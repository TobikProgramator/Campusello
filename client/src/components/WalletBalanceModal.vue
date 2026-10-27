<script setup lang="ts">
import { ref, watch } from 'vue'
import BaseModal from './BaseModal.vue'
import CurrencyHint from './CurrencyHint.vue'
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
  <BaseModal :open="open" labelledby="wallet-title" @close="emit('close')">
    <div class="mb-6 flex items-start justify-between">
      <div><p class="text-xs font-semibold uppercase tracking-[0.16em] text-zinc-500 dark:text-zinc-400">Peněženky</p><h2 id="wallet-title" class="mt-1 text-xl font-semibold tracking-tight text-zinc-900 dark:text-white">Upravit zůstatky</h2></div>
      <button aria-label="Zavřít" type="button" class="-mr-2 -mt-2 grid size-11 shrink-0 place-items-center rounded-xl text-zinc-500 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-zinc-800 fine:size-9" @click="emit('close')"><X :size="18" /></button>
    </div>
    <p class="mb-4 text-xs leading-relaxed text-zinc-500 dark:text-zinc-400">Zůstatky nastavuješ ručně · propojení s bankou brzy (nikdy)</p>
    <form class="space-y-4" @submit.prevent="submit">
      <CurrencyHint />
      <label class="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Hlavní účet
        <div class="mt-1.5 flex items-center rounded-xl border border-zinc-200 bg-white px-3 transition focus-within:border-blue-500 focus-within:ring-2 focus-within:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950">
          <input v-model="cardAmount" autofocus required type="number" step="1" min="-100000000" max="100000000" inputmode="numeric" class="w-full border-0 bg-transparent py-3 text-lg font-semibold outline-none dark:text-white" />
          <span class="text-sm text-zinc-500 dark:text-zinc-400">Kč</span>
        </div>
      </label>
      <label class="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Hotovost
        <div class="mt-1.5 flex items-center rounded-xl border border-zinc-200 bg-white px-3 transition focus-within:border-blue-500 focus-within:ring-2 focus-within:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950">
          <input v-model="cashAmount" required type="number" step="1" min="-100000000" max="100000000" inputmode="numeric" class="w-full border-0 bg-transparent py-3 text-lg font-semibold outline-none dark:text-white" />
          <span class="text-sm text-zinc-500 dark:text-zinc-400">Kč</span>
        </div>
      </label>
      <label class="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Očekávané příjmy (do konce měsíce)
        <div class="mt-1.5 flex items-center rounded-xl border border-zinc-200 bg-white px-3 transition focus-within:border-blue-500 focus-within:ring-2 focus-within:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950">
          <input v-model="expectedIncomeAmount" type="number" step="1" min="0" max="100000000" inputmode="numeric" class="w-full border-0 bg-transparent py-3 text-lg font-semibold outline-none dark:text-white" />
          <span class="text-sm text-zinc-500 dark:text-zinc-400">Kč</span>
        </div>
      </label>
      <p class="text-xs text-zinc-500 dark:text-zinc-400">Celkový zůstatek: {{ new Intl.NumberFormat('cs-CZ', { style: 'currency', currency: 'CZK', maximumFractionDigits: 0 }).format((Number(cardAmount) || 0) + (Number(cashAmount) || 0)) }}</p>
      <p v-if="error" role="alert" class="text-sm text-rose-600">{{ error }}</p>
      <button :disabled="saving" class="w-full rounded-xl bg-blue-600 py-3 text-sm font-semibold text-white shadow-sm shadow-blue-500/25 transition hover:bg-blue-700 disabled:opacity-50 dark:bg-blue-600 dark:hover:bg-blue-500">{{ saving ? 'Ukládám…' : 'Uložit zůstatek' }}</button>
    </form>
  </BaseModal>
</template>
