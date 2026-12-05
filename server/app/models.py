from __future__ import annotations

from datetime import date
from typing import Optional

from sqlalchemy import Boolean, Date, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), index=True)
    kind: Mapped[str] = mapped_column(String(10), index=True)
    color: Mapped[str] = mapped_column(String(20), default="zinc")
    is_fixed: Mapped[bool] = mapped_column(Boolean, default=False)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    transactions: Mapped[list["Transaction"]] = relationship(back_populates="category")
    budget_limits: Mapped[list["BudgetLimit"]] = relationship(back_populates="category")


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    amount: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(10), index=True)
    note: Mapped[str] = mapped_column(String(160), default="")
    payment_method: Mapped[str] = mapped_column(String(20), default="Karta")
    date: Mapped[date] = mapped_column(Date, index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"))
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), index=True)
    recurring_bill_id: Mapped[Optional[int]] = mapped_column(ForeignKey("recurring_bills.id", ondelete="SET NULL"), nullable=True)
    # The wallet whose balance this transaction moved. NULL only for legacy rows that could not be
    # mapped unambiguously; those wait for the user to assign a wallet. payment_method keeps the label.
    wallet_id: Mapped[Optional[int]] = mapped_column(ForeignKey("wallets.id", ondelete="RESTRICT"), nullable=True, index=True)
    category: Mapped[Category] = relationship(back_populates="transactions")


class BudgetLimit(Base):
    __tablename__ = "student_budget_limits"
    __table_args__ = (UniqueConstraint("user_id", "category_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    monthly_limit: Mapped[int] = mapped_column(Integer)
    category: Mapped[Category] = relationship(back_populates="budget_limits")


class RecurringBill(Base):
    __tablename__ = "recurring_bills"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    amount: Mapped[int] = mapped_column(Integer)
    due_day: Mapped[int] = mapped_column(Integer)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_paid: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    last_notified_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(10), default="expense")
    category_id: Mapped[Optional[int]] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), nullable=True)
    payment_method: Mapped[str] = mapped_column(String(30), default="Hlavní účet")
    category: Mapped[Optional[Category]] = relationship()


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    google_id: Mapped[Optional[str]] = mapped_column(String(255), unique=True, index=True, nullable=True)
    wallet_balance: Mapped[int] = mapped_column(Integer, default=0)
    card_balance: Mapped[int] = mapped_column(Integer, default=0)
    cash_balance: Mapped[int] = mapped_column(Integer, default=0)
    name: Mapped[str] = mapped_column(String(100), default="Student")
    university: Mapped[str] = mapped_column(String(160), default="")
    study_program: Mapped[str] = mapped_column(String(160), default="")
    avatar_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    expected_income: Mapped[int] = mapped_column(Integer, default=0)
    # True once the user has their own copies of the default categories
    categories_seeded: Mapped[bool] = mapped_column(Boolean, default=False)


class SavingsGoal(Base):
    __tablename__ = "savings_goals"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    target_amount: Mapped[int] = mapped_column(Integer)
    current_amount: Mapped[int] = mapped_column(Integer, default=0)
    color: Mapped[str] = mapped_column(String(20), default="blue")
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)


class Wallet(Base):
    __tablename__ = "wallets"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    balance: Mapped[int] = mapped_column(Integer, default=0)
    color: Mapped[str] = mapped_column(String(20), default="blue")
    icon: Mapped[str] = mapped_column(String(30), default="wallet")
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)


class PushSubscription(Base):
    __tablename__ = "push_subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    endpoint: Mapped[str] = mapped_column(String(600), unique=True, index=True)
    # Stable per-install id from the client: one row per device even when the endpoint rotates.
    device_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    p256dh: Mapped[str] = mapped_column(String(200))
    auth: Mapped[str] = mapped_column(String(100))
    notify_daily_limit: Mapped[bool] = mapped_column(Boolean, default=True)
    notify_recurring_bills: Mapped[bool] = mapped_column(Boolean, default=True)
    last_daily_limit_notified: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    last_bill_notified_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    # Quiet hours as local "HH:MM" in the device's IANA timezone; both null = off.
    quiet_start: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)
    quiet_end: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)
    timezone: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

