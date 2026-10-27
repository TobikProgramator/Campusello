<script setup lang="ts">
// Icon-only row action: always visible, named for screen readers, 44px tap area on touch screens
withDefaults(defineProps<{ label: string; tone?: 'default' | 'danger' }>(), { tone: 'default' })
defineEmits<{ click: [event: MouseEvent] }>()
</script>

<template>
  <button
    type="button"
    :aria-label="label"
    :title="label"
    class="inline-grid size-11 shrink-0 place-items-center rounded-xl text-zinc-500 transition dark:text-zinc-400 fine:size-8"
    :class="tone === 'danger'
      ? 'hover:bg-rose-50 hover:text-rose-700 dark:hover:bg-rose-950/50 dark:hover:text-rose-400'
      : 'hover:bg-zinc-100 hover:text-zinc-900 dark:hover:bg-zinc-800 dark:hover:text-white'"
    @click="$emit('click', $event)"
  >
    <slot />
  </button>
</template>
