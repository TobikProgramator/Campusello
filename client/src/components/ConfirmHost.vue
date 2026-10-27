<script setup lang="ts">
import { computed } from 'vue'
import BaseModal from './BaseModal.vue'
import { pendingConfirm, settleConfirm } from '../services/confirm'

const open = computed(() => pendingConfirm.value !== null)
</script>

<template>
  <BaseModal :open="open" labelledby="confirm-title" :describedby="pendingConfirm?.body ? 'confirm-body' : undefined" stacked @close="settleConfirm(false)">
    <template v-if="pendingConfirm">
      <h2 id="confirm-title" class="text-lg font-semibold tracking-tight text-zinc-900 dark:text-white">{{ pendingConfirm.title }}</h2>
      <p v-if="pendingConfirm.body" id="confirm-body" class="mt-2 text-sm leading-relaxed text-zinc-600 dark:text-zinc-300">{{ pendingConfirm.body }}</p>
      <div class="mt-6 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <!-- Cancel takes focus: Enter on an unexpected dialog must not delete anything -->
        <button
          type="button"
          autofocus
          class="min-h-11 rounded-xl border border-zinc-200 px-4 text-sm font-semibold text-zinc-700 transition hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-800"
          @click="settleConfirm(false)"
        >
          Zrušit
        </button>
        <button
          type="button"
          class="min-h-11 rounded-xl bg-rose-600 px-4 text-sm font-semibold text-white transition hover:bg-rose-700"
          @click="settleConfirm(true)"
        >
          {{ pendingConfirm.confirmLabel || 'Smazat' }}
        </button>
      </div>
    </template>
  </BaseModal>
</template>
