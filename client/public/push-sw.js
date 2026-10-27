// Push notification event listener for Campusello PWA

self.addEventListener('push', (event) => {
  let data = {
    title: 'Campusello',
    body: 'Nové oznámení z Campusello.',
    icon: '/icons/campusello-192.png',
    badge: '/icons/campusello-192.png',
    url: '/',
    tag: 'campusello',
  }

  if (event.data) {
    try {
      const parsed = event.data.json()
      data = { ...data, ...parsed }
    } catch (e) {
      data.body = event.data.text()
    }
  }

  const options = {
    body: data.body,
    icon: data.icon || '/icons/campusello-192.png',
    badge: data.badge || '/icons/campusello-192.png',
    data: {
      url: data.url || '/',
      dateOfArrival: Date.now(),
    },
    vibrate: [100, 50, 100],
    // Same tag replaces the earlier notification silently instead of alerting twice
    tag: data.tag || 'campusello-alert',
  }

  event.waitUntil(
    focusedClient().then((client) => {
      // App open and focused: show an in-app banner instead of a system notification.
      // Only Chromium allows skipping the notification; Safari/iOS revoke the subscription
      // after pushes that show nothing, and Firefox counts them against a quota.
      if (client && canSkipSystemNotification()) {
        client.postMessage({ type: 'push-notice', title: data.title, body: data.body, url: data.url })
        return
      }
      return self.registration.showNotification(data.title, options)
    })
  )
})

function focusedClient() {
  return clients
    .matchAll({ type: 'window', includeUncontrolled: true })
    .then((list) => list.find((c) => c.focused && c.visibilityState === 'visible'))
}

function canSkipSystemNotification() {
  const ua = self.navigator.userAgent
  return /Chrome|Chromium|Edg\//.test(ua) && !/Firefox|FxiOS|CriOS/.test(ua)
}

self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  const targetUrl = event.notification.data?.url || '/'

  event.waitUntil(
    clients.matchAll({ type: 'window', includeUncontrolled: true }).then((windowClients) => {
      // If a tab is already open with the app, focus it and navigate
      for (const client of windowClients) {
        if ('focus' in client) {
          if (client.url.includes(self.location.origin)) {
            client.focus()
            if ('navigate' in client && targetUrl !== '/') {
              return client.navigate(targetUrl)
            }
            return client
          }
        }
      }
      // Otherwise open a new window
      if (clients.openWindow) {
        return clients.openWindow(targetUrl)
      }
    })
  )
})
