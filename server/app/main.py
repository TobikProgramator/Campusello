from __future__ import annotations

import csv
import io
import json
import math
import os
import sqlite3
import warnings
from calendar import monthrange
from datetime import date, datetime, timedelta, timezone as dt_timezone
from urllib.parse import quote
from zoneinfo import ZoneInfo
from io import BytesIO
from pathlib import Path
from typing import Optional, Union
from uuid import uuid4

from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError
from sqlalchemy import case, delete, func, inspect, or_, select, text, update
from sqlalchemy.orm import Session, joinedload

from .auth import (
    ACCESS_POLICY,
    DUMMY_PASSWORD_HASH,
    create_access_token,
    get_current_user,
    hash_password,
    verify_google_credential,
    verify_password,
)
from .database import Base, SessionLocal, engine, get_db
from .models import (
    BudgetLimit,
    Category,
    PushSubscription,
    RecurringBill,
    SavingsGoal,
    Transaction,
    User,
    Wallet,
)
from .push import get_vapid_public_key, send_web_push
from .schemas import (
    BudgetCreate,
    BudgetOut,
    BudgetUpdate,
    CategoryCreate,
    CategoryOut,
    CategoryUpdate,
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
    TransactionWalletLink,
    WalletBalanceUpdate,
    WalletCreate,
    WalletOut,
    WalletUpdate,
    ReportOut,
    ExchangeRateOut,
    PushSubscribeRequest,
    PushSettingsOut,
    PushSettingsUpdate,
    VapidPublicKeyOut,
    PushTestResponse,
)
from .ratelimit import GOOGLE_ATTEMPTS, LOGIN_ATTEMPTS, LOGIN_FAILURES, REGISTRATIONS, SlidingWindowLimiter
from .seed import adopt_default_categories_for_all, seed_categories, seed_user_defaults
from .wallet_links import link_transactions_to_wallets, match_wallet_id


def backup_sqlite_database(label: str) -> None:
    """Copy the SQLite file before a one-off data migration. A failed copy is reported, not fatal."""
    if engine.url.get_backend_name() != "sqlite" or not engine.url.database:
        return
    if not Path(engine.url.database).is_file():
        return
    target = f"{engine.url.database}.pre-{label}-{datetime.now():%Y%m%d-%H%M%S}.bak"
    try:
        source, copy = sqlite3.connect(engine.url.database), sqlite3.connect(target)
        try:
            source.backup(copy)
        finally:
            copy.close()
            source.close()
        print(f"[Startup] Database backed up to {target} before the {label} migration")
    except Exception as e:
        # The migration is idempotent and tested; a failed safety copy should not keep the API down
        print(f"[Startup] Database backup before the {label} migration failed: {e}")


def transactions_need_wallet_links() -> bool:
    inspector = inspect(engine)
    return inspector.has_table("transactions") and "wallet_id" not in {
        column["name"] for column in inspector.get_columns("transactions")
    }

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
        if inspector.has_table("transactions"):
            tx_columns = {column["name"] for column in inspector.get_columns("transactions")}
            if "recurring_bill_id" not in tx_columns:
                connection.execute(
                    text("ALTER TABLE transactions ADD COLUMN recurring_bill_id INTEGER REFERENCES recurring_bills(id)")
                )
        if inspector.has_table("recurring_bills"):
            bill_columns = {column["name"] for column in inspector.get_columns("recurring_bills")}
            if "kind" not in bill_columns:
                connection.execute(
                    text("ALTER TABLE recurring_bills ADD COLUMN kind VARCHAR(10) NOT NULL DEFAULT 'expense'")
                )
            if "category_id" not in bill_columns:
                connection.execute(
                    text("ALTER TABLE recurring_bills ADD COLUMN category_id INTEGER REFERENCES categories(id)")
                )
            if "payment_method" not in bill_columns:
                connection.execute(
                    text("ALTER TABLE recurring_bills ADD COLUMN payment_method VARCHAR(30) NOT NULL DEFAULT 'Hlavní účet'")
                )
            if "last_notified_date" not in bill_columns:
                connection.execute(
                    text("ALTER TABLE recurring_bills ADD COLUMN last_notified_date DATE")
                )
        if inspector.has_table("push_subscriptions"):
            push_columns = {column["name"] for column in inspector.get_columns("push_subscriptions")}
            if "last_daily_limit_notified" not in push_columns:
                connection.execute(
                    text("ALTER TABLE push_subscriptions ADD COLUMN last_daily_limit_notified DATE")
                )
            if "last_bill_notified_date" not in push_columns:
                connection.execute(
                    text("ALTER TABLE push_subscriptions ADD COLUMN last_bill_notified_date DATE")
                )
            if "device_id" not in push_columns:
                connection.execute(
                    text("ALTER TABLE push_subscriptions ADD COLUMN device_id VARCHAR(64)")
                )
            for column, ddl in (("quiet_start", "VARCHAR(5)"), ("quiet_end", "VARCHAR(5)"), ("timezone", "VARCHAR(64)")):
                if column not in push_columns:
                    connection.execute(text(f"ALTER TABLE push_subscriptions ADD COLUMN {column} {ddl}"))
        if inspector.has_table("categories"):
            cat_columns = {column["name"] for column in inspector.get_columns("categories")}
            if "is_fixed" not in cat_columns:
                connection.execute(
                    text("ALTER TABLE categories ADD COLUMN is_fixed BOOLEAN NOT NULL DEFAULT 0")
                )
            if "user_id" not in cat_columns:
                connection.execute(
                    text("ALTER TABLE categories ADD COLUMN user_id INTEGER REFERENCES users(id)")
                )
            # Databases created before per-user categories have a UNIQUE index on the name alone,
            # which forbids two users (or a user and the shared template) from having e.g. "Potraviny".
            # Replace it with the plain index the model now declares.
            for index in inspector.get_indexes("categories"):
                if index.get("unique") and index.get("column_names") == ["name"]:
                    connection.execute(text(f'DROP INDEX "{index["name"]}"'))
                    connection.execute(
                        text("CREATE INDEX IF NOT EXISTS ix_categories_name ON categories (name)")
                    )
                    print(f"[Startup] Replaced unique index {index['name']} on categories.name with a plain one")
            connection.execute(
                text("UPDATE categories SET is_fixed = 1 WHERE user_id IS NULL AND name IN ('Nájem / Kolej', 'Lítačka (MHD)', 'ISIC & Školní pomůcky', 'Paušál & Předplatné')")
            )
            connection.execute(text("""
                UPDATE recurring_bills SET category_id = (
                    SELECT id FROM categories WHERE categories.name = 'Nájem / Kolej' AND categories.user_id IS NULL
                ) WHERE (name LIKE '%Nájem%' OR name LIKE '%Kolej%') AND category_id IS NULL
            """))
            connection.execute(text("""
                UPDATE recurring_bills SET category_id = (
                    SELECT id FROM categories WHERE categories.name = 'Lítačka (MHD)' AND categories.user_id IS NULL
                ) WHERE name LIKE '%Lítačka%' AND category_id IS NULL
            """))
            connection.execute(text("""
                UPDATE recurring_bills SET category_id = (
                    SELECT id FROM categories WHERE categories.name = 'Paušál & Předplatné' AND categories.user_id IS NULL
                ) WHERE (name LIKE '%Spotify%' OR name LIKE '%Paušál%') AND category_id IS NULL
            """))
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
        if "categories_seeded" not in user_columns:
            connection.execute(
                text("ALTER TABLE users ADD COLUMN categories_seeded BOOLEAN NOT NULL DEFAULT 0")
            )
            user_columns.add("categories_seeded")

        # Create wallets table if missing and seed default wallets
        try:
            Wallet.__table__.create(bind=connection, checkfirst=True)
            user_wallet_rows = connection.execute(text("SELECT id, card_balance, cash_balance, wallet_balance FROM users")).fetchall()
            for u_id, c_bal, cs_bal, w_bal in user_wallet_rows:
                has_wallets = connection.execute(
                    text("SELECT id FROM wallets WHERE user_id = :uid"), {"uid": u_id}
                ).fetchone()
                if not has_wallets:
                    card_b = c_bal if c_bal else (w_bal or 0)
                    cash_b = cs_bal or 0
                    connection.execute(
                        text("""
                            INSERT INTO wallets (user_id, name, balance, color, icon, is_default)
                            VALUES (:uid, 'Hlavní účet', :bal, 'blue', 'credit-card', 1)
                        """),
                        {"uid": u_id, "bal": card_b}
                    )
                    connection.execute(
                        text("""
                            INSERT INTO wallets (user_id, name, balance, color, icon, is_default)
                            VALUES (:uid, 'Hotovost', :bal, 'emerald', 'coins', 0)
                        """),
                        {"uid": u_id, "bal": cash_b}
                    )
        except Exception:
            pass

        # One-off: link existing transactions to wallets by name, once, when the column appears.
        # Later runs never re-guess rows left NULL, since a wallet created afterwards under an old
        # name is not the wallet those rows moved.
        if inspector.has_table("transactions"):
            tx_columns = {column["name"] for column in inspector.get_columns("transactions")}
            if "wallet_id" not in tx_columns:
                connection.execute(
                    text("ALTER TABLE transactions ADD COLUMN wallet_id INTEGER REFERENCES wallets(id)")
                )
                connection.execute(
                    text("CREATE INDEX IF NOT EXISTS ix_transactions_wallet_id ON transactions (wallet_id)")
                )
                linked, unresolved = link_transactions_to_wallets(connection)
                print(
                    f"[Startup] Linked {linked} transactions to wallets; "
                    f"{unresolved} left without a wallet for review"
                )


User.__table__.create(bind=engine, checkfirst=True)
SavingsGoal.__table__.create(bind=engine, checkfirst=True)
Wallet.__table__.create(bind=engine, checkfirst=True)
if transactions_need_wallet_links():
    backup_sqlite_database("wallet-links")
migrate_legacy_columns()
Base.metadata.create_all(bind=engine)
def backup_database_before_category_migration(db: Session) -> None:
    """One-off copy of the SQLite file, taken only while some user still waits for their own categories."""
    if db.scalar(select(User.id).where(User.categories_seeded.is_(False)).limit(1)) is None:
        return
    backup_sqlite_database("categories")


with SessionLocal() as startup_db:
    seed_categories(startup_db)
    backup_database_before_category_migration(startup_db)
    adopt_default_categories_for_all(startup_db)

app = FastAPI(title="Campusello API", version="1.0.0")
cors_origins_env = os.getenv("CORS_ORIGINS", "*").strip()
if cors_origins_env == "*" or not cors_origins_env:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_origin_regex=r"^https://.*\.onrender\.com$",
        allow_methods=["*"],
        allow_headers=["*"],
        # Cross-origin JS can only read headers listed here
        expose_headers=["X-Notices"],
    )
else:
    allowed_origins = [
        origin.strip().rstrip("/")
        for origin in cors_origins_env.split(",")
        if origin.strip()
    ]
    allowed_origins = [
        origin if "://" in origin else f"https://{origin}"
        for origin in allowed_origins
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_origin_regex=r"^https://.*\.onrender\.com$",
        allow_methods=["*"],
        allow_headers=["*"],
        # Cross-origin JS can only read headers listed here
        expose_headers=["X-Notices"],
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


def is_email_allowed(email: str) -> bool:
    return ACCESS_POLICY.allows(email)


TOO_MANY_ATTEMPTS = "Příliš mnoho pokusů. Zkus to prosím znovu za chvíli."
INVALID_LOGIN = "E-mail nebo heslo není správné."


def client_address(request: Request) -> str:
    # Behind Render's proxy this can be the proxy's address, so the limits behind it are generous.
    return request.client.host if request.client else "unknown"


def raise_if_throttled(limiter: SlidingWindowLimiter, key) -> None:
    retry_after = limiter.retry_after(key)
    if retry_after is not None:
        raise HTTPException(
            status_code=429, detail=TOO_MANY_ATTEMPTS, headers={"Retry-After": str(retry_after)}
        )


def throttle(limiter: SlidingWindowLimiter, key) -> None:
    raise_if_throttled(limiter, key)
    limiter.add(key)


def get_owned_category(db: Session, user: User, category_id: Optional[int]) -> Optional[Category]:
    if category_id is None:
        return None
    category = db.get(Category, category_id)
    if category is None or category.user_id != user.id:
        return None
    return category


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


_cnb_rate_cache: dict = {
    "rate": 24.365,
    "currency": "EUR",
    "source": "ČNB",
    "valid_for": None,
    "fetched_timestamp": 0.0,
    "fetched_at": "",
}


def fetch_cnb_eur_rate(force: bool = False) -> dict:
    global _cnb_rate_cache
    import time
    from datetime import datetime, timezone
    import requests

    now = time.time()
    # Cache for 1 hour unless force refresh is requested
    if not force and _cnb_rate_cache["fetched_timestamp"] and (now - _cnb_rate_cache["fetched_timestamp"] < 3600):
        return _cnb_rate_cache

    # 1. Primary: ČNB REST API
    try:
        resp = requests.get(
            "https://api.cnb.cz/cnbapi/exrates/daily?currency=EUR",
            headers={"User-Agent": "Campusello/1.0"},
            timeout=4,
        )
        if resp.status_code == 200:
            data = resp.json()
            for r in data.get("rates", []):
                if r.get("currencyCode") == "EUR":
                    _cnb_rate_cache = {
                        "rate": float(r.get("rate")),
                        "currency": "EUR",
                        "source": "ČNB",
                        "valid_for": str(r.get("validFor")),
                        "fetched_timestamp": now,
                        "fetched_at": datetime.now(timezone.utc).isoformat(),
                    }
                    return _cnb_rate_cache
    except Exception:
        pass

    # 2. Fallback: ČNB daily text table
    try:
        txt_resp = requests.get(
            "https://www.cnb.cz/cs/financni-trhy/devizovy-trh/kurzy-devizoveho-trhu/kurzy-devizoveho-trhu/denni_kurz.txt",
            headers={"User-Agent": "Campusello/1.0"},
            timeout=4,
        )
        if txt_resp.status_code == 200:
            lines = txt_resp.text.strip().splitlines()
            valid_date = lines[0].split()[0] if lines else None
            for line in lines[2:]:
                parts = line.split("|")
                if len(parts) >= 5 and parts[3].strip() == "EUR":
                    _cnb_rate_cache = {
                        "rate": float(parts[4].replace(",", ".").strip()),
                        "currency": "EUR",
                        "source": "ČNB",
                        "valid_for": valid_date,
                        "fetched_timestamp": now,
                        "fetched_at": datetime.now(timezone.utc).isoformat(),
                    }
                    return _cnb_rate_cache
    except Exception:
        pass

    # 3. If previous successful fetch exists, keep it
    if _cnb_rate_cache.get("fetched_timestamp"):
        return _cnb_rate_cache

    from datetime import datetime, timezone
    _cnb_rate_cache["fetched_at"] = datetime.now(timezone.utc).isoformat()
    return _cnb_rate_cache


@app.get("/api/exchange-rates/eur", response_model=ExchangeRateOut)
def get_exchange_rate_eur(force: bool = Query(False, description="Vynutit aktualizaci z ČNB")):
    from datetime import datetime, timezone
    rate_info = fetch_cnb_eur_rate(force=force)
    return ExchangeRateOut(
        rate=rate_info["rate"],
        currency=rate_info["currency"],
        source=rate_info["source"],
        valid_for=rate_info.get("valid_for"),
        fetched_at=rate_info.get("fetched_at") or datetime.now(timezone.utc).isoformat(),
    )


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
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    throttle(REGISTRATIONS, client_address(request))
    email = payload.email.strip().lower()
    if not is_email_allowed(email):
        raise HTTPException(
            status_code=403,
            detail="Tento e-mail nemá oprávnění k registraci v aplikaci.",
        )
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(status_code=409, detail="Účet s tímto e-mailem už existuje.")
    user = User(
        email=email,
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
def google_auth(payload: GoogleAuthRequest, request: Request, db: Session = Depends(get_db)):
    throttle(GOOGLE_ATTEMPTS, client_address(request))
    claims = verify_google_credential(payload.credential)
    google_id = str(claims.get("sub", "")).strip()
    email = str(claims.get("email", "")).strip().lower()
    if not google_id or not email:
        raise HTTPException(status_code=400, detail="Neplatný profil z Google účtu.")
    # Only an address Google has verified may create an account or take over one with the same e-mail.
    # Older tokens carry the claim as the string "true".
    if claims.get("email_verified") not in (True, "true"):
        raise HTTPException(status_code=403, detail="E-mail Google účtu není ověřený.")

    if not is_email_allowed(email):
        raise HTTPException(
            status_code=403,
            detail="Tento Google účet nemá přístup k aplikaci.",
        )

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
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    throttle(LOGIN_ATTEMPTS, client_address(request))
    raise_if_throttled(LOGIN_FAILURES, email)
    user = db.scalar(select(User).where(User.email == email))
    # Every failure gets the same answer, so it reveals neither the allowlist nor which accounts exist
    if user is None:
        verify_password(payload.password, DUMMY_PASSWORD_HASH)
        valid = False
    else:
        valid = verify_password(payload.password, user.password_hash or "")
    if not valid or not is_email_allowed(email):
        LOGIN_FAILURES.add(email)
        raise HTTPException(status_code=401, detail=INVALID_LOGIN)
    LOGIN_FAILURES.reset(email)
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
    if not is_email_allowed(email):
        raise HTTPException(
            status_code=403,
            detail="Změna e-mailu na tuto adresu není povolena.",
        )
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


@app.get("/api/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.scalars(
        select(Category)
        .where(Category.user_id == user.id)
        .order_by(Category.kind, Category.name)
    ).all()


@app.post("/api/categories", response_model=CategoryOut, status_code=201)
def create_category(
    payload: CategoryCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    name = payload.name.strip()
    existing = db.scalar(
        select(Category).where(Category.name == name, Category.user_id == user.id)
    )
    if existing:
        return existing
    category = Category(
        name=name,
        kind=payload.kind,
        color=payload.color,
        is_fixed=payload.is_fixed,
        user_id=user.id,
    )
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


@app.put("/api/categories/{category_id}", response_model=CategoryOut)
def update_category(
    category_id: int,
    payload: CategoryUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    category = get_owned_category(db, user, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Kategorie nebyla nalezena.")
    category.name = payload.name.strip()
    if payload.color:
        category.color = payload.color
    if payload.is_fixed is not None:
        category.is_fixed = payload.is_fixed
    db.commit()
    db.refresh(category)
    return category


@app.delete("/api/categories/{category_id}", status_code=204)
def delete_category(
    category_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    category = get_owned_category(db, user, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Kategorie nebyla nalezena.")
    tx_count = db.scalar(
        select(func.count(Transaction.id)).where(Transaction.category_id == category_id)
    )
    if tx_count and tx_count > 0:
        raise HTTPException(status_code=400, detail="Kategorii nelze smazat, protože obsahuje transakce.")
    # SQLite does not enforce the FK actions, so apply them here: the budget goes, bills keep running uncategorised
    db.execute(delete(BudgetLimit).where(BudgetLimit.category_id == category.id))
    db.execute(update(RecurringBill).where(RecurringBill.category_id == category.id).values(category_id=None))
    db.delete(category)
    db.commit()
    return Response(status_code=204)


NEEDS_WALLET_REVIEW = (
    "Transakce zatím není přiřazená k žádnému účtu, takže nevíme, kterému zůstatku ji vrátit. "
    "Nejdřív jí přiřaď účet."
)


def signed_amount(amount: int, kind: str) -> int:
    return amount if kind == "income" else -amount


def match_user_wallet(wallets: list[Wallet], name: Optional[str]) -> Optional[Wallet]:
    """The one wallet `name` refers to (exact name, then legacy alias), never a fallback."""
    wallet_id = match_wallet_id(name, [(w.id, w.name) for w in wallets])
    return next((w for w in wallets if w.id == wallet_id), None) if wallet_id is not None else None


def resolve_booking_wallet(
    db: Session, user: User, wallet_id: Optional[int], payment_method: Optional[str]
) -> Wallet:
    """The current user's wallet a new booking goes to: by id when given, else by name. 422 if none."""
    wallets = ensure_user_wallets(db, user)
    if wallet_id is not None:
        wallet = next((w for w in wallets if w.id == wallet_id), None)
        if wallet is None:
            raise HTTPException(status_code=422, detail="Vybraný účet neexistuje.")
        return wallet
    wallet = match_user_wallet(wallets, payment_method)
    if wallet is None:
        raise HTTPException(
            status_code=422,
            detail=f"Účet „{payment_method}“ nebyl nalezen. Vyber jeden ze svých účtů.",
        )
    return wallet


def shift_wallet_balance(db: Session, user: User, wallet_id: int, delta: int) -> None:
    """Add delta to one of the user's wallets in SQL, so concurrent requests cannot lose an update."""
    result = db.execute(
        update(Wallet)
        .where(Wallet.id == wallet_id, Wallet.user_id == user.id)
        .values(balance=Wallet.balance + delta)
        .execution_options(synchronize_session="fetch")
    )
    if result.rowcount != 1:
        raise HTTPException(status_code=409, detail=NEEDS_WALLET_REVIEW)


def ensure_user_wallets(db: Session, user: User) -> list[Wallet]:
    wallets = db.scalars(
        select(Wallet).where(Wallet.user_id == user.id).order_by(Wallet.id)
    ).all()
    if not wallets:
        w1 = Wallet(
            name="Hlavní účet",
            balance=user.card_balance or user.wallet_balance or 0,
            color="blue",
            icon="credit-card",
            is_default=True,
            user_id=user.id,
        )
        w2 = Wallet(
            name="Hotovost",
            balance=user.cash_balance or 0,
            color="emerald",
            icon="coins",
            is_default=False,
            user_id=user.id,
        )
        db.add_all([w1, w2])
        db.commit()
        wallets = [w1, w2]
    return list(wallets)


def refresh_user_balances(db: Session, user: User) -> list[Wallet]:
    """Recompute the user's aggregate balances from their wallets. Does not commit."""
    db.flush()
    wallets = ensure_user_wallets(db, user)
    for wallet in wallets:
        db.refresh(wallet, ["balance"])
    total_balance = sum(w.balance for w in wallets)
    user.wallet_balance = total_balance
    main_wallet = next((w for w in wallets if w.name in ("Hlavní účet", "Karta") or w.is_default), wallets[0])
    cash_wallet = next((w for w in wallets if w.name == "Hotovost"), None)
    user.card_balance = main_wallet.balance if main_wallet else total_balance
    user.cash_balance = cash_wallet.balance if cash_wallet else 0
    return wallets


def sync_user_wallets_and_balance(db: Session, user: User) -> list[Wallet]:
    wallets = refresh_user_balances(db, user)
    db.commit()
    return wallets


@app.get("/api/wallets", response_model=list[WalletOut])
def list_wallets(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return sync_user_wallets_and_balance(db, user)


@app.post("/api/wallets", response_model=WalletOut, status_code=201)
def create_wallet(
    payload: WalletCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    wallet = Wallet(
        name=payload.name.strip(),
        balance=payload.balance,
        color=payload.color or "blue",
        icon=payload.icon or "wallet",
        is_default=payload.is_default,
        user_id=user.id,
    )
    if wallet.is_default:
        db.execute(
            update(Wallet).where(Wallet.user_id == user.id).values(is_default=False)
        )
    db.add(wallet)
    db.commit()
    db.refresh(wallet)
    sync_user_wallets_and_balance(db, user)
    return wallet


@app.put("/api/wallets/{wallet_id}", response_model=WalletOut)
def update_wallet_item(
    wallet_id: int,
    payload: WalletUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    wallet = db.scalar(
        select(Wallet).where(Wallet.id == wallet_id, Wallet.user_id == user.id)
    )
    if wallet is None:
        raise HTTPException(status_code=404, detail="Peněženka nebyla nalezena.")
    if payload.is_default:
        db.execute(
            update(Wallet).where(Wallet.user_id == user.id, Wallet.id != wallet_id).values(is_default=False)
        )
    wallet.name = payload.name.strip()
    wallet.balance = payload.balance
    wallet.color = payload.color
    wallet.icon = payload.icon
    wallet.is_default = payload.is_default
    db.commit()
    db.refresh(wallet)
    sync_user_wallets_and_balance(db, user)
    return wallet


@app.delete("/api/wallets/{wallet_id}", status_code=204)
def delete_wallet_item(
    wallet_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    wallet = db.scalar(
        select(Wallet).where(Wallet.id == wallet_id, Wallet.user_id == user.id)
    )
    if wallet is None:
        raise HTTPException(status_code=404, detail="Peněženka nebyla nalezena.")
    count = db.scalar(select(func.count(Wallet.id)).where(Wallet.user_id == user.id))
    if count <= 1:
        raise HTTPException(status_code=400, detail="Nemůžeš smazat svou jedinou peněženku.")
    # History stays tied to the wallet it moved; it is never moved to another wallet silently
    history = db.scalar(select(func.count(Transaction.id)).where(Transaction.wallet_id == wallet.id))
    if history:
        raise HTTPException(
            status_code=409,
            detail="Peněženku nelze smazat, protože má transakce. Můžeš ji přejmenovat.",
        )
    db.delete(wallet)
    db.commit()
    sync_user_wallets_and_balance(db, user)
    return Response(status_code=204)


@app.get("/api/transactions", response_model=list[TransactionOut])
def list_transactions(
    search: Optional[str] = None,
    kind: Optional[str] = Query(default=None, pattern="^(income|expense)$"),
    category_id: Optional[int] = None,
    payment_method: Optional[str] = None,
    wallet_id: Optional[int] = None,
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
        # The label, or the wallet now carrying that name, so a renamed wallet still finds its history
        query = query.where(
            or_(
                Transaction.payment_method == payment_method,
                Transaction.wallet_id.in_(
                    select(Wallet.id).where(Wallet.user_id == user.id, Wallet.name == payment_method)
                ),
            )
        )
    if wallet_id is not None:
        query = query.where(Transaction.wallet_id == wallet_id)
    query = query.order_by(Transaction.date.desc(), Transaction.id.desc()).offset(offset).limit(limit)
    return db.scalars(query).unique().all()


def get_device_id(x_device_id: Optional[str] = Header(default=None, max_length=64)) -> Optional[str]:
    """Per-install id the client sends on every request (see client/src/services/device.ts)."""
    return x_device_id or None


@app.post("/api/transactions", response_model=TransactionOut, status_code=201)
def create_transaction(
    payload: TransactionCreate,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    device_id: Optional[str] = Depends(get_device_id),
):
    category = get_owned_category(db, user, payload.category_id)
    if category is None:
        raise HTTPException(status_code=422, detail="Vybraná kategorie neexistuje.")
    if category.kind != payload.kind:
        raise HTTPException(status_code=422, detail="Typ transakce neodpovídá kategorii.")
    wallet = resolve_booking_wallet(db, user, payload.wallet_id, payload.payment_method)
    fields = payload.model_dump(exclude={"wallet_id", "payment_method"})
    transaction = Transaction(**fields, payment_method=wallet.name, wallet_id=wallet.id, user_id=user.id)
    db.add(transaction)
    shift_wallet_balance(db, user, wallet.id, signed_amount(payload.amount, payload.kind))
    refresh_user_balances(db, user)
    db.commit()
    if payload.kind == "expense":
        try:
            attach_notices(response, check_and_send_budget_and_daily_limit_push(db, user, payload.date, payload.category_id, origin_device_id=device_id))
        except Exception as e:
            print(f"Error checking daily limit push: {e}")
    return load_transaction(db, transaction.id, user.id)


def owned_transaction(db: Session, user: User, transaction_id: int) -> Transaction:
    transaction = db.scalar(
        select(Transaction).where(
            Transaction.id == transaction_id, Transaction.user_id == user.id
        )
    )
    if transaction is None:
        raise HTTPException(status_code=404, detail="Transakce nebyla nalezena.")
    return transaction


@app.delete("/api/transactions/{transaction_id}", status_code=204)
def delete_transaction(
    transaction_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    transaction = owned_transaction(db, user, transaction_id)
    if transaction.wallet_id is None:
        raise HTTPException(status_code=409, detail=NEEDS_WALLET_REVIEW)
    shift_wallet_balance(
        db, user, transaction.wallet_id, -signed_amount(transaction.amount, transaction.kind)
    )
    db.delete(transaction)
    refresh_user_balances(db, user)
    db.commit()
    return Response(status_code=204)


@app.put("/api/transactions/{transaction_id}", response_model=TransactionOut)
def update_transaction(
    transaction_id: int,
    payload: TransactionUpdate,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    device_id: Optional[str] = Depends(get_device_id),
):
    transaction = owned_transaction(db, user, transaction_id)
    category = get_owned_category(db, user, payload.category_id)
    if category is None:
        raise HTTPException(status_code=422, detail="Vybraná kategorie neexistuje.")
    if category.kind != payload.kind:
        raise HTTPException(status_code=422, detail="Typ transakce neodpovídá kategorii.")
    if transaction.wallet_id is None:
        raise HTTPException(status_code=409, detail=NEEDS_WALLET_REVIEW)
    # Same label and no id: the wallet stays, even if it has been renamed since
    wallet_changed = payload.wallet_id is not None or payload.payment_method != transaction.payment_method
    if wallet_changed:
        new_wallet_id = resolve_booking_wallet(db, user, payload.wallet_id, payload.payment_method).id
    else:
        new_wallet_id = transaction.wallet_id
    shift_wallet_balance(
        db, user, transaction.wallet_id, -signed_amount(transaction.amount, transaction.kind)
    )
    shift_wallet_balance(db, user, new_wallet_id, signed_amount(payload.amount, payload.kind))

    for field, value in payload.model_dump(exclude={"wallet_id", "payment_method"}).items():
        setattr(transaction, field, value)
    if new_wallet_id != transaction.wallet_id:
        transaction.wallet_id = new_wallet_id
        transaction.payment_method = db.get(Wallet, new_wallet_id).name
    refresh_user_balances(db, user)
    db.commit()
    if payload.kind == "expense":
        try:
            attach_notices(response, check_and_send_budget_and_daily_limit_push(db, user, payload.date, payload.category_id, origin_device_id=device_id))
        except Exception as e:
            print(f"Error checking daily limit push: {e}")
    return load_transaction(db, transaction_id, user.id)


@app.put("/api/transactions/{transaction_id}/wallet", response_model=TransactionOut)
def link_transaction_wallet(
    transaction_id: int,
    payload: TransactionWalletLink,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Review step for a legacy row the migration could not map: record which wallet it moved.

    Balances are left alone, because the amount was already applied to some wallet when the
    row was created; this only records which one.
    """
    transaction = owned_transaction(db, user, transaction_id)
    if transaction.wallet_id is not None:
        raise HTTPException(status_code=409, detail="Transakce už je přiřazená k účtu.")
    wallet = resolve_booking_wallet(db, user, payload.wallet_id, None)
    transaction.wallet_id = wallet.id
    db.commit()
    return load_transaction(db, transaction_id, user.id)


@app.get("/api/summary", response_model=SummaryOut)
def summary(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    today = date.today()
    start = today.replace(day=1)
    wallets = sync_user_wallets_and_balance(db, user)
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
        wallets=wallets,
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
        if getattr(bill, "kind", "expense") == "expense"
        and (bill.last_paid is None or (bill.last_paid.year, bill.last_paid.month) != (today.year, today.month))
    )
    unpaid_income = sum(
        bill.amount
        for bill in bills
        if getattr(bill, "kind", "expense") == "income"
        and (bill.last_paid is None or (bill.last_paid.year, bill.last_paid.month) != (today.year, today.month))
    )
    remaining_days = monthrange(today.year, today.month)[1] - today.day + 1
    expected_inc = (getattr(user, "expected_income", 0) or 0) + unpaid_income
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
    wallets = ensure_user_wallets(db, user)
    w_card = match_user_wallet(wallets, "Hlavní účet")
    if w_card:
        w_card.balance = payload.card_balance
    w_cash = match_user_wallet(wallets, "Hotovost")
    # Without a cash wallet the cash figure has nowhere to go; never write it over another wallet
    if w_cash and w_cash is not w_card:
        w_cash.balance = payload.cash_balance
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
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    device_id: Optional[str] = Depends(get_device_id),
):
    category = get_owned_category(db, user, payload.category_id)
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
    try:
        attach_notices(response, check_and_send_budget_and_daily_limit_push(db, user, date.today(), payload.category_id, origin_device_id=device_id))
    except Exception as e:
        print(f"Error checking budget push on create: {e}")
    return next(row for row in list_budgets(db, user) if row.category_id == payload.category_id)


@app.put("/api/budgets/{category_id}", response_model=BudgetOut)
def update_budget(
    category_id: int,
    payload: BudgetUpdate,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    device_id: Optional[str] = Depends(get_device_id),
):
    category = get_owned_category(db, user, category_id)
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
    try:
        attach_notices(response, check_and_send_budget_and_daily_limit_push(db, user, date.today(), category_id, origin_device_id=device_id))
    except Exception as e:
        print(f"Error checking budget push on update: {e}")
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
        .options(joinedload(RecurringBill.category))
        .where(RecurringBill.user_id == user.id)
        .order_by(RecurringBill.due_day)
    ).all()


@app.post("/api/recurring-bills", response_model=RecurringBillOut, status_code=201)
def create_bill(
    payload: RecurringBillCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if payload.category_id is not None and get_owned_category(db, user, payload.category_id) is None:
        raise HTTPException(status_code=422, detail="Vybraná kategorie neexistuje.")
    bill = RecurringBill(**payload.model_dump(), user_id=user.id)
    db.add(bill)
    db.commit()
    db.refresh(bill)
    if bill.category_id:
        bill.category = db.get(Category, bill.category_id)
    try:
        check_and_send_recurring_bills_push(db, user)
    except Exception as e:
        print(f"Error checking recurring bills push on create: {e}")
    return bill


@app.put("/api/recurring-bills/{bill_id}", response_model=RecurringBillOut)
def replace_bill(
    bill_id: int,
    payload: RecurringBillUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    bill = db.scalar(
        select(RecurringBill)
        .options(joinedload(RecurringBill.category))
        .where(RecurringBill.id == bill_id, RecurringBill.user_id == user.id)
    )
    if bill is None:
        raise HTTPException(status_code=404, detail="Pravidelná položka nebyla nalezena.")
    if payload.category_id is not None and get_owned_category(db, user, payload.category_id) is None:
        raise HTTPException(status_code=422, detail="Vybraná kategorie neexistuje.")
    for field, value in payload.model_dump().items():
        setattr(bill, field, value)
    db.commit()
    db.refresh(bill)
    if bill.category_id:
        bill.category = db.get(Category, bill.category_id)
    try:
        check_and_send_recurring_bills_push(db, user)
    except Exception as e:
        print(f"Error checking recurring bills push on replace: {e}")
    return bill


@app.patch("/api/recurring-bills/{bill_id}", response_model=RecurringBillOut)
def update_bill_payment(
    bill_id: int,
    payload: RecurringBillPaymentUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    bill = db.scalar(
        select(RecurringBill)
        .options(joinedload(RecurringBill.category))
        .where(RecurringBill.id == bill_id, RecurringBill.user_id == user.id)
    )
    if bill is None:
        raise HTTPException(status_code=404, detail="Pravidelná položka nebyla nalezena.")

    today = date.today()
    was_paid_this_month = (
        bill.last_paid is not None
        and bill.last_paid.year == today.year
        and bill.last_paid.month == today.month
    )
    is_now_paid = payload.last_paid is not None

    if is_now_paid and not was_paid_this_month:
        wallet = resolve_booking_wallet(db, user, None, bill.payment_method or "Hlavní účet")
        shift_wallet_balance(db, user, wallet.id, signed_amount(bill.amount, bill.kind))

        cat_id = bill.category_id
        if not cat_id:
            fallback_cat = db.scalars(
                select(Category).where(
                    Category.kind == bill.kind,
                    Category.user_id == user.id,
                )
            ).first()
            cat_id = fallback_cat.id if fallback_cat else None

        if cat_id:
            tx = Transaction(
                amount=bill.amount,
                kind=bill.kind,
                note=f"Fixní {('příjem' if bill.kind == 'income' else 'výdaj')}: {bill.name}",
                payment_method=wallet.name,
                wallet_id=wallet.id,
                date=payload.last_paid,
                category_id=cat_id,
                user_id=user.id,
                recurring_bill_id=bill.id,
            )
            db.add(tx)

    elif not is_now_paid and was_paid_this_month:
        # Undo only this month's payment; earlier months stay paid
        month_start = today.replace(day=1)
        month_end = today.replace(day=monthrange(today.year, today.month)[1])
        txs = db.scalars(
            select(Transaction).where(
                Transaction.user_id == user.id,
                Transaction.recurring_bill_id == bill.id,
                Transaction.date >= month_start,
                Transaction.date <= month_end,
            )
        ).all()
        if any(tx.wallet_id is None for tx in txs):
            raise HTTPException(status_code=409, detail=NEEDS_WALLET_REVIEW)
        for tx in txs:
            shift_wallet_balance(db, user, tx.wallet_id, -signed_amount(tx.amount, tx.kind))
            db.delete(tx)

    bill.active = payload.active
    bill.last_paid = payload.last_paid
    refresh_user_balances(db, user)
    db.commit()
    db.refresh(bill)
    if bill.category_id:
        bill.category = db.get(Category, bill.category_id)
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


CZECH_MONTHS = [
    "leden", "únor", "březen", "duben", "květen", "červen",
    "červenec", "srpen", "září", "říjen", "listopad", "prosinec"
]
CZECH_MONTHS_SHORT = [
    "led", "úno", "bře", "dub", "kvě", "čvn",
    "čvc", "srp", "zář", "říj", "lis", "pro"
]
WEEKDAYS_CZ = ["Po", "Út", "St", "Čt", "Pá", "So", "Ne"]


@app.get("/api/stats/report", response_model=ReportOut)
def stats_report(
    period: str = Query(default="month", pattern="^(day|week|month|year|all)$"),
    ref_date: Optional[date] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    today = date.today()
    ref = ref_date or today

    if period == "day":
        start_date = ref
        end_date = ref
        prev_start_date = ref - timedelta(days=1)
        prev_end_date = prev_start_date
        period_label = f"{ref.day}. {CZECH_MONTHS[ref.month - 1]} {ref.year}"
    elif period == "week":
        start_date = ref - timedelta(days=ref.weekday())
        end_date = start_date + timedelta(days=6)
        prev_start_date = start_date - timedelta(days=7)
        prev_end_date = end_date - timedelta(days=7)
        week_num = ref.isocalendar()[1]
        period_label = f"{week_num}. týden {ref.year} ({start_date.day}.–{end_date.day}. {CZECH_MONTHS_SHORT[end_date.month - 1]})"
    elif period == "month":
        start_date = ref.replace(day=1)
        _, days_in_month = monthrange(ref.year, ref.month)
        end_date = ref.replace(day=days_in_month)
        prev_month_end = start_date - timedelta(days=1)
        prev_start_date = prev_month_end.replace(day=1)
        prev_end_date = prev_month_end
        period_label = f"{CZECH_MONTHS[ref.month - 1].capitalize()} {ref.year}"
    elif period == "year":
        start_date = ref.replace(month=1, day=1)
        end_date = ref.replace(month=12, day=31)
        prev_start_date = ref.replace(year=ref.year - 1, month=1, day=1)
        prev_end_date = ref.replace(year=ref.year - 1, month=12, day=31)
        period_label = f"Rok {ref.year}"
    else:
        earliest = db.scalar(
            select(func.min(Transaction.date)).where(Transaction.user_id == user.id)
        ) or ref
        start_date = earliest
        end_date = today
        prev_start_date = None
        prev_end_date = None
        period_label = "Celé období"

    txs = db.scalars(
        select(Transaction)
        .options(joinedload(Transaction.category))
        .where(
            Transaction.user_id == user.id,
            Transaction.date >= start_date,
            Transaction.date <= end_date,
        )
        .order_by(Transaction.date.asc(), Transaction.id.asc())
    ).unique().all()

    income = sum(t.amount for t in txs if t.kind == "income")
    expense = sum(t.amount for t in txs if t.kind == "expense")
    balance = income - expense
    tx_count = len(txs)

    prev_income = None
    prev_expense = None
    prev_balance = None
    if prev_start_date and prev_end_date:
        prev_txs = db.scalars(
            select(Transaction).where(
                Transaction.user_id == user.id,
                Transaction.date >= prev_start_date,
                Transaction.date <= prev_end_date,
            )
        ).all()
        prev_income = sum(t.amount for t in prev_txs if t.kind == "income")
        prev_expense = sum(t.amount for t in prev_txs if t.kind == "expense")
        prev_balance = prev_income - prev_expense

    elapsed_days = max(1, (min(end_date, today) - start_date).days + 1)
    daily_avg = math.floor(expense / elapsed_days)
    savings_rate = max(0, round(((income - expense) / income) * 100)) if income > 0 else 0

    from .schemas import DailyStat, CategoryShare, WalletReportItem, PaymentMethodShare, WeekdayStat, TopExpenseItem, WeeklyReportItem

    daily_series: list[DailyStat] = []
    if period in ("day", "week", "month"):
        curr = start_date
        while curr <= end_date:
            day_txs = [t for t in txs if t.date == curr]
            day_inc = sum(t.amount for t in day_txs if t.kind == "income")
            day_exp = sum(t.amount for t in day_txs if t.kind == "expense")
            lbl = WEEKDAYS_CZ[curr.weekday()] if period == "week" else str(curr.day)
            daily_series.append(
                DailyStat(
                    date=curr.isoformat(),
                    label=lbl,
                    income=day_inc,
                    expense=day_exp,
                    balance=day_inc - day_exp,
                )
            )
            curr += timedelta(days=1)
    elif period == "year":
        for m in range(1, 13):
            m_txs = [t for t in txs if t.date.month == m]
            m_inc = sum(t.amount for t in m_txs if t.kind == "income")
            m_exp = sum(t.amount for t in m_txs if t.kind == "expense")
            daily_series.append(
                DailyStat(
                    date=f"{ref.year}-{m:02d}-01",
                    label=CZECH_MONTHS_SHORT[m - 1].capitalize(),
                    income=m_inc,
                    expense=m_exp,
                    balance=m_inc - m_exp,
                )
            )
    else:
        curr = start_date.replace(day=1)
        end_month = end_date.replace(day=1)
        while curr <= end_month:
            m_txs = [t for t in txs if t.date.year == curr.year and t.date.month == curr.month]
            m_inc = sum(t.amount for t in m_txs if t.kind == "income")
            m_exp = sum(t.amount for t in m_txs if t.kind == "expense")
            daily_series.append(
                DailyStat(
                    date=curr.isoformat(),
                    label=f"{CZECH_MONTHS_SHORT[curr.month - 1]} {str(curr.year)[2:]}",
                    income=m_inc,
                    expense=m_exp,
                    balance=m_inc - m_exp,
                )
            )
            if curr.month == 12:
                curr = curr.replace(year=curr.year + 1, month=1)
            else:
                curr = curr.replace(month=curr.month + 1)

    future_txs = db.scalars(
        select(Transaction).where(
            Transaction.user_id == user.id,
            Transaction.date > end_date,
        )
    ).all()
    future_delta = sum(t.amount if t.kind == "income" else -t.amount for t in future_txs)
    closing_balance = user.wallet_balance - future_delta
    start_period_balance = closing_balance - balance

    cashflow_series: list[DailyStat] = []
    running = start_period_balance
    min_cf = running
    max_cf = running
    for pt in daily_series:
        running += pt.balance
        if running < min_cf:
            min_cf = running
        if running > max_cf:
            max_cf = running
        cashflow_series.append(
            DailyStat(
                date=pt.date,
                label=pt.label,
                income=pt.income,
                expense=pt.expense,
                balance=running,
            )
        )

    exp_cat_map: dict[str, dict] = {}
    for t in txs:
        if t.kind == "expense":
            c_name = t.category.name if t.category else "Bez kategorie"
            c_col = t.category.color if t.category else "zinc"
            if c_name not in exp_cat_map:
                exp_cat_map[c_name] = {"category": c_name, "color": c_col, "amount": 0, "count": 0}
            exp_cat_map[c_name]["amount"] += t.amount
            exp_cat_map[c_name]["count"] += 1

    expense_categories = [
        CategoryShare(
            category=v["category"],
            amount=v["amount"],
            color=v["color"],
            count=v["count"],
            percentage=round((v["amount"] / expense) * 100, 1) if expense > 0 else 0.0,
        )
        for v in sorted(exp_cat_map.values(), key=lambda x: x["amount"], reverse=True)
    ]

    inc_cat_map: dict[str, dict] = {}
    for t in txs:
        if t.kind == "income":
            c_name = t.category.name if t.category else "Bez kategorie"
            c_col = t.category.color if t.category else "emerald"
            if c_name not in inc_cat_map:
                inc_cat_map[c_name] = {"category": c_name, "color": c_col, "amount": 0, "count": 0}
            inc_cat_map[c_name]["amount"] += t.amount
            inc_cat_map[c_name]["count"] += 1

    income_sources = [
        CategoryShare(
            category=v["category"],
            amount=v["amount"],
            color=v["color"],
            count=v["count"],
            percentage=round((v["amount"] / income) * 100, 1) if income > 0 else 0.0,
        )
        for v in sorted(inc_cat_map.values(), key=lambda x: x["amount"], reverse=True)
    ]

    user_wallets = sync_user_wallets_and_balance(db, user)
    wallet_report: list[WalletReportItem] = []
    for w in user_wallets:
        w_txs = [t for t in txs if t.wallet_id == w.id]
        w_mov = sum(t.amount if t.kind == "income" else -t.amount for t in w_txs)
        wallet_report.append(
            WalletReportItem(
                id=w.id,
                name=w.name,
                color=w.color or "blue",
                current_balance=w.balance,
                movement=w_mov,
            )
        )

    pm_map: dict[str, int] = {}
    for t in txs:
        if t.kind == "expense":
            pm = t.payment_method or "Karta"
            pm_map[pm] = pm_map.get(pm, 0) + t.amount
    payment_methods = [
        PaymentMethodShare(
            name=k,
            amount=v,
            percentage=round((v / expense) * 100, 1) if expense > 0 else 0.0,
        )
        for k, v in sorted(pm_map.items(), key=lambda x: x[1], reverse=True)
    ]

    weekday_counts = {i: 0 for i in range(7)}
    curr_d = start_date
    while curr_d <= min(end_date, today):
        weekday_counts[curr_d.weekday()] += 1
        curr_d += timedelta(days=1)

    weekday_totals = {i: 0 for i in range(7)}
    for t in txs:
        if t.kind == "expense":
            weekday_totals[t.date.weekday()] += t.amount

    weekday_averages = [
        WeekdayStat(
            day=WEEKDAYS_CZ[i],
            amount=round(weekday_totals[i] / max(1, weekday_counts[i])),
        )
        for i in range(7)
    ]

    exp_txs = [t for t in txs if t.kind == "expense"]
    exp_txs.sort(key=lambda x: x.amount, reverse=True)
    top_expenses = [
        TopExpenseItem(
            id=t.id,
            amount=t.amount,
            note=t.note or (t.category.name if t.category else "Výdaj"),
            category=t.category.name if t.category else "Bez kategorie",
            color=t.category.color if t.category else "zinc",
            date=t.date.isoformat(),
            payment_method=t.payment_method or "Karta",
        )
        for t in exp_txs[:5]
    ]

    weekly_expenses: list[WeeklyReportItem] = []
    if period in ("month", "all", "year"):
        num_weeks = max(1, math.ceil((end_date - start_date).days / 7))
        for w_idx in range(min(5, num_weeks)):
            w_start = start_date + timedelta(days=w_idx * 7)
            w_end = min(end_date, w_start + timedelta(days=6))
            if w_start > today:
                break
            w_amt = sum(t.amount for t in txs if t.kind == "expense" and w_start <= t.date <= w_end)
            weekly_expenses.append(
                WeeklyReportItem(
                    week=f"{w_start.day}.–{w_end.day}. {CZECH_MONTHS_SHORT[w_end.month - 1]}",
                    amount=w_amt,
                )
            )
    else:
        for weeks_ago in range(3, -1, -1):
            w_start = today - timedelta(days=today.weekday() + 7 * weeks_ago)
            w_end = today if weeks_ago == 0 else w_start + timedelta(days=6)
            w_amt = db.scalar(
                select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                    Transaction.user_id == user.id,
                    Transaction.kind == "expense",
                    Transaction.date >= w_start,
                    Transaction.date <= w_end,
                )
            ) or 0
            weekly_expenses.append(
                WeeklyReportItem(
                    week=f"{w_start.day}.{w_start.month}.",
                    amount=w_amt,
                )
            )

    return ReportOut(
        period=period,
        period_label=period_label,
        start_date=start_date.isoformat(),
        end_date=end_date.isoformat(),
        income=income,
        expense=expense,
        balance=balance,
        prev_income=prev_income,
        prev_expense=prev_expense,
        prev_balance=prev_balance,
        daily_avg=daily_avg,
        tx_count=tx_count,
        savings_rate=savings_rate,
        current_total_balance=user.wallet_balance,
        closing_balance=closing_balance,
        min_cashflow=min_cf,
        max_cashflow=max_cf,
        daily_series=daily_series,
        cashflow_series=cashflow_series,
        expense_categories=expense_categories,
        income_sources=income_sources,
        wallets=wallet_report,
        payment_methods=payment_methods,
        weekday_averages=weekday_averages,
        top_expenses=top_expenses,
        weekly_expenses=weekly_expenses,
    )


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


DEFAULT_PUSH_TIMEZONE = "Europe/Prague"


def in_quiet_hours(sub: PushSubscription, now: datetime) -> bool:
    start, end = sub.quiet_start, sub.quiet_end
    if not start or not end or start == end:
        return False
    try:
        tz = ZoneInfo(sub.timezone or DEFAULT_PUSH_TIMEZONE)
    except Exception:
        tz = ZoneInfo(DEFAULT_PUSH_TIMEZONE)
    local = now.astimezone(tz).strftime("%H:%M")
    if start < end:
        return start <= local < end
    return local >= start or local < end  # window crosses midnight, e.g. 22:00–07:00


def push_targets(subs: list[PushSubscription], origin_device_id: Optional[str] = None) -> list[PushSubscription]:
    """Devices that should buzz: not the one that caused the event, and not in quiet hours."""
    now = datetime.now(dt_timezone.utc)
    return [
        s for s in subs
        if not (origin_device_id and s.device_id == origin_device_id) and not in_quiet_hours(s, now)
    ]


def deliver_push(
    targets: list[PushSubscription], title: str, body: str, url: str, tag: str, expired_ids: list[int]
) -> list[PushSubscription]:
    """Sends one notification to each target; returns the ones it reached."""
    delivered = []
    for s in targets:
        success, is_expired = send_web_push(
            endpoint=s.endpoint, p256dh=s.p256dh, auth=s.auth, title=title, body=body, url=url, tag=tag
        )
        if success:
            delivered.append(s)
        elif is_expired:
            expired_ids.append(s.id)
    return delivered


def attach_notices(response: Response, notices: list[dict]) -> None:
    """Hands in-app notices to the originating device; header values must be ASCII."""
    if notices:
        response.headers["X-Notices"] = quote(json.dumps(notices, ensure_ascii=False))


def check_and_send_budget_and_daily_limit_push(
    db: Session,
    user: User,
    target_date: Union[date, str],
    category_id: Optional[int] = None,
    origin_device_id: Optional[str] = None,
) -> list[dict]:
    """Pushes spending alerts to the user's other devices.

    The device that caused the change is skipped; the alerts are returned so the caller can
    show them in-app on that device instead.
    """
    if isinstance(target_date, str):
        try:
            target_date = date.fromisoformat(target_date)
        except Exception:
            target_date = date.today()

    subs = db.scalars(
        select(PushSubscription).where(
            PushSubscription.user_id == user.id,
            or_(PushSubscription.notify_daily_limit.is_(True), PushSubscription.notify_daily_limit.is_(None)),
        )
    ).all()
    targets = push_targets(subs, origin_device_id)
    print(f"[Push Debug] check_and_send_budget_and_daily_limit_push user={user.id}, cat={category_id}, target_date={target_date}, subs_count={len(subs)}, targets={len(targets)}")

    today = date.today()
    total_days_in_month = monthrange(today.year, today.month)[1]
    start_of_month = today.replace(day=1)
    end_of_month = today.replace(day=total_days_in_month)
    expired_ids: list[int] = []
    alerts: list[dict] = []
    cat_alert_sent = False

    # 1. Check category budget limit
    if category_id:
        category = db.get(Category, category_id)
        budget = db.scalar(
            select(BudgetLimit).where(
                BudgetLimit.user_id == user.id,
                BudgetLimit.category_id == category_id,
            )
        )
        # Fallback to match by category name or keyword (e.g. 'Menza & Obědy' vs 'Menza a jídlo')
        if not budget and category:
            similar_cats = db.scalars(
                select(Category).where(
                    Category.user_id == user.id,
                    Category.kind == "expense",
                )
            ).all()
            target_norm = category.name.lower().replace("&", "a").replace("  ", " ").strip()
            for c in similar_cats:
                if c.id != category_id:
                    c_norm = c.name.lower().replace("&", "a").replace("  ", " ").strip()
                    if c_norm == target_norm or ("menza" in c_norm and "menza" in target_norm):
                        alt_b = db.scalar(
                            select(BudgetLimit).where(
                                BudgetLimit.user_id == user.id,
                                BudgetLimit.category_id == c.id,
                            )
                        )
                        if alt_b:
                            budget = alt_b
                            print(f"[Push Debug] Matched budget limit via similar category: {c.name} (id={c.id})")
                            break

        if budget and budget.monthly_limit > 0:
            cat_name = category.name if category else "Kategorie"
            month_spent = db.scalar(
                select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                    Transaction.user_id == user.id,
                    Transaction.category_id == category_id,
                    Transaction.kind == "expense",
                    Transaction.date >= start_of_month,
                    Transaction.date <= end_of_month,
                )
            ) or 0

            today_cat_spent = db.scalar(
                select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                    Transaction.user_id == user.id,
                    Transaction.category_id == category_id,
                    Transaction.kind == "expense",
                    Transaction.date == target_date,
                )
            ) or 0

            daily_cat_lim = math.floor(budget.monthly_limit / total_days_in_month)
            print(f"[Push Debug] Category '{cat_name}': month_spent={month_spent}/{budget.monthly_limit}, today_spent={today_cat_spent}/{daily_cat_lim}")

            # Case A: Monthly budget exceeded
            if month_spent > budget.monthly_limit:
                over = month_spent - budget.monthly_limit
                cat_title = f"⚠️ Překročen měsíční rozpočet: {cat_name}"
                cat_body = f"V kategorii {cat_name} jsi vyčerpal {month_spent} Kč z měsíčního limitu {budget.monthly_limit} Kč (+{over} Kč nad limit)."
                deliver_push(targets, cat_title, cat_body, "/rozpocty", f"budget-limit-month-{budget.category_id}", expired_ids)
                alerts.append({"title": cat_title, "body": cat_body, "url": "/rozpocty"})
                cat_alert_sent = True

            # Case B: Daily budget for category exceeded (if monthly limit alert not triggered)
            elif daily_cat_lim > 0 and today_cat_spent > daily_cat_lim:
                over = today_cat_spent - daily_cat_lim
                cat_title = f"⚠️ Překročen denní rozpočet: {cat_name}"
                cat_body = f"V kategorii {cat_name} jsi dnes utratil {today_cat_spent} Kč z doporučených {daily_cat_lim} Kč (+{over} Kč nad denní limit)."
                deliver_push(targets, cat_title, cat_body, "/rozpocty", f"budget-limit-daily-{budget.category_id}", expired_ids)
                alerts.append({"title": cat_title, "body": cat_body, "url": "/rozpocty"})
                cat_alert_sent = True

    # 2. Check overall safe daily limit (if target_date == today and no category alert was just sent)
    if target_date == today and not cat_alert_sent:
        balance = user.wallet_balance
        bills = db.scalars(
            select(RecurringBill).where(
                RecurringBill.user_id == user.id, RecurringBill.active.is_(True)
            )
        ).all()
        unpaid = sum(
            bill.amount
            for bill in bills
            if getattr(bill, "kind", "expense") == "expense"
            and (bill.last_paid is None or (bill.last_paid.year, bill.last_paid.month) != (today.year, today.month))
        )
        unpaid_income = sum(
            bill.amount
            for bill in bills
            if getattr(bill, "kind", "expense") == "income"
            and (bill.last_paid is None or (bill.last_paid.year, bill.last_paid.month) != (today.year, today.month))
        )
        remaining_days = max(1, total_days_in_month - today.day + 1)
        expected_inc = (getattr(user, "expected_income", 0) or 0) + unpaid_income
        daily_limit = math.floor((balance - unpaid + expected_inc) / remaining_days)

        today_spent = db.scalar(
            select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                Transaction.user_id == user.id,
                Transaction.kind == "expense",
                Transaction.date == today,
            )
        ) or 0

        print(f"[Push Debug] Overall safe daily limit: today_spent={today_spent}/{daily_limit}")
        if (daily_limit > 0 and today_spent > daily_limit) or (daily_limit <= 0 and today_spent > 0):
            over = today_spent - max(0, daily_limit)
            title = "⚠️ Překročen denní limit"
            if daily_limit > 0:
                body = f"Dnes jsi utratil celkem {today_spent} Kč z doporučeného limitu {daily_limit} Kč (+{over} Kč nad limit)."
            else:
                body = f"Dnes jsi utratil celkem {today_spent} Kč, ačkoliv tvůj doporučený denní limit je vyčerpaný (0 Kč)."

            # Once per device per day: later expenses the same day don't re-alert
            fresh = [s for s in targets if s.last_daily_limit_notified != today]
            for s in deliver_push(fresh, title, body, "/", "daily-limit-alert", expired_ids):
                s.last_daily_limit_notified = today
            alerts.append({"title": title, "body": body, "url": "/"})

    if expired_ids:
        db.execute(delete(PushSubscription).where(PushSubscription.id.in_(expired_ids)))
    db.commit()

    # The originating device switched these alerts off: no in-app copy either
    muted = origin_device_id and db.scalar(
        select(PushSubscription.id).where(
            PushSubscription.user_id == user.id,
            PushSubscription.device_id == origin_device_id,
            PushSubscription.notify_daily_limit.is_(False),
        )
    )
    return [] if muted else alerts


def check_and_send_daily_limit_push(db: Session, user: User, target_date: date) -> None:
    check_and_send_budget_and_daily_limit_push(db, user, target_date)


def check_and_send_recurring_bills_push(db: Session, user: User) -> list[str]:
    today = date.today()
    subs = db.scalars(
        select(PushSubscription).where(
            PushSubscription.user_id == user.id,
            or_(PushSubscription.notify_recurring_bills.is_(True), PushSubscription.notify_recurring_bills.is_(None)),
        )
    ).all()
    # Reminders aren't caused by the user's own action, so every device gets them,
    # including the one that triggered the check (quiet hours still apply).
    subs = push_targets(subs)
    print(f"[Push Debug] check_and_send_recurring_bills_push user={user.id}, subs_count={len(subs)}")
    if not subs:
        return []

    bills = db.scalars(
        select(RecurringBill).where(
            RecurringBill.user_id == user.id,
            RecurringBill.active.is_(True),
            RecurringBill.kind == "expense",
        )
    ).all()

    notified: list[str] = []
    expired_ids: list[int] = []
    bills_to_update: list[RecurringBill] = []

    for bill in bills:
        # Check if already paid this month
        if bill.last_paid and (bill.last_paid.year, bill.last_paid.month) == (today.year, today.month):
            continue

        # Daily deduplication: only notify once per day for each bill!
        if bill.last_notified_date == today:
            print(f"[Push Debug] Bill '{bill.name}' (id={bill.id}) already notified today ({today}), skipping")
            continue

        # Calculate exact days ahead
        total_days_this_month = monthrange(today.year, today.month)[1]
        bill_day = min(bill.due_day, total_days_this_month)
        due_this_month = date(today.year, today.month, bill_day)
        diff = (due_this_month - today).days

        if diff < 0:
            # Check next month's due date
            next_m_year = today.year + (1 if today.month == 12 else 0)
            next_m_month = 1 if today.month == 12 else today.month + 1
            max_d = monthrange(next_m_year, next_m_month)[1]
            due_next_month = date(next_m_year, next_m_month, min(bill.due_day, max_d))
            diff = (due_next_month - today).days

        if diff in (0, 1, 2):
            if diff == 0:
                when_str = "dnes"
            elif diff == 1:
                when_str = "zítra"
            else:
                when_str = "za 2 dny"

            title = f"📅 Blíží se platba: {bill.name}"
            body = f"Platba {bill.amount} Kč ({bill.name}) je splatná {when_str}. Zkontroluj stav financí."

            if deliver_push(subs, title, body, "/rozpocty", f"bill-due-{bill.id}", expired_ids):
                bill.last_notified_date = today
                bills_to_update.append(bill)
                notified.append(f"{bill.name} ({when_str})")
                print(f"[Push Debug] Bill '{bill.name}' notified for {when_str}, marked last_notified_date={today}")

    if expired_ids:
        db.execute(delete(PushSubscription).where(PushSubscription.id.in_(expired_ids)))

    if bills_to_update or expired_ids:
        db.commit()

    return notified


@app.get("/api/notifications/vapid-public-key", response_model=VapidPublicKeyOut)
def get_vapid_key():
    return VapidPublicKeyOut(public_key=get_vapid_public_key())


def this_device_subscription(db: Session, user: User, device_id: Optional[str]) -> Optional[PushSubscription]:
    if not device_id:
        return None
    return db.scalar(
        select(PushSubscription).where(PushSubscription.user_id == user.id, PushSubscription.device_id == device_id)
    )


def push_settings_out(sub: Optional[PushSubscription]) -> PushSettingsOut:
    if sub is None:
        return PushSettingsOut(subscribed=False)
    return PushSettingsOut(
        subscribed=True,
        notify_daily_limit=sub.notify_daily_limit,
        notify_recurring_bills=sub.notify_recurring_bills,
        quiet_start=sub.quiet_start,
        quiet_end=sub.quiet_end,
    )


@app.get("/api/notifications/settings", response_model=PushSettingsOut)
def get_push_settings(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    device_id: Optional[str] = Depends(get_device_id),
):
    # Settings are per device; clients without a device id get the account's first row
    if device_id:
        return push_settings_out(this_device_subscription(db, user, device_id))
    return push_settings_out(
        db.scalar(select(PushSubscription).where(PushSubscription.user_id == user.id).order_by(PushSubscription.id))
    )


@app.put("/api/notifications/settings", response_model=PushSettingsOut)
def update_push_settings(
    payload: PushSettingsUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    device_id: Optional[str] = Depends(get_device_id),
):
    if device_id:
        sub = this_device_subscription(db, user, device_id)
        subs = [sub] if sub else []
    else:
        subs = db.scalars(select(PushSubscription).where(PushSubscription.user_id == user.id)).all()
    fields = payload.model_fields_set
    for s in subs:
        if payload.notify_daily_limit is not None:
            s.notify_daily_limit = payload.notify_daily_limit
        if payload.notify_recurring_bills is not None:
            s.notify_recurring_bills = payload.notify_recurring_bills
        if "quiet_start" in fields or "quiet_end" in fields:
            s.quiet_start = payload.quiet_start
            s.quiet_end = payload.quiet_end
        if payload.timezone:
            s.timezone = payload.timezone
    db.commit()
    return push_settings_out(subs[0] if subs else None)


@app.post("/api/notifications/subscribe", response_model=PushSettingsOut)
def subscribe_push(
    payload: PushSubscribeRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if payload.device_id:
        # One row per device: drop this device's rotated endpoints, plus legacy rows saved
        # before devices had ids (live devices re-enroll with an id on their next launch).
        db.execute(
            delete(PushSubscription).where(
                PushSubscription.user_id == user.id,
                PushSubscription.endpoint != payload.endpoint,
                or_(PushSubscription.device_id == payload.device_id, PushSubscription.device_id.is_(None)),
            )
        )
    sub = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == payload.endpoint))
    if sub is None:
        sub = PushSubscription(endpoint=payload.endpoint)
        db.add(sub)
    # The client sends this device's own preferences, so each device keeps its own settings
    sub.user_id = user.id
    sub.device_id = payload.device_id or sub.device_id
    sub.p256dh = payload.keys.p256dh
    sub.auth = payload.keys.auth
    sub.notify_daily_limit = payload.notify_daily_limit
    sub.notify_recurring_bills = payload.notify_recurring_bills
    sub.quiet_start = payload.quiet_start
    sub.quiet_end = payload.quiet_end
    sub.timezone = payload.timezone or sub.timezone
    db.commit()
    return push_settings_out(sub)


@app.post("/api/notifications/unsubscribe")
def unsubscribe_push(
    payload: dict,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    endpoint = payload.get("endpoint")
    if endpoint:
        db.execute(
            delete(PushSubscription).where(
                PushSubscription.user_id == user.id, PushSubscription.endpoint == endpoint
            )
        )
        db.commit()
    return {"status": "unsubscribed"}


@app.post("/api/notifications/test", response_model=PushTestResponse)
def test_push_notification(
    type: str = Query("general"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    device_id: Optional[str] = Depends(get_device_id),
):
    # A test checks this device; quiet hours and the skip-the-sender rule don't apply
    own = this_device_subscription(db, user, device_id)
    subs = [own] if own else db.scalars(select(PushSubscription).where(PushSubscription.user_id == user.id)).all()
    if not subs:
        raise HTTPException(
            status_code=400,
            detail="Nemáš aktivní žádné odběry notifikací v tomto prohlížeči. Povol notifikace v nastavení.",
        )

    sent = 0
    expired_ids = []

    tests_to_send = []
    if type == "limit":
        tests_to_send.append({
            "title": "⚠️ Test: Překročení rozpočtu",
            "body": "V kategorii Jídlo jsi překročil limit o 350 Kč (utraceno 2 350 Kč z měsíčního limitu 2 000 Kč).",
            "url": "/rozpocty",
            "tag": "test-limit-notification",
        })
    elif type == "bill":
        tests_to_send.append({
            "title": "📅 Test: Blížící se fixní platba",
            "body": "Pravidelná platba 4 500 Kč (Kolej / Nájem) je splatná zítra. Zkontroluj stav financí.",
            "url": "/rozpocty",
            "tag": "test-bill-notification",
        })
    else:
        tests_to_send.append({
            "title": "Campusello · Test oznámení",
            "body": "🔔 Notifikace fungují skvěle! Budeš dostávat upozornění na limit i blížící se platby.",
            "url": "/",
            "tag": "test-notification",
        })

    for item in tests_to_send:
        for s in subs:
            success, is_expired = send_web_push(
                endpoint=s.endpoint,
                p256dh=s.p256dh,
                auth=s.auth,
                title=item["title"],
                body=item["body"],
                url=item["url"],
                tag=item["tag"],
            )
            if success:
                sent += 1
            elif is_expired:
                expired_ids.append(s.id)

    if expired_ids:
        db.execute(delete(PushSubscription).where(PushSubscription.id.in_(expired_ids)))
        db.commit()

    if sent == 0:
        return PushTestResponse(
            status="error",
            count=0,
            detail="Nepodařilo se doručit zprávu na zaregistrovaná zařízení. Zkus notifikace znovu povolit.",
        )

    return PushTestResponse(
        status="ok",
        count=sent,
        detail=f"Testovací notifikace byla úspěšně odeslána na {sent} zařízení.",
    )


@app.post("/api/notifications/check-recurring")
def check_recurring_bills_endpoint(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    notified = check_and_send_recurring_bills_push(db, user)
    return {"notified": notified, "count": len(notified)}
