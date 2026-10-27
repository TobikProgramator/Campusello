<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  ArrowDownLeft,
  ArrowRight,
  ArrowUpRight,
  CircleHelp,
  CirclePlus,
  CreditCard,
  Pencil,
  Plus,
  Target,
  Trash2,
  Wallet,
} from 'lucide-vue-next'
import { useTransactionsStore } from '../stores/transactions'
import { usePreferencesStore } from '../stores/preferences'
import { getRandomStudentTip, type StudentTip } from '../constants/studentTips'
import { budgetApi } from '../services/api'
import { swr } from '../services/cache'
import WalletModal from '../components/WalletModal.vue'
import ExpectedIncomeModal from '../components/ExpectedIncomeModal.vue'
import SavingsGoalModal from '../components/SavingsGoalModal.vue'
import type { BudgetLimit, SavingsGoal, Wallet as WalletType } from '../types/budget'

const emit = defineEmits<{ addTransaction: [] }>()
const store = useTransactionsStore()
const preferences = usePreferencesStore()

const walletModalOpen = ref(false)
const editingWallet = ref<WalletType | null>(null)
const expectedIncomeModalOpen = ref(false)
const savingsModalOpen = ref(false)
const editingGoal = ref<SavingsGoal | null>(null)
const budgets = ref<BudgetLimit[]>([])
const savingsGoals = ref<SavingsGoal[]>([])
const mobileTip = ref<StudentTip>(getRandomStudentTip())

function nextMobileTip() {
  mobileTip.value = getRandomStudentTip(mobileTip.value.id)
}

function openAddWallet() {
  editingWallet.value = null
  walletModalOpen.value = true
}

function openEditWallet(w: WalletType) {
  editingWallet.value = w
  walletModalOpen.value = true
}

function walletColorClass(color?: string) {
  const map: Record<string, string> = {
    blue: 'bg-blue-500',
    emerald: 'bg-emerald-500',
    amber: 'bg-amber-500',
    rose: 'bg-rose-500',
    indigo: 'bg-indigo-500',
    violet: 'bg-violet-500',
    cyan: 'bg-cyan-500',
    zinc: 'bg-zinc-500',
  }
  return map[color ?? 'blue'] ?? 'bg-blue-500'
}

const defaultWallets = computed<WalletType[]>(() => [
  { id: 1, name: 'Hlavní účet', balance: store.summary?.card_balance ?? 0, color: 'blue', is_default: true, icon: 'credit-card', user_id: 0 },
  { id: 2, name: 'Hotovost', balance: store.summary?.cash_balance ?? 0, color: 'emerald', is_default: false, icon: 'coins', user_id: 0 },
])

const transactions = computed(() => store.summary?.recent_transactions ?? [])

const totalSaved = computed(() =>
  savingsGoals.value.reduce((sum, g) => sum + g.current_amount, 0)
)

const tempoUtraty = computed(() => {
  const day = Math.max(1, new Date().getDate())
  const monthlyExpenses = store.summary?.monthly_expenses ?? 0
  return Math.round(monthlyExpenses / day)
})

const endOfMonthEstimate = computed(() => {
  const balance = store.dailyBudget?.balance ?? 0
  const unpaid = store.dailyBudget?.unpaid_fixed_expenses ?? 0
  const expected = store.dailyBudget?.expected_income ?? 0
  return balance - unpaid + expected
})

function formatTxDate(dateStr: string) {
  try {
    const d = new Date(`${dateStr}T12:00:00`)
    return new Intl.DateTimeFormat('cs-CZ', { day: 'numeric', month: 'short' }).format(d)
  } catch {
    return dateStr
  }
}

async function loadBudgets(stale = false) {
  try {
    await swr('budgets', () => budgetApi.budgets(), (d) => { budgets.value = d }, stale)
  } catch {
    // silently catch or use fallback
  }
}

async function loadGoals(stale = false) {
  try {
    await swr('savingsGoals', () => budgetApi.savingsGoals(), (d) => { savingsGoals.value = d }, stale)
  } catch {
    // silently catch
  }
}

async function loadAll(stale = false) {
  await Promise.all([store.loadDashboard(stale), loadBudgets(stale), loadGoals(stale)])
}

onMounted(() => {
  void loadAll(true)
})

async function removeTx(id: number) {
  if (window.confirm('Opravdu chceš tuto transakci smazat?')) {
    await store.removeTransaction(id)
    await loadBudgets()
  }
}

function openGoalModal(goal: SavingsGoal | null = null) {
  editingGoal.value = goal
  savingsModalOpen.value = true
}

async function deleteGoal(goal: SavingsGoal) {
  if (!window.confirm(`Opravdu chceš smazat spořicí cíl „${goal.name}“?`)) return
  try {
    await budgetApi.deleteSavingsGoal(goal.id)
    await loadGoals()
  } catch {
    // silently handle
  }
}
</script>

<template>
  <div class="space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-lg font-bold tracking-tight text-zinc-900 dark:text-white">Dashboard</h1>
        <p class="mt-0.5 text-xs text-zinc-400">Přehled peněženek, denních limitů a rozpočtů.</p>
      </div>
      <button
        class="hidden items-center gap-2 rounded-xl bg-blue-600 px-3.5 py-2 text-xs sm:inline-flex font-semibold text-white shadow-sm shadow-blue-500/25 transition hover:bg-blue-700 active:scale-95 dark:bg-blue-600 dark:hover:bg-blue-500"
        @click="emit('addTransaction')"
      >
        <CirclePlus :size="15" /> Přidat transakci
      </button>
    </div>

    <div
      v-if="store.error"
      role="alert"
      class="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300"
    >
      {{ store.error }}
    </div>

    <!-- Studentský tip pro mobilní zařízení (na desktopu je v postranním panelu) -->
    <div
      class="flex md:hidden cursor-pointer items-start gap-3 rounded-2xl border border-blue-100 bg-blue-50/70 p-3.5 transition active:scale-[0.99] dark:border-blue-950/60 dark:bg-blue-950/30"
      title="Klepnutím zobrazíš další tip"
      @click="nextMobileTip"
    >
      <span class="grid size-7 shrink-0 place-items-center rounded-lg bg-blue-100 text-blue-600 dark:bg-blue-900/40 dark:text-blue-400">
        <CircleHelp :size="16" />
      </span>
      <div class="min-w-0 flex-1">
        <div class="flex items-center justify-between gap-1">
          <span class="text-xs font-semibold text-blue-900 dark:text-blue-300">Studentský tip</span>
          <span v-if="mobileTip.tag" class="rounded bg-blue-100/90 px-1.5 py-0.5 text-[9px] font-semibold text-blue-700 dark:bg-blue-900/50 dark:text-blue-300">
            {{ mobileTip.tag }}
          </span>
        </div>
        <p class="mt-1 text-[11px] leading-relaxed text-blue-950/80 dark:text-blue-200/90">
          {{ mobileTip.text }}
        </p>
        <div class="mt-1.5 flex items-center justify-end text-[10px] font-medium text-blue-600/75 dark:text-blue-400/75">
          <span>Další tip ↻</span>
        </div>
      </div>
    </div>

    <div class="grid gap-6 lg:grid-cols-2">
      <!-- 1. PENĚŽENKY · CELKOVÝ ZŮSTATEK -->
      <section class="card-surface p-5 sm:p-6">
        <div class="flex items-center justify-between">
          <span class="section-badge">PENĚŽENKY · CELKOVÝ ZŮSTATEK</span>
          <button
            class="inline-flex items-center gap-1 rounded-lg border border-zinc-200 px-2.5 py-1 text-xs font-semibold text-blue-600 transition hover:border-blue-300 hover:bg-blue-50 dark:border-zinc-700 dark:text-blue-400 dark:hover:bg-zinc-800"
            @click="openAddWallet"
          >
            <Plus :size="13" /> Nová
          </button>
        </div>

        <p class="mt-3 text-3xl font-extrabold tracking-tight text-zinc-900 dark:text-white">
          {{ preferences.displayMoney(store.summary?.balance ?? 0) }}
        </p>

        <div class="mt-4 divide-y divide-zinc-100 rounded-xl border border-zinc-100 bg-zinc-50/60 dark:divide-zinc-800 dark:border-zinc-800 dark:bg-zinc-950/50">
          <div
            v-for="w in (store.summary?.wallets?.length ? store.summary.wallets : defaultWallets)"
            :key="w.id ?? w.name"
            class="group flex items-center justify-between px-3.5 py-2.5 transition hover:bg-zinc-100/60 dark:hover:bg-zinc-800/40"
          >
            <div class="flex items-center gap-2.5">
              <span
                class="size-2 rounded-full"
                :class="walletColorClass(w.color)"
              ></span>
              <span class="text-xs font-medium text-zinc-700 dark:text-zinc-200">
                {{ w.name }}
              </span>
              <span
                v-if="w.is_default"
                class="rounded bg-blue-50 px-1 py-0.5 text-[9px] font-semibold text-blue-600 dark:bg-blue-950/50 dark:text-blue-400"
              >
                výchozí
              </span>
            </div>
            <div class="flex items-center gap-2">
              <span class="text-xs font-semibold text-zinc-900 dark:text-white">
                {{ preferences.displayMoney(w.balance) }}
              </span>
              <button
                class="rounded p-1 text-zinc-400 opacity-0 transition hover:text-zinc-800 group-hover:opacity-100 dark:hover:text-zinc-100"
                :aria-label="`Upravit peněženku ${w.name}`"
                @click="openEditWallet(w)"
              >
                <Pencil :size="12" />
              </button>
            </div>
          </div>
        </div>

        <!-- Expected income quick row -->
        <div class="mt-3 flex items-center justify-between border-t border-zinc-100 pt-2.5 text-[11px] text-zinc-500 dark:border-zinc-800/80 dark:text-zinc-400">
          <span>Očekávaný příjem (do konce měsíce):</span>
          <div class="flex items-center gap-1.5 font-medium text-zinc-700 dark:text-zinc-300">
            <span>{{ preferences.displayMoney(store.dailyBudget?.expected_income ?? 0) }}</span>
            <button
              class="rounded p-0.5 text-zinc-400 transition hover:text-blue-600 dark:hover:text-blue-400"
              aria-label="Upravit očekávané příjmy"
              @click="expectedIncomeModalOpen = true"
            >
              <Pencil :size="11" />
            </button>
          </div>
        </div>

        <p class="mt-2 text-[11px] text-zinc-400">
          Zůstatky nastavuješ ručně · propojení s bankou brzy (nikdy)
        </p>
      </section>

      <!-- 2. DENNÍ LIMIT NA ÚTRATU -->
      <section class="relative overflow-hidden rounded-2xl bg-gradient-to-br from-blue-600 via-blue-700 to-indigo-800 p-5 text-white shadow-lg shadow-blue-600/20 sm:p-6">
        <div class="pointer-events-none absolute -right-8 -top-24 size-64 rounded-full border border-white/[0.12]"></div>
        <div class="pointer-events-none absolute -right-1 -top-16 size-48 rounded-full border border-white/[0.15]"></div>

        <span class="text-[10px] font-semibold uppercase tracking-wider text-blue-200">
          DENNÍ LIMIT NA ÚTRATU
        </span>

        <p class="mt-2 text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
          {{ preferences.displayMoney(store.dailyBudget?.daily_limit ?? 0) }}
        </p>

        <p class="mt-2 text-xs leading-relaxed text-blue-100/90">
          ({{ preferences.displayMoney(store.dailyBudget?.balance ?? 0) }} zůstatek −
          {{ preferences.displayMoney(store.dailyBudget?.unpaid_fixed_expenses ?? 0) }} nezaplacené fixní +
          {{ preferences.displayMoney(store.dailyBudget?.expected_income ?? 0) }} očekávané příjmy) /
          {{ store.dailyBudget?.remaining_days ?? 1 }} dní
        </p>
      </section>

      <!-- 3. DOŽIJU DO VÝPLATY? -->
      <section class="card-surface p-5 sm:p-6">
        <div class="flex items-center justify-between">
          <RouterLink
            to="/rozpocty"
            class="group inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-blue-600 hover:text-blue-700 dark:text-blue-400 dark:hover:text-blue-300"
          >
            <span>DOŽIJU DO VÝPLATY?</span>
            <ArrowRight :size="13" class="transition group-hover:translate-x-0.5" />
          </RouterLink>
        </div>

        <p class="mt-3 text-sm font-semibold text-zinc-900 dark:text-zinc-100">
          <span v-if="endOfMonthEstimate >= 0" class="text-emerald-600 dark:text-emerald-400">Ano</span>
          <span v-else class="text-rose-600 dark:text-rose-400">Pozor</span>
          — na konci měsíce ti zbyde odhadem {{ preferences.displayMoney(endOfMonthEstimate) }}.
        </p>

        <p class="mt-2 text-xs text-zinc-500 dark:text-zinc-400">
          Tempo útraty {{ preferences.displayMoney(tempoUtraty) }} / den
        </p>
      </section>

      <!-- 4. DENNÍ ROZPOČTY · DNES -->
      <section class="card-surface p-5 sm:p-6">
        <div class="flex items-center justify-between border-b border-zinc-100 pb-3 dark:border-zinc-800">
          <span class="section-badge">Denní rozpočty · dnes</span>
          <RouterLink
            to="/rozpocty"
            class="text-xs font-semibold text-blue-600 hover:text-blue-700 dark:text-blue-400 dark:hover:text-blue-300"
          >
            Upravit
          </RouterLink>
        </div>

        <div v-if="budgets.length" class="mt-4 space-y-4">
          <div v-for="b in budgets" :key="b.category_id" class="space-y-1.5">
            <div class="flex items-center justify-between text-xs">
              <span class="font-semibold text-zinc-900 dark:text-zinc-100">{{ b.category }}</span>
              <span class="text-zinc-500">
                zbývá {{ preferences.displayMoney(Math.max(0, b.daily_limit - b.spent_today)) }}
              </span>
            </div>

            <div class="h-2 w-full overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
              <div
                class="h-full rounded-full transition-all"
                :class="
                  b.spent_today > b.daily_limit
                    ? 'bg-rose-500'
                    : b.spent_today / Math.max(b.daily_limit, 1) > 0.8
                    ? 'bg-amber-500'
                    : 'bg-blue-600 dark:bg-blue-500'
                "
                :style="{
                  width: `${Math.min(100, Math.round((b.spent_today / Math.max(b.daily_limit, 1)) * 100))}%`,
                }"
              ></div>
            </div>

            <div class="text-right text-[10px] text-zinc-400">
              {{ preferences.displayMoney(b.spent_today) }} / {{ preferences.displayMoney(b.daily_limit) }}
            </div>
          </div>
        </div>

        <div v-else class="mt-6 text-center text-xs text-zinc-400">
          Zatím nemáš nastavené žádné denní rozpočty.
          <RouterLink to="/rozpocty" class="ml-1 text-blue-600 underline dark:text-blue-400">
            Nastavit rozpočty
          </RouterLink>
        </div>
      </section>

      <!-- 5. SPOŘICÍ CÍLE -->
      <section class="card-surface p-5 sm:p-6">
        <div class="flex items-center justify-between border-b border-zinc-100 pb-3 dark:border-zinc-800">
          <div>
            <span class="section-badge">Spořicí cíle</span>
            <p class="mt-0.5 text-xs text-zinc-400">
              Odloženo {{ preferences.displayMoney(totalSaved) }}
            </p>
          </div>
          <button
            class="inline-flex items-center gap-1 rounded-lg border border-zinc-200 px-2.5 py-1 text-xs font-semibold text-blue-600 transition hover:border-blue-300 hover:bg-blue-50 dark:border-zinc-700 dark:text-blue-400 dark:hover:bg-zinc-800"
            @click="openGoalModal()"
          >
            <Plus :size="13" /> Nový
          </button>
        </div>

        <div v-if="savingsGoals.length" class="mt-4 space-y-3">
          <div
            v-for="g in savingsGoals"
            :key="g.id"
            class="rounded-xl border border-zinc-100 bg-zinc-50/70 p-3 dark:border-zinc-800 dark:bg-zinc-950/60"
          >
            <div class="flex items-center justify-between text-xs">
              <span class="font-medium text-zinc-800 dark:text-zinc-200">{{ g.name }}</span>
              <div class="flex items-center gap-2">
                <span class="font-semibold text-zinc-900 dark:text-white">
                  {{ preferences.displayMoney(g.current_amount) }} / {{ preferences.displayMoney(g.target_amount) }}
                </span>
                <button
                  :aria-label="`Upravit ${g.name}`"
                  class="rounded p-1 text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200"
                  @click="openGoalModal(g)"
                >
                  <Pencil :size="12" />
                </button>
                <button
                  :aria-label="`Smazat ${g.name}`"
                  class="rounded p-1 text-zinc-400 hover:text-rose-600"
                  @click="deleteGoal(g)"
                >
                  <Trash2 :size="12" />
                </button>
              </div>
            </div>
            <div class="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
              <div
                class="h-full rounded-full bg-blue-600 dark:bg-blue-500"
                :style="{
                  width: `${Math.min(100, Math.round((g.current_amount / Math.max(g.target_amount, 1)) * 100))}%`,
                }"
              ></div>
            </div>
          </div>
        </div>

        <div v-else class="mt-6 text-center text-xs text-zinc-400">
          Zatím žádný cíl — třeba „Kauce na byt“ nebo „Festival“.
        </div>
      </section>

      <!-- 6. MĚSÍČNÍ PŘÍJMY & MĚSÍČNÍ VÝDAJE -->
      <div class="grid grid-cols-2 gap-4">
        <section class="card-surface p-5 sm:p-6">
          <div class="flex items-center justify-between">
            <span class="section-badge">MĚSÍČNÍ PŘÍJMY</span>
            <span class="grid size-8 place-items-center rounded-lg bg-emerald-50 text-emerald-600 dark:bg-emerald-950/50 dark:text-emerald-400">
              <ArrowDownLeft :size="16" />
            </span>
          </div>
          <p class="mt-3 text-2xl font-bold tracking-tight text-emerald-700 dark:text-emerald-400 sm:text-3xl">
            {{ preferences.displayMoney(store.summary?.monthly_income ?? 0) }}
          </p>
        </section>

        <section class="card-surface p-5 sm:p-6">
          <div class="flex items-center justify-between">
            <span class="section-badge">MĚSÍČNÍ VÝDAJE</span>
            <span class="grid size-8 place-items-center rounded-lg bg-rose-50 text-rose-600 dark:bg-rose-950/50 dark:text-rose-400">
              <ArrowUpRight :size="16" />
            </span>
          </div>
          <p class="mt-3 text-2xl font-bold tracking-tight text-rose-700 dark:text-rose-400 sm:text-3xl">
            {{ preferences.displayMoney(store.summary?.monthly_expenses ?? 0) }}
          </p>
        </section>
      </div>
    </div>

    <!-- 7. POSLEDNÍ TRANSAKCE -->
    <section class="card-surface overflow-hidden">
      <div class="flex items-center justify-between border-b border-zinc-100 px-5 py-4 dark:border-zinc-800 sm:px-6">
        <h2 class="text-sm font-semibold text-zinc-900 dark:text-white">Poslední transakce</h2>
        <RouterLink
          to="/transakce"
          class="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-700 dark:text-blue-400 dark:hover:text-blue-300"
        >
          Vše <ArrowRight :size="13" />
        </RouterLink>
      </div>

      <div v-if="store.loading && !store.summary" class="space-y-3 p-5">
        <div v-for="i in 3" :key="i" class="h-12 animate-pulse rounded-xl bg-zinc-100 dark:bg-zinc-800"></div>
      </div>

      <div v-else-if="transactions.length" class="divide-y divide-zinc-100 dark:divide-zinc-800">
        <div
          v-for="item in transactions"
          :key="item.id"
          class="group flex items-center justify-between gap-4 px-5 py-3.5 sm:px-6"
        >
          <div class="min-w-0 flex-1">
            <p class="truncate text-sm font-semibold text-zinc-900 dark:text-zinc-100">
              {{ item.note || item.category.name }}
            </p>
            <p class="mt-0.5 truncate text-[11px] text-zinc-400">
              {{ formatTxDate(item.date) }} · {{ item.category.name }} · {{ item.payment_method }}
            </p>
          </div>

          <div class="flex items-center gap-2">
            <span
              class="text-right text-sm font-bold tracking-tight"
              :class="item.kind === 'income' ? 'text-emerald-600 dark:text-emerald-400' : 'text-zinc-900 dark:text-zinc-100'"
            >
              {{ item.kind === 'income' ? '+' : '−' }}{{ preferences.displayMoney(item.amount) }}
            </span>
            <button
              :aria-label="`Smazat transakci ${item.note || item.category.name}`"
              class="rounded-lg p-1.5 text-zinc-300 opacity-100 transition hover:bg-rose-50 hover:text-rose-600 sm:opacity-0 sm:group-hover:opacity-100"
              @click="removeTx(item.id)"
            >
              <Trash2 :size="14" />
            </button>
          </div>
        </div>
      </div>

      <div v-else class="p-8 text-center text-xs text-zinc-400">
        Zatím tu nejsou žádné transakce.
        <button class="ml-1 text-blue-600 underline dark:text-blue-400" @click="emit('addTransaction')">
          Přidat první transakci
        </button>
      </div>
    </section>

    <!-- Modals -->
    <WalletModal
      :open="walletModalOpen"
      :wallet="editingWallet"
      :can-delete="(store.summary?.wallets?.length ?? 0) > 1"
      @close="walletModalOpen = false"
      @saved="loadAll"
      @deleted="loadAll"
    />
    <ExpectedIncomeModal
      :open="expectedIncomeModalOpen"
      :current-amount="store.dailyBudget?.expected_income ?? 0"
      @close="expectedIncomeModalOpen = false"
      @saved="loadAll"
    />
    <SavingsGoalModal
      :open="savingsModalOpen"
      :goal="editingGoal"
      @close="savingsModalOpen = false"
      @saved="loadGoals"
    />
  </div>
</template>

<style scoped>
.card-surface {
  @apply rounded-2xl border border-zinc-200 bg-white shadow-soft dark:border-zinc-800 dark:bg-zinc-900;
}
.section-badge {
  @apply text-[10px] font-semibold uppercase tracking-wider text-zinc-400;
}
</style>
