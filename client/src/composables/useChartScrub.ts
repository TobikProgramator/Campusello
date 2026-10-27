import { ref } from 'vue'

/**
 * Pointer + keyboard inspection for hand-built charts.
 * - mouse: hover previews, click pins, leaving clears an unpinned preview
 * - touch/pen: tap or drag selects and stays selected until cleared
 * - keyboard: arrows / Home / End move, Escape clears
 * `indexAt` maps a pointer event to a data index (or null when out of range).
 */
export function useChartScrub(
  count: () => number,
  indexAt: (e: PointerEvent, el: Element) => number | null,
) {
  const active = ref<number | null>(null)
  const pinned = ref(false)
  let downIndex: number | null = null
  let prevIndex: number | null = null
  let moved = false

  function clear() {
    active.value = null
    pinned.value = false
  }

  function onPointerDown(e: PointerEvent) {
    const idx = indexAt(e, e.currentTarget as Element)
    if (idx === null) return
    if (e.pointerType === 'mouse' && e.button !== 0) return
    prevIndex = pinned.value ? active.value : null
    downIndex = idx
    moved = false
    active.value = idx
    pinned.value = true
  }

  function onPointerMove(e: PointerEvent) {
    const touchLike = e.pointerType !== 'mouse'
    if (touchLike && downIndex === null) return
    if (e.pointerType === 'mouse' && pinned.value && e.buttons === 0) return
    const idx = indexAt(e, e.currentTarget as Element)
    if (idx === null) return
    if (idx !== downIndex) moved = true
    active.value = idx
  }

  function onPointerUp(e: PointerEvent) {
    // A tap on the already selected point toggles it off
    if (downIndex !== null && !moved && downIndex === prevIndex) clear()
    downIndex = null
    if (e.pointerType === 'mouse') return
  }

  function onPointerCancel() {
    // Browser took over (vertical scroll): keep whatever is selected
    downIndex = null
  }

  function onPointerLeave(e: PointerEvent) {
    if (e.pointerType === 'mouse' && !pinned.value) active.value = null
  }

  function onKeydown(e: KeyboardEvent) {
    const n = count()
    if (!n) return
    const cur = active.value
    let next: number | null = null
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown') next = cur === null ? 0 : Math.min(n - 1, cur + 1)
    else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') next = cur === null ? n - 1 : Math.max(0, cur - 1)
    else if (e.key === 'Home') next = 0
    else if (e.key === 'End') next = n - 1
    else if (e.key === 'Escape') {
      clear()
      return
    } else return
    e.preventDefault()
    active.value = next
    pinned.value = true
  }

  const handlers = {
    pointerdown: onPointerDown,
    pointermove: onPointerMove,
    pointerup: onPointerUp,
    pointercancel: onPointerCancel,
    pointerleave: onPointerLeave,
    keydown: onKeydown,
  }

  return { active, pinned, clear, handlers }
}

/** Index of an equal-width band under the pointer (bar charts). */
export function bandIndexAt(n: number) {
  return (e: PointerEvent, el: Element) => {
    if (!n) return null
    const r = el.getBoundingClientRect()
    if (!r.width) return null
    const f = (e.clientX - r.left) / r.width
    return Math.min(n - 1, Math.max(0, Math.floor(f * n)))
  }
}
