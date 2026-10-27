<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { X } from 'lucide-vue-next'
import { dismissNotice, notices, pushNotice, type Notice } from '../services/notices'

const router = useRouter()

function onServiceWorkerMessage(event: MessageEvent) {
  if (event.data?.type === 'push-notice') pushNotice(event.data)
}

function open(notice: Notice) {
  dismissNotice(notice.id)
  if (notice.url && notice.url !== router.currentRoute.value.path) router.push(notice.url)
}

onMounted(() => navigator.serviceWorker?.addEventListener('message', onServiceWorkerMessage))
onBeforeUnmount(() => navigator.serviceWorker?.removeEventListener('message', onServiceWorkerMessage))
</script>

<template>
  <div
    class="pointer-events-none fixed inset-x-0 top-0 z-40 flex flex-col items-center gap-2 px-3.5 pt-[calc(env(safe-area-inset-top)+0.75rem)] md:items-end md:px-6"
    aria-live="polite"
  >
    <TransitionGroup
      enter-from-class="-translate-y-2 opacity-0"
      leave-to-class="-translate-y-2 opacity-0"
      enter-active-class="transition duration-200"
      leave-active-class="transition duration-200"
    >
      <div
        v-for="notice in notices"
        :key="notice.id"
        class="pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-2xl border border-zinc-200 bg-white p-3.5 shadow-lg shadow-zinc-900/10 dark:border-zinc-800 dark:bg-zinc-900"
        role="status"
      >
        <button type="button" class="min-w-0 flex-1 text-left" @click="open(notice)">
          <p class="text-xs font-semibold text-zinc-900 dark:text-zinc-100">{{ notice.title }}</p>
          <p v-if="notice.body" class="mt-0.5 text-[11px] leading-snug text-zinc-500 dark:text-zinc-400">{{ notice.body }}</p>
        </button>
        <button
          type="button"
          aria-label="Zavřít"
          class="-m-1 rounded-lg p-1 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700 dark:hover:bg-zinc-800 dark:hover:text-zinc-200"
          @click="dismissNotice(notice.id)"
        >
          <X :size="14" />
        </button>
      </div>
    </TransitionGroup>
  </div>
</template>
