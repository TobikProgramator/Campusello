from __future__ import annotations

import re
from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


Kind = Literal["income", "expense"]
PaymentMethod = Literal["Karta", "Hotovost", "Revolut"]


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    kind: Kind
    color: str
    is_fixed: bool = False
    user_id: Optional[int] = None


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    kind: Kind
    color: str = Field(default="zinc", max_length=20)
    is_fixed: bool = False


class CategoryUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    color: Optional[str] = Field(default=None, max_length=20)
    is_fixed: Optional[bool] = None


class TransactionCreate(BaseModel):
    amount: int = Field(gt=0, le=10_000_000)
    kind: Kind
    note: str = Field(default="", max_length=160)
    payment_method: str = Field(default="Karta", max_length=50)
    # Preferred over payment_method when given: names the wallet by its stable id.
    wallet_id: Optional[int] = None
    date: date
    category_id: int


class TransactionWalletLink(BaseModel):
    wallet_id: int


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: int
    kind: Kind
    note: str
    payment_method: str
    wallet_id: Optional[int] = None
    date: date
    category_id: int
    category: CategoryOut


class TransactionUpdate(TransactionCreate):
    pass


class BudgetOut(BaseModel):
    category_id: int
    category: str
    monthly_limit: int
    spent: int
    spent_today: int = 0
    daily_limit: int = 0


class BudgetCreate(BaseModel):
    category_id: int
    monthly_limit: int = Field(ge=0, le=10_000_000)


class BudgetUpdate(BaseModel):
    monthly_limit: int = Field(ge=0, le=10_000_000)


class RecurringBillOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    amount: int
    due_day: int
    active: bool
    last_paid: Optional[date]
    kind: Kind = "expense"
    category_id: Optional[int] = None
    category: Optional[CategoryOut] = None
    payment_method: str = "Hlavní účet"


class RecurringBillUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    amount: int = Field(gt=0, le=10_000_000)
    due_day: int = Field(ge=1, le=31)
    active: bool
    last_paid: Optional[date] = None
    kind: Kind = "expense"
    category_id: Optional[int] = None
    payment_method: str = Field(default="Hlavní účet", max_length=50)


class RecurringBillCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    amount: int = Field(gt=0, le=10_000_000)
    due_day: int = Field(ge=1, le=31)
    active: bool = True
    kind: Kind = "expense"
    category_id: Optional[int] = None
    payment_method: str = Field(default="Hlavní účet", max_length=50)


class RecurringBillPaymentUpdate(BaseModel):
    active: bool
    last_paid: Optional[date] = None


class StudentProfileUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=254)
    university: str = Field(default="", max_length=160)
    study_program: str = Field(default="", max_length=160)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Jméno nesmí být prázdné.")
        return value

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Zadej platnou e-mailovou adresu.")
        return value


class StudentProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    email: Optional[str]
    university: str
    study_program: str
    avatar_url: Optional[str]


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    university: str = Field(default="", max_length=160)
    study_program: str = Field(default="", max_length=160)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Jméno nesmí být prázdné.")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Zadej platnou e-mailovou adresu.")
        return value


class LoginRequest(BaseModel):
    email: str
    password: str


class GoogleAuthRequest(BaseModel):
    credential: str = Field(min_length=1)


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: StudentProfileOut


class DailyBudgetOut(BaseModel):
    balance: int
    card_balance: int
    cash_balance: int
    unpaid_fixed_expenses: int
    expected_income: int = 0
    remaining_days: int
    daily_limit: int


class WalletBalanceUpdate(BaseModel):
    card_balance: int = Field(ge=-100_000_000, le=100_000_000)
    cash_balance: int = Field(ge=-100_000_000, le=100_000_000)
    expected_income: Optional[int] = Field(default=None, ge=0, le=100_000_000)


class SavingsGoalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    target_amount: int
    current_amount: int
    color: str


class SavingsGoalCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    target_amount: int = Field(gt=0, le=100_000_000)
    current_amount: int = Field(default=0, ge=0, le=100_000_000)
    color: str = Field(default="blue", max_length=20)


class SavingsGoalUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    target_amount: int = Field(gt=0, le=100_000_000)
    current_amount: int = Field(ge=0, le=100_000_000)
    color: str = Field(default="blue", max_length=20)


class CategoryStat(BaseModel):
    category: str
    amount: int
    color: str


class WalletOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    balance: int
    color: str = "blue"
    icon: str = "wallet"
    is_default: bool = False
    user_id: int


class WalletCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    balance: int = Field(default=0, ge=-100_000_000, le=100_000_000)
    color: str = Field(default="blue", max_length=20)
    icon: str = Field(default="wallet", max_length=30)
    is_default: bool = False


class WalletUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    balance: int = Field(ge=-100_000_000, le=100_000_000)
    color: str = Field(default="blue", max_length=20)
    icon: str = Field(default="wallet", max_length=30)
    is_default: bool = False


class SummaryOut(BaseModel):
    balance: int
    card_balance: int
    cash_balance: int
    monthly_income: int
    monthly_expenses: int
    recent_transactions: list[TransactionOut]
    wallets: list[WalletOut] = []


class DailyStat(BaseModel):
    date: str
    label: str
    income: int
    expense: int
    balance: int


class CategoryShare(BaseModel):
    category: str
    amount: int
    color: str
    percentage: float
    count: int


class WalletReportItem(BaseModel):
    id: int
    name: str
    color: str
    current_balance: int
    movement: int


class PaymentMethodShare(BaseModel):
    name: str
    amount: int
    percentage: float


class WeekdayStat(BaseModel):
    day: str
    amount: int


class TopExpenseItem(BaseModel):
    id: int
    amount: int
    note: str
    category: str
    color: str
    date: str
    payment_method: str


class WeeklyReportItem(BaseModel):
    week: str
    amount: int


class ReportOut(BaseModel):
    period: str
    period_label: str
    start_date: str
    end_date: str
    income: int
    expense: int
    balance: int
    prev_income: Optional[int] = None
    prev_expense: Optional[int] = None
    prev_balance: Optional[int] = None
    daily_avg: int
    tx_count: int
    savings_rate: int
    current_total_balance: int
    closing_balance: int
    min_cashflow: int
    max_cashflow: int
    daily_series: list[DailyStat] = []
    cashflow_series: list[DailyStat] = []
    expense_categories: list[CategoryShare] = []
    income_sources: list[CategoryShare] = []
    wallets: list[WalletReportItem] = []
    payment_methods: list[PaymentMethodShare] = []
    weekday_averages: list[WeekdayStat] = []
    top_expenses: list[TopExpenseItem] = []
    weekly_expenses: list[WeeklyReportItem] = []


class ExchangeRateOut(BaseModel):
    rate: float
    currency: str = "EUR"
    source: str = "ČNB"
    valid_for: Optional[str] = None
    fetched_at: str


QUIET_TIME_PATTERN = r"^([01]\d|2[0-3]):[0-5]\d$"


class PushSubscriptionKeys(BaseModel):
    p256dh: str
    auth: str


class PushSubscribeRequest(BaseModel):
    endpoint: str
    keys: PushSubscriptionKeys
    device_id: Optional[str] = Field(default=None, max_length=64)
    notify_daily_limit: bool = True
    notify_recurring_bills: bool = True
    quiet_start: Optional[str] = Field(default=None, pattern=QUIET_TIME_PATTERN)
    quiet_end: Optional[str] = Field(default=None, pattern=QUIET_TIME_PATTERN)
    timezone: Optional[str] = Field(default=None, max_length=64)


class PushSettingsOut(BaseModel):
    subscribed: bool
    notify_daily_limit: bool = True
    notify_recurring_bills: bool = True
    quiet_start: Optional[str] = None
    quiet_end: Optional[str] = None


class PushSettingsUpdate(BaseModel):
    notify_daily_limit: Optional[bool] = None
    notify_recurring_bills: Optional[bool] = None
    # Send both quiet times as null to turn quiet hours off.
    quiet_start: Optional[str] = Field(default=None, pattern=QUIET_TIME_PATTERN)
    quiet_end: Optional[str] = Field(default=None, pattern=QUIET_TIME_PATTERN)
    timezone: Optional[str] = Field(default=None, max_length=64)


class VapidPublicKeyOut(BaseModel):
    public_key: str


class PushTestResponse(BaseModel):
    status: str
    count: int
    detail: Optional[str] = None

