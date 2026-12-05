"""Regression tests: the API must not start with a missing or unsafe JWT_SECRET."""
import base64
import importlib.util
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1] / "app"
OLD_FALLBACK = "local-development-secret-change-before-deploying"
UNSAFE_SECRETS = {
    "missing": None,
    "empty": "",
    "blank": " " * 48,
    "old public fallback": OLD_FALLBACK,
    "old fallback with whitespace": f"  {OLD_FALLBACK}  ",
    "README placeholder": "replace-with-a-long-random-secret",
    "too short": secrets.token_urlsafe(32)[:31],
    "repeated character": "a" * 64,
}
PRINT_SECRET = "from app import auth; print(auth.JWT_SECRET)"
HAS_APP_DEPENDENCIES = all(
    importlib.util.find_spec(name) for name in ("fastapi", "sqlalchemy", "dotenv", "pwdlib")
)


class LoadJwtSecretTest(unittest.TestCase):
    """The decision itself; needs only the standard library."""

    def load(self, **env):
        from app.jwt_secret import load_jwt_secret

        return load_jwt_secret({key: value for key, value in env.items() if value is not None})

    def test_unsafe_secret_is_refused_outside_local_development(self):
        for app_env in (None, "", "production", "staging", "dev"):
            for label, secret in UNSAFE_SECRETS.items():
                with self.subTest(app_env=app_env, secret=label):
                    with self.assertRaisesRegex(RuntimeError, "JWT_SECRET"):
                        self.load(APP_ENV=app_env, JWT_SECRET=secret)

    def test_development_mode_is_ignored_on_render(self):
        with self.assertRaisesRegex(RuntimeError, "JWT_SECRET"):
            self.load(APP_ENV="development", RENDER="true")

    def test_valid_random_secret_is_used_as_is(self):
        # The last form is base64 of 256 random bits, like Render's generateValue.
        valid = (secrets.token_hex(32), secrets.token_urlsafe(48),
                 base64.b64encode(secrets.token_bytes(32)).decode())
        for app_env in (None, "production", "development"):
            for secret in valid:
                with self.subTest(app_env=app_env, length=len(secret)):
                    self.assertEqual(self.load(APP_ENV=app_env, JWT_SECRET=secret), secret)

    def test_local_development_replaces_unsafe_secret_with_random_one(self):
        for label, secret in UNSAFE_SECRETS.items():
            with self.subTest(secret=label):
                first = self.load(APP_ENV="development", JWT_SECRET=secret)
                second = self.load(APP_ENV="development", JWT_SECRET=secret)
                self.assertGreaterEqual(len(first), 32)
                self.assertNotEqual(first, second)
                self.assertNotIn(OLD_FALLBACK, first)

    def test_error_message_does_not_leak_the_rejected_value(self):
        rejected = secrets.token_urlsafe(32)[:31]
        with self.assertRaises(RuntimeError) as raised:
            self.load(JWT_SECRET=rejected)
        self.assertNotIn(rejected, str(raised.exception))


@unittest.skipUnless(HAS_APP_DEPENDENCIES, "server requirements are not installed")
class JwtSecretStartupTest(unittest.TestCase):
    """The real application startup is wired to that decision."""

    def setUp(self):
        # A copy of the package, so no developer's .env file can leak into the test.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        shutil.copytree(APP_DIR, self.root / "app", ignore=shutil.ignore_patterns("__pycache__"))

    def start(self, code=PRINT_SECRET, **variables):
        env = {
            "PATH": os.environ.get("PATH", ""),
            "DATABASE_URL": f"sqlite:///{self.root / 'test.db'}",
            "UPLOAD_DIR": str(self.root / "uploads"),
            "VAPID_KEYS_FILE": str(self.root / "vapid_keys.json"),
            # Required to start outside local development; unrelated to the secret
            "ALLOWED_EMAILS": "owner@example.com",
            **variables,
        }
        return subprocess.run(
            [sys.executable, "-c", code], cwd=self.root, env=env,
            capture_output=True, text=True, timeout=60,
        )

    def assert_refused(self, result):
        self.assertNotEqual(result.returncode, 0, "application started")
        self.assertIn("RuntimeError: JWT_SECRET", result.stderr)

    def test_whole_application_refuses_start_without_secret(self):
        self.assert_refused(self.start("import app.main"))

    def test_whole_application_refuses_start_with_old_public_secret(self):
        self.assert_refused(self.start("import app.main", JWT_SECRET=OLD_FALLBACK))

    def test_auth_uses_valid_secret_as_is(self):
        secret = secrets.token_urlsafe(48)
        result = self.start(JWT_SECRET=secret)
        self.assertEqual(result.stdout.strip(), secret, result.stderr)

    def test_whole_application_starts_with_valid_secret(self):
        result = self.start("import app.main", JWT_SECRET=secrets.token_urlsafe(48))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_whole_application_starts_in_local_development(self):
        result = self.start("import app.main", APP_ENV="development")
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
