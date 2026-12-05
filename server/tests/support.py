"""Imports the real application once, against a throwaway database, for the API tests."""
import atexit
import os
import secrets
import shutil
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="campusello-tests-"))
atexit.register(shutil.rmtree, _TMP, True)
# Set before app.main is imported: it reads them, and migrates the database, at import time.
os.environ.update({
    "DATABASE_URL": f"sqlite:///{_TMP / 'test.db'}",
    "UPLOAD_DIR": str(_TMP / "uploads"),
    "VAPID_KEYS_FILE": str(_TMP / "vapid_keys.json"),
    "JWT_SECRET": secrets.token_urlsafe(48),
    "ALLOWED_EMAILS": "",
    "ALLOW_PUBLIC_REGISTRATION": "true",
    "GOOGLE_CLIENT_ID": "test-client.apps.googleusercontent.com",
})
os.environ.pop("APP_ENV", None)

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models import Transaction, User, Wallet  # noqa: E402
from app.ratelimit import ALL_LIMITERS  # noqa: E402

client = TestClient(main.app)
PASSWORD = "correct horse battery"


def reset_limits() -> None:
    for limiter in ALL_LIMITERS:
        limiter.clear()


class Account:
    """A freshly registered user with the default wallets and categories."""

    def __init__(self):
        reset_limits()
        self.email = f"user-{secrets.token_hex(6)}@example.com"
        response = client.post(
            "/api/auth/register", json={"name": "Test", "email": self.email, "password": PASSWORD}
        )
        assert response.status_code == 201, response.text
        with SessionLocal() as db:
            self.id = db.query(User.id).filter(User.email == self.email).scalar()
        self.headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
        self.wallets = {w["name"]: w["id"] for w in self.get("/api/wallets").json()}
        categories = self.get("/api/categories").json()
        self.expense_category = next(c["id"] for c in categories if c["kind"] == "expense")
        self.income_category = next(c["id"] for c in categories if c["kind"] == "income")

    def get(self, url, **kwargs):
        return client.get(url, headers=self.headers, **kwargs)

    def post(self, url, **kwargs):
        return client.post(url, headers=self.headers, **kwargs)

    def put(self, url, **kwargs):
        return client.put(url, headers=self.headers, **kwargs)

    def patch(self, url, **kwargs):
        return client.patch(url, headers=self.headers, **kwargs)

    def delete(self, url, **kwargs):
        return client.delete(url, headers=self.headers, **kwargs)

    def create_wallet(self, name, balance=0):
        response = self.post("/api/wallets", json={"name": name, "balance": balance})
        assert response.status_code == 201, response.text
        self.wallets[name] = response.json()["id"]
        return response.json()["id"]

    def set_balance(self, wallet_id, balance):
        wallet = self.wallet(wallet_id)
        response = self.put(f"/api/wallets/{wallet_id}", json={
            "name": wallet.name, "balance": balance, "color": wallet.color,
            "icon": wallet.icon, "is_default": wallet.is_default,
        })
        assert response.status_code == 200, response.text

    def transaction_body(self, amount=100, kind="expense", wallet=None, payment_method=None, **extra):
        body = {
            "amount": amount,
            "kind": kind,
            "note": "test",
            "date": "2026-12-01",
            "category_id": self.expense_category if kind == "expense" else self.income_category,
        }
        if wallet is not None:
            body["wallet_id"] = wallet
        if payment_method is not None:
            body["payment_method"] = payment_method
        body.update(extra)
        return body

    def add(self, **kwargs):
        response = self.post("/api/transactions", json=self.transaction_body(**kwargs))
        assert response.status_code == 201, response.text
        return response.json()

    # Read straight from the database, not through the API under test.
    def wallet(self, wallet_id) -> Wallet:
        with SessionLocal() as db:
            return db.get(Wallet, wallet_id)

    def balances(self) -> dict:
        with SessionLocal() as db:
            return {w.name: w.balance for w in db.query(Wallet).filter(Wallet.user_id == self.id)}

    def user(self) -> User:
        with SessionLocal() as db:
            return db.get(User, self.id)

    def transaction(self, transaction_id) -> Transaction:
        with SessionLocal() as db:
            return db.get(Transaction, transaction_id)

    def assert_user_totals_match_wallets(self, case):
        user, balances = self.user(), self.balances()
        case.assertEqual(user.wallet_balance, sum(balances.values()))
        case.assertEqual(user.card_balance, balances.get("Hlavní účet"))
        case.assertEqual(user.cash_balance, balances.get("Hotovost", 0))
