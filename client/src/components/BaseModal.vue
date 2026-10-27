<script lang="ts">
// Shared across every open dialog: only the topmost one reacts to Escape/Tab, and the page stays locked until the last one closes
const openStack: symbol[] = []
let scrollLocks = 0

function lockScroll() {
  if (scrollLocks++ === 0) document.body.style.overflow = 'hidden'
}

function unlockScroll() {
  if (--scrollLocks === 0) document.body.style.overflow = ''
}

const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
</script>

<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'

// stacked: sits above another open modal (e.g. a confirmation opened from inside a form)
const props = defineProps<{ open: boolean; labelledby: string; describedby?: string; stacked?: boolean }>()
const emit = defineEmits<{ close: [] }>()

const panel = ref<HTMLElement | null>(null)
const id = Symbol('modal')
let active = false
let returnFocusTo: HTMLElement | null = null

function focusables() {
  if (!panel.value) return []
  return [...panel.value.querySelectorAll<HTMLElement>(FOCUSABLE)].filter((el) => el.getClientRects().length > 0)
}

function onKeydown(event: KeyboardEvent) {
  if (openStack[openStack.length - 1] !== id || !panel.value) return
  if (event.key === 'Escape') {
    event.preventDefault()
    emit('close')
    return
  }
  if (event.key !== 'Tab') return
  const items = focusables()
  if (!items.length) {
    event.preventDefault()
    panel.value.focus()
    return
  }
  const first = items[0]
  const last = items[items.length - 1]
  const current = document.activeElement
  const outside = !panel.value.contains(current)
  if (event.shiftKey && (current === first || current === panel.value || outside)) {
    event.preventDefault()
    last.focus()
  } else if (!event.shiftKey && (current === last || outside)) {
    event.preventDefault()
    first.focus()
  }
}

async function activate() {
  if (active) return
  active = true
  returnFocusTo = document.activeElement instanceof HTMLElement ? document.activeElement : null
  openStack.push(id)
  document.addEventListener('keydown', onKeydown)
  lockScroll()
  await nextTick()
  // An explicit autofocus field wins; otherwise focus the dialog itself so no keyboard pops up unasked on phones
  const target = panel.value?.querySelector<HTMLElement>('[autofocus]') ?? panel.value
  target?.focus()
}

function deactivate() {
  if (!active) return
  active = false
  openStack.splice(openStack.indexOf(id), 1)
  document.removeEventListener('keydown', onKeydown)
  unlockScroll()
  if (returnFocusTo?.isConnected && returnFocusTo !== document.body) returnFocusTo.focus()
  returnFocusTo = null
}

watch(() => props.open, (open) => (open ? void activate() : deactivate()), { immediate: true })
onBeforeUnmount(deactivate)
</script>

<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="open" class="fixed inset-0 flex items-end justify-center bg-zinc-950/35 p-0 backdrop-blur-[2px] sm:items-center sm:p-4" :class="stacked ? 'z-[60]' : 'z-50'" @click.self="emit('close')">
        <section
          ref="panel"
          :role="stacked ? 'alertdialog' : 'dialog'"
          aria-modal="true"
          :aria-labelledby="labelledby"
          :aria-describedby="describedby"
          tabindex="-1"
          class="w-full max-w-md rounded-t-3xl border border-zinc-200 bg-white p-6 shadow-2xl outline-none dark:border-zinc-800 dark:bg-zinc-900 sm:rounded-3xl"
        >
          <slot />
        </section>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.modal-enter-active, .modal-leave-active { transition: opacity .18s ease; }
.modal-enter-from, .modal-leave-to { opacity: 0; }
</style>
