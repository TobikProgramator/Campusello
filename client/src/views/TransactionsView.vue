<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ArrowDownLeft, ArrowUpRight, Search, SlidersHorizontal, Trash2 } from 'lucide-vue-next'
import { useTransactionsStore } from '../stores/transactions'
import { usePreferencesStore } from '../stores/preferences'
import { relativeDate } from '../services/format'

const store = useTransactionsStore()
const preferences = usePreferencesStore()
const search = ref('')
const kind = ref('')
const categoryId = ref('')
const payment = ref('')
const filtered = computed(() => store.transactions)
let timer: ReturnType<typeof setTimeout>

function filters() {
  return {
    search: search.value || undefined,
    kind: kind.value || undefined,
    category_id: categoryId.value ? Number(categoryId.value) : undefined,
    payment_method: payment.value || undefined,
  }
}

async function refresh(stale = false) {
  await store.loadTransactions({
    ...filters(),
    limit: 50,
  }, false, stale)
}

async function loadMore() {
  await store.loadTransactions({ ...filters(), offset: store.transactions.length, limit: 50 }, true)
}

watch([search, kind, categoryId, payment], () => {
  clearTimeout(timer)
  timer = setTimeout(() => void refresh(true), 250)
})
onMounted(() => { void Promise.all([refresh(true), store.loadDashboard(true)]) })

async function remove(id: number) {
  if (window.confirm('Opravdu chceš tuto transakci smazat?')) {
    await store.removeTransaction(id)
    await refresh()
  }
}
</script>

<template>
  <div class="space-y-6">
    <div class="flex flex-wrap items-end justify-between gap-3"><div><p class="text-sm text-zinc-500">Všechny příjmy a výdaje na jednom místě.</p></div><span class="text-xs text-zinc-400">{{ store.transactions.length }} záznamů</span></div>
    <section class="rounded-2xl border border-zinc-200 bg-white p-4 shadow-soft dark:border-zinc-800 dark:bg-zinc-900">
      <div class="grid gap-3 sm:grid-cols-2 xl:grid-cols-[minmax(220px,1.5fr)_repeat(3,minmax(140px,1fr))]">
        <label class="relative"><Search :size="16" class="absolute left-3 top-1/2 -translate-y-1/2 text-zinc-400" /><input v-model="search" class="field pl-9"/></label>
        <select v-model="kind" class="field"><option value="">Všechny typy</option><option value="income">Příjem</option><option value="expense">Výdaj</option></select>
        <select v-model="categoryId" class="field"><option value="">Všechny kategorie</option><option v-for="category in store.categories" :key="category.id" :value="category.id">{{ category.name }}</option></select>
        <select v-model="payment" class="field"><option value="">Všechny platby</option><option>Karta</option><option>Hotovost</option><option>Revolut</option></select>
      </div>
      <p v-if="store.error" role="alert" class="mt-3 text-sm text-rose-600">{{ store.error }}</p>
    </section>

    <section class="overflow-hidden rounded-2xl border border-zinc-200 bg-white shadow-soft dark:border-zinc-800 dark:bg-zinc-900">
      <div class="hidden grid-cols-[1.4fr_1fr_1fr_120px_130px_36px] gap-4 border-b border-zinc-100 bg-zinc-50/70 px-5 py-3 text-[10px] font-semibold uppercase tracking-wider text-zinc-400 dark:border-zinc-800 dark:bg-zinc-900 sm:grid"><span>Transakce</span><span>Kategorie</span><span>Způsob platby</span><span>Datum</span><span class="text-right">Částka</span><span></span></div>
      <div v-if="store.loading && !store.transactions.length" class="p-6 text-sm text-zinc-400">Načítám transakce…</div>
      <div v-else-if="filtered.length">
        <div v-for="item in filtered" :key="item.id" class="group grid grid-cols-[1fr_auto_32px] items-center gap-3 border-b border-zinc-100 px-4 py-3.5 last:border-0 dark:border-zinc-800 sm:grid-cols-[1.4fr_1fr_1fr_120px_130px_36px] sm:gap-4 sm:px-5">
          <div class="flex min-w-0 items-center gap-3"><span class="grid size-9 shrink-0 place-items-center rounded-xl" :class="item.kind === 'income' ? 'bg-emerald-50 text-emerald-600 dark:bg-emerald-950/50 dark:text-emerald-400' : 'bg-rose-50 text-rose-600 dark:bg-rose-950/50 dark:text-rose-400'"><ArrowDownLeft v-if="item.kind === 'income'" :size="17" /><ArrowUpRight v-else :size="17" /></span><div class="min-w-0"><p class="truncate text-[13px] font-medium">{{ item.note || item.category.name }}</p><p class="mt-0.5 text-[10px] text-zinc-400 sm:hidden">{{ item.category.name }} · {{ relativeDate(item.date) }}</p></div></div>
          <span class="hidden truncate text-xs text-zinc-500 sm:block">{{ item.category.name }}</span><span class="hidden text-xs text-zinc-500 sm:block">{{ item.payment_method }}</span><span class="hidden text-xs text-zinc-500 sm:block">{{ relativeDate(item.date) }}</span>
          <span class="whitespace-nowrap text-right text-[13px] font-semibold" :class="item.kind === 'income' ? 'text-emerald-600 dark:text-emerald-400' : 'text-zinc-800 dark:text-zinc-200'">{{ item.kind === 'income' ? '+' : '−' }}{{ preferences.displayMoney(item.amount) }}</span>
          <button :aria-label="`Smazat ${item.note || item.category.name}`" class="rounded-lg p-2 text-zinc-300 hover:bg-rose-50 hover:text-rose-600 sm:opacity-0 sm:group-hover:opacity-100" @click="remove(item.id)"><Trash2 :size="15" /></button>
        </div>
      </div>
      <div v-else class="px-6 py-14 text-center"><SlidersHorizontal :size="22" class="mx-auto text-zinc-300" /><p class="mt-3 text-sm font-medium">Žádné transakce</p><p class="mt-1 text-xs text-zinc-400">Zkus upravit filtry nebo přidej nový záznam.</p></div>
      <div v-if="store.hasMoreTransactions" class="border-t border-zinc-100 p-4 text-center dark:border-zinc-800"><button :disabled="store.loading" class="text-xs font-semibold text-blue-600 hover:text-blue-700 disabled:opacity-50 dark:text-blue-400 dark:hover:text-blue-300" @click="loadMore">{{ store.loading ? 'Načítám…' : 'Načíst další' }}</button></div>
    </section>
  </div>
</template>

<style scoped>
.field { @apply w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-xs text-zinc-700 outline-none transition focus:border-blue-500 focus:ring-1 focus:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-200; }
</style>
