<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { X, ArrowDownLeft, ArrowUpRight } from 'lucide-vue-next'
import { useTransactionsStore } from '../stores/transactions'
import { localIsoDate } from '../services/format'
import type { PaymentMethod, TransactionKind } from '../types/budget'

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: []; saved: [] }>()
const store = useTransactionsStore()
const kind = ref<TransactionKind>('expense')
const amount = ref('')
const note = ref('')
const categoryId = ref<number | null>(null)
const paymentMethod = ref<PaymentMethod>('Karta')
const date = ref(localIsoDate())
const saving = ref(false)
const formError = ref('')
const availableCategories = computed(() => store.categories.filter((category) => category.kind === kind.value))
const paymentMethodOptions = computed(() => {
  const wallets = store.summary?.wallets?.map((w) => w.name) ?? []
  const set = new Set([...wallets, 'Hlavní účet', 'Karta', 'Hotovost'])
  return Array.from(set)
})

watch(kind, () => { categoryId.value = availableCategories.value[0]?.id ?? null })
watch(() => props.open, (open) => {
  if (open) {
    formError.value = ''
    date.value = localIsoDate()
    if (!store.categories.length) void store.loadDashboard()
    categoryId.value = availableCategories.value[0]?.id ?? null
  }
})
onMounted(() => { if (!store.categories.length) void store.loadDashboard() })

async function submit() {
  const parsedAmount = Number(amount.value)
  if (!Number.isFinite(parsedAmount) || parsedAmount <= 0 || !categoryId.value) {
    formError.value = 'Vyplň částku a kategorii.'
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
      payment_method: paymentMethod.value,
      date: date.value,
    })
    amount.value = ''
    note.value = ''
    emit('saved')
    emit('close')
  } catch {
    formError.value = 'Transakci se nepodařilo uložit.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="open" class="fixed inset-0 z-50 flex items-end justify-center bg-zinc-950/35 p-0 backdrop-blur-[2px] sm:items-center sm:p-4" @click.self="emit('close')">
        <section role="dialog" aria-modal="true" aria-labelledby="transaction-title" class="w-full max-w-md rounded-t-3xl border border-zinc-200 bg-white p-6 shadow-2xl dark:border-zinc-800 dark:bg-zinc-900 sm:rounded-3xl">
          <div class="mb-6 flex items-start justify-between">
            <div>
              <p class="text-xs font-semibold uppercase tracking-[0.16em] text-zinc-400">Nový záznam</p>
              <h2 id="transaction-title" class="mt-1 text-xl font-semibold tracking-tight text-zinc-900 dark:text-white">Přidat transakci</h2>
            </div>
            <button aria-label="Zavřít" class="rounded-xl p-2 text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800" @click="emit('close')"><X :size="18" /></button>
          </div>

          <div class="mb-5 grid grid-cols-2 rounded-xl bg-zinc-100 p-1 dark:bg-zinc-800">
            <button class="flex items-center justify-center gap-2 rounded-lg py-2.5 text-sm font-medium transition" :class="kind === 'expense' ? 'bg-white text-zinc-900 shadow-sm dark:bg-zinc-700 dark:text-white' : 'text-zinc-500'" @click="kind = 'expense'"><ArrowUpRight :size="16" class="text-rose-500" /> Výdaj</button>
            <button class="flex items-center justify-center gap-2 rounded-lg py-2.5 text-sm font-medium transition" :class="kind === 'income' ? 'bg-white text-zinc-900 shadow-sm dark:bg-zinc-700 dark:text-white' : 'text-zinc-500'" @click="kind = 'income'"><ArrowDownLeft :size="16" class="text-emerald-600" /> Příjem</button>
          </div>

          <form class="space-y-4" @submit.prevent="submit">
            <label class="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Částka
              <div class="mt-1.5 flex items-center rounded-xl border border-zinc-200 bg-white px-3 transition focus-within:border-blue-500 focus-within:ring-2 focus-within:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950">
                <input v-model="amount" autofocus required min="1" type="number" inputmode="numeric" placeholder="0" class="w-full border-0 bg-transparent py-3 text-lg font-semibold outline-none dark:text-white" />
                <span class="text-sm text-zinc-400">Kč</span>
              </div>
            </label>
            <label class="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Kategorie
              <select v-model.number="categoryId" required class="field mt-1.5">
                <option v-for="category in availableCategories" :key="category.id" :value="category.id">{{ category.name }}</option>
              </select>
            </label>
            <label class="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Poznámka
              <input v-model="note" maxlength="160" placeholder="Např. oběd v menze" class="field mt-1.5" />
            </label>
            <div class="grid grid-cols-2 gap-3">
              <label class="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Platba
                <select v-model="paymentMethod" class="field mt-1.5">
                  <option v-for="opt in paymentMethodOptions" :key="opt" :value="opt">{{ opt }}</option>
                </select>
                <span class="mt-1 block truncate text-[11px] font-normal text-zinc-400">Účet: {{ paymentMethod }}</span>
              </label>
              <label class="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Datum
                <input v-model="date" type="date" required class="field mt-1.5" />
              </label>
            </div>
            <p v-if="formError" role="alert" class="text-sm text-rose-600">{{ formError }}</p>
            <button :disabled="saving" class="w-full rounded-xl bg-blue-600 py-3 text-sm font-semibold text-white shadow-sm shadow-blue-500/25 transition hover:bg-blue-700 disabled:opacity-50 dark:bg-blue-600 dark:hover:bg-blue-500">{{ saving ? 'Ukládám…' : 'Uložit transakci' }}</button>
          </form>
        </section>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.field { @apply w-full rounded-xl border border-zinc-200 bg-white px-3 py-3 text-sm outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950 dark:text-white; }
.modal-enter-active, .modal-leave-active { transition: opacity .18s ease; }
.modal-enter-from, .modal-leave-to { opacity: 0; }
</style>
