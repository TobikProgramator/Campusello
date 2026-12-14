import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { budgetApi } from '../services/api'
import { getDeviceId, getTimeZone } from '../services/device'

function urlBase64ToUint8Array(base64String: string): Uint8Array<ArrayBuffer> {
  const padding = '='.repeat((4 - (base64String.length % 4)) % 4)
  const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/')
  const rawData = window.atob(base64)
  const outputArray = new Uint8Array(rawData.length)
  for (let i = 0; i < rawData.length; ++i) {
    outputArray[i] = rawData.charCodeAt(i)
  }
  return outputArray
}

function arrayBufferToBase64Url(buffer: ArrayBuffer | null): string {
  if (!buffer) return ''
  const bytes = new Uint8Array(buffer)
  let binary = ''
  for (let i = 0; i < bytes.byteLength; i++) {
    binary += String.fromCharCode(bytes[i])
  }
  return window.btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
}

function getSubscriptionPayload(sub: PushSubscription) {
  const json = typeof sub.toJSON === 'function' ? sub.toJSON() : {}
  let p256dh = json.keys?.p256dh || ''
  let auth = json.keys?.auth || ''

  // Fallback for Safari iOS where sub.toJSON().keys may be missing
  if (!p256dh && typeof sub.getKey === 'function') {
    try {
      const keyBuffer = sub.getKey('p256dh')
      if (keyBuffer) {
        p256dh = arrayBufferToBase64Url(keyBuffer)
      }
    } catch (e) {
      console.warn('Could not extract p256dh via getKey:', e)
    }
  }

  if (!auth && typeof sub.getKey === 'function') {
    try {
      const authBuffer = sub.getKey('auth')
      if (authBuffer) {
        auth = arrayBufferToBase64Url(authBuffer)
      }
    } catch (e) {
      console.warn('Could not extract auth via getKey:', e)
    }
  }

  const endpoint = sub.endpoint || json.endpoint || ''

  return {
    endpoint,
    p256dh,
    auth,
  }
}

const OPT_OUT_KEY = 'push.deviceOptOut'

function isDeviceOptedOut(): boolean {
  try { return localStorage.getItem(OPT_OUT_KEY) === '1' } catch { return false }
}

function setDeviceOptOut(value: boolean) {
  try {
    if (value) localStorage.setItem(OPT_OUT_KEY, '1')
    else localStorage.removeItem(OPT_OUT_KEY)
  } catch {
    // storage unavailable; the device simply stays auto-enrolled
  }
}

function sameKey(sub: PushSubscription, vapidKey: string): boolean {
  const current = sub.options?.applicationServerKey
  if (!current) return true
  return arrayBufferToBase64Url(current as ArrayBuffer) === vapidKey.replace(/=+$/, '')
}

export const useNotificationsStore = defineStore('notifications', () => {
  const isSupported = ref(false)
  const permission = ref<NotificationPermission>('default')
  const isSubscribed = ref(false)
  const notifyDailyLimit = ref(true)
  const notifyRecurringBills = ref(true)
  // Quiet hours for this device, "HH:MM"; both empty = off
  const quietStart = ref('')
  const quietEnd = ref('')
  const isLoading = ref(false)
  const isTesting = ref(false)
  const statusMessage = ref('')
  const errorMessage = ref('')

  const canEnable = computed(() => isSupported.value && permission.value !== 'denied')

  async function checkSupport() {
    isSupported.value =
      typeof window !== 'undefined' &&
      'serviceWorker' in navigator &&
      'PushManager' in window &&
      'Notification' in window

    if (isSupported.value) {
      permission.value = Notification.permission
    }
  }

  async function syncSubscription(sub: PushSubscription) {
    const { endpoint, p256dh, auth } = getSubscriptionPayload(sub)
    if (!endpoint || !p256dh || !auth) {
      throw new Error(
        'Prohlížeč neposkytl potřebné šifrovací klíče pro doručení notifikací.'
      )
    }
    await budgetApi.subscribePush({
      endpoint,
      keys: {
        p256dh,
        auth,
      },
      device_id: getDeviceId(),
      notify_daily_limit: notifyDailyLimit.value,
      notify_recurring_bills: notifyRecurringBills.value,
      quiet_start: quietStart.value || null,
      quiet_end: quietEnd.value || null,
      timezone: getTimeZone(),
    })
  }

  /**
   * Makes this device a push target for the signed-in user. A subscription made with
   * outdated VAPID keys is replaced, and the server record is always refreshed so the
   * endpoint belongs to whoever is signed in here now.
   */
  async function enrollDevice(): Promise<boolean> {
    const vapidKey = await budgetApi.getVapidPublicKey()
    const reg = await navigator.serviceWorker.ready

    let sub = await reg.pushManager.getSubscription()
    if (sub && !sameKey(sub, vapidKey)) {
      const staleEndpoint = sub.endpoint
      await sub.unsubscribe()
      await budgetApi.unsubscribePush(staleEndpoint).catch(() => {})
      sub = null
    }
    if (!sub) {
      sub = await reg.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: urlBase64ToUint8Array(vapidKey),
      })
    }
    await syncSubscription(sub)
    return true
  }

  async function init() {
    await checkSupport()
    if (!isSupported.value) return

    try {
      const settings = await budgetApi.getNotificationSettings()
      notifyDailyLimit.value = settings.notify_daily_limit
      notifyRecurringBills.value = settings.notify_recurring_bills
      quietStart.value = settings.quiet_start || ''
      quietEnd.value = settings.quiet_end || ''

      // Permission already granted on this device and not switched off here: enroll it
      // automatically so every signed-in device gets the alerts without a manual step.
      if (Notification.permission === 'granted' && !isDeviceOptedOut()) {
        try {
          isSubscribed.value = await enrollDevice()
        } catch (enrollErr) {
          console.warn('Automatic device enrollment failed:', enrollErr)
          isSubscribed.value = false
        }
        return
      }

      const reg = await navigator.serviceWorker.ready
      isSubscribed.value = Boolean(await reg.pushManager.getSubscription())
    } catch {
      // User might not be logged in yet or service worker still loading
    }
  }

  /** Called on sign-out: this device stops receiving the account's notifications. */
  async function releaseDevice() {
    if (!('serviceWorker' in navigator) || !('PushManager' in window)) return
    const work = (async () => {
      const reg = await navigator.serviceWorker.ready
      const sub = await reg.pushManager.getSubscription()
      if (!sub) return
      const endpoint = sub.endpoint
      await budgetApi.unsubscribePush(endpoint).catch(() => {})
      await sub.unsubscribe()
    })()
    // Never hold sign-out hostage to a slow network
    await Promise.race([work.catch(() => {}), new Promise((resolve) => setTimeout(resolve, 2500))])
    isSubscribed.value = false
  }

  async function enableNotifications(): Promise<boolean> {
    if (!isSupported.value) {
      errorMessage.value = 'Tento prohlížeč nepodporuje Web Push notifikace.'
      return false
    }

    isLoading.value = true
    errorMessage.value = ''
    statusMessage.value = ''

    try {
      const perm = await Notification.requestPermission()
      permission.value = perm

      if (perm !== 'granted') {
        errorMessage.value =
          perm === 'denied'
            ? 'Oznámení byla v prohlížeči zakázána. Pro zapnutí je povol v nastavení webu.'
            : 'Oprávnění k oznámením nebylo uděleno.'
        isLoading.value = false
        return false
      }

      setDeviceOptOut(false)
      await enrollDevice()
      isSubscribed.value = true
      statusMessage.value = 'Oznámení byla úspěšně aktivována!'
      return true
    } catch (err: any) {
      console.error('Chyba při přihlašování k notifikacím:', err)
      isSubscribed.value = false
      errorMessage.value =
        err?.response?.data?.detail ||
        err?.message ||
        'Nepodařilo se aktivovat push notifikace na tomto zařízení.'
      return false
    } finally {
      isLoading.value = false
    }
  }

  async function disableNotifications(): Promise<boolean> {
    isLoading.value = true
    errorMessage.value = ''
    statusMessage.value = ''

    try {
      setDeviceOptOut(true)
      if ('serviceWorker' in navigator) {
        const reg = await navigator.serviceWorker.ready
        const sub = await reg.pushManager.getSubscription()
        if (sub) {
          const endpoint = sub.endpoint
          await sub.unsubscribe()
          try {
            await budgetApi.unsubscribePush(endpoint)
          } catch {
            // Ignore server-side deletion error
          }
        }
      }
      isSubscribed.value = false
      statusMessage.value = 'Oznámení byla vypnuta.'
      return true
    } catch (err: any) {
      console.error('Chyba při vypínání notifikací:', err)
      errorMessage.value = 'Nepodařilo se odhlásit odběr notifikací.'
      return false
    } finally {
      isLoading.value = false
    }
  }

  async function updateSetting(
    key: 'notifyDailyLimit' | 'notifyRecurringBills',
    value: boolean
  ) {
    if (key === 'notifyDailyLimit') notifyDailyLimit.value = value
    if (key === 'notifyRecurringBills') notifyRecurringBills.value = value

    try {
      await budgetApi.updateNotificationSettings({
        notify_daily_limit: notifyDailyLimit.value,
        notify_recurring_bills: notifyRecurringBills.value,
      })
    } catch (err) {
      console.warn('Nepodařilo se uložit nastavení notifikací na server:', err)
    }
  }

  /** Quiet hours for this device only; pass two empty strings to turn them off. */
  async function updateQuietHours(start: string, end: string) {
    quietStart.value = start
    quietEnd.value = end
    try {
      await budgetApi.updateNotificationSettings({
        quiet_start: start && end ? start : null,
        quiet_end: start && end ? end : null,
        timezone: getTimeZone(),
      })
    } catch (err) {
      console.warn('Nepodařilo se uložit tichý režim na server:', err)
    }
  }

  async function testNotification(type: 'general' | 'limit' | 'bill' = 'general'): Promise<boolean> {
    isTesting.value = true
    errorMessage.value = ''
    statusMessage.value = ''

    try {
      // Auto-resync browser subscription to server if available
      if ('serviceWorker' in navigator) {
        try {
          const reg = await navigator.serviceWorker.ready
          const sub = await reg.pushManager.getSubscription()
          if (sub) {
            await syncSubscription(sub)
            isSubscribed.value = true
          }
        } catch (resyncErr) {
          console.warn('Auto-resync before test failed:', resyncErr)
        }
      }

      const res = await budgetApi.testPushNotification(type)
      if (res.status === 'ok') {
        const typeLabel =
          type === 'limit'
            ? 'Test překročení limitu byl odeslán!'
            : type === 'bill'
            ? 'Test blížící se platby byl odeslán!'
            : 'Testovací notifikace byla úspěšně odeslána!'
        statusMessage.value = `${typeLabel} Měla by se za okamžik zobrazit na tvém zařízení.`
        return true
      }
      errorMessage.value = res.detail || 'Testovací zprávu se nepodařilo doručit.'
      return false
    } catch (err: any) {
      errorMessage.value =
        err?.response?.data?.detail || 'Chyba při odesílání testovací notifikace.'
      return false
    } finally {
      isTesting.value = false
    }
  }

  return {
    isSupported,
    permission,
    isSubscribed,
    notifyDailyLimit,
    notifyRecurringBills,
    quietStart,
    quietEnd,
    isLoading,
    isTesting,
    statusMessage,
    errorMessage,
    canEnable,
    init,
    releaseDevice,
    enableNotifications,
    disableNotifications,
    updateSetting,
    updateQuietHours,
    testNotification,
  }
})
