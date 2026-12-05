import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { budgetApi } from '../services/api'
import { clearCache, swr } from '../services/cache'
import type { Category, DailyBudget, Summary, Transaction, TransactionDraft, WalletBalances } from '../types/budget'

export const useTransactionsStore = defineStore('transactions', () => {
  const summary = ref<Summary | null>(null)
  const dailyBudget = ref<DailyBudget | null>(null)
  const transactions = ref<Transaction[]>([])
  const categories = ref<Category[]>([])
  const hasMoreTransactions = ref(false)
  const loading = ref(false)
  const error = ref('')
  const wallets = computed(() => summary.value?.wallets ?? [])
  // The user's wallets plus the built-in labels older transactions carry; for filtering history only
  const paymentMethods = computed(() =>
    Array.from(new Set([...(summary.value?.wallets?.map((w) => w.name) ?? []), 'Hlavní účet', 'Karta', 'Hotovost']))
  )

  async function loadDashboard(stale = false) {
    loading.value = true
    error.value = ''
    try {
      await Promise.all([
        swr('summary', () => budgetApi.summary(), (d) => { summary.value = d }, stale),
        swr('dailyBudget', () => budgetApi.dailyBudget(), (d) => { dailyBudget.value = d }, stale),
        swr('categories', () => budgetApi.categories(), (d) => { categories.value = d }, stale),
      ])
    } catch {
      error.value = 'Data se nepodařilo načíst. Zkontroluj, že běží server.'
    } finally {
      loading.value = false
    }
  }

  async function loadTransactions(
    params: Record<string, string | number | undefined> = {},
    append = false,
    stale = false,
  ) {
    loading.value = true
    error.value = ''
    try {
      const limit = Number(params.limit ?? 50)
      const query = { limit, ...params }
      if (append) {
        const result = await budgetApi.transactions(query)
        transactions.value = [...transactions.value, ...result]
        hasMoreTransactions.value = result.length === limit
      } else {
        await swr(`transactions:${JSON.stringify(query)}`, () => budgetApi.transactions(query), (result) => {
          transactions.value = result
          hasMoreTransactions.value = result.length === limit
        }, stale)
      }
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
    clearCache()
    summary.value = null
    dailyBudget.value = null
    transactions.value = []
    categories.value = []
    hasMoreTransactions.value = false
    error.value = ''
  }

  return {
    summary, dailyBudget, transactions, categories, loading, error, hasMoreTransactions, paymentMethods, wallets,
    loadDashboard, loadTransactions, addTransaction, updateWalletBalance, removeTransaction, clear,
  }
})
