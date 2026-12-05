"""Existing transactions are linked to wallets once, conservatively, and nothing else changes."""
import importlib.util
import os
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1] / "app"
HAS_APP_DEPENDENCIES = all(
    importlib.util.find_spec(name) for name in ("fastapi", "sqlalchemy", "dotenv", "pwdlib")
)

# transactions as it was before wallet_id existed
OLD_TRANSACTIONS_DDL = """
CREATE TABLE transactions (
    id INTEGER PRIMARY KEY,
    amount INTEGER NOT NULL,
    kind VARCHAR(10) NOT NULL,
    note VARCHAR(160) NOT NULL,
    payment_method VARCHAR(20) NOT NULL,
    date DATE NOT NULL,
    category_id INTEGER NOT NULL REFERENCES categories(id),
    user_id INTEGER REFERENCES users(id),
    recurring_bill_id INTEGER REFERENCES recurring_bills(id)
)
"""


class MatchWalletIdTest(unittest.TestCase):
    def test_rules(self):
        from app.wallet_links import match_wallet_id

        standard = [(1, "Hlavní účet"), (2, "Hotovost"), (3, "Revolut")]
        cases = [
            ("Hlavní účet", standard, 1), (" hlavní ÚČET ", standard, 1), ("Karta", standard, 1),
            ("card", standard, 1), ("Hotovost", standard, 2), ("cash", standard, 2),
            ("Revolut", standard, 3), ("Unknown", standard, None), ("", standard, None),
            (None, standard, None), ("Karta", [], None),
            # Exact name beats alias
            ("Karta", [(1, "Hlavní účet"), (5, "Karta")], 5),
            # Alias with two candidates is ambiguous
            ("card", [(1, "Hlavní účet"), (5, "Karta")], None),
            # Two wallets with the same name are ambiguous, and no alias is tried instead
            ("Hotovost", [(2, "Hotovost"), (6, "hotovost "), (7, "cash")], None),
            # An unrelated wallet is never a fallback, default or not
            ("Hotovost", [(1, "Hlavní účet")], None),
        ]
        for name, wallets, expected in cases:
            with self.subTest(name=name, wallets=wallets):
                self.assertEqual(match_wallet_id(name, wallets), expected)


@unittest.skipUnless(HAS_APP_DEPENDENCIES, "server requirements are not installed")
class StartupMigrationTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        shutil.copytree(APP_DIR, self.root / "app", ignore=shutil.ignore_patterns("__pycache__"))
        self.db_path = self.root / "budget.db"
        self.build_old_database()

    def build_old_database(self):
        # Every table but transactions from the current models, in a separate process so this
        # one keeps the app package the other tests imported
        create_tables = (
            "from app.database import Base, engine; import app.models; "
            "Base.metadata.create_all(engine, tables=[t for n, t in Base.metadata.tables.items() if n != 'transactions'])"
        )
        result = subprocess.run(
            [sys.executable, "-c", create_tables], cwd=self.root, capture_output=True, text=True, timeout=60,
            env={"PATH": os.environ.get("PATH", ""), "DATABASE_URL": f"sqlite:///{self.db_path}"},
        )
        self.assertEqual(result.returncode, 0, result.stderr)

        db = sqlite3.connect(self.db_path)
        db.execute(OLD_TRANSACTIONS_DDL)
        users = {1: "one@example.com", 2: "two@example.com"}
        for user_id, email in users.items():
            db.execute(
                "INSERT INTO users (id, email, password_hash, wallet_balance, card_balance, cash_balance, "
                "name, university, study_program, expected_income, categories_seeded) "
                "VALUES (?, ?, 'x', 123, 456, 789, 'U', '', '', 0, 1)", (user_id, email))
        db.execute("INSERT INTO categories (id, name, kind, color, is_fixed, user_id) VALUES (1, 'Jídlo', 'expense', 'zinc', 0, 1)")
        db.execute("INSERT INTO categories (id, name, kind, color, is_fixed, user_id) VALUES (2, 'Jídlo', 'expense', 'zinc', 0, 2)")
        wallets = [
            # id, user, name, balance (set by hand, unrelated to the transactions), default
            (10, 1, "Hlavní účet", 5000, 1), (11, 1, "Hotovost", 300, 0), (12, 1, "Revolut", 777, 0),
            (20, 2, "Karta", 100, 1), (21, 2, "Hlavní účet", 200, 0), (22, 2, "Hotovost", 300, 0),
            (23, 2, "hotovost ", 400, 0), (24, 2, "Spořák", 500, 0),
        ]
        db.executemany(
            "INSERT INTO wallets (id, user_id, name, balance, color, icon, is_default) VALUES (?, ?, ?, ?, 'blue', 'wallet', ?)",
            wallets)
        self.expected = {
            # id: (user, payment_method, expected wallet_id)
            100: (1, "Karta", 10), 101: (1, "Hlavní účet", 10), 102: (1, "Hotovost", 11),
            103: (1, "Revolut", 12), 104: (1, "Stará karta", None), 105: (1, "", None),
            106: (1, "Spořák", None),  # another user's wallet name
            200: (2, "Karta", 20), 201: (2, "Hlavní účet", 21), 202: (2, "card", None),
            203: (2, "Hotovost", None), 204: (2, "Spořák", 24), 205: (2, "cash", None),
        }
        for tx_id, (user_id, method, _) in self.expected.items():
            db.execute(
                "INSERT INTO transactions (id, amount, kind, note, payment_method, date, category_id, user_id) "
                "VALUES (?, ?, 'expense', 'n', ?, '2025-01-01', ?, ?)",
                (tx_id, tx_id, method, user_id, user_id))
        db.commit()
        db.close()
        self.before = self.snapshot()

    def snapshot(self):
        db = sqlite3.connect(self.db_path)
        try:
            return {
                "wallets": db.execute("SELECT id, user_id, name, balance, is_default FROM wallets ORDER BY id").fetchall(),
                "users": db.execute("SELECT id, wallet_balance, card_balance, cash_balance FROM users ORDER BY id").fetchall(),
                "transactions": db.execute(
                    "SELECT id, amount, kind, note, payment_method, date, category_id, user_id FROM transactions ORDER BY id"
                ).fetchall(),
            }
        finally:
            db.close()

    def wallet_links(self):
        db = sqlite3.connect(self.db_path)
        try:
            return dict(db.execute("SELECT id, wallet_id FROM transactions").fetchall())
        finally:
            db.close()

    def start_app(self):
        env = {
            "PATH": os.environ.get("PATH", ""),
            "DATABASE_URL": f"sqlite:///{self.db_path}",
            "UPLOAD_DIR": str(self.root / "uploads"),
            "VAPID_KEYS_FILE": str(self.root / "vapid_keys.json"),
            "JWT_SECRET": secrets.token_urlsafe(48),
            "ALLOWED_EMAILS": "one@example.com",
        }
        result = subprocess.run(
            [sys.executable, "-c", "import app.main"], cwd=self.root, env=env,
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_links_unambiguous_rows_and_changes_nothing_else(self):
        output = self.start_app()
        self.assertIn("Linked 7 transactions to wallets; 6 left without a wallet for review", output)
        self.assertEqual(self.wallet_links(), {tx: wallet for tx, (_, _, wallet) in self.expected.items()})
        self.assertEqual(self.snapshot(), self.before)
        backups = list(self.root.glob("budget.db.pre-wallet-links-*.bak"))
        self.assertEqual(len(backups), 1)
        backup = sqlite3.connect(backups[0])
        try:
            columns = {row[1] for row in backup.execute("PRAGMA table_info(transactions)")}
        finally:
            backup.close()
        self.assertNotIn("wallet_id", columns)

    def test_runs_once_and_never_guesses_later(self):
        self.start_app()
        links = self.wallet_links()
        # A wallet created later under an old name is not the wallet those rows moved
        db = sqlite3.connect(self.db_path)
        db.execute("INSERT INTO wallets (user_id, name, balance, color, icon, is_default) VALUES (1, 'Stará karta', 0, 'blue', 'wallet', 0)")
        db.commit()
        db.close()
        output = self.start_app()
        self.assertNotIn("Linked", output)
        self.assertEqual(self.wallet_links(), links)
        self.assertEqual(len(list(self.root.glob("budget.db.pre-wallet-links-*.bak"))), 1)


if __name__ == "__main__":
    unittest.main()
