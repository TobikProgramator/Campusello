export type TransactionKind = 'income' | 'expense'
export type PaymentMethod = 'Karta' | 'Hotovost' | 'Revolut'

export interface Category {
  id: number
  name: string
  kind: TransactionKind
  color: string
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
  date: string
  category_id: number
  category: Category
}

export interface TransactionDraft {
  amount: number
  kind: TransactionKind
  note: string
  payment_method: PaymentMethod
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
}

export interface RecurringBillDraft {
  name: string
  amount: number
  due_day: number
  active: boolean
  last_paid: string | null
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
