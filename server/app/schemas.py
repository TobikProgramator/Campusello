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


class TransactionCreate(BaseModel):
    amount: int = Field(gt=0, le=10_000_000)
    kind: Kind
    note: str = Field(default="", max_length=160)
    payment_method: PaymentMethod = "Karta"
    date: date
    category_id: int


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: int
    kind: Kind
    note: str
    payment_method: str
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


class RecurringBillUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    amount: int = Field(gt=0, le=10_000_000)
    due_day: int = Field(ge=1, le=31)
    active: bool
    last_paid: Optional[date] = None


class RecurringBillCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    amount: int = Field(gt=0, le=10_000_000)
    due_day: int = Field(ge=1, le=31)
    active: bool = True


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


class SummaryOut(BaseModel):
    balance: int
    card_balance: int
    cash_balance: int
    monthly_income: int
    monthly_expenses: int
    recent_transactions: list[TransactionOut]
