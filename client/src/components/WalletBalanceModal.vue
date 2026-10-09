<script setup lang="ts">
import { ref, watch } from 'vue'
import { X } from 'lucide-vue-next'
import { useTransactionsStore } from '../stores/transactions'

const props = defineProps<{ open: boolean; cardBalance: number; cashBalance: number; expectedIncome?: number }>()
const emit = defineEmits<{ close: []; saved: [] }>()
const store = useTransactionsStore()
const cardAmount = ref('')
const cashAmount = ref('')
const expectedIncomeAmount = ref('')
const error = ref('')
const saving = ref(false)

watch(() => [props.open, props.cardBalance, props.cashBalance, props.expectedIncome] as const, ([open, cardBalance, cashBalance, expectedIncome]) => {
  if (!open) return
  cardAmount.value = String(cardBalance)
  cashAmount.value = String(cashBalance)
  expectedIncomeAmount.value = String(expectedIncome ?? 0)
  error.value = ''
})

async function submit() {
  const cardBalance = Number(cardAmount.value)
  const cashBalance = Number(cashAmount.value)
  const expectedIncome = Number(expectedIncomeAmount.value) || 0
  if (
    !Number.isSafeInteger(cardBalance) ||
    !Number.isSafeInteger(cashBalance) ||
    Math.abs(cardBalance) > 100_000_000 ||
    Math.abs(cashBalance) > 100_000_000 ||
    expectedIncome < 0 ||
    expectedIncome > 100_000_000
  ) {
    error.value = 'Zadej platné částky v rozumném rozsahu.'
    return
  }
  saving.value = true
  error.value = ''
  try {
    await store.updateWalletBalance({ card_balance: cardBalance, cash_balance: cashBalance, expected_income: expectedIncome })
    emit('saved')
    emit('close')
  } catch {
    error.value = 'Zůstatek peněženky se nepodařilo uložit.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="fixed inset-0 z-50 flex items-end justify-center bg-zinc-950/35 p-0 backdrop-blur-[2px] sm:items-center sm:p-4" @click.self="emit('close')">
      <section role="dialog" aria-modal="true" aria-labelledby="wallet-title" class="w-full max-w-md rounded-t-3xl border border-zinc-200 bg-white p-6 shadow-2xl dark:border-zinc-800 dark:bg-zinc-900 sm:rounded-3xl">
        <div class="mb-6 flex items-start justify-between">
          <div><p class="text-xs font-semibold uppercase tracking-[0.16em] text-zinc-400">Peněženky</p><h2 id="wallet-title" class="mt-1 text-xl font-semibold tracking-tight text-zinc-900 dark:text-white">Upravit zůstatky</h2></div>
          <button aria-label="Zavřít" class="rounded-xl p-2 text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800" @click="emit('close')"><X :size="18" /></button>
        </div>
        <p class="mb-4 text-xs leading-relaxed text-zinc-500">Zůstatky nastavuješ ručně · propojení s bankou brzy (nikdy)</p>
        <form class="space-y-4" @submit.prevent="submit">
          <label class="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Hlavní účet
            <div class="mt-1.5 flex items-center rounded-xl border border-zinc-200 bg-white px-3 transition focus-within:border-blue-500 focus-within:ring-2 focus-within:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950">
              <input v-model="cardAmount" autofocus required type="number" step="1" min="-100000000" max="100000000" inputmode="numeric" class="w-full border-0 bg-transparent py-3 text-lg font-semibold outline-none dark:text-white" />
              <span class="text-sm text-zinc-400">Kč</span>
            </div>
          </label>
          <label class="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Hotovost
            <div class="mt-1.5 flex items-center rounded-xl border border-zinc-200 bg-white px-3 transition focus-within:border-blue-500 focus-within:ring-2 focus-within:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950">
              <input v-model="cashAmount" required type="number" step="1" min="-100000000" max="100000000" inputmode="numeric" class="w-full border-0 bg-transparent py-3 text-lg font-semibold outline-none dark:text-white" />
              <span class="text-sm text-zinc-400">Kč</span>
            </div>
          </label>
          <label class="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Očekávané příjmy (do konce měsíce)
            <div class="mt-1.5 flex items-center rounded-xl border border-zinc-200 bg-white px-3 transition focus-within:border-blue-500 focus-within:ring-2 focus-within:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950">
              <input v-model="expectedIncomeAmount" type="number" step="1" min="0" max="100000000" inputmode="numeric" class="w-full border-0 bg-transparent py-3 text-lg font-semibold outline-none dark:text-white" />
              <span class="text-sm text-zinc-400">Kč</span>
            </div>
          </label>
          <p class="text-xs text-zinc-400">Celkový zůstatek: {{ new Intl.NumberFormat('cs-CZ', { style: 'currency', currency: 'CZK', maximumFractionDigits: 0 }).format((Number(cardAmount) || 0) + (Number(cashAmount) || 0)) }}</p>
          <p v-if="error" role="alert" class="text-sm text-rose-600">{{ error }}</p>
          <button :disabled="saving" class="w-full rounded-xl bg-blue-600 py-3 text-sm font-semibold text-white shadow-sm shadow-blue-500/25 transition hover:bg-blue-700 disabled:opacity-50 dark:bg-blue-600 dark:hover:bg-blue-500">{{ saving ? 'Ukládám…' : 'Uložit zůstatek' }}</button>
        </form>
      </section>
    </div>
  </Teleport>
</template>
