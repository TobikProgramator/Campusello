"""Older databases have a UNIQUE index on categories.name; startup must still give each user their own copies."""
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


@unittest.skipUnless(HAS_APP_DEPENDENCIES, "server requirements are not installed")
class UniqueCategoryNameIndexTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        shutil.copytree(APP_DIR, self.root / "app", ignore=shutil.ignore_patterns("__pycache__"))
        self.db_path = self.root / "budget.db"
        self.env = {
            "PATH": os.environ.get("PATH", ""),
            "DATABASE_URL": f"sqlite:///{self.db_path}",
            "UPLOAD_DIR": str(self.root / "uploads"),
            "VAPID_KEYS_FILE": str(self.root / "vapid_keys.json"),
            "JWT_SECRET": secrets.token_urlsafe(48),
            "ALLOWED_EMAILS": "one@example.com",
        }
        self.run_python(
            "from app.database import Base, engine; import app.models; Base.metadata.create_all(engine)"
        )
        db = sqlite3.connect(self.db_path)
        # The index as the original model (name: unique=True, index=True) created it
        db.execute("DROP INDEX ix_categories_name")
        db.execute("CREATE UNIQUE INDEX ix_categories_name ON categories (name)")
        db.execute("INSERT INTO categories (id, name, kind, color, is_fixed, user_id) VALUES (1, 'Potraviny', 'expense', 'rose', 0, NULL)")
        for user_id in (1, 2):
            db.execute(
                "INSERT INTO users (id, email, password_hash, wallet_balance, card_balance, cash_balance, "
                "name, university, study_program, expected_income, categories_seeded) "
                "VALUES (?, ?, 'x', 0, 0, 0, 'U', '', '', 0, 0)", (user_id, f"user{user_id}@example.com"))
            db.execute(
                "INSERT INTO transactions (id, amount, kind, note, payment_method, date, category_id, user_id) "
                "VALUES (?, 100, 'expense', 'n', 'Karta', '2025-01-01', 1, ?)", (user_id, user_id))
        db.commit()
        db.close()

    def run_python(self, code):
        result = subprocess.run(
            [sys.executable, "-c", code], cwd=self.root, env=self.env,
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def query(self, sql, *args):
        db = sqlite3.connect(self.db_path)
        try:
            return db.execute(sql, args).fetchall()
        finally:
            db.close()

    def test_startup_succeeds_and_every_user_gets_own_categories(self):
        self.run_python("import app.main")
        index = self.query("SELECT sql FROM sqlite_master WHERE name = 'ix_categories_name'")
        self.assertEqual(len(index), 1)
        self.assertNotIn("UNIQUE", index[0][0].upper())
        for user_id in (1, 2):
            with self.subTest(user=user_id):
                own = self.query(
                    "SELECT id FROM categories WHERE user_id = ? AND name = 'Potraviny'", user_id)
                self.assertEqual(len(own), 1)
                self.assertEqual(
                    self.query("SELECT category_id FROM transactions WHERE id = ?", user_id), own)
                self.assertEqual(
                    self.query("SELECT categories_seeded FROM users WHERE id = ?", user_id), [(1,)])
        # Template kept; nothing else lost
        self.assertEqual(self.query("SELECT COUNT(*) FROM categories WHERE id = 1"), [(1,)])
        self.assertEqual(self.query("SELECT COUNT(*) FROM transactions"), [(2,)])

    def test_second_start_changes_nothing(self):
        self.run_python("import app.main")
        before = self.query("SELECT * FROM categories ORDER BY id")
        output = self.run_python("import app.main")
        self.assertNotIn("Replaced unique index", output)
        self.assertEqual(self.query("SELECT * FROM categories ORDER BY id"), before)


if __name__ == "__main__":
    unittest.main()
