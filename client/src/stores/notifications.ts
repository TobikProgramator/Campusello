import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { budgetApi } from '../services/api'

function urlBase64ToUint8Array(base64String: string): Uint8Array {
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

export const useNotificationsStore = defineStore('notifications', () => {
  const isSupported = ref(false)
  const permission = ref<NotificationPermission>('default')
  const isSubscribed = ref(false)
  const notifyDailyLimit = ref(true)
  const notifyRecurringBills = ref(true)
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
      notify_daily_limit: notifyDailyLimit.value,
      notify_recurring_bills: notifyRecurringBills.value,
    })
  }

  async function init() {
    await checkSupport()
    if (!isSupported.value) return

    try {
      const reg = await navigator.serviceWorker.ready
      const sub = await reg.pushManager.getSubscription()

      // Fetch user settings from server
      const settings = await budgetApi.getNotificationSettings()
      notifyDailyLimit.value = settings.notify_daily_limit
      notifyRecurringBills.value = settings.notify_recurring_bills

      if (sub) {
        // If server doesn't have subscription yet, sync it
        if (!settings.subscribed) {
          try {
            await syncSubscription(sub)
            isSubscribed.value = true
          } catch (syncErr) {
            console.warn('Sync existing subscription failed:', syncErr)
            isSubscribed.value = false
          }
        } else {
          isSubscribed.value = true
        }
      } else {
        isSubscribed.value = false
      }
    } catch {
      // User might not be logged in yet or service worker still loading
    }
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

      const vapidKey = await budgetApi.getVapidPublicKey()
      const reg = await navigator.serviceWorker.ready

      let sub = await reg.pushManager.getSubscription()
      if (!sub) {
        sub = await reg.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey: urlBase64ToUint8Array(vapidKey),
        })
      }

      await syncSubscription(sub)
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
    isLoading,
    isTesting,
    statusMessage,
    errorMessage,
    canEnable,
    init,
    enableNotifications,
    disableNotifications,
    updateSetting,
    testNotification,
  }
})
