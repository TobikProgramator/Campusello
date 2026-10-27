<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  ArrowDownLeft,
  ArrowUpRight,
  Check,
  Circle,
  Pencil,
  Plus,
  Tag,
  Trash2,
  WalletCards,
} from 'lucide-vue-next'
import { budgetApi } from '../services/api'
import { swr } from '../services/cache'
import RecurringBillModal from '../components/RecurringBillModal.vue'
import BudgetModal from '../components/BudgetModal.vue'
import CategoryModal from '../components/CategoryModal.vue'
import IconButton from '../components/IconButton.vue'
import { confirmAction } from '../services/confirm'
import { errorDetail, notifyError } from '../services/notices'
import { localIsoDate } from '../services/format'
import { usePreferencesStore } from '../stores/preferences'
import { useTransactionsStore } from '../stores/transactions'
import type { BudgetLimit, Category, RecurringBill, TransactionKind } from '../types/budget'

const preferences = usePreferencesStore()
const transactionsStore = useTransactionsStore()
const budgets = ref<BudgetLimit[]>([])
const bills = ref<RecurringBill[]>([])
const categories = ref<Category[]>([])
const error = ref('')

// Budget limits state
const budgetModalOpen = ref(false)
const editingBudget = ref<BudgetLimit | null>(null)

// Recurring bills state
const billModalOpen = ref(false)
const editingBill = ref<RecurringBill | null>(null)
const billDefaultKind = ref<TransactionKind>('expense')

// Category modal state
const categoryModalOpen = ref(false)
const editingCategory = ref<Category | null>(null)
const categoryModalKind = ref<TransactionKind>('income')
const categoryModalIsFixed = ref(false)

const expenseBills = computed(() =>
  bills.value.filter((bill) => (bill.kind ?? 'expense') === 'expense')
)
const incomeBills = computed(() =>
  bills.value.filter((bill) => bill.kind === 'income')
)

const paidExpensesCount = computed(() =>
  expenseBills.value.filter((bill) => isPaid(bill)).length
)
const receivedIncomesCount = computed(() =>
  incomeBills.value.filter((bill) => isPaid(bill)).length
)

const unpaidExpensesTotal = computed(() =>
  expenseBills.value
    .filter((bill) => bill.active && !isPaid(bill))
    .reduce((sum, bill) => sum + bill.amount, 0)
)
const expectedIncomesTotal = computed(() =>
  incomeBills.value
    .filter((bill) => bill.active && !isPaid(bill))
    .reduce((sum, bill) => sum + bill.amount, 0)
)

const incomeCategories = computed(() =>
  categories.value.filter((c) => c.kind === 'income')
)
const fixedExpenseCategories = computed(() =>
  categories.value.filter((c) => c.kind === 'expense' && c.is_fixed)
)
const variableExpenseCategories = computed(() =>
  categories.value.filter((c) => c.kind === 'expense' && !c.is_fixed)
)
const categoryGroups = computed(() => [
  {
    key: 'expense',
    title: 'Kategorie výdajů',
    subtitle: 'Kam řadíš běžné útraty',
    kind: 'expense' as TransactionKind,
    isFixed: false,
    items: variableExpenseCategories.value,
    empty: 'Zatím nemáš vytvořené žádné kategorie výdajů.',
  },
  {
    key: 'income',
    title: 'Kategorie příjmů',
    subtitle: 'Kam řadíš příjmy',
    kind: 'income' as TransactionKind,
    isFixed: false,
    items: incomeCategories.value,
    empty: 'Zatím nemáš vytvořené žádné kategorie příjmů.',
  },
  {
    key: 'fixed',
    title: 'Kategorie fixních plateb',
    subtitle: 'Kam řadíš fixní výdaje',
    kind: 'expense' as TransactionKind,
    isFixed: true,
    items: fixedExpenseCategories.value,
    empty: 'Zatím nemáš vytvořené žádné kategorie fixních plateb.',
  },
])

const categoryDot: Record<string, string> = {
  emerald: 'bg-emerald-500',
  amber: 'bg-amber-500',
  rose: 'bg-rose-500',
  blue: 'bg-blue-500',
  indigo: 'bg-indigo-500',
  violet: 'bg-violet-500',
  cyan: 'bg-cyan-500',
  teal: 'bg-teal-500',
}

function isPaid(bill: RecurringBill) {
  if (!bill.last_paid) return false
  const paid = new Date(`${bill.last_paid}T12:00:00`)
  const now = new Date()
  return paid.getFullYear() === now.getFullYear() && paid.getMonth() === now.getMonth()
}

async function load(stale = false) {
  try {
    await Promise.all([
      swr('budgets', () => budgetApi.budgets(), (d) => { budgets.value = d }, stale),
      swr('recurringBills', () => budgetApi.recurringBills(), (d) => { bills.value = d }, stale),
      // Keep the add-transaction form's category list in step with edits made here
      swr('categories', () => budgetApi.categories(), (d) => { categories.value = d; transactionsStore.categories = d }, stale),
    ])
    void budgetApi.checkRecurringBillsPush().catch(() => {})
  } catch {
    error.value = 'Data se nepodařilo načíst. Zkontroluj připojení k serveru.'
  }
}

// Budget methods
function openBudgetModal(budget: BudgetLimit | null = null) {
  editingBudget.value = budget
  budgetModalOpen.value = true
}

async function deleteBudget(budget: BudgetLimit) {
  const confirmed = await confirmAction({ title: 'Smazat rozpočet?', body: `Limit pro kategorii „${budget.category}“ se zruší. Transakce zůstanou.` })
  if (!confirmed) return
  try {
    await budgetApi.deleteBudget(budget.category_id)
    await load()
  } catch (err) {
    notifyError('Rozpočet se nepodařilo smazat.', errorDetail(err, 'Zkus to prosím znovu.'))
  }
}

// Category methods
function openCategoryModal(
  kind: TransactionKind,
  isFixed: boolean,
  cat: Category | null = null
) {
  categoryModalKind.value = kind
  categoryModalIsFixed.value = isFixed
  editingCategory.value = cat
  categoryModalOpen.value = true
}

async function deleteCategory(category: Category) {
  const confirmed = await confirmAction({ title: 'Smazat kategorii?', body: `Kategorie „${category.name}“ zmizí i s případným rozpočtem. Kategorii s transakcemi smazat nejde.` })
  if (!confirmed) return
  try {
    await budgetApi.deleteCategory(category.id)
    await load()
  } catch (err) {
    notifyError('Kategorii se nepodařilo smazat.', errorDetail(err, 'Zkus to prosím znovu.'))
  }
}

// Bill methods
function openBillModal(bill: RecurringBill | null = null, kind: TransactionKind = 'expense') {
  editingBill.value = bill
  billDefaultKind.value = bill?.kind ?? kind
  billModalOpen.value = true
}

async function toggleBill(bill: RecurringBill) {
  const paid = !isPaid(bill)
  try {
    await budgetApi.updateRecurringBill(bill.id, bill.active, paid ? localIsoDate() : null)
    await Promise.all([
      load(),
      transactionsStore.loadDashboard(),
    ])
  } catch (err) {
    notifyError('Stav platby se nepodařilo změnit.', errorDetail(err, 'Zkus to prosím znovu.'))
  }
}

async function deleteBill(bill: RecurringBill) {
  const title = bill.kind === 'income' ? 'pravidelný příjem' : 'fixní výdaj'
  const confirmed = await confirmAction({ title: `Smazat ${title}?`, body: `„${bill.name}“ se přestane započítávat do denního limitu.` })
  if (!confirmed) return
  try {
    await budgetApi.deleteRecurringBill(bill.id)
    await load()
  } catch (err) {
    notifyError('Položku se nepodařilo smazat.', errorDetail(err, 'Zkus to prosím znovu.'))
  }
}

onMounted(() => {
  void load(true)
})
</script>

<template>
  <div class="space-y-6">
    <p class="text-sm text-zinc-500 dark:text-zinc-400">Nastav si limity a hlídej pravidelné platby a příjmy.</p>

    <p
      v-if="error"
      role="alert"
      class="rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700 dark:bg-rose-950/50 dark:text-rose-300"
    >
      {{ error }}
    </p>

    <!-- SECTION 1: Limity na tento měsíc -->
    <section class="rounded-2xl border border-zinc-200 bg-white shadow-soft dark:border-zinc-800 dark:bg-zinc-900">
      <div class="flex items-center justify-between border-b border-zinc-100 px-4 py-3.5 sm:px-5 sm:py-4 dark:border-zinc-800">
        <div>
          <h2 class="text-sm font-semibold text-zinc-900 dark:text-white">Limity na tento měsíc</h2>
          <p class="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">Doporučený denní limit a stav čerpání.</p>
        </div>
        <button
          type="button"
          class="btn-add"
          aria-label="Přidat měsíční limit"
          @click="openBudgetModal()"
        >
          <Plus :size="14" /> Přidat
        </button>
      </div>

      <div v-if="budgets.length" class="divide-y divide-zinc-100 dark:divide-zinc-800">
        <div v-for="budget in budgets" :key="budget.category_id" class="px-4 py-3.5 sm:px-5 sm:py-4">
          <div class="mb-2 flex flex-col gap-1.5 sm:flex-row sm:items-center sm:justify-between">
            <div class="flex flex-wrap items-center gap-2">
              <span class="text-sm font-semibold text-zinc-900 dark:text-white">{{ budget.category }}</span>
              <span class="inline-flex items-center rounded-md bg-zinc-100 px-2 py-0.5 text-xs font-medium text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">
                denně {{ preferences.displayMoney(budget.daily_limit) }}
              </span>
            </div>

            <div class="flex items-center justify-between gap-2 sm:justify-end">
              <span class="text-xs font-semibold text-zinc-700 dark:text-zinc-300">
                {{ preferences.displayMoney(budget.spent) }} / {{ preferences.displayMoney(budget.monthly_limit) }}
              </span>
              <div class="flex items-center gap-2">
                <IconButton :label="`Upravit limit ${budget.category}`" @click="openBudgetModal(budget)">
                  <Pencil :size="14" />
                </IconButton>
                <IconButton :label="`Smazat rozpočet ${budget.category}`" tone="danger" @click="deleteBudget(budget)">
                  <Trash2 :size="14" />
                </IconButton>
              </div>
            </div>
          </div>

          <!-- Progress bar -->
          <div class="h-2 overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
            <div
              class="h-full rounded-full transition-all duration-300"
              :class="
                budget.spent > budget.monthly_limit
                  ? 'bg-rose-500'
                  : budget.spent / Math.max(budget.monthly_limit, 1) > 0.8
                    ? 'bg-amber-500'
                    : 'bg-blue-600 dark:bg-blue-500'
              "
              :style="{
                width: `${Math.min(100, (budget.spent / Math.max(budget.monthly_limit, 1)) * 100)}%`,
              }"
            ></div>
          </div>
        </div>
      </div>
      <div v-else class="p-6 text-center text-xs text-zinc-500 dark:text-zinc-400">
        Zatím tu nemáš nastavené žádné měsíční limity.
      </div>
    </section>

    <!-- SECTION 2: Kategorie výdajů, příjmů a fixních plateb -->
    <div class="grid gap-4 sm:gap-6 lg:grid-cols-2 xl:grid-cols-3">
      <section
        v-for="group in categoryGroups"
        :key="group.key"
        class="flex flex-col rounded-2xl border border-zinc-200 bg-white shadow-soft dark:border-zinc-800 dark:bg-zinc-900"
      >
        <div class="flex items-center justify-between gap-3 border-b border-zinc-100 px-4 py-3.5 sm:px-5 sm:py-4 dark:border-zinc-800">
          <div class="min-w-0">
            <h2 class="text-sm font-semibold text-zinc-900 dark:text-white">{{ group.title }}</h2>
            <p class="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">{{ group.subtitle }}</p>
          </div>
          <button
          type="button"
          class="btn-add"
            :aria-label="`Přidat: ${group.title}`"
            @click="openCategoryModal(group.kind, group.isFixed)"
          >
            <Plus :size="14" /> Přidat
          </button>
        </div>

        <div v-if="group.items.length" class="divide-y divide-zinc-100 p-2 dark:divide-zinc-800">
          <div
            v-for="cat in group.items"
            :key="cat.id"
            class="flex items-center justify-between rounded-xl py-0.5 pl-3 pr-1 transition hover:bg-zinc-50 dark:hover:bg-zinc-800/50"
          >
            <div class="flex min-w-0 flex-1 items-center gap-2.5 pr-2">
              <span class="size-2 shrink-0 rounded-full" :class="categoryDot[cat.color] ?? 'bg-zinc-400'"></span>
              <span class="truncate text-xs font-medium text-zinc-800 dark:text-zinc-200">{{ cat.name }}</span>
            </div>
            <div class="flex shrink-0 items-center gap-2">
              <IconButton :label="`Upravit kategorii ${cat.name}`" @click="openCategoryModal(group.kind, group.isFixed, cat)">
                <Pencil :size="14" />
              </IconButton>
              <IconButton :label="`Smazat kategorii ${cat.name}`" tone="danger" @click="deleteCategory(cat)">
                <Trash2 :size="14" />
              </IconButton>
            </div>
          </div>
        </div>
        <div v-else class="p-6 text-center text-xs text-zinc-500 dark:text-zinc-400">
          {{ group.empty }}
        </div>
      </section>
    </div>

    <!-- SECTION 4 & 5: Fixní výdaje & Fixní příjmy (2-col grid on lg) -->
    <div class="grid gap-4 sm:gap-6 lg:grid-cols-2">
      <!-- SECTION 4: Fixní výdaje -->
      <section class="flex flex-col rounded-2xl border border-zinc-200 bg-white shadow-soft dark:border-zinc-800 dark:bg-zinc-900">
        <div class="flex items-center justify-between border-b border-zinc-100 px-4 py-3.5 sm:px-5 sm:py-4 dark:border-zinc-800">
          <div class="flex items-center gap-2.5">
            <span class="grid size-8 place-items-center rounded-lg bg-rose-50 text-rose-600 dark:bg-rose-950/40 dark:text-rose-400">
              <ArrowUpRight :size="16" />
            </span>
            <div>
              <div class="flex items-center gap-2">
                <h2 class="text-sm font-semibold text-zinc-900 dark:text-white">Fixní výdaje</h2>
                <span class="rounded-full bg-zinc-100 px-2 py-0.5 text-xs font-semibold text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">
                  Zaplaceno {{ paidExpensesCount }} / {{ expenseBills.length }}
                </span>
              </div>
              <p class="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">Spravuj pravidelné platby.</p>
            </div>
          </div>
          <button
          type="button"
          class="btn-add"
          aria-label="Přidat fixní výdaj"
          @click="openBillModal(null, 'expense')"
        >
            <Plus :size="14" /> Přidat
          </button>
        </div>

        <div v-if="expenseBills.length" class="divide-y divide-zinc-100 dark:divide-zinc-800">
          <div
            v-for="bill in expenseBills"
            :key="bill.id"
            class="flex flex-col gap-2 px-4 py-3 transition hover:bg-zinc-50/70 dark:hover:bg-zinc-800/40 sm:flex-row sm:items-center sm:gap-3 sm:px-5 sm:py-3.5"
          >
            <!-- Top / Left in row: Checkbox + info -->
            <div class="flex min-w-0 flex-1 items-center gap-3">
              <button
                :aria-label="isPaid(bill) ? `Označit ${bill.name} jako nezaplacené` : `Označit ${bill.name} jako zaplacené`"
                type="button"
                :aria-pressed="isPaid(bill)"
                class="-my-2 -ml-3 grid size-11 shrink-0 place-items-center rounded-xl transition-colors hover:bg-zinc-100 dark:hover:bg-zinc-800 fine:-ml-2 fine:size-8"
                :class="isPaid(bill) ? 'text-emerald-700 dark:text-emerald-400' : 'text-zinc-500 hover:text-zinc-800 dark:text-zinc-400 dark:hover:text-zinc-200'"
                @click="toggleBill(bill)"
              >
                <Check v-if="isPaid(bill)" :size="18" />
                <Circle v-else :size="18" />
              </button>

              <div class="min-w-0 flex-1">
                <span
                  class="block truncate text-[13px] font-medium transition-colors"
                  :class="isPaid(bill) ? 'text-zinc-400 line-through' : 'text-zinc-900 dark:text-white'"
                >
                  {{ bill.name }}
                </span>
                <span class="mt-0.5 block truncate text-xs text-zinc-500 dark:text-zinc-400">
                  Splatnost {{ bill.due_day }}. v měsíci<template v-if="bill.category"> · {{ bill.category.name }}</template><template v-if="bill.payment_method"> · {{ bill.payment_method }}</template>
                </span>
              </div>
            </div>

            <!-- Bottom / Right in row: Amount + Status + Actions -->
            <div class="flex items-center justify-between gap-3 pl-7.5 sm:justify-end sm:pl-0">
              <div class="text-left sm:text-right">
                <span class="block text-[13px] font-semibold text-zinc-900 dark:text-zinc-100">
                  {{ preferences.displayMoney(bill.amount) }}
                </span>
                <span
                  class="mt-0.5 block text-xs font-medium"
                  :class="isPaid(bill) ? 'text-emerald-700 dark:text-emerald-400' : 'text-amber-700 dark:text-amber-400'"
                >
                  {{ isPaid(bill) ? 'Zaplaceno' : 'Čeká na platbu' }}
                </span>
              </div>

              <div class="flex shrink-0 items-center gap-2">
                <IconButton :label="`Upravit ${bill.name}`" @click="openBillModal(bill, 'expense')">
                    <Pencil :size="14" />
                  </IconButton>
                  <IconButton :label="`Smazat ${bill.name}`" tone="danger" @click="deleteBill(bill)">
                    <Trash2 :size="14" />
                  </IconButton>
              </div>
            </div>
          </div>
        </div>
        <div v-else class="px-5 py-8 text-center text-xs text-zinc-500 dark:text-zinc-400">
          Zatím tu nemáš žádné fixní výdaje.
        </div>

        <div class="mt-auto flex justify-between border-t border-zinc-100 px-4 py-3 text-xs sm:px-5 dark:border-zinc-800">
          <span class="text-zinc-500 dark:text-zinc-400">Nezaplacené fixní výdaje</span>
          <span class="font-semibold text-zinc-800 dark:text-zinc-200">
            {{ preferences.displayMoney(unpaidExpensesTotal) }}
          </span>
        </div>
      </section>

      <!-- SECTION 5: Fixní příjmy -->
      <section class="flex flex-col rounded-2xl border border-zinc-200 bg-white shadow-soft dark:border-zinc-800 dark:bg-zinc-900">
        <div class="flex items-center justify-between border-b border-zinc-100 px-4 py-3.5 sm:px-5 sm:py-4 dark:border-zinc-800">
          <div class="flex items-center gap-2.5">
            <span class="grid size-8 place-items-center rounded-lg bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-400">
              <ArrowDownLeft :size="16" />
            </span>
            <div>
              <div class="flex items-center gap-2">
                <h2 class="text-sm font-semibold text-zinc-900 dark:text-white">Fixní příjmy</h2>
                <span class="rounded-full bg-zinc-100 px-2 py-0.5 text-xs font-semibold text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">
                  Přijato {{ receivedIncomesCount }} / {{ incomeBills.length }}
                </span>
              </div>
              <p class="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">Pravidelná stipendia a kapesné.</p>
            </div>
          </div>
          <button
          type="button"
          class="btn-add"
          aria-label="Přidat fixní příjem"
          @click="openBillModal(null, 'income')"
        >
            <Plus :size="14" /> Přidat
          </button>
        </div>

        <div v-if="incomeBills.length" class="divide-y divide-zinc-100 dark:divide-zinc-800">
          <div
            v-for="bill in incomeBills"
            :key="bill.id"
            class="flex flex-col gap-2 px-4 py-3 transition hover:bg-zinc-50/70 dark:hover:bg-zinc-800/40 sm:flex-row sm:items-center sm:gap-3 sm:px-5 sm:py-3.5"
          >
            <!-- Top / Left in row: Checkbox + info -->
            <div class="flex min-w-0 flex-1 items-center gap-3">
              <button
                :aria-label="isPaid(bill) ? `Označit ${bill.name} jako nepřijaté` : `Označit ${bill.name} jako přijaté`"
                type="button"
                :aria-pressed="isPaid(bill)"
                class="-my-2 -ml-3 grid size-11 shrink-0 place-items-center rounded-xl transition-colors hover:bg-zinc-100 dark:hover:bg-zinc-800 fine:-ml-2 fine:size-8"
                :class="isPaid(bill) ? 'text-emerald-700 dark:text-emerald-400' : 'text-zinc-500 hover:text-zinc-800 dark:text-zinc-400 dark:hover:text-zinc-200'"
                @click="toggleBill(bill)"
              >
                <Check v-if="isPaid(bill)" :size="18" />
                <Circle v-else :size="18" />
              </button>

              <div class="min-w-0 flex-1">
                <span
                  class="block truncate text-[13px] font-medium transition-colors"
                  :class="isPaid(bill) ? 'text-zinc-500 dark:text-zinc-400' : 'text-zinc-900 dark:text-white'"
                >
                  {{ bill.name }}
                </span>
                <span class="mt-0.5 block truncate text-xs text-zinc-500 dark:text-zinc-400">
                  Přichází {{ bill.due_day }}. v měsíci<template v-if="bill.category"> · {{ bill.category.name }}</template><template v-if="bill.payment_method"> · {{ bill.payment_method }}</template>
                </span>
              </div>
            </div>

            <!-- Bottom / Right in row: Amount + Status + Actions -->
            <div class="flex items-center justify-between gap-3 pl-7.5 sm:justify-end sm:pl-0">
              <div class="text-left sm:text-right">
                <span class="block text-[13px] font-semibold text-emerald-700 dark:text-emerald-400">
                  +{{ preferences.displayMoney(bill.amount) }}
                </span>
                <span
                  class="mt-0.5 block text-xs font-medium"
                  :class="isPaid(bill) ? 'text-emerald-700 dark:text-emerald-400' : 'text-blue-600 dark:text-blue-400'"
                >
                  {{ isPaid(bill) ? 'Přijato' : 'Čeká na připsání' }}
                </span>
              </div>

              <div class="flex shrink-0 items-center gap-2">
                <IconButton :label="`Upravit ${bill.name}`" @click="openBillModal(bill, 'income')">
                    <Pencil :size="14" />
                  </IconButton>
                  <IconButton :label="`Smazat ${bill.name}`" tone="danger" @click="deleteBill(bill)">
                    <Trash2 :size="14" />
                  </IconButton>
              </div>
            </div>
          </div>
        </div>
        <div v-else class="px-5 py-8 text-center text-xs text-zinc-500 dark:text-zinc-400">
          Zatím tu nemáš žádné fixní příjmy.
        </div>

        <div class="mt-auto flex justify-between border-t border-zinc-100 px-4 py-3 text-xs sm:px-5 dark:border-zinc-800">
          <span class="text-zinc-500 dark:text-zinc-400">Čekající fixní příjmy</span>
          <span class="font-semibold text-emerald-700 dark:text-emerald-400">
            +{{ preferences.displayMoney(expectedIncomesTotal) }}
          </span>
        </div>
      </section>
    </div>

    <!-- Modals -->
    <RecurringBillModal
      :open="billModalOpen"
      :bill="editingBill"
      :default-kind="billDefaultKind"
      @close="billModalOpen = false"
      @saved="load"
    />
    <BudgetModal
      :open="budgetModalOpen"
      :budget="editingBudget"
      :existing-budgets="budgets"
      @close="budgetModalOpen = false"
      @saved="load"
    />
    <CategoryModal
      :open="categoryModalOpen"
      :kind="categoryModalKind"
      :is-fixed="categoryModalIsFixed"
      :category="editingCategory"
      @close="categoryModalOpen = false"
      @saved="load"
    />
  </div>
</template>
