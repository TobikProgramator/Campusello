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

  async function init() {
    await checkSupport()
    if (!isSupported.value) return

    try {
      const reg = await navigator.serviceWorker.ready
      const sub = await reg.pushManager.getSubscription()
      isSubscribed.value = !!sub

      // Fetch user settings from server
      const settings = await budgetApi.getNotificationSettings()
      notifyDailyLimit.value = settings.notify_daily_limit
      notifyRecurringBills.value = settings.notify_recurring_bills

      // If browser has subscription but server doesn't, sync it
      if (sub && !settings.subscribed) {
        await syncSubscription(sub)
      }
    } catch {
      // User might not be logged in yet or service worker still loading
    }
  }

  async function syncSubscription(sub: PushSubscription) {
    const json = sub.toJSON()
    if (!json.endpoint || !json.keys?.p256dh || !json.keys?.auth) return
    await budgetApi.subscribePush({
      endpoint: json.endpoint,
      keys: {
        p256dh: json.keys.p256dh,
        auth: json.keys.auth,
      },
      notify_daily_limit: notifyDailyLimit.value,
      notify_recurring_bills: notifyRecurringBills.value,
    })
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
      errorMessage.value =
        err?.message || 'Nepodařilo se aktivovat push notifikace na tomto zařízení.'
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

  async function testNotification(): Promise<boolean> {
    isTesting.value = true
    errorMessage.value = ''
    statusMessage.value = ''

    try {
      const res = await budgetApi.testPushNotification()
      if (res.status === 'ok') {
        statusMessage.value = 'Testovací notifikace byla úspěšně odeslána! Měla by se za okamžik zobrazit.'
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
