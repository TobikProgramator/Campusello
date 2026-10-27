import axios from 'axios'
import { getDeviceId } from './device'
import { pushNoticesFromHeader } from './notices'
import type {
  BudgetLimit,
  AuthResponse,
  Category,
  CategoryDraft,
  CategoryStat,
  DailyBudget,
  RecurringBill,
  Summary,
  StudentProfile,
  StudentProfileDraft,
  Transaction,
  TransactionDraft,
  WeeklyStat,
  RecurringBillDraft,
  RegisterDraft,
  SavingsGoal,
  SavingsGoalDraft,
  Wallet,
  WalletDraft,
  WalletBalances,
  ReportData,
  StatsPeriod,
  ExchangeRateResponse,
  PushSettings,
  PushTestResult,
} from '../types/budget'

function resolveApiBaseUrl(): string {
  const envUrl = (import.meta.env.VITE_API_URL || '').trim()
  if (envUrl) {
    return envUrl.endsWith('/') ? envUrl.slice(0, -1) : envUrl
  }

  const host = (import.meta.env.VITE_API_HOST || '').trim()
  if (host) {
    if (host.startsWith('http://') || host.startsWith('https://')) {
      return host.endsWith('/api') ? host : `${host.replace(/\/+$/, '')}/api`
    }
    // Render's internal host (e.g. "campusello-api") lacks the .onrender.com domain for public browser requests
    const fqdn = host.includes('.') ? host : `${host}.onrender.com`
    return `https://${fqdn}/api`
  }

  if (typeof window !== 'undefined' && window.location.hostname.endsWith('.onrender.com')) {
    return 'https://campusello-api.onrender.com/api'
  }

  if (typeof window !== 'undefined') {
    return `${window.location.protocol}//${window.location.hostname}:8000/api`
  }

  return 'http://localhost:8000/api'
}

const api = axios.create({
  baseURL: resolveApiBaseUrl(),
  headers: { 'Content-Type': 'application/json' },
})

api.interceptors.request.use((config) => {
  const deviceId = getDeviceId()
  if (deviceId) config.headers.set('X-Device-Id', deviceId)
  return config
})

api.interceptors.response.use((response) => {
  pushNoticesFromHeader(response.headers['x-notices'])
  return response
})

export const budgetApi = {
  async loginWithGoogle(credential: string) {
    return (await api.post<AuthResponse>('/auth/google', { credential })).data
  },
  async login(email: string, password: string) {
    return (await api.post<AuthResponse>('/auth/login', { email, password })).data
  },
  async register(payload: RegisterDraft) {
    return (await api.post<AuthResponse>('/auth/register', payload)).data
  },
  async currentUser() {
    return (await api.get<StudentProfile>('/auth/me')).data
  },
  setAuthToken(token: string | null) {
    if (token) api.defaults.headers.common.Authorization = `Bearer ${token}`
    else delete api.defaults.headers.common.Authorization
  },
  async summary() {
    return (await api.get<Summary>('/summary')).data
  },
  async dailyBudget() {
    return (await api.get<DailyBudget>('/daily-budget')).data
  },
  async wallets() {
    return (await api.get<Wallet[]>('/wallets')).data
  },
  async createWallet(payload: WalletDraft) {
    return (await api.post<Wallet>('/wallets', payload)).data
  },
  async updateWallet(id: number, payload: WalletDraft) {
    return (await api.put<Wallet>(`/wallets/${id}`, payload)).data
  },
  async deleteWallet(id: number) {
    await api.delete(`/wallets/${id}`)
  },
  async updateWalletBalance(balances: WalletBalances) {
    return (await api.put<DailyBudget>('/wallet', balances)).data
  },
  async transactions(params: Record<string, string | number | undefined> = {}) {
    return (await api.get<Transaction[]>('/transactions', { params })).data
  },
  async createTransaction(payload: TransactionDraft) {
    return (await api.post<Transaction>('/transactions', payload)).data
  },
  async updateTransaction(id: number, payload: TransactionDraft) {
    return (await api.put<Transaction>(`/transactions/${id}`, payload)).data
  },
  async deleteTransaction(id: number) {
    await api.delete(`/transactions/${id}`)
  },
  async categories() {
    return (await api.get<Category[]>('/categories')).data
  },
  async createCategory(payload: CategoryDraft) {
    return (await api.post<Category>('/categories', payload)).data
  },
  async updateCategory(id: number, payload: Partial<CategoryDraft>) {
    return (await api.put<Category>(`/categories/${id}`, payload)).data
  },
  async deleteCategory(id: number) {
    await api.delete(`/categories/${id}`)
  },
  async budgets() {
    return (await api.get<BudgetLimit[]>('/budgets')).data
  },
  async createBudget(categoryId: number, monthly_limit: number) {
    return (await api.post<BudgetLimit>('/budgets', { category_id: categoryId, monthly_limit })).data
  },
  async updateBudget(categoryId: number, monthly_limit: number) {
    return (await api.put<BudgetLimit>(`/budgets/${categoryId}`, { monthly_limit })).data
  },
  async deleteBudget(categoryId: number) {
    await api.delete(`/budgets/${categoryId}`)
  },
  async savingsGoals() {
    return (await api.get<SavingsGoal[]>('/savings-goals')).data
  },
  async createSavingsGoal(payload: SavingsGoalDraft) {
    return (await api.post<SavingsGoal>('/savings-goals', payload)).data
  },
  async updateSavingsGoal(id: number, payload: SavingsGoalDraft) {
    return (await api.put<SavingsGoal>(`/savings-goals/${id}`, payload)).data
  },
  async deleteSavingsGoal(id: number) {
    await api.delete(`/savings-goals/${id}`)
  },
  async recurringBills() {
    return (await api.get<RecurringBill[]>('/recurring-bills')).data
  },
  async updateRecurringBill(id: number, active: boolean, last_paid: string | null) {
    return (await api.patch<RecurringBill>(`/recurring-bills/${id}`, { active, last_paid })).data
  },
  async createRecurringBill(payload: Omit<RecurringBillDraft, 'last_paid'>) {
    return (await api.post<RecurringBill>('/recurring-bills', payload)).data
  },
  async replaceRecurringBill(id: number, payload: RecurringBillDraft) {
    return (await api.put<RecurringBill>(`/recurring-bills/${id}`, payload)).data
  },
  async deleteRecurringBill(id: number) {
    await api.delete(`/recurring-bills/${id}`)
  },
  async profile() {
    return (await api.get<StudentProfile>('/profile')).data
  },
  async updateProfile(payload: StudentProfileDraft) {
    return (await api.put<StudentProfile>('/profile', payload)).data
  },
  async deleteAccount() {
    await api.delete('/profile')
  },
  async uploadAvatar(file: File) {
    const form = new FormData()
    form.append('file', file)
    return (await api.post<StudentProfile>('/profile/avatar', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })).data
  },
  async deleteAvatar() {
    return (await api.delete<StudentProfile>('/profile/avatar')).data
  },
  mediaUrl(path: string | null) {
    if (!path) return ''
    if (path.startsWith('http://') || path.startsWith('https://')) return path
    const base = api.defaults.baseURL ?? ''
    return `${base.replace(/\/api\/?$/, '')}${path}`
  },
  async report(period: StatsPeriod = 'month', refDate?: string) {
    const params = refDate ? { period, ref_date: refDate } : { period }
    return (await api.get<ReportData>('/stats/report', { params })).data
  },
  async categoryStats() {
    return (await api.get<CategoryStat[]>('/stats/categories')).data
  },
  async weeklyStats() {
    return (await api.get<WeeklyStat[]>('/stats/weekly')).data
  },
  exportUrl(format: 'csv' | 'json') {
    return `${api.defaults.baseURL}/export/${format}`
  },
  async downloadExport(format: 'csv' | 'json') {
    const response = await api.get<Blob>(`/export/${format}`, { responseType: 'blob' })
    const url = URL.createObjectURL(response.data)
    const link = document.createElement('a')
    link.href = url
    link.download = `rozpocet.${format}`
    link.click()
    URL.revokeObjectURL(url)
  },
  async getExchangeRate(currency = 'EUR', force = false) {
    return (await api.get<ExchangeRateResponse>(`/exchange-rates/${currency.toLowerCase()}`, {
      params: force ? { force: true } : undefined,
    })).data
  },
  async getVapidPublicKey() {
    return (await api.get<{ public_key: string }>('/notifications/vapid-public-key')).data.public_key
  },
  async getNotificationSettings() {
    return (await api.get<PushSettings>('/notifications/settings')).data
  },
  async updateNotificationSettings(payload: Partial<PushSettings> & { timezone?: string }) {
    return (await api.put<PushSettings>('/notifications/settings', payload)).data
  },
  async subscribePush(payload: {
    endpoint: string
    keys: { p256dh: string; auth: string }
    device_id?: string
    notify_daily_limit?: boolean
    notify_recurring_bills?: boolean
    quiet_start?: string | null
    quiet_end?: string | null
    timezone?: string
  }) {
    return (await api.post<PushSettings>('/notifications/subscribe', payload)).data
  },
  async unsubscribePush(endpoint: string) {
    return (await api.post('/notifications/unsubscribe', { endpoint })).data
  },
  async testPushNotification(type: 'general' | 'limit' | 'bill' = 'general') {
    return (await api.post<PushTestResult>(`/notifications/test?type=${type}`)).data
  },
  async checkRecurringBillsPush() {
    return (await api.post<{ notified: string[]; count: number }>('/notifications/check-recurring')).data
  },
}
