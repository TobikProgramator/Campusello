<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Check, Circle, Pencil, Plus, Trash2, WalletCards } from 'lucide-vue-next'
import { budgetApi } from '../services/api'
import RecurringBillModal from '../components/RecurringBillModal.vue'
import BudgetModal from '../components/BudgetModal.vue'
import { localIsoDate } from '../services/format'
import { usePreferencesStore } from '../stores/preferences'
import type { BudgetLimit, RecurringBill } from '../types/budget'

const preferences = usePreferencesStore()
const budgets = ref<BudgetLimit[]>([])
const bills = ref<RecurringBill[]>([])
const error = ref('')
const editing = ref<number | null>(null)
const newLimit = ref(0)
const billModalOpen = ref(false)
const editingBill = ref<RecurringBill | null>(null)
const budgetModalOpen = ref(false)
const editingBudget = ref<BudgetLimit | null>(null)
const unpaidTotal = computed(() => bills.value.filter((bill) => bill.active && !isPaid(bill)).reduce((total, bill) => total + bill.amount, 0))

function isPaid(bill: RecurringBill) {
  if (!bill.last_paid) return false
  const paid = new Date(`${bill.last_paid}T12:00:00`)
  const now = new Date()
  return paid.getFullYear() === now.getFullYear() && paid.getMonth() === now.getMonth()
}

async function load() {
  try {
    ;[budgets.value, bills.value] = await Promise.all([budgetApi.budgets(), budgetApi.recurringBills()])
  } catch {
    error.value = 'Rozpočty se nepodařilo načíst. Zkontroluj připojení k serveru.'
  }
}

async function saveBudget(budget: BudgetLimit) {
  try {
    await budgetApi.updateBudget(budget.category_id, newLimit.value)
    editing.value = null
    await load()
  } catch {
    error.value = 'Rozpočet se nepodařilo uložit.'
  }
}

function openBudgetModal(budget: BudgetLimit | null = null) {
  editingBudget.value = budget
  budgetModalOpen.value = true
}

async function deleteBudget(budget: BudgetLimit) {
  if (!window.confirm(`Opravdu chceš smazat rozpočet pro kategorii „${budget.category}“?`)) return
  try {
    await budgetApi.deleteBudget(budget.category_id)
    await load()
  } catch {
    error.value = 'Rozpočet se nepodařilo smazat.'
  }
}

async function toggleBill(bill: RecurringBill) {
  const paid = !isPaid(bill)
  try {
    await budgetApi.updateRecurringBill(bill.id, bill.active, paid ? localIsoDate() : null)
    await load()
  } catch {
    error.value = 'Stav výdaje se nepodařilo změnit.'
  }
}

function openBillModal(bill: RecurringBill | null = null) {
  editingBill.value = bill
  billModalOpen.value = true
}

async function deleteBill(bill: RecurringBill) {
  if (!window.confirm(`Opravdu chceš smazat platbu „${bill.name}“?`)) return
  try {
    await budgetApi.deleteRecurringBill(bill.id)
    await load()
  } catch {
    error.value = 'Platbu se nepodařilo smazat.'
  }
}

onMounted(() => { void load() })
</script>

<template>
  <div class="space-y-6">
    <div><p class="text-sm text-zinc-500">Nastav si limity a hlídej pravidelné platby.</p></div>
    <p v-if="error" role="alert" class="rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700 dark:bg-rose-950/50 dark:text-rose-300">{{ error }}</p>
    <div class="grid gap-5 xl:grid-cols-[1.15fr_.85fr]">
      <section class="rounded-2xl border border-zinc-200 bg-white shadow-soft dark:border-zinc-800 dark:bg-zinc-900">
        <div class="flex items-center justify-between border-b border-zinc-100 px-5 py-4 dark:border-zinc-800">
          <div><h2 class="text-sm font-semibold">Měsíční rozpočty</h2><p class="mt-1 text-xs text-zinc-400">Kolik můžeš utratit v jednotlivých kategoriích.</p></div>
          <button class="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-2.5 py-2 text-[11px] font-semibold text-white shadow-sm shadow-blue-500/20 transition hover:bg-blue-700 active:scale-95 dark:bg-blue-600 dark:hover:bg-blue-500" @click="openBudgetModal()"><Plus :size="14" /> Přidat</button>
        </div>
        <div v-if="budgets.length" class="divide-y divide-zinc-100 dark:divide-zinc-800">
          <div v-for="budget in budgets" :key="budget.category_id" class="px-5 py-5">
            <div class="mb-3 flex items-center justify-between gap-3">
              <div><p class="text-[13px] font-medium">{{ budget.category }}</p><p class="mt-1 text-[11px] text-zinc-400">{{ preferences.displayMoney(budget.spent) }} utraceno</p></div>
              <div v-if="editing === budget.category_id" class="flex items-center gap-1">
                <input v-model.number="newLimit" type="number" min="0" class="w-28 rounded-lg border border-zinc-200 px-2 py-1.5 text-xs dark:border-zinc-700 dark:bg-zinc-950" />
                <button class="rounded-lg p-2 text-emerald-600" aria-label="Uložit limit" @click="saveBudget(budget)"><Check :size="16" /></button>
              </div>
              <div v-else class="flex items-center gap-2">
                <button class="flex items-center gap-1.5 text-xs font-medium text-zinc-500 hover:text-zinc-900 dark:hover:text-white" @click="editing = budget.category_id; newLimit = budget.monthly_limit">
                  <span>{{ preferences.displayMoney(budget.monthly_limit) }}</span>
                  <Pencil :size="13" />
                </button>
                <button :aria-label="`Smazat rozpočet ${budget.category}`" class="rounded-lg p-1.5 text-zinc-400 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/50" @click="deleteBudget(budget)">
                  <Trash2 :size="14" />
                </button>
              </div>
            </div>
            <div class="h-2 overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800"><div class="h-full rounded-full transition-all" :class="budget.spent > budget.monthly_limit ? 'bg-rose-500' : budget.spent / Math.max(budget.monthly_limit, 1) > .8 ? 'bg-amber-500' : 'bg-blue-600 dark:bg-blue-500'" :style="{ width: `${Math.min(100, budget.spent / Math.max(budget.monthly_limit, 1) * 100)}%` }"></div></div>
            <p class="mt-2 text-right text-[10px] text-zinc-400">{{ Math.round(budget.spent / Math.max(budget.monthly_limit, 1) * 100) }} % limitu</p>
          </div>
        </div>
        <div v-else class="p-6 text-sm text-zinc-400">Zatím nemáš nastavené žádné limity.</div>
      </section>

      <section class="rounded-2xl border border-zinc-200 bg-white shadow-soft dark:border-zinc-800 dark:bg-zinc-900">
        <div class="flex items-center justify-between border-b border-zinc-100 px-5 py-4 dark:border-zinc-800"><div class="flex items-center gap-3"><span class="grid size-9 place-items-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950/40 dark:text-blue-400"><WalletCards :size="17" /></span><div><h2 class="text-sm font-semibold">Fixní výdaje</h2><p class="mt-1 text-xs text-zinc-400">Spravuj pravidelné platby a jejich úhrady.</p></div></div><button class="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-2.5 py-2 text-[11px] font-semibold text-white shadow-sm shadow-blue-500/20 transition hover:bg-blue-700 active:scale-95 dark:bg-blue-600 dark:hover:bg-blue-500" @click="openBillModal()"><Plus :size="14" /> Přidat</button></div>
        <div class="divide-y divide-zinc-100 dark:divide-zinc-800">
          <div v-for="bill in bills" :key="bill.id" class="flex items-center gap-3 px-5 py-4 transition hover:bg-zinc-50/70 dark:hover:bg-zinc-800/40">
            <button :aria-label="isPaid(bill) ? `Označit ${bill.name} jako nezaplacené` : `Označit ${bill.name} jako zaplacené`" class="shrink-0 text-zinc-300" :class="isPaid(bill) ? 'text-emerald-600 dark:text-emerald-400' : ''" @click="toggleBill(bill)"><Check v-if="isPaid(bill)" :size="19" /><Circle v-else :size="19" /></button>
            <span class="min-w-0 flex-1"><span class="block text-[13px] font-medium" :class="isPaid(bill) ? 'text-zinc-400 line-through' : ''">{{ bill.name }}</span><span class="mt-1 block text-[11px] text-zinc-400">Splatnost {{ bill.due_day }}. den v měsíci</span></span>
            <span class="text-right"><span class="block text-[13px] font-semibold">{{ preferences.displayMoney(bill.amount) }}</span><span class="mt-1 block text-[10px]" :class="isPaid(bill) ? 'text-emerald-600' : 'text-amber-600'">{{ isPaid(bill) ? 'Zaplaceno' : 'Čeká na platbu' }}</span></span>
            <div class="flex shrink-0"><button :aria-label="`Upravit ${bill.name}`" class="rounded-lg p-2 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-900 dark:hover:bg-zinc-700 dark:hover:text-white" @click="openBillModal(bill)"><Pencil :size="15" /></button><button :aria-label="`Smazat ${bill.name}`" class="rounded-lg p-2 text-zinc-400 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/50" @click="deleteBill(bill)"><Trash2 :size="15" /></button></div>
          </div>
        </div>
        <div v-if="!bills.length" class="px-5 py-8 text-center text-xs text-zinc-400">Zatím tu nemáš žádné pravidelné platby.</div>
        <div class="flex justify-between border-t border-zinc-100 px-5 py-4 text-xs dark:border-zinc-800"><span class="text-zinc-500">Nezaplacené fixní výdaje</span><span class="font-semibold">{{ preferences.displayMoney(unpaidTotal) }}</span></div>
      </section>
    </div>
    <RecurringBillModal :open="billModalOpen" :bill="editingBill" @close="billModalOpen = false" @saved="load" />
    <BudgetModal :open="budgetModalOpen" :budget="editingBudget" :existing-budgets="budgets" @close="budgetModalOpen = false" @saved="load" />
  </div>
</template>
