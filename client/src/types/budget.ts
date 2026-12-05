export type TransactionKind = 'income' | 'expense'
export type PaymentMethod = 'Karta' | 'Hotovost' | 'Revolut' | string

export interface Category {
  id: number
  name: string
  kind: TransactionKind
  color: string
  is_fixed?: boolean
  user_id?: number | null
}

export interface CategoryDraft {
  name: string
  kind: TransactionKind
  color?: string
  is_fixed?: boolean
}

export interface Wallet {
  id: number
  name: string
  balance: number
  color: string
  icon: string
  is_default: boolean
  user_id: number
}

export interface WalletDraft {
  name: string
  balance: number
  color?: string
  icon?: string
  is_default?: boolean
}

export interface WalletBalances {
  card_balance: number
  cash_balance: number
  expected_income?: number
}

export interface Transaction {
  id: number
  amount: number
  kind: TransactionKind
  note: string
  payment_method: PaymentMethod
  /** null: a legacy row not yet assigned to a wallet */
  wallet_id?: number | null
  date: string
  category_id: number
  category: Category
}

export interface TransactionDraft {
  amount: number
  kind: TransactionKind
  note: string
  payment_method: PaymentMethod
  wallet_id?: number
  date: string
  category_id: number
}

export interface Summary {
  balance: number
  card_balance: number
  cash_balance: number
  monthly_income: number
  monthly_expenses: number
  recent_transactions: Transaction[]
  wallets: Wallet[]
}

export interface DailyBudget {
  balance: number
  card_balance: number
  cash_balance: number
  unpaid_fixed_expenses: number
  expected_income: number
  remaining_days: number
  daily_limit: number
}

export interface BudgetLimit {
  category_id: number
  category: string
  monthly_limit: number
  spent: number
  spent_today: number
  daily_limit: number
}

export interface SavingsGoal {
  id: number
  name: string
  target_amount: number
  current_amount: number
  color: string
}

export interface SavingsGoalDraft {
  name: string
  target_amount: number
  current_amount: number
  color?: string
}

export interface RecurringBill {
  id: number
  name: string
  amount: number
  due_day: number
  active: boolean
  last_paid: string | null
  kind?: TransactionKind
  category_id?: number | null
  category?: Category | null
  payment_method?: string
}

export interface RecurringBillDraft {
  name: string
  amount: number
  due_day: number
  active: boolean
  last_paid: string | null
  kind?: TransactionKind
  category_id?: number | null
  payment_method?: string
}

export interface StudentProfile {
  name: string
  email: string | null
  university: string
  study_program: string
  avatar_url: string | null
}

export interface StudentProfileDraft {
  name: string
  email: string
  university: string
  study_program: string
}

export interface AuthResponse {
  access_token: string
  token_type: string
  user: StudentProfile
}

export interface RegisterDraft {
  name: string
  email: string
  password: string
  university: string
  study_program: string
}

export interface CategoryStat {
  category: string
  amount: number
  color: string
}

export interface WeeklyStat {
  week: string
  amount: number
}

export type StatsPeriod = 'day' | 'week' | 'month' | 'year' | 'all'

export interface DailyStat {
  date: string
  label: string
  income: number
  expense: number
  balance: number
}

export interface CategoryShare {
  category: string
  amount: number
  color: string
  percentage: number
  count: number
}

export interface WalletReportItem {
  id: number
  name: string
  color: string
  current_balance: number
  movement: number
}

export interface PaymentMethodShare {
  name: string
  amount: number
  percentage: number
}

export interface WeekdayStat {
  day: string
  amount: number
}

export interface TopExpenseItem {
  id: number
  amount: number
  note: string
  category: string
  color: string
  date: string
  payment_method: string
}

export interface WeeklyReportItem {
  week: string
  amount: number
}

export interface ReportData {
  period: StatsPeriod
  period_label: string
  start_date: string
  end_date: string
  income: number
  expense: number
  balance: number
  prev_income?: number | null
  prev_expense?: number | null
  prev_balance?: number | null
  daily_avg: number
  tx_count: number
  savings_rate: number
  current_total_balance: number
  closing_balance: number
  min_cashflow: number
  max_cashflow: number
  daily_series: DailyStat[]
  cashflow_series: DailyStat[]
  expense_categories: CategoryShare[]
  income_sources: CategoryShare[]
  wallets: WalletReportItem[]
  payment_methods: PaymentMethodShare[]
  weekday_averages: WeekdayStat[]
  top_expenses: TopExpenseItem[]
  weekly_expenses: WeeklyReportItem[]
}

export interface ExchangeRateResponse {
  rate: number
  currency: string
  source: string
  valid_for?: string | null
  fetched_at: string
}

export interface PushSettings {
  subscribed: boolean
  notify_daily_limit: boolean
  notify_recurring_bills: boolean
  quiet_start?: string | null
  quiet_end?: string | null
}

export interface PushTestResult {
  status: string
  count: number
  detail?: string
}

