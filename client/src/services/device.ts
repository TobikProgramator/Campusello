const DEVICE_ID_KEY = 'push.deviceId'

let cached: string | undefined

/**
 * Stable per-install id. The server uses it to keep one push subscription per device,
 * keep notification settings per device, and skip the device that caused an alert.
 */
export function getDeviceId(): string | undefined {
  if (cached) return cached
  try {
    let id = localStorage.getItem(DEVICE_ID_KEY)
    if (!id) {
      id = typeof crypto.randomUUID === 'function'
        ? crypto.randomUUID()
        : Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, '0')).join('')
      localStorage.setItem(DEVICE_ID_KEY, id)
    }
    cached = id
    return id
  } catch {
    // storage unavailable; the server falls back to matching by endpoint
    return undefined
  }
}

export function getTimeZone(): string | undefined {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone
  } catch {
    return undefined
  }
}
