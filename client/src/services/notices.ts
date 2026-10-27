import { ref } from 'vue'

export interface Notice {
  id: number
  title: string
  body: string
  url: string
}

/** In-app alerts: shown on the device that caused them, or when a push arrives while the app is focused. */
export const notices = ref<Notice[]>([])

let nextId = 1

export function pushNotice(notice: { title?: string; body?: string; url?: string }) {
  if (!notice.title) return
  // Same alert already on screen (e.g. header and push for one event): keep a single copy
  if (notices.value.some((n) => n.title === notice.title && n.body === (notice.body || ''))) return
  const entry: Notice = { id: nextId++, title: notice.title, body: notice.body || '', url: notice.url || '/' }
  notices.value = [...notices.value.slice(-2), entry]
  setTimeout(() => dismissNotice(entry.id), 8000)
}

export function dismissNotice(id: number) {
  notices.value = notices.value.filter((n) => n.id !== id)
}

/** Reads the server's X-Notices header (URL-encoded JSON list). */
export function pushNoticesFromHeader(raw: string | undefined) {
  if (!raw) return
  try {
    const list = JSON.parse(decodeURIComponent(raw))
    if (Array.isArray(list)) list.forEach(pushNotice)
  } catch {
    // malformed header; nothing to show
  }
}
