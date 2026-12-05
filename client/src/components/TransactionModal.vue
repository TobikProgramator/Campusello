<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import BaseModal from './BaseModal.vue'
import CurrencyHint from './CurrencyHint.vue'
import BaseSelect from './BaseSelect.vue'
import { X, ArrowDownLeft, ArrowUpRight } from 'lucide-vue-next'
import { useTransactionsStore } from '../stores/transactions'
import { localIsoDate } from '../services/format'
import type { TransactionKind } from '../types/budget'

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: []; saved: [] }>()
const store = useTransactionsStore()
const kind = ref<TransactionKind>('expense')
const amount = ref('')
const note = ref('')
const categoryId = ref<number | null>(null)
const walletId = ref<number | null>(null)
const date = ref(localIsoDate())
const saving = ref(false)
const formError = ref('')
const availableCategories = computed(() => store.categories.filter((category) => category.kind === kind.value))
// Only wallets that exist: the server books each transaction to one specific wallet
const walletOptions = computed(() => store.wallets.map((w) => ({ value: w.id, label: w.name })))
const selectedWallet = computed(() => store.wallets.find((w) => w.id === walletId.value))

function pickDefaultWallet() {
  if (selectedWallet.value) return
  walletId.value = (store.wallets.find((w) => w.is_default) ?? store.wallets[0])?.id ?? null
}
watch(() => store.wallets, pickDefaultWallet, { immediate: true })
const categoryOptions = computed(() => availableCategories.value.map((c) => ({ value: c.id, label: c.name })))

watch(kind, () => { categoryId.value = availableCategories.value[0]?.id ?? null })
watch(() => props.open, (open) => {
  if (open) {
    formError.value = ''
    date.value = localIsoDate()
    if (!store.categories.length) void store.loadDashboard()
    categoryId.value = availableCategories.value[0]?.id ?? null
    pickDefaultWallet()
  }
})
onMounted(() => { if (!store.categories.length) void store.loadDashboard() })

async function submit() {
  const parsedAmount = Number(amount.value)
  if (!Number.isFinite(parsedAmount) || parsedAmount <= 0 || !categoryId.value) {
    formError.value = 'Vyplň částku a kategorii.'
    return
  }
  if (!selectedWallet.value) {
    formError.value = 'Vyber účet.'
    return
  }
  saving.value = true
  formError.value = ''
  try {
    await store.addTransaction({
      amount: Math.round(parsedAmount),
      kind: kind.value,
      note: note.value.trim(),
      category_id: categoryId.value,
      payment_method: selectedWallet.value.name,
      wallet_id: selectedWallet.value.id,
      date: date.value,
    })
    amount.value = ''
    note.value = ''
    emit('saved')
    emit('close')
  } catch (err: any) {
    formError.value = err?.response?.data?.detail || 'Transakci se nepodařilo uložit.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <BaseModal :open="open" labelledby="transaction-title" @close="emit('close')">
    <div class="mb-6 flex items-start justify-between">
      <div>
        <p class="text-xs font-semibold uppercase tracking-[0.16em] text-zinc-500 dark:text-zinc-400">Nový záznam</p>
        <h2 id="transaction-title" class="mt-1 text-xl font-semibold tracking-tight text-zinc-900 dark:text-white">Přidat transakci</h2>
      </div>
      <button aria-label="Zavřít" type="button" class="-mr-2 -mt-2 grid size-11 shrink-0 place-items-center rounded-xl text-zinc-500 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-zinc-800 fine:size-9" @click="emit('close')"><X :size="18" /></button>
    </div>

    <div class="mb-5 grid grid-cols-2 rounded-xl bg-zinc-100 p-1 dark:bg-zinc-800" role="group" aria-label="Typ transakce">
      <button type="button" :aria-pressed="kind === 'expense'" class="flex min-h-11 items-center justify-center gap-2 rounded-lg text-sm font-medium transition" :class="kind === 'expense' ? 'bg-white text-zinc-900 shadow-sm dark:bg-zinc-700 dark:text-white' : 'text-zinc-600 dark:text-zinc-400'" @click="kind = 'expense'"><ArrowUpRight :size="16" class="text-rose-500" /> Výdaj</button>
      <button type="button" :aria-pressed="kind === 'income'" class="flex min-h-11 items-center justify-center gap-2 rounded-lg text-sm font-medium transition" :class="kind === 'income' ? 'bg-white text-zinc-900 shadow-sm dark:bg-zinc-700 dark:text-white' : 'text-zinc-600 dark:text-zinc-400'" @click="kind = 'income'"><ArrowDownLeft :size="16" class="text-emerald-700" /> Příjem</button>
    </div>

    <form class="space-y-4" @submit.prevent="submit">
      <CurrencyHint />
      <label class="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Částka
        <div class="mt-1.5 flex items-center rounded-xl border border-zinc-200 bg-white px-3 transition focus-within:border-blue-500 focus-within:ring-2 focus-within:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950">
          <input v-model="amount" autofocus required min="1" type="number" inputmode="numeric" placeholder="0" class="w-full border-0 bg-transparent py-3 text-lg font-semibold outline-none dark:text-white" />
          <span class="text-sm text-zinc-500 dark:text-zinc-400">Kč</span>
        </div>
      </label>
      <div class="block text-sm font-medium text-zinc-700 dark:text-zinc-300">
        <BaseSelect v-model="categoryId" label="Kategorie" :options="categoryOptions" placeholder="Vyber kategorii" />
      </div>
      <label class="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Poznámka
        <input v-model="note" maxlength="160" placeholder="Např. oběd v menze" class="field mt-1.5" />
      </label>
      <div class="grid grid-cols-2 gap-3">
        <div class="block min-w-0 text-sm font-medium text-zinc-700 dark:text-zinc-300">
          <BaseSelect v-model="walletId" label="Platba" :options="walletOptions" />
          <span class="mt-1 block truncate text-xs font-normal text-zinc-500 dark:text-zinc-400">Účet: {{ selectedWallet?.name ?? '–' }}</span>
        </div>
        <label class="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Datum
          <input v-model="date" type="date" required class="field mt-1.5" />
        </label>
      </div>
      <p v-if="formError" role="alert" class="text-sm text-rose-600">{{ formError }}</p>
      <button :disabled="saving" class="w-full rounded-xl bg-blue-600 py-3 text-sm font-semibold text-white shadow-sm shadow-blue-500/25 transition hover:bg-blue-700 disabled:opacity-50 dark:bg-blue-600 dark:hover:bg-blue-500">{{ saving ? 'Ukládám…' : 'Uložit transakci' }}</button>
    </form>
  </BaseModal>
</template>

<style scoped>
.field { @apply w-full rounded-xl border border-zinc-200 bg-white px-3 py-3 text-sm outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950 dark:text-white; }
</style>
