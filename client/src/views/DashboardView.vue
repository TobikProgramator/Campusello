<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ArrowDownLeft, ArrowRight, ArrowUpRight, CalendarDays, CirclePlus, CreditCard, MoreHorizontal, Pencil, TrendingUp, Trash2, Wallet } from 'lucide-vue-next'
import { useTransactionsStore } from '../stores/transactions'
import { usePreferencesStore } from '../stores/preferences'
import { relativeDate } from '../services/format'
import WalletBalanceModal from '../components/WalletBalanceModal.vue'

const emit = defineEmits<{ addTransaction: [] }>()
const store = useTransactionsStore()
const preferences = usePreferencesStore()
const walletModalOpen = ref(false)
const transactions = computed(() => store.summary?.recent_transactions ?? [])
const today = new Intl.DateTimeFormat('cs-CZ', { month: 'long', year: 'numeric' }).format(new Date())

onMounted(() => { void store.loadDashboard() })

async function remove(id: number) {
  if (window.confirm('Opravdu chceš tuto transakci smazat?')) await store.removeTransaction(id)
}
</script>

<template>
  <div class="space-y-7">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div><p class="text-sm text-zinc-500">Ahoj! Tady je přehled tvých financí.</p><p class="mt-1 text-xs capitalize text-zinc-400">{{ today }}</p></div>
      <button class="inline-flex items-center gap-2 rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs font-medium text-zinc-700 shadow-sm hover:bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800" @click="emit('addTransaction')"><CirclePlus :size="15" /> Rychlý záznam</button>
    </div>

    <div v-if="store.error" role="alert" class="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">{{ store.error }}</div>

    <section class="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      <article class="metric-card">
        <div class="flex items-center justify-between"><span class="metric-label">Stav peněženky</span><span class="icon-tile bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300"><Wallet :size="17" /></span></div>
        <p class="mt-5 text-[28px] font-semibold tracking-[-0.045em]">{{ preferences.displayMoney(store.summary?.balance ?? 0) }}</p>
        <div class="mt-3 grid grid-cols-2 gap-2">
          <div class="rounded-xl bg-zinc-50 px-3 py-2 dark:bg-zinc-800/70"><p class="text-[10px] text-zinc-400">Card</p><p class="mt-1 text-xs font-semibold">{{ preferences.displayMoney(store.summary?.card_balance ?? 0) }}</p></div>
          <div class="rounded-xl bg-zinc-50 px-3 py-2 dark:bg-zinc-800/70"><p class="text-[10px] text-zinc-400">Cash</p><p class="mt-1 text-xs font-semibold">{{ preferences.displayMoney(store.summary?.cash_balance ?? 0) }}</p></div>
        </div>
        <button class="mt-1 inline-flex items-center gap-1 text-xs text-zinc-400 transition hover:text-zinc-700 dark:hover:text-zinc-200" @click="walletModalOpen = true"><Pencil :size="11" /> Upravit ručně</button>
      </article>
      <article class="metric-card">
        <div class="flex items-center justify-between"><span class="metric-label">Měsíční příjmy</span><span class="icon-tile bg-emerald-50 text-emerald-600 dark:bg-emerald-950/50 dark:text-emerald-400"><ArrowDownLeft :size="17" /></span></div>
        <p class="mt-5 text-[28px] font-semibold tracking-[-0.045em] text-emerald-700 dark:text-emerald-400">{{ preferences.displayMoney(store.summary?.monthly_income ?? 0) }}</p>
        <p class="mt-1 text-xs text-zinc-400">Od začátku tohoto měsíce</p>
      </article>
      <article class="metric-card">
        <div class="flex items-center justify-between"><span class="metric-label">Měsíční výdaje</span><span class="icon-tile bg-rose-50 text-rose-600 dark:bg-rose-950/50 dark:text-rose-400"><ArrowUpRight :size="17" /></span></div>
        <p class="mt-5 text-[28px] font-semibold tracking-[-0.045em] text-rose-700 dark:text-rose-400">{{ preferences.displayMoney(store.summary?.monthly_expenses ?? 0) }}</p>
        <p class="mt-1 text-xs text-zinc-400">Od začátku tohoto měsíce</p>
      </article>
    </section>

    <section class="relative overflow-hidden rounded-2xl bg-zinc-900 p-5 text-white shadow-soft dark:bg-zinc-900 sm:p-6">
      <div class="pointer-events-none absolute -right-8 -top-24 size-64 rounded-full border border-white/[0.06]"></div>
      <div class="pointer-events-none absolute -right-1 -top-16 size-48 rounded-full border border-white/[0.08]"></div>
      <div class="relative grid gap-6 sm:grid-cols-[1fr_auto] sm:items-center">
        <div>
          <div class="flex items-center gap-2 text-xs font-medium text-zinc-300"><CalendarDays :size="15" /> Denní limit na útratu</div>
          <p class="mt-4 text-[34px] font-semibold tracking-[-0.05em]">{{ preferences.displayMoney(store.dailyBudget?.daily_limit ?? 0) }}<span class="ml-2 text-sm font-normal tracking-normal text-zinc-400">/ den</span></p>
          <p class="mt-1 max-w-md text-xs leading-relaxed text-zinc-400">Po odečtení nezaplacených fixních výdajů můžeš tento měsíc utratit přibližně tolik každý den.</p>
        </div>
        <div class="grid grid-cols-2 gap-x-8 gap-y-3 border-t border-white/10 pt-4 sm:border-l sm:border-t-0 sm:pl-7 sm:pt-0">
          <div><p class="text-[10px] uppercase tracking-wider text-zinc-400">Fixní výdaje</p><p class="mt-1 text-sm font-medium">{{ preferences.displayMoney(store.dailyBudget?.unpaid_fixed_expenses ?? 0) }}</p></div>
          <div><p class="text-[10px] uppercase tracking-wider text-zinc-400">Zbývá dní</p><p class="mt-1 text-sm font-medium">{{ store.dailyBudget?.remaining_days ?? '—' }} dní</p></div>
          <div class="col-span-2 flex items-center gap-1.5 text-[10px] text-zinc-500"><TrendingUp :size="12" /> Výpočet se aktualizuje podle aktuálního zůstatku</div>
        </div>
      </div>
    </section>

    <section class="overflow-hidden rounded-2xl border border-zinc-200 bg-white shadow-soft dark:border-zinc-800 dark:bg-zinc-900">
      <div class="flex items-center justify-between border-b border-zinc-100 px-5 py-4 dark:border-zinc-800 sm:px-6">
        <div><h2 class="text-sm font-semibold">Poslední transakce</h2><p class="mt-1 text-xs text-zinc-400">Tvých posledních 5 záznamů</p></div>
        <RouterLink to="/transakce" class="inline-flex items-center gap-1 text-xs font-medium text-zinc-500 hover:text-zinc-900 dark:hover:text-white">Všechny transakce <ArrowRight :size="14" /></RouterLink>
      </div>
      <div v-if="store.loading && !store.summary" class="space-y-4 p-6"><div v-for="i in 3" :key="i" class="h-12 animate-pulse rounded-xl bg-zinc-100 dark:bg-zinc-800"></div></div>
      <div v-else-if="transactions.length" class="divide-y divide-zinc-100 dark:divide-zinc-800">
        <div v-for="item in transactions" :key="item.id" class="group flex items-center gap-3 px-5 py-3.5 sm:px-6">
          <span class="grid size-10 shrink-0 place-items-center rounded-xl" :class="item.kind === 'income' ? 'bg-emerald-50 text-emerald-600 dark:bg-emerald-950/50 dark:text-emerald-400' : 'bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300'"><ArrowDownLeft v-if="item.kind === 'income'" :size="18" /><CreditCard v-else :size="17" /></span>
          <div class="min-w-0 flex-1"><p class="truncate text-[13px] font-medium">{{ item.note || item.category.name }}</p><p class="mt-1 truncate text-[11px] text-zinc-400">{{ item.category.name }} <span class="px-1">·</span> {{ item.payment_method }}</p></div>
          <span class="hidden text-[11px] text-zinc-400 sm:block">{{ relativeDate(item.date) }}</span>
          <span class="w-28 text-right text-[13px] font-semibold" :class="item.kind === 'income' ? 'text-emerald-600 dark:text-emerald-400' : 'text-zinc-800 dark:text-zinc-200'">{{ item.kind === 'income' ? '+' : '−' }}{{ preferences.displayMoney(item.amount) }}</span>
          <button :aria-label="`Smazat ${item.note || item.category.name}`" class="rounded-lg p-2 text-zinc-300 opacity-100 transition hover:bg-rose-50 hover:text-rose-600 sm:opacity-0 sm:group-hover:opacity-100" @click="remove(item.id)"><Trash2 :size="15" /></button>
        </div>
      </div>
      <div v-else class="flex flex-col items-center px-6 py-12 text-center"><span class="grid size-12 place-items-center rounded-2xl bg-zinc-100 text-zinc-500 dark:bg-zinc-800"><MoreHorizontal :size="20" /></span><p class="mt-3 text-sm font-medium">Zatím tu nic není</p><p class="mt-1 text-xs text-zinc-400">Přidej první transakci a začni mít přehled.</p><button class="mt-4 text-xs font-semibold text-zinc-700 underline underline-offset-4 dark:text-zinc-200" @click="emit('addTransaction')">Přidat transakci</button></div>
    </section>
    <WalletBalanceModal :open="walletModalOpen" :card-balance="store.summary?.card_balance ?? 0" :cash-balance="store.summary?.cash_balance ?? 0" @close="walletModalOpen = false" />
  </div>
</template>

<style scoped>
.metric-card { @apply rounded-2xl border border-zinc-200 bg-white p-5 shadow-soft dark:border-zinc-800 dark:bg-zinc-900 sm:p-6; }
.metric-label { @apply text-[13px] font-medium text-zinc-500; }
.icon-tile { @apply grid size-9 place-items-center rounded-xl; }
</style>
