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

  event.waitUntil(self.registration.showNotification(data.title, options))
})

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
