<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  ArrowDownLeft,
  ArrowRight,
  ArrowUpRight,
  CircleHelp,
  CreditCard,
  Pencil,
  Plus,
  RotateCw,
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
import IconButton from '../components/IconButton.vue'
import { confirmAction } from '../services/confirm'
import { errorDetail, notifyError } from '../services/notices'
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
    notifyError('Denní rozpočty se nepodařilo načíst.', 'Zkontroluj připojení a zkus stránku obnovit.')
  }
}

async function loadGoals(stale = false) {
  try {
    await swr('savingsGoals', () => budgetApi.savingsGoals(), (d) => { savingsGoals.value = d }, stale)
  } catch {
    notifyError('Spořicí cíle se nepodařilo načíst.', 'Zkontroluj připojení a zkus stránku obnovit.')
  }
}

async function loadAll(stale = false) {
  await Promise.all([store.loadDashboard(stale), loadBudgets(stale), loadGoals(stale)])
}

onMounted(() => {
  void loadAll(true)
})

async function removeTx(item: { id: number; note: string; category: { name: string } }) {
  const confirmed = await confirmAction({
    title: 'Smazat transakci?',
    body: `„${item.note || item.category.name}“ zmizí z přehledů a zůstatek se přepočítá.`,
  })
  if (!confirmed) return
  try {
    await store.removeTransaction(item.id)
    await loadBudgets()
  } catch (err) {
    notifyError('Transakci se nepodařilo smazat.', errorDetail(err, 'Zkus to prosím znovu.'))
  }
}

function openGoalModal(goal: SavingsGoal | null = null) {
  editingGoal.value = goal
  savingsModalOpen.value = true
}

async function deleteGoal(goal: SavingsGoal) {
  const confirmed = await confirmAction({ title: 'Smazat spořicí cíl?', body: `Cíl „${goal.name}“ se odstraní z přehledu.` })
  if (!confirmed) return
  try {
    await budgetApi.deleteSavingsGoal(goal.id)
    await loadGoals()
  } catch (err) {
    notifyError('Spořicí cíl se nepodařilo smazat.', errorDetail(err, 'Zkus to prosím znovu.'))
  }
}
</script>

<template>
  <div class="space-y-6">
    <p class="text-sm text-zinc-500 dark:text-zinc-400">Přehled peněženek, denních limitů a rozpočtů.</p>

    <div
      v-if="store.error"
      role="alert"
      class="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300"
    >
      {{ store.error }}
    </div>

    <!-- Studentský tip pro mobilní zařízení (na desktopu je v postranním panelu) -->
    <button
      type="button"
      class="flex w-full items-start gap-3 rounded-2xl border border-blue-100 bg-blue-50/70 p-3.5 text-left transition active:scale-[0.99] dark:border-blue-950/60 dark:bg-blue-950/30 md:hidden"
      @click="nextMobileTip"
    >
      <span class="grid size-7 shrink-0 place-items-center rounded-lg bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-400">
        <CircleHelp :size="16" />
      </span>
      <span class="block min-w-0 flex-1">
        <span class="flex items-center justify-between gap-1">
          <span class="text-xs font-semibold text-blue-900 dark:text-blue-300">Studentský tip</span>
          <span v-if="mobileTip.tag" class="rounded bg-blue-100 px-1.5 py-0.5 text-xs font-semibold text-blue-800 dark:bg-blue-900/50 dark:text-blue-200">
            {{ mobileTip.tag }}
          </span>
        </span>
        <span class="mt-1 block text-xs leading-relaxed text-blue-950 dark:text-blue-100" aria-live="polite">{{ mobileTip.text }}</span>
        <span class="mt-1.5 flex items-center justify-end gap-1 text-xs font-medium text-blue-700 dark:text-blue-300">
          Další tip <RotateCw :size="12" />
        </span>
      </span>
    </button>

    <div class="grid gap-6 lg:grid-cols-2">
      <!-- 1. PENĚŽENKY · CELKOVÝ ZŮSTATEK -->
      <section class="card-surface p-5 sm:p-6">
        <div class="flex items-center justify-between">
          <h2 class="section-badge">PENĚŽENKY · CELKOVÝ ZŮSTATEK</h2>
          <button type="button" class="btn-add" aria-label="Nová peněženka" @click="openAddWallet">
            <Plus :size="14" /> Nová
          </button>
        </div>

        <p class="mt-3 text-3xl font-extrabold tracking-tight text-zinc-900 dark:text-white">
          {{ preferences.displayMoney(store.summary?.balance ?? 0) }}
        </p>

        <div class="mt-4 divide-y divide-zinc-100 rounded-xl border border-zinc-100 bg-zinc-50/60 dark:divide-zinc-800 dark:border-zinc-800 dark:bg-zinc-950/50">
          <div
            v-for="w in (store.summary?.wallets?.length ? store.summary.wallets : defaultWallets)"
            :key="w.id ?? w.name"
            class="flex items-center justify-between py-0.5 pl-3.5 pr-1 transition hover:bg-zinc-100/60 dark:hover:bg-zinc-800/40"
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
                class="rounded bg-blue-50 px-1.5 py-0.5 text-xs font-semibold text-blue-700 dark:bg-blue-950/50 dark:text-blue-300"
              >
                výchozí
              </span>
            </div>
            <div class="flex items-center gap-2">
              <span class="text-xs font-semibold text-zinc-900 dark:text-white">
                {{ preferences.displayMoney(w.balance) }}
              </span>
              <IconButton :label="`Upravit peněženku ${w.name}`" @click="openEditWallet(w)">
                <Pencil :size="14" />
              </IconButton>
            </div>
          </div>
        </div>

        <!-- Expected income quick row -->
        <div class="mt-3 flex items-center justify-between gap-2 border-t border-zinc-100 pt-1.5 text-xs text-zinc-600 dark:border-zinc-800/80 dark:text-zinc-400">
          <span>Očekávaný příjem do konce měsíce</span>
          <div class="flex items-center gap-1 font-medium text-zinc-800 dark:text-zinc-200">
            <span>{{ preferences.displayMoney(store.dailyBudget?.expected_income ?? 0) }}</span>
            <IconButton label="Upravit očekávané příjmy" @click="expectedIncomeModalOpen = true">
              <Pencil :size="14" />
            </IconButton>
          </div>
        </div>

        <p class="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
          Zůstatky nastavuješ ručně.
        </p>
      </section>

      <!-- 2. DENNÍ LIMIT NA ÚTRATU -->
      <section class="relative overflow-hidden rounded-2xl bg-gradient-to-br from-blue-600 via-blue-700 to-indigo-800 p-5 text-white shadow-lg shadow-blue-600/20 sm:p-6">
        <div class="pointer-events-none absolute -right-8 -top-24 size-64 rounded-full border border-white/[0.12]"></div>
        <div class="pointer-events-none absolute -right-1 -top-16 size-48 rounded-full border border-white/[0.15]"></div>

        <h2 class="text-[11px] font-semibold uppercase tracking-wider text-blue-100">
          Denní limit na útratu
        </h2>

        <p class="mt-2 text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
          {{ preferences.displayMoney(store.dailyBudget?.daily_limit ?? 0) }}
        </p>

        <p class="relative mt-2 text-sm text-blue-50">
          Tolik můžeš denně utratit, aby ti peníze vydržely do konce měsíce ({{ store.dailyBudget?.remaining_days ?? 1 }} dní).
        </p>
        <details class="relative mt-1 text-xs text-blue-50">
          <summary class="inline-flex min-h-11 cursor-pointer list-none items-center font-semibold text-white underline decoration-white/50 underline-offset-2 fine:min-h-8 [&::-webkit-details-marker]:hidden">
            Jak se to počítá?
          </summary>
          <dl class="mt-1 space-y-1 rounded-xl bg-white/10 p-3">
            <div class="flex justify-between gap-3"><dt>Zůstatek</dt><dd class="font-semibold">{{ preferences.displayMoney(store.dailyBudget?.balance ?? 0) }}</dd></div>
            <div class="flex justify-between gap-3"><dt>− nezaplacené fixní výdaje</dt><dd class="font-semibold">{{ preferences.displayMoney(store.dailyBudget?.unpaid_fixed_expenses ?? 0) }}</dd></div>
            <div class="flex justify-between gap-3"><dt>+ očekávané příjmy</dt><dd class="font-semibold">{{ preferences.displayMoney(store.dailyBudget?.expected_income ?? 0) }}</dd></div>
            <div class="flex justify-between gap-3 border-t border-white/20 pt-1"><dt>÷ zbývající dny</dt><dd class="font-semibold">{{ store.dailyBudget?.remaining_days ?? 1 }}</dd></div>
          </dl>
        </details>
      </section>

      <!-- 3. DOŽIJU DO VÝPLATY? -->
      <section class="card-surface p-5 sm:p-6">
        <div class="flex items-center justify-between">
          <RouterLink
            to="/rozpocty"
            class="group inline-flex min-h-11 items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-blue-700 hover:text-blue-800 dark:text-blue-400 dark:hover:text-blue-300 fine:min-h-6"
          >
            <span>DOŽIJU DO VÝPLATY?</span>
            <ArrowRight :size="13" class="transition group-hover:translate-x-0.5" />
          </RouterLink>
        </div>

        <p class="mt-3 text-sm font-semibold text-zinc-900 dark:text-zinc-100">
          <span v-if="endOfMonthEstimate >= 0" class="text-emerald-700 dark:text-emerald-400">Ano</span>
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
          <h2 class="section-badge">Denní rozpočty · dnes</h2>
          <RouterLink
            to="/rozpocty"
            class="-mr-2 inline-flex min-h-11 min-w-11 items-center justify-center px-2 text-xs font-semibold text-blue-700 hover:text-blue-800 dark:text-blue-400 dark:hover:text-blue-300 fine:min-h-6"
            aria-label="Upravit denní rozpočty"
          >
            Upravit
          </RouterLink>
        </div>

        <div v-if="budgets.length" class="mt-4 space-y-4">
          <div v-for="b in budgets" :key="b.category_id" class="space-y-1.5">
            <div class="flex items-center justify-between text-xs">
              <span class="font-semibold text-zinc-900 dark:text-zinc-100">{{ b.category }}</span>
              <span class="text-zinc-500 dark:text-zinc-400">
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

            <div class="text-right text-xs text-zinc-500 dark:text-zinc-400">
              {{ preferences.displayMoney(b.spent_today) }} / {{ preferences.displayMoney(b.daily_limit) }}
            </div>
          </div>
        </div>

        <div v-else class="mt-6 text-center text-xs text-zinc-500 dark:text-zinc-400">
          Zatím nemáš nastavené žádné denní rozpočty.
          <RouterLink to="/rozpocty" class="ml-1 text-blue-700 underline dark:text-blue-400">
            Nastavit rozpočty
          </RouterLink>
        </div>
      </section>

      <!-- 5. SPOŘICÍ CÍLE -->
      <section class="card-surface p-5 sm:p-6">
        <div class="flex items-center justify-between border-b border-zinc-100 pb-3 dark:border-zinc-800">
          <div>
            <h2 class="section-badge">Spořicí cíle</h2>
            <p class="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
              Odloženo {{ preferences.displayMoney(totalSaved) }}
            </p>
          </div>
          <button type="button" class="btn-add" aria-label="Nový spořicí cíl" @click="openGoalModal()">
            <Plus :size="14" /> Nový
          </button>
        </div>

        <div v-if="savingsGoals.length" class="mt-4 space-y-3">
          <div
            v-for="g in savingsGoals"
            :key="g.id"
            class="rounded-xl border border-zinc-100 bg-zinc-50/70 py-1.5 pl-3 pr-1.5 dark:border-zinc-800 dark:bg-zinc-950/60"
            >
              <div class="flex items-center justify-between gap-2 text-xs">
                <div class="min-w-0">
                  <p class="truncate font-medium text-zinc-800 dark:text-zinc-200">{{ g.name }}</p>
                  <p class="mt-0.5 font-semibold text-zinc-900 dark:text-white">
                    {{ preferences.displayMoney(g.current_amount) }} / {{ preferences.displayMoney(g.target_amount) }}
                  </p>
                </div>
                <div class="flex shrink-0 items-center gap-2">
                  <IconButton :label="`Upravit cíl ${g.name}`" @click="openGoalModal(g)">
                    <Pencil :size="14" />
                  </IconButton>
                  <IconButton :label="`Smazat cíl ${g.name}`" tone="danger" @click="deleteGoal(g)">
                    <Trash2 :size="14" />
                  </IconButton>
                </div>
              </div>
              <div class="my-1.5 mr-1.5 h-1.5 overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
              <div
                class="h-full rounded-full bg-blue-600 dark:bg-blue-500"
                :style="{
                  width: `${Math.min(100, Math.round((g.current_amount / Math.max(g.target_amount, 1)) * 100))}%`,
                }"
              ></div>
            </div>
          </div>
        </div>

        <div v-else class="mt-6 text-center text-xs text-zinc-500 dark:text-zinc-400">
          Zatím žádný cíl — třeba „Kauce na byt“ nebo „Festival“.
        </div>
      </section>

      <!-- 6. MĚSÍČNÍ PŘÍJMY & MĚSÍČNÍ VÝDAJE -->
      <div class="grid grid-cols-2 gap-4">
        <section class="card-surface p-5 sm:p-6">
          <div class="flex items-center justify-between">
            <h2 class="section-badge">MĚSÍČNÍ PŘÍJMY</h2>
            <span class="grid size-8 place-items-center rounded-lg bg-emerald-50 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-400">
              <ArrowDownLeft :size="16" />
            </span>
          </div>
          <p class="mt-3 text-2xl font-bold tracking-tight text-emerald-700 dark:text-emerald-400 sm:text-3xl">
            {{ preferences.displayMoney(store.summary?.monthly_income ?? 0) }}
          </p>
        </section>

        <section class="card-surface p-5 sm:p-6">
          <div class="flex items-center justify-between">
            <h2 class="section-badge">MĚSÍČNÍ VÝDAJE</h2>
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
          class="-mr-2 inline-flex min-h-11 min-w-11 items-center justify-center gap-1 px-2 text-xs font-semibold text-blue-700 hover:text-blue-800 dark:text-blue-400 dark:hover:text-blue-300 fine:min-h-6"
          aria-label="Zobrazit všechny transakce"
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
          class="flex items-center justify-between gap-3 py-2 pl-5 pr-3 sm:pl-6 sm:pr-4"
        >
          <div class="min-w-0 flex-1">
            <p class="truncate text-sm font-semibold text-zinc-900 dark:text-zinc-100">
              {{ item.note || item.category.name }}
            </p>
            <p class="mt-0.5 truncate text-xs text-zinc-500 dark:text-zinc-400">
              {{ formatTxDate(item.date) }} · {{ item.category.name }} · {{ item.payment_method }}
            </p>
          </div>

          <div class="flex items-center gap-2">
            <span
              class="text-right text-sm font-bold tracking-tight"
              :class="item.kind === 'income' ? 'text-emerald-700 dark:text-emerald-400' : 'text-zinc-900 dark:text-zinc-100'"
            >
              {{ item.kind === 'income' ? '+' : '−' }}{{ preferences.displayMoney(item.amount) }}
            </span>
            <IconButton :label="`Smazat transakci ${item.note || item.category.name}`" tone="danger" @click="removeTx(item)">
              <Trash2 :size="15" />
            </IconButton>
          </div>
        </div>
      </div>

      <div v-else class="p-8 text-center text-xs text-zinc-500 dark:text-zinc-400">
        Zatím tu nejsou žádné transakce.
        <button type="button" class="ml-1 text-blue-700 underline dark:text-blue-400" @click="emit('addTransaction')">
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
  @apply text-[11px] font-semibold uppercase tracking-wider text-zinc-500 dark:text-zinc-400;
}
</style>
