<script setup lang="ts">
import { X } from 'lucide-vue-next'

defineProps<{ active: boolean; pinned?: boolean; hint: string }>()
defineEmits<{ clear: [] }>()
</script>

<template>
  <!-- Fixed height so selecting never shifts the chart below -->
  <div class="mb-3 flex min-h-[40px] items-center justify-between gap-2" aria-live="polite">
    <div
      v-if="active"
      class="inline-flex min-w-0 flex-wrap items-center gap-x-2 gap-y-0.5 rounded-lg bg-zinc-900 px-3 py-1.5 text-xs text-white shadow-md dark:bg-zinc-100 dark:text-zinc-900"
    >
      <slot />
    </div>
    <p v-else class="text-xs text-zinc-500 dark:text-zinc-400">{{ hint }}</p>
    <button
      v-if="active && pinned"
      type="button"
      class="inline-flex size-11 shrink-0 items-center justify-center rounded-xl text-zinc-500 transition hover:bg-zinc-100 hover:text-zinc-900 dark:text-zinc-400 dark:hover:bg-zinc-800 dark:hover:text-white"
      aria-label="Zrušit výběr"
      @click="$emit('clear')"
    >
      <X :size="16" />
    </button>
  </div>
</template>
