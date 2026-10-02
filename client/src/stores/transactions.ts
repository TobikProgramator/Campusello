import { defineStore } from 'pinia'
import { ref } from 'vue'
import { budgetApi } from '../services/api'
import type { Category, DailyBudget, Summary, Transaction, TransactionDraft, WalletBalances } from '../types/budget'

export const useTransactionsStore = defineStore('transactions', () => {
  const summary = ref<Summary | null>(null)
  const dailyBudget = ref<DailyBudget | null>(null)
  const transactions = ref<Transaction[]>([])
  const categories = ref<Category[]>([])
  const hasMoreTransactions = ref(false)
  const loading = ref(false)
  const error = ref('')

  async function loadDashboard() {
    loading.value = true
    error.value = ''
    try {
      const [nextSummary, nextDailyBudget, nextCategories] = await Promise.all([
        budgetApi.summary(),
        budgetApi.dailyBudget(),
        budgetApi.categories(),
      ])
      summary.value = nextSummary
      dailyBudget.value = nextDailyBudget
      categories.value = nextCategories
    } catch {
      error.value = 'Data se nepodařilo načíst. Zkontroluj, že běží server.'
    } finally {
      loading.value = false
    }
  }

  async function loadTransactions(
    params: Record<string, string | number | undefined> = {},
    append = false,
  ) {
    loading.value = true
    error.value = ''
    try {
      const limit = Number(params.limit ?? 50)
      const result = await budgetApi.transactions({ limit, ...params })
      transactions.value = append ? [...transactions.value, ...result] : result
      hasMoreTransactions.value = result.length === limit
    } catch {
      error.value = 'Transakce se nepodařilo načíst.'
    } finally {
      loading.value = false
    }
  }

  async function addTransaction(draft: TransactionDraft) {
    const transaction = await budgetApi.createTransaction(draft)
    await Promise.all([loadDashboard(), loadTransactions()])
    return transaction
  }

  async function updateWalletBalance(balances: WalletBalances) {
    const nextDailyBudget = await budgetApi.updateWalletBalance(balances)
    dailyBudget.value = nextDailyBudget
    if (summary.value) {
      summary.value.balance = nextDailyBudget.balance
      summary.value.card_balance = nextDailyBudget.card_balance
      summary.value.cash_balance = nextDailyBudget.cash_balance
    }
  }

  async function removeTransaction(id: number) {
    await budgetApi.deleteTransaction(id)
    await Promise.all([loadDashboard(), loadTransactions()])
  }

  function clear() {
    summary.value = null
    dailyBudget.value = null
    transactions.value = []
    categories.value = []
    hasMoreTransactions.value = false
    error.value = ''
  }

  return {
    summary, dailyBudget, transactions, categories, loading, error, hasMoreTransactions,
    loadDashboard, loadTransactions, addTransaction, updateWalletBalance, removeTransaction, clear,
  }
})
