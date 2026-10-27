// Stale-while-revalidate cache for read requests: pages paint from the last response
// instantly and update when the fresh one lands. Persisted so a reopened app paints at once too.
const STORAGE_KEY = 'budget.swrCache.v1'
const store = new Map<string, unknown>()

try {
  const raw = localStorage.getItem(STORAGE_KEY)
  if (raw) for (const [key, value] of Object.entries(JSON.parse(raw))) store.set(key, value)
} catch {
  // storage unavailable or corrupt: start empty
}

let persistTimer: ReturnType<typeof setTimeout> | undefined
function persist() {
  clearTimeout(persistTimer)
  persistTimer = setTimeout(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(Object.fromEntries(store)))
    } catch {
      // quota exceeded: memory cache still works
    }
  }, 300)
}

/**
 * Runs `fetcher`, handing `apply` the cached value first (when `stale` and one exists)
 * and the fresh value after. Use `stale: false` after edits so old data never flashes back.
 */
export async function swr<T>(key: string, fetcher: () => Promise<T>, apply: (data: T) => void, stale = true): Promise<T> {
  if (stale && store.has(key)) apply(store.get(key) as T)
  const fresh = await fetcher()
  store.set(key, fresh)
  persist()
  apply(fresh)
  return fresh
}

/** Overwrite a cached value with the server's response to an edit. */
export function setCached<T>(key: string, value: T) {
  store.set(key, value)
  persist()
}

export function hasCached(key: string): boolean {
  return store.has(key)
}

/** Call on sign-in and sign-out so one account never sees another's data. */
export function clearCache() {
  store.clear()
  clearTimeout(persistTimer)
  try {
    localStorage.removeItem(STORAGE_KEY)
  } catch {
    // ignore
  }
}
