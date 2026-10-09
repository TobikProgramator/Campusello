<script setup lang="ts">
import { ref, watch } from 'vue'
import { X } from 'lucide-vue-next'
import { budgetApi } from '../services/api'
import { useTransactionsStore } from '../stores/transactions'

const props = defineProps<{
  open: boolean
  currentAmount: number
}>()

const emit = defineEmits<{
  close: []
  saved: []
}>()

const store = useTransactionsStore()
const amount = ref('')
const saving = ref(false)
const error = ref('')

watch(
  () => [props.open, props.currentAmount] as const,
  ([open, current]) => {
    if (!open) return
    amount.value = String(current || 0)
    error.value = ''
  }
)

async function submit() {
  const num = Number(amount.value)
  if (!Number.isFinite(num) || num < 0 || num > 100_000_000) {
    error.value = 'Zadej platnou částku.'
    return
  }
  saving.value = true
  error.value = ''
  try {
    await budgetApi.updateWalletBalance({
      card_balance: store.summary?.card_balance ?? 0,
      cash_balance: store.summary?.cash_balance ?? 0,
      expected_income: Math.round(num),
    })
    await store.loadDashboard()
    emit('saved')
    emit('close')
  } catch (err: any) {
    error.value = err?.response?.data?.detail || 'Částku se nepodařilo uložit.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="fixed inset-0 z-50 flex items-end justify-center bg-zinc-950/35 p-0 backdrop-blur-[2px] sm:items-center sm:p-4"
      @click.self="emit('close')"
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="expected-income-title"
        class="w-full max-w-md rounded-t-3xl border border-zinc-200 bg-white p-6 shadow-2xl dark:border-zinc-800 dark:bg-zinc-900 sm:rounded-3xl"
      >
        <div class="mb-5 flex items-start justify-between">
          <div>
            <p class="text-xs font-semibold uppercase tracking-[0.16em] text-zinc-400">
              Příjmy
            </p>
            <h2
              id="expected-income-title"
              class="mt-1 text-xl font-semibold tracking-tight text-zinc-900 dark:text-white"
            >
              Očekávané příjmy
            </h2>
          </div>
          <button
            aria-label="Zavřít"
            class="rounded-xl p-2 text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800"
            @click="emit('close')"
          >
            <X :size="18" />
          </button>
        </div>

        <form class="space-y-4" @submit.prevent="submit">
          <p class="text-xs text-zinc-500">
            Částka, kterou ještě očekáváš do konce měsíce. Zvyšuje tvůj denní limit na útratu.
          </p>

          <label class="block text-xs font-medium text-zinc-700 dark:text-zinc-300">
            Očekávaný příjem do konce měsíce
            <div
              class="mt-1.5 flex items-center rounded-xl border border-zinc-200 bg-white px-3 transition focus-within:border-blue-500 focus-within:ring-1 focus-within:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950"
            >
              <input
                v-model="amount"
                type="number"
                step="1"
                min="0"
                max="100000000"
                inputmode="numeric"
                class="w-full border-0 bg-transparent py-2.5 text-sm font-semibold outline-none dark:text-white"
              />
              <span class="text-xs text-zinc-400">Kč</span>
            </div>
          </label>

          <p v-if="error" role="alert" class="text-xs text-rose-600">{{ error }}</p>

          <div class="pt-2">
            <button
              :disabled="saving"
              class="w-full rounded-xl bg-blue-600 py-2.5 text-xs font-semibold text-white shadow-sm shadow-blue-500/25 transition hover:bg-blue-700 disabled:opacity-50 dark:bg-blue-600 dark:hover:bg-blue-500"
            >
              {{ saving ? 'Ukládám…' : 'Uložit' }}
            </button>
          </div>
        </form>
      </section>
    </div>
  </Teleport>
</template>
