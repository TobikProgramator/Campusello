<script setup lang="ts">
// In-app dropdown replacing native <select>: ARIA select-only combobox. DOM focus stays on the trigger
// (aria-activedescendant points at the active option), so BaseModal's focus trap and Escape keep working.
import { computed, nextTick, onBeforeUnmount, ref, useId, watch } from 'vue'
import { Check, ChevronDown } from 'lucide-vue-next'

type Value = string | number | null

const props = withDefaults(defineProps<{
  modelValue: Value
  options: { value: Value; label: string }[]
  /** Visible label rendered above the field (inherits the wrapper's text styles) */
  label?: string
  /** Accessible name when there is no visible label */
  ariaLabel?: string
  placeholder?: string
  disabled?: boolean
  /** sm matches the compact filter bar, md the form fields */
  size?: 'sm' | 'md'
}>(), { label: '', ariaLabel: undefined, placeholder: 'Vyber…', disabled: false, size: 'md' })

const emit = defineEmits<{ 'update:modelValue': [value: Value] }>()

const uid = useId()
const labelId = `${uid}-label`
const listId = `${uid}-list`
const optionId = (i: number) => `${uid}-opt-${i}`

const trigger = ref<HTMLElement | null>(null)
const list = ref<HTMLElement | null>(null)
const open = ref(false)
const activeIndex = ref(-1)
const placement = ref<{ top?: string; bottom?: string; left: string; width: string; maxHeight: string }>({ left: '0px', width: '0px', maxHeight: '288px' })

const selectedIndex = computed(() => props.options.findIndex((o) => o.value === props.modelValue))
const selectedLabel = computed(() => props.options[selectedIndex.value]?.label ?? '')

function position() {
  if (!trigger.value) return
  const rect = trigger.value.getBoundingClientRect()
  const gap = 6
  const below = window.innerHeight - rect.bottom - gap - 8
  const above = rect.top - gap - 8
  // Open upwards only when the list would be cramped below and there is more room above (e.g. bottom sheets)
  const up = below < 200 && above > below
  const maxHeight = Math.max(120, Math.min(288, up ? above : below))
  placement.value = {
    left: `${rect.left}px`,
    width: `${rect.width}px`,
    maxHeight: `${maxHeight}px`,
    ...(up ? { bottom: `${window.innerHeight - rect.top + gap}px` } : { top: `${rect.bottom + gap}px` }),
  }
}

function scrollActiveIntoView() {
  nextTick(() => list.value?.querySelector<HTMLElement>(`#${CSS.escape(optionId(activeIndex.value))}`)?.scrollIntoView({ block: 'nearest' }))
}

function openList(index = selectedIndex.value >= 0 ? selectedIndex.value : 0) {
  if (props.disabled || !props.options.length) return
  position()
  open.value = true
  activeIndex.value = Math.min(Math.max(index, 0), props.options.length - 1)
  scrollActiveIntoView()
}

function closeList() {
  open.value = false
}

function choose(index: number) {
  const option = props.options[index]
  if (option && option.value !== props.modelValue) emit('update:modelValue', option.value)
  closeList()
}

function move(index: number) {
  activeIndex.value = Math.min(Math.max(index, 0), props.options.length - 1)
  scrollActiveIntoView()
}

// Type-to-select: letters jump to the first matching option, ignoring case and diacritics
let typed = ''
let typedTimer: ReturnType<typeof setTimeout> | undefined
const fold = (text: string) => text.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
function typeahead(char: string) {
  typed += fold(char)
  clearTimeout(typedTimer)
  typedTimer = setTimeout(() => { typed = '' }, 500)
  const start = typed.length === 1 ? activeIndex.value + 1 : activeIndex.value
  const order = [...props.options.keys()].map((i) => (i + Math.max(start, 0)) % props.options.length)
  const match = order.find((i) => fold(props.options[i].label).startsWith(typed))
  if (match === undefined) return
  if (open.value) move(match)
  else openList(match)
}

function onKeydown(event: KeyboardEvent) {
  if (props.disabled) return
  const { key } = event
  if (!open.value) {
    if (['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(key)) {
      event.preventDefault()
      openList()
    } else if (key === 'Home' || key === 'End') {
      event.preventDefault()
      openList(key === 'Home' ? 0 : props.options.length - 1)
    } else if (key.length === 1 && !event.ctrlKey && !event.metaKey && !event.altKey) {
      typeahead(key)
    }
    return
  }
  switch (key) {
    case 'ArrowDown':
      event.preventDefault()
      if (event.altKey) choose(activeIndex.value)
      else move(activeIndex.value + 1)
      break
    case 'ArrowUp':
      event.preventDefault()
      if (event.altKey) choose(activeIndex.value)
      else move(activeIndex.value - 1)
      break
    case 'Home':
      event.preventDefault(); move(0); break
    case 'End':
      event.preventDefault(); move(props.options.length - 1); break
    case 'PageDown':
      event.preventDefault(); move(activeIndex.value + 10); break
    case 'PageUp':
      event.preventDefault(); move(activeIndex.value - 10); break
    case 'Enter':
    case ' ':
      event.preventDefault()
      choose(activeIndex.value)
      break
    case 'Escape':
      // Close only the list; an enclosing modal must not see this Escape
      event.preventDefault()
      event.stopPropagation()
      closeList()
      break
    case 'Tab':
      choose(activeIndex.value)
      break
    default:
      if (key.length === 1 && !event.ctrlKey && !event.metaKey && !event.altKey) typeahead(key)
  }
}

function onOptionClick(index: number) {
  choose(index)
  trigger.value?.focus()
}

function onPointerDownOutside(event: PointerEvent) {
  const target = event.target as Node
  if (trigger.value?.contains(target) || list.value?.contains(target)) return
  closeList()
}

watch(open, (isOpen) => {
  if (isOpen) {
    document.addEventListener('pointerdown', onPointerDownOutside, true)
    window.addEventListener('resize', position)
    window.addEventListener('scroll', position, true)
  } else {
    document.removeEventListener('pointerdown', onPointerDownOutside, true)
    window.removeEventListener('resize', position)
    window.removeEventListener('scroll', position, true)
  }
})
watch(() => props.disabled, (disabled) => { if (disabled) closeList() })
onBeforeUnmount(() => {
  closeList()
  document.removeEventListener('pointerdown', onPointerDownOutside, true)
  window.removeEventListener('resize', position)
  window.removeEventListener('scroll', position, true)
  clearTimeout(typedTimer)
})
</script>

<template>
  <div class="w-full">
    <span v-if="label" :id="labelId" class="block" @click="!disabled && trigger?.focus()">{{ label }}</span>
    <div
      ref="trigger"
      role="combobox"
      :tabindex="disabled ? -1 : 0"
      aria-haspopup="listbox"
      :aria-expanded="open"
      :aria-controls="listId"
      :aria-labelledby="label ? labelId : undefined"
      :aria-label="label ? undefined : ariaLabel"
      :aria-activedescendant="open && activeIndex >= 0 ? optionId(activeIndex) : undefined"
      :aria-disabled="disabled || undefined"
      class="flex min-h-11 w-full cursor-pointer select-none items-center justify-between gap-2 rounded-xl border bg-white px-3 text-left text-base font-normal outline-none transition dark:bg-zinc-950"
      :class="[
        label ? 'mt-1.5' : '',
        size === 'sm' ? 'md:text-xs' : 'md:text-sm',
        open ? 'border-blue-500 ring-2 ring-blue-500/30' : 'border-zinc-200 hover:border-zinc-300 focus-visible:border-blue-500 focus-visible:ring-2 focus-visible:ring-blue-500/30 dark:border-zinc-700 dark:hover:border-zinc-600',
        disabled ? 'cursor-not-allowed bg-zinc-50 opacity-60 dark:bg-zinc-900' : '',
      ]"
      @click="open ? closeList() : openList()"
      @keydown="onKeydown"
      @blur="closeList"
    >
      <span class="min-w-0 truncate" :class="selectedLabel ? 'text-zinc-900 dark:text-zinc-100' : 'text-zinc-500 dark:text-zinc-400'">
        {{ selectedLabel || placeholder }}
      </span>
      <ChevronDown :size="16" class="shrink-0 text-zinc-500 transition-transform duration-150 dark:text-zinc-400" :class="open ? 'rotate-180' : ''" aria-hidden="true" />
    </div>

    <Teleport to="body">
      <Transition
        enter-active-class="transition duration-100 ease-out motion-reduce:transition-none"
        enter-from-class="opacity-0 scale-[0.98]"
        leave-active-class="transition duration-75 ease-in motion-reduce:transition-none"
        leave-to-class="opacity-0"
      >
        <!-- mousedown.prevent keeps focus on the trigger while choosing with the pointer -->
        <ul
          v-show="open"
          :id="listId"
          ref="list"
          role="listbox"
          :aria-labelledby="label ? labelId : undefined"
          :aria-label="label ? undefined : ariaLabel"
          class="fixed z-[70] overflow-y-auto overscroll-contain rounded-xl border border-zinc-200 bg-white p-1 text-sm shadow-lg shadow-zinc-900/10 dark:border-zinc-700 dark:bg-zinc-900 dark:shadow-black/40"
          :style="placement"
          @mousedown.prevent
        >
          <li
            v-for="(option, i) in options"
            :id="optionId(i)"
            :key="String(option.value)"
            role="option"
            :aria-selected="i === selectedIndex"
            class="flex min-h-11 cursor-pointer items-center justify-between gap-3 rounded-lg px-3 fine:min-h-9"
            :class="[
              i === activeIndex ? 'bg-zinc-100 dark:bg-zinc-800' : '',
              i === selectedIndex ? 'font-semibold text-blue-700 dark:text-blue-400' : 'text-zinc-800 dark:text-zinc-200',
            ]"
            @pointermove="activeIndex = i"
            @click="onOptionClick(i)"
          >
            <span class="min-w-0 truncate">{{ option.label }}</span>
            <Check v-if="i === selectedIndex" :size="15" class="shrink-0" aria-hidden="true" />
          </li>
        </ul>
      </Transition>
    </Teleport>
  </div>
</template>
