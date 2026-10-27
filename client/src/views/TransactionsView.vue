<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ArrowDownLeft, ArrowUpRight, Search, SlidersHorizontal, Trash2 } from 'lucide-vue-next'
import IconButton from '../components/IconButton.vue'
import BaseSelect from '../components/BaseSelect.vue'
import { useTransactionsStore } from '../stores/transactions'
import { usePreferencesStore } from '../stores/preferences'
import { relativeDate } from '../services/format'
import { confirmAction } from '../services/confirm'
import { errorDetail, notifyError } from '../services/notices'
import type { Transaction } from '../types/budget'

const store = useTransactionsStore()
const preferences = usePreferencesStore()
const search = ref('')
const kind = ref('')
const categoryId = ref<string | number>('')
const payment = ref('')
const filtered = computed(() => store.transactions)
const filtersActive = computed(() => Boolean(search.value || kind.value || categoryId.value || payment.value))
// The API pages results and reports no total, so say how many are shown rather than imply it is everything
const countLabel = computed(() => {
  const n = store.transactions.length
  const noun = n === 1 ? 'záznam' : n >= 2 && n <= 4 ? 'záznamy' : 'záznamů'
  return store.hasMoreTransactions ? `Zobrazeno ${n} ${noun}, další načteš dole` : `${n} ${noun}`
})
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

function resetFilters() {
  search.value = ''
  kind.value = ''
  categoryId.value = ''
  payment.value = ''
}

watch([search, kind, categoryId, payment], () => {
  clearTimeout(timer)
  timer = setTimeout(() => void refresh(true), 250)
})
onMounted(() => { void Promise.all([refresh(true), store.loadDashboard(true)]) })

async function remove(item: Transaction) {
  const confirmed = await confirmAction({
    title: 'Smazat transakci?',
    body: `„${item.note || item.category.name}“ zmizí z přehledů a zůstatek se přepočítá.`,
  })
  if (!confirmed) return
  try {
    await store.removeTransaction(item.id)
    await refresh()
  } catch (err) {
    notifyError('Transakci se nepodařilo smazat.', errorDetail(err, 'Zkus to prosím znovu.'))
  }
}
</script>

<template>
  <div class="space-y-6">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <p class="text-sm text-zinc-500 dark:text-zinc-400">Všechny příjmy a výdaje na jednom místě.</p>
      <span class="text-xs text-zinc-500 dark:text-zinc-400" aria-live="polite">{{ countLabel }}</span>
    </div>
    <section class="rounded-2xl border border-zinc-200 bg-white p-4 shadow-soft dark:border-zinc-800 dark:bg-zinc-900" aria-label="Filtry transakcí">
      <div class="grid gap-3 sm:grid-cols-2 xl:grid-cols-[minmax(220px,1.5fr)_repeat(3,minmax(140px,1fr))]">
        <label class="relative">
          <span class="sr-only">Hledat</span>
          <Search :size="16" class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-zinc-500 dark:text-zinc-400" />
          <input v-model="search" type="search" placeholder="Hledat v poznámkách a kategoriích" class="field !pl-9" />
        </label>
        <BaseSelect v-model="kind" aria-label="Typ" size="sm" :options="[{ value: '', label: 'Všechny typy' }, { value: 'income', label: 'Příjem' }, { value: 'expense', label: 'Výdaj' }]" />
        <BaseSelect v-model="categoryId" aria-label="Kategorie" size="sm" :options="[{ value: '', label: 'Všechny kategorie' }, ...store.categories.map((c) => ({ value: c.id, label: c.name }))]" />
        <BaseSelect v-model="payment" aria-label="Způsob platby" size="sm" :options="[{ value: '', label: 'Všechny platby' }, ...store.paymentMethods.map((m) => ({ value: m, label: m }))]" />
      </div>
      <p v-if="store.error" role="alert" class="mt-3 text-sm text-rose-700 dark:text-rose-400">{{ store.error }}</p>
    </section>

    <section class="overflow-hidden rounded-2xl border border-zinc-200 bg-white shadow-soft dark:border-zinc-800 dark:bg-zinc-900" aria-label="Seznam transakcí">
      <div class="hidden grid-cols-[1.4fr_1fr_1fr_120px_130px_44px] gap-4 border-b border-zinc-100 bg-zinc-50/70 px-5 py-3 text-[11px] font-semibold uppercase tracking-wider text-zinc-500 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-400 sm:grid" aria-hidden="true"><span>Transakce</span><span>Kategorie</span><span>Způsob platby</span><span>Datum</span><span class="text-right">Částka</span><span></span></div>
      <div v-if="store.loading && !store.transactions.length" class="p-6 text-sm text-zinc-500 dark:text-zinc-400">Načítám transakce…</div>
      <ul v-else-if="filtered.length">
        <li v-for="item in filtered" :key="item.id" class="grid grid-cols-[1fr_auto_auto] items-center gap-2 border-b border-zinc-100 py-1.5 pl-4 pr-2 last:border-0 dark:border-zinc-800 sm:grid-cols-[1.4fr_1fr_1fr_120px_130px_44px] sm:gap-4 sm:pl-5 sm:pr-3">
          <div class="flex min-w-0 items-center gap-3"><span class="grid size-9 shrink-0 place-items-center rounded-xl" :class="item.kind === 'income' ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-400' : 'bg-rose-50 text-rose-700 dark:bg-rose-950/50 dark:text-rose-400'"><ArrowDownLeft v-if="item.kind === 'income'" :size="17" aria-label="Příjem" /><ArrowUpRight v-else :size="17" aria-label="Výdaj" /></span><div class="min-w-0"><p class="truncate text-[13px] font-medium">{{ item.note || item.category.name }}</p><p class="mt-0.5 truncate text-xs text-zinc-500 dark:text-zinc-400 sm:hidden">{{ item.category.name }} · {{ relativeDate(item.date) }}</p></div></div>
          <span class="hidden truncate text-xs text-zinc-600 dark:text-zinc-400 sm:block">{{ item.category.name }}</span><span class="hidden truncate text-xs text-zinc-600 dark:text-zinc-400 sm:block">{{ item.payment_method }}</span><span class="hidden text-xs text-zinc-600 dark:text-zinc-400 sm:block">{{ relativeDate(item.date) }}</span>
          <span class="whitespace-nowrap text-right text-[13px] font-semibold" :class="item.kind === 'income' ? 'text-emerald-700 dark:text-emerald-400' : 'text-zinc-800 dark:text-zinc-200'">{{ item.kind === 'income' ? '+' : '−' }}{{ preferences.displayMoney(item.amount) }}</span>
          <IconButton :label="`Smazat ${item.note || item.category.name}`" tone="danger" @click="remove(item)"><Trash2 :size="15" /></IconButton>
        </li>
      </ul>
      <div v-else class="px-6 py-14 text-center">
        <SlidersHorizontal :size="22" class="mx-auto text-zinc-500 dark:text-zinc-400" />
        <p class="mt-3 text-sm font-medium">Žádné transakce</p>
        <p class="mt-1 text-xs text-zinc-500 dark:text-zinc-400">{{ filtersActive ? 'Těmto filtrům nic neodpovídá.' : 'Zatím tu nic není. Přidej první záznam.' }}</p>
        <button v-if="filtersActive" type="button" class="btn-add mx-auto mt-4" @click="resetFilters">Zrušit filtry</button>
      </div>
      <div v-if="store.hasMoreTransactions" class="border-t border-zinc-100 p-2 text-center dark:border-zinc-800"><button type="button" :disabled="store.loading" class="min-h-11 rounded-xl px-4 text-xs font-semibold text-blue-700 hover:bg-blue-50 hover:text-blue-800 disabled:opacity-50 dark:text-blue-400 dark:hover:bg-zinc-800 dark:hover:text-blue-300" @click="loadMore">{{ store.loading ? 'Načítám…' : 'Načíst další' }}</button></div>
    </section>
  </div>
</template>

<style scoped>
.field { @apply min-h-11 w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-xs text-zinc-700 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/30 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-200; }
</style>
