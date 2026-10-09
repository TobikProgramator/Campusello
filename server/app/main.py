from __future__ import annotations

import csv
import io
import json
import math
import os
import warnings
from calendar import monthrange
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from typing import Optional
from uuid import uuid4

from fastapi import Depends, FastAPI, File, HTTPException, Query, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError
from sqlalchemy import case, func, inspect, or_, select, text, update
from sqlalchemy.orm import Session, joinedload

from .auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_google_credential,
    verify_password,
)
from .database import Base, SessionLocal, engine, get_db
from .models import BudgetLimit, Category, RecurringBill, SavingsGoal, Transaction, User
from .schemas import (
    BudgetCreate,
    BudgetOut,
    BudgetUpdate,
    CategoryStat,
    DailyBudgetOut,
    AuthResponse,
    GoogleAuthRequest,
    LoginRequest,
    RegisterRequest,
    RecurringBillOut,
    RecurringBillCreate,
    RecurringBillPaymentUpdate,
    RecurringBillUpdate,
    SavingsGoalCreate,
    SavingsGoalOut,
    SavingsGoalUpdate,
    SummaryOut,
    StudentProfileOut,
    StudentProfileUpdate,
    TransactionCreate,
    TransactionOut,
    TransactionUpdate,
    WalletBalanceUpdate,
)
from .seed import seed_categories, seed_user_defaults

def migrate_legacy_columns() -> None:
    inspector = inspect(engine)
    with engine.begin() as connection:
        for table in ("transactions", "recurring_bills"):
            if not inspector.has_table(table):
                continue
            columns = {column["name"] for column in inspector.get_columns(table)}
            if "user_id" not in columns:
                connection.execute(
                    text(f"ALTER TABLE {table} ADD COLUMN user_id INTEGER REFERENCES users(id)")
                )
        user_columns = {column["name"] for column in inspector.get_columns("users")}
        if "wallet_balance" not in user_columns:
            connection.execute(
                text("ALTER TABLE users ADD COLUMN wallet_balance INTEGER NOT NULL DEFAULT 0")
            )
            connection.execute(
                text(
                    "UPDATE users SET wallet_balance = COALESCE(("
                    "SELECT SUM(CASE WHEN transactions.kind = 'income' "
                    "THEN transactions.amount ELSE -transactions.amount END) "
                    "FROM transactions WHERE transactions.user_id = users.id"
                    "), 0)"
                )
            )
            user_columns.add("wallet_balance")
        if "card_balance" not in user_columns:
            connection.execute(
                text(
                    "ALTER TABLE users ADD COLUMN card_balance INTEGER NOT NULL DEFAULT 0"
                )
            )
        if "cash_balance" not in user_columns:
            connection.execute(
                text(
                    "ALTER TABLE users ADD COLUMN cash_balance INTEGER NOT NULL DEFAULT 0"
                )
            )
        if "card_balance" not in user_columns:
            connection.execute(
                text("UPDATE users SET card_balance = wallet_balance")
            )
        if "google_id" not in user_columns:
            connection.execute(
                text("ALTER TABLE users ADD COLUMN google_id VARCHAR(255)")
            )
            user_columns.add("google_id")
        if "expected_income" not in user_columns:
            connection.execute(
                text("ALTER TABLE users ADD COLUMN expected_income INTEGER NOT NULL DEFAULT 0")
            )
            user_columns.add("expected_income")


User.__table__.create(bind=engine, checkfirst=True)
SavingsGoal.__table__.create(bind=engine, checkfirst=True)
migrate_legacy_columns()
Base.metadata.create_all(bind=engine)
with SessionLocal() as startup_db:
    seed_categories(startup_db)

app = FastAPI(title="CampusLedger API", version="1.0.0")
allowed_origins = [
    origin.strip().rstrip("/")
    for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]
allowed_origins = [
    origin if "://" in origin else f"https://{origin}"
    for origin in allowed_origins
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)
UPLOAD_DIR = Path(
    os.getenv("UPLOAD_DIR", str(Path(__file__).resolve().parents[1] / "uploads"))
)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")
MAX_AVATAR_BYTES = 5 * 1024 * 1024
MAX_AVATAR_PIXELS = 20_000_000


def remove_avatar_file(avatar_url: Optional[str]) -> None:
    if not avatar_url or not avatar_url.startswith("/uploads/avatar-"):
        return
    filename = avatar_url.removeprefix("/uploads/")
    path = UPLOAD_DIR / filename
    if path.parent == UPLOAD_DIR and path.is_file():
        path.unlink()


def load_transaction(db: Session, transaction_id: int, user_id: int) -> Transaction:
    transaction = db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.category))
        .where(Transaction.id == transaction_id, Transaction.user_id == user_id)
    )
    if transaction is None:
        raise HTTPException(status_code=404, detail="Transakce nebyla nalezena.")
    return transaction


@app.get("/api/health")
def health():
    return {"status": "ok"}


def migrate_legacy_data(db: Session, user: User) -> bool:
    if db.scalar(select(func.count(User.id))) != 1:
        return False

    db.execute(update(Transaction).where(Transaction.user_id.is_(None)).values(user_id=user.id))
    legacy_bills = db.scalars(
        select(RecurringBill).where(RecurringBill.user_id.is_(None))
    ).all()
    for bill in legacy_bills:
        bill.user_id = user.id

    database_inspector = inspect(db.connection())
    if database_inspector.has_table("budget_limits"):
        for category_id, monthly_limit in db.execute(
            text("SELECT category_id, monthly_limit FROM budget_limits")
        ):
            if db.scalar(
                select(BudgetLimit.id).where(
                    BudgetLimit.user_id == user.id, BudgetLimit.category_id == category_id
                )
            ) is None:
                db.add(
                    BudgetLimit(
                        user_id=user.id,
                        category_id=category_id,
                        monthly_limit=monthly_limit,
                    )
                )

    if database_inspector.has_table("student_profile"):
        legacy_profile = db.execute(
            text(
                "SELECT name, university, study_program, avatar_url "
                "FROM student_profile WHERE id = 1"
            )
        ).first()
        if legacy_profile:
            user.avatar_url = legacy_profile.avatar_url
    user.wallet_balance = db.scalar(
        select(
            func.coalesce(
                func.sum(
                    case(
                        (Transaction.kind == "income", Transaction.amount),
                        else_=-Transaction.amount,
                    )
                ),
                0,
            )
        ).where(Transaction.user_id == user.id)
    ) or 0
    user.card_balance = user.wallet_balance
    user.cash_balance = 0
    db.flush()
    return bool(legacy_bills)


@app.post("/api/auth/register", response_model=AuthResponse, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.scalar(select(User.id).where(User.email == payload.email)):
        raise HTTPException(status_code=409, detail="Účet s tímto e-mailem už existuje.")
    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        name=payload.name.strip(),
        university=payload.university.strip(),
        study_program=payload.study_program.strip(),
    )
    db.add(user)
    db.flush()
    legacy_bills_migrated = migrate_legacy_data(db, user)
    db.commit()
    seed_user_defaults(db, user.id, include_bills=not legacy_bills_migrated)
    return AuthResponse(access_token=create_access_token(user.id), user=user)


@app.post("/api/auth/google", response_model=AuthResponse)
def google_auth(payload: GoogleAuthRequest, db: Session = Depends(get_db)):
    claims = verify_google_credential(payload.credential)
    google_id = str(claims.get("sub", "")).strip()
    email = str(claims.get("email", "")).strip().lower()
    if not google_id or not email:
        raise HTTPException(status_code=400, detail="Neplatný profil z Google účtu.")

    name = claims.get("name") or claims.get("given_name") or email.split("@")[0]
    picture = claims.get("picture")

    user = db.scalar(select(User).where(User.google_id == google_id))
    if user is None:
        user = db.scalar(select(User).where(User.email == email))
        if user is not None:
            user.google_id = google_id
            if picture and not user.avatar_url:
                user.avatar_url = picture
            db.commit()

    if user is None:
        user = User(
            email=email,
            google_id=google_id,
            password_hash="!oauth_google",
            name=str(name)[:100],
            avatar_url=picture,
            university="",
            study_program="",
        )
        db.add(user)
        db.flush()
        legacy_bills_migrated = migrate_legacy_data(db, user)
        db.commit()
        seed_user_defaults(db, user.id, include_bills=not legacy_bills_migrated)

    return AuthResponse(access_token=create_access_token(user.id), user=user)


@app.post("/api/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(payload.password, user.password_hash or ""):
        raise HTTPException(status_code=401, detail="E-mail nebo heslo není správné.")
    return AuthResponse(access_token=create_access_token(user.id), user=user)


@app.get("/api/auth/me", response_model=StudentProfileOut)
def current_profile(user: User = Depends(get_current_user)):
    return user


@app.get("/api/profile", response_model=StudentProfileOut)
def read_profile(user: User = Depends(get_current_user)):
    return user


@app.put("/api/profile", response_model=StudentProfileOut)
def update_profile(
    payload: StudentProfileUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    name = payload.name.strip()
    email = payload.email.strip().lower()
    if not name:
        raise HTTPException(status_code=422, detail="Jméno nesmí být prázdné.")
    if email and db.scalar(select(User.id).where(User.email == email, User.id != user.id)):
        raise HTTPException(status_code=409, detail="Účet s tímto e-mailem už existuje.")
    user.name = name
    user.email = email
    user.university = payload.university.strip()
    user.study_program = payload.study_program.strip()
    db.commit()
    db.refresh(user)
    return user


@app.post("/api/profile/avatar", response_model=StudentProfileOut)
async def upload_profile_avatar(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    content = await file.read(MAX_AVATAR_BYTES + 1)
    await file.close()
    if len(content) > MAX_AVATAR_BYTES:
        raise HTTPException(status_code=413, detail="Fotografie může mít nejvýše 5 MB.")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(BytesIO(content))
            if image.format not in {"JPEG", "PNG", "WEBP"}:
                raise HTTPException(status_code=415, detail="Použij obrázek JPG, PNG nebo WebP.")
            if image.width * image.height > MAX_AVATAR_PIXELS:
                raise HTTPException(status_code=413, detail="Rozlišení fotografie je příliš velké.")
            image.load()
            image = image.convert("RGB")
            image.thumbnail((512, 512))
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise HTTPException(status_code=415, detail="Soubor není platný obrázek.")

    filename = f"avatar-{uuid4().hex}.jpg"
    image.save(UPLOAD_DIR / filename, format="JPEG", quality=88, optimize=True)
    old_avatar = user.avatar_url
    user.avatar_url = f"/uploads/{filename}"
    db.commit()
    db.refresh(user)
    remove_avatar_file(old_avatar)
    return user


@app.delete("/api/profile/avatar", response_model=StudentProfileOut)
def delete_profile_avatar(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    old_avatar = user.avatar_url
    user.avatar_url = None
    db.commit()
    db.refresh(user)
    remove_avatar_file(old_avatar)
    return user


@app.delete("/api/profile", status_code=204)
def delete_account(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.avatar_url:
        remove_avatar_file(user.avatar_url)
    db.execute(text("DELETE FROM transactions WHERE user_id = :uid"), {"uid": user.id})
    db.execute(text("DELETE FROM recurring_bills WHERE user_id = :uid"), {"uid": user.id})
    db.execute(text("DELETE FROM student_budget_limits WHERE user_id = :uid"), {"uid": user.id})
    db.execute(text("DELETE FROM savings_goals WHERE user_id = :uid"), {"uid": user.id})
    db.delete(user)
    db.commit()
    return Response(status_code=204)


@app.get("/api/categories")
def list_categories(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.scalars(select(Category).order_by(Category.kind, Category.name)).all()


@app.get("/api/transactions", response_model=list[TransactionOut])
def list_transactions(
    search: Optional[str] = None,
    kind: Optional[str] = Query(default=None, pattern="^(income|expense)$"),
    category_id: Optional[int] = None,
    payment_method: Optional[str] = Query(default=None, pattern="^(Karta|Hotovost|Revolut)$"),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = select(Transaction).options(joinedload(Transaction.category)).where(
        Transaction.user_id == user.id
    )
    if search:
        query = query.join(Transaction.category).where(
            or_(Transaction.note.ilike(f"%{search}%"), Category.name.ilike(f"%{search}%"))
        )
    if kind:
        query = query.where(Transaction.kind == kind)
    if category_id:
        query = query.where(Transaction.category_id == category_id)
    if payment_method:
        query = query.where(Transaction.payment_method == payment_method)
    query = query.order_by(Transaction.date.desc(), Transaction.id.desc()).offset(offset).limit(limit)
    return db.scalars(query).unique().all()


@app.post("/api/transactions", response_model=TransactionOut, status_code=201)
def create_transaction(
    payload: TransactionCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    category = db.get(Category, payload.category_id)
    if category is None:
        raise HTTPException(status_code=422, detail="Vybraná kategorie neexistuje.")
    if category.kind != payload.kind:
        raise HTTPException(status_code=422, detail="Typ transakce neodpovídá kategorii.")
    transaction = Transaction(**payload.model_dump(), user_id=user.id)
    db.add(transaction)
    delta = payload.amount if payload.kind == "income" else -payload.amount
    balance_field = User.cash_balance if payload.payment_method == "Hotovost" else User.card_balance
    db.execute(update(User).where(User.id == user.id).values(
        wallet_balance=User.wallet_balance + delta,
        **{
            "cash_balance" if payload.payment_method == "Hotovost" else "card_balance":
                balance_field + delta
        },
    ))
    db.commit()
    return load_transaction(db, transaction.id, user.id)


@app.delete("/api/transactions/{transaction_id}", status_code=204)
def delete_transaction(
    transaction_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    transaction = db.scalar(
        select(Transaction).where(
            Transaction.id == transaction_id, Transaction.user_id == user.id
        )
    )
    if transaction is None:
        raise HTTPException(status_code=404, detail="Transakce nebyla nalezena.")
    delta = -transaction.amount if transaction.kind == "income" else transaction.amount
    balance_field = (
        User.cash_balance if transaction.payment_method == "Hotovost" else User.card_balance
    )
    balance_column = (
        "cash_balance" if transaction.payment_method == "Hotovost" else "card_balance"
    )
    db.execute(update(User).where(User.id == user.id).values(
        wallet_balance=User.wallet_balance + delta,
        **{balance_column: balance_field + delta},
    ))
    db.delete(transaction)
    db.commit()
    return Response(status_code=204)


@app.put("/api/transactions/{transaction_id}", response_model=TransactionOut)
def update_transaction(
    transaction_id: int,
    payload: TransactionUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    transaction = db.scalar(
        select(Transaction).where(
            Transaction.id == transaction_id, Transaction.user_id == user.id
        )
    )
    if transaction is None:
        raise HTTPException(status_code=404, detail="Transakce nebyla nalezena.")
    category = db.get(Category, payload.category_id)
    if category is None:
        raise HTTPException(status_code=422, detail="Vybraná kategorie neexistuje.")
    if category.kind != payload.kind:
        raise HTTPException(status_code=422, detail="Typ transakce neodpovídá kategorii.")
    old_delta = transaction.amount if transaction.kind == "income" else -transaction.amount
    new_delta = payload.amount if payload.kind == "income" else -payload.amount
    old_balance_field = (
        "cash_balance" if transaction.payment_method == "Hotovost" else "card_balance"
    )
    new_balance_field = (
        "cash_balance" if payload.payment_method == "Hotovost" else "card_balance"
    )
    old_account_delta = {
        "cash_balance": old_delta if old_balance_field == "cash_balance" else 0,
        "card_balance": old_delta if old_balance_field == "card_balance" else 0,
    }
    new_account_delta = {
        "cash_balance": new_delta if new_balance_field == "cash_balance" else 0,
        "card_balance": new_delta if new_balance_field == "card_balance" else 0,
    }
    for field, value in payload.model_dump().items():
        setattr(transaction, field, value)
    db.execute(
        update(User)
        .where(User.id == user.id)
        .values(
            wallet_balance=User.wallet_balance + new_delta - old_delta,
            card_balance=User.card_balance
            + new_account_delta["card_balance"]
            - old_account_delta["card_balance"],
            cash_balance=User.cash_balance
            + new_account_delta["cash_balance"]
            - old_account_delta["cash_balance"],
        )
    )
    db.commit()
    return load_transaction(db, transaction_id, user.id)


@app.get("/api/summary", response_model=SummaryOut)
def summary(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    today = date.today()
    start = today.replace(day=1)
    balance = user.wallet_balance
    monthly_income = db.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.user_id == user.id,
            Transaction.kind == "income", Transaction.date >= start, Transaction.date <= today
        )
    ) or 0
    monthly_expenses = db.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.user_id == user.id,
            Transaction.kind == "expense", Transaction.date >= start, Transaction.date <= today
        )
    ) or 0
    recent = db.scalars(
        select(Transaction)
        .options(joinedload(Transaction.category))
        .where(Transaction.user_id == user.id)
        .order_by(Transaction.date.desc(), Transaction.id.desc())
        .limit(5)
    ).unique().all()
    return SummaryOut(
        balance=balance,
        card_balance=user.card_balance,
        cash_balance=user.cash_balance,
        monthly_income=monthly_income,
        monthly_expenses=monthly_expenses,
        recent_transactions=recent,
    )


@app.get("/api/daily-budget", response_model=DailyBudgetOut)
def daily_budget(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    today = date.today()
    balance = user.wallet_balance
    bills = db.scalars(
        select(RecurringBill).where(
            RecurringBill.user_id == user.id, RecurringBill.active.is_(True)
        )
    ).all()
    unpaid = sum(
        bill.amount
        for bill in bills
        if bill.last_paid is None or (bill.last_paid.year, bill.last_paid.month) != (today.year, today.month)
    )
    remaining_days = monthrange(today.year, today.month)[1] - today.day + 1
    expected_inc = getattr(user, "expected_income", 0) or 0
    return DailyBudgetOut(
        balance=balance,
        card_balance=user.card_balance,
        cash_balance=user.cash_balance,
        unpaid_fixed_expenses=unpaid,
        expected_income=expected_inc,
        remaining_days=remaining_days,
        daily_limit=math.floor((balance - unpaid + expected_inc) / remaining_days),
    )


@app.put("/api/wallet", response_model=DailyBudgetOut)
def update_wallet(
    payload: WalletBalanceUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    user.card_balance = payload.card_balance
    user.cash_balance = payload.cash_balance
    user.wallet_balance = payload.card_balance + payload.cash_balance
    if payload.expected_income is not None:
        user.expected_income = payload.expected_income
    db.commit()
    db.refresh(user)
    return daily_budget(db, user)


@app.get("/api/budgets", response_model=list[BudgetOut])
def list_budgets(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    today = date.today()
    start = today.replace(day=1)
    total_days = monthrange(today.year, today.month)[1]
    rows = db.execute(
        select(BudgetLimit, Category)
        .join(Category)
        .where(BudgetLimit.user_id == user.id)
        .order_by(Category.name)
    ).all()
    result = []
    for budget, category in rows:
        spent = db.scalar(
            select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                Transaction.category_id == category.id,
                Transaction.user_id == user.id,
                Transaction.kind == "expense",
                Transaction.date >= start,
                Transaction.date <= today,
            )
        ) or 0
        spent_today = db.scalar(
            select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                Transaction.category_id == category.id,
                Transaction.user_id == user.id,
                Transaction.kind == "expense",
                Transaction.date == today,
            )
        ) or 0
        daily_lim = math.floor(budget.monthly_limit / total_days)
        result.append(
            BudgetOut(
                category_id=category.id,
                category=category.name,
                monthly_limit=budget.monthly_limit,
                spent=spent,
                spent_today=spent_today,
                daily_limit=daily_lim,
            )
        )
    return result


@app.post("/api/budgets", response_model=BudgetOut, status_code=201)
def create_budget(
    payload: BudgetCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    category = db.get(Category, payload.category_id)
    if category is None or category.kind != "expense":
        raise HTTPException(status_code=404, detail="Výdajová kategorie nebyla nalezena.")
    budget = db.scalar(
        select(BudgetLimit).where(
            BudgetLimit.user_id == user.id, BudgetLimit.category_id == payload.category_id
        )
    )
    if budget is None:
        budget = BudgetLimit(
            user_id=user.id, category_id=payload.category_id, monthly_limit=payload.monthly_limit
        )
        db.add(budget)
    else:
        budget.monthly_limit = payload.monthly_limit
    db.commit()
    return next(row for row in list_budgets(db, user) if row.category_id == payload.category_id)


@app.put("/api/budgets/{category_id}", response_model=BudgetOut)
def update_budget(
    category_id: int,
    payload: BudgetUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    category = db.get(Category, category_id)
    if category is None or category.kind != "expense":
        raise HTTPException(status_code=404, detail="Výdajová kategorie nebyla nalezena.")
    budget = db.scalar(
        select(BudgetLimit).where(
            BudgetLimit.user_id == user.id, BudgetLimit.category_id == category_id
        )
    )
    if budget is None:
        budget = BudgetLimit(
            user_id=user.id, category_id=category_id, monthly_limit=payload.monthly_limit
        )
        db.add(budget)
    else:
        budget.monthly_limit = payload.monthly_limit
    db.commit()
    return next(row for row in list_budgets(db, user) if row.category_id == category_id)


@app.delete("/api/budgets/{category_id}", status_code=204)
def delete_budget(
    category_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    budget = db.scalar(
        select(BudgetLimit).where(
            BudgetLimit.user_id == user.id, BudgetLimit.category_id == category_id
        )
    )
    if budget is None:
        raise HTTPException(status_code=404, detail="Rozpočet nebyl nalezen.")
    db.delete(budget)
    db.commit()
    return Response(status_code=204)


@app.get("/api/savings-goals", response_model=list[SavingsGoalOut])
def list_savings_goals(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.scalars(
        select(SavingsGoal).where(SavingsGoal.user_id == user.id).order_by(SavingsGoal.id)
    ).all()


@app.post("/api/savings-goals", response_model=SavingsGoalOut, status_code=201)
def create_savings_goal(
    payload: SavingsGoalCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    goal = SavingsGoal(
        user_id=user.id,
        name=payload.name.strip(),
        target_amount=payload.target_amount,
        current_amount=payload.current_amount,
        color=payload.color,
    )
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return goal


@app.put("/api/savings-goals/{goal_id}", response_model=SavingsGoalOut)
def update_savings_goal(
    goal_id: int,
    payload: SavingsGoalUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    goal = db.scalar(
        select(SavingsGoal).where(SavingsGoal.id == goal_id, SavingsGoal.user_id == user.id)
    )
    if goal is None:
        raise HTTPException(status_code=404, detail="Spořicí cíl nebyl nalezen.")
    goal.name = payload.name.strip()
    goal.target_amount = payload.target_amount
    goal.current_amount = payload.current_amount
    goal.color = payload.color
    db.commit()
    db.refresh(goal)
    return goal


@app.delete("/api/savings-goals/{goal_id}", status_code=204)
def delete_savings_goal(
    goal_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    goal = db.scalar(
        select(SavingsGoal).where(SavingsGoal.id == goal_id, SavingsGoal.user_id == user.id)
    )
    if goal is None:
        raise HTTPException(status_code=404, detail="Spořicí cíl nebyl nalezen.")
    db.delete(goal)
    db.commit()
    return Response(status_code=204)


@app.get("/api/recurring-bills", response_model=list[RecurringBillOut])
def list_bills(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.scalars(
        select(RecurringBill)
        .where(RecurringBill.user_id == user.id)
        .order_by(RecurringBill.due_day)
    ).all()


@app.post("/api/recurring-bills", response_model=RecurringBillOut, status_code=201)
def create_bill(
    payload: RecurringBillCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    bill = RecurringBill(**payload.model_dump(), user_id=user.id)
    db.add(bill)
    db.commit()
    db.refresh(bill)
    return bill


@app.put("/api/recurring-bills/{bill_id}", response_model=RecurringBillOut)
def replace_bill(
    bill_id: int,
    payload: RecurringBillUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    bill = db.scalar(
        select(RecurringBill).where(
            RecurringBill.id == bill_id, RecurringBill.user_id == user.id
        )
    )
    if bill is None:
        raise HTTPException(status_code=404, detail="Pravidelný výdaj nebyl nalezen.")
    for field, value in payload.model_dump().items():
        setattr(bill, field, value)
    db.commit()
    db.refresh(bill)
    return bill


@app.patch("/api/recurring-bills/{bill_id}", response_model=RecurringBillOut)
def update_bill_payment(
    bill_id: int,
    payload: RecurringBillPaymentUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    bill = db.scalar(
        select(RecurringBill).where(
            RecurringBill.id == bill_id, RecurringBill.user_id == user.id
        )
    )
    if bill is None:
        raise HTTPException(status_code=404, detail="Pravidelný výdaj nebyl nalezen.")
    bill.active = payload.active
    bill.last_paid = payload.last_paid
    db.commit()
    db.refresh(bill)
    return bill


@app.delete("/api/recurring-bills/{bill_id}", status_code=204)
def delete_bill(
    bill_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    bill = db.scalar(
        select(RecurringBill).where(
            RecurringBill.id == bill_id, RecurringBill.user_id == user.id
        )
    )
    if bill is None:
        raise HTTPException(status_code=404, detail="Pravidelný výdaj nebyl nalezen.")
    db.delete(bill)
    db.commit()
    return Response(status_code=204)


@app.get("/api/stats/categories", response_model=list[CategoryStat])
def category_stats(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    today = date.today()
    start = today.replace(day=1)
    rows = db.execute(
        select(Category.name, Category.color, func.sum(Transaction.amount))
        .join(Transaction, Transaction.category_id == Category.id)
        .where(
            Transaction.user_id == user.id,
            Transaction.kind == "expense",
            Transaction.date >= start,
            Transaction.date <= today,
        )
        .group_by(Category.id)
        .order_by(func.sum(Transaction.amount).desc())
    ).all()
    return [CategoryStat(category=name, color=color, amount=amount) for name, color, amount in rows]


@app.get("/api/stats/weekly")
def weekly_stats(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    today = date.today()
    weeks = []
    for weeks_ago in range(3, -1, -1):
        start = today - timedelta(days=today.weekday() + 7 * weeks_ago)
        end = today if weeks_ago == 0 else start + timedelta(days=6)
        amount = db.scalar(
            select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                Transaction.user_id == user.id,
                Transaction.kind == "expense",
                Transaction.date >= start,
                Transaction.date <= end,
            )
        ) or 0
        weeks.append({"week": f"{start.day}.{start.month}.", "amount": amount})
    return weeks


@app.get("/api/export/{format}")
def export_data(
    format: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    transactions = db.scalars(
        select(Transaction)
        .options(joinedload(Transaction.category))
        .where(Transaction.user_id == user.id)
        .order_by(Transaction.date)
    ).unique().all()
    rows = [
        {
            "date": item.date.isoformat(),
            "type": item.kind,
            "amount": item.amount,
            "category": item.category.name,
            "note": item.note,
            "payment_method": item.payment_method,
        }
        for item in transactions
    ]
    if format == "json":
        return Response(
            content=json.dumps(rows, ensure_ascii=False, indent=2),
            media_type="application/json; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="rozpocet.json"'},
        )
    if format == "csv":
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=list(rows[0]) if rows else [
            "date", "type", "amount", "category", "note", "payment_method"
        ])
        writer.writeheader()
        writer.writerows(rows)
        return Response(
            content="\ufeff" + output.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="rozpocet.csv"'},
        )
    raise HTTPException(status_code=404, detail="Formát exportu musí být csv nebo json.")
