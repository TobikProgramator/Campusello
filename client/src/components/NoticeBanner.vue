<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { CircleAlert, X } from 'lucide-vue-next'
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
        class="pointer-events-auto flex w-full max-w-sm items-start gap-2 rounded-2xl border bg-white py-1.5 pl-3.5 pr-1.5 shadow-lg shadow-zinc-900/10 dark:bg-zinc-900"
        :class="notice.tone === 'error' ? 'border-rose-200 dark:border-rose-900/70' : 'border-zinc-200 dark:border-zinc-800'"
        :role="notice.tone === 'error' ? 'alert' : 'status'"
      >
        <component
          :is="notice.url ? 'button' : 'div'"
          :type="notice.url ? 'button' : undefined"
          class="min-w-0 flex-1 py-2 text-left"
          @click="notice.url && open(notice)"
        >
          <p class="flex items-center gap-1.5 text-sm font-semibold" :class="notice.tone === 'error' ? 'text-rose-700 dark:text-rose-400' : 'text-zinc-900 dark:text-zinc-100'">
            <CircleAlert v-if="notice.tone === 'error'" :size="15" class="shrink-0" />{{ notice.title }}
          </p>
          <p v-if="notice.body" class="mt-0.5 text-xs leading-snug text-zinc-600 dark:text-zinc-300">{{ notice.body }}</p>
        </component>
        <button
          type="button"
          aria-label="Zavřít oznámení"
          class="grid size-11 shrink-0 place-items-center rounded-xl text-zinc-500 hover:bg-zinc-100 hover:text-zinc-800 dark:text-zinc-400 dark:hover:bg-zinc-800 dark:hover:text-zinc-200 fine:size-8"
          @click="dismissNotice(notice.id)"
        >
          <X :size="16" />
        </button>
      </div>
    </TransitionGroup>
  </div>
</template>
