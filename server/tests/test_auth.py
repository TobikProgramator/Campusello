"""Access policy, Google e-mail verification, login errors and throttling."""
import unittest
from unittest import mock

from support import PASSWORD, Account, SessionLocal, User, client, main, reset_limits

from app.access import AccessPolicy, load_access_policy
from app.ratelimit import SlidingWindowLimiter


class AccessPolicyTest(unittest.TestCase):
    def test_allowlist_admits_only_listed_emails(self):
        policy = load_access_policy({"ALLOWED_EMAILS": " A@Example.com , b@example.com "})
        self.assertTrue(policy.allows("a@example.com"))
        self.assertTrue(policy.allows(" B@EXAMPLE.COM"))
        self.assertFalse(policy.allows("c@example.com"))

    def test_missing_allowlist_refuses_to_start_outside_local_development(self):
        for env in ({}, {"ALLOWED_EMAILS": ""}, {"ALLOWED_EMAILS": " , "}, {"APP_ENV": "production"},
                    {"APP_ENV": "development", "RENDER": "true"}, {"ALLOW_PUBLIC_REGISTRATION": "false"}):
            with self.subTest(env=env), self.assertRaisesRegex(RuntimeError, "ALLOWED_EMAILS"):
                load_access_policy(env)

    def test_public_registration_must_be_explicit(self):
        policy = load_access_policy({"ALLOW_PUBLIC_REGISTRATION": "true"})
        self.assertTrue(policy.allows("anyone@example.com"))

    def test_both_settings_together_are_refused(self):
        with self.assertRaises(RuntimeError):
            load_access_policy({"ALLOWED_EMAILS": "a@example.com", "ALLOW_PUBLIC_REGISTRATION": "true"})

    def test_local_development_without_allowlist_admits_everyone(self):
        self.assertTrue(load_access_policy({"APP_ENV": "development"}).allows("anyone@example.com"))


PRIVATE = AccessPolicy(frozenset({"owner@example.com"}), False)


class AllowlistEndpointTest(unittest.TestCase):
    def setUp(self):
        reset_limits()

    def test_registration_outside_allowlist_is_refused(self):
        with mock.patch.object(main, "ACCESS_POLICY", PRIVATE):
            response = client.post("/api/auth/register", json={"name": "X", "email": "stranger@example.com", "password": PASSWORD})
        self.assertEqual(response.status_code, 403)
        with SessionLocal() as db:
            self.assertIsNone(db.query(User).filter(User.email == "stranger@example.com").first())

    def test_login_failures_look_the_same(self):
        account = Account()
        with mock.patch.object(main, "ACCESS_POLICY", AccessPolicy(frozenset({account.email}), False)):
            wrong_password = client.post("/api/auth/login", json={"email": account.email, "password": "wrong-password"})
            unknown = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": PASSWORD})
            ok = client.post("/api/auth/login", json={"email": account.email, "password": PASSWORD})
        with mock.patch.object(main, "ACCESS_POLICY", PRIVATE):
            # A real account and the right password, but no longer on the allowlist
            removed = client.post("/api/auth/login", json={"email": account.email, "password": PASSWORD})
        self.assertEqual(ok.status_code, 200)
        for response in (wrong_password, unknown, removed):
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.json(), wrong_password.json())


class GoogleLoginTest(unittest.TestCase):
    def setUp(self):
        reset_limits()

    def google(self, **claims):
        base = {"sub": "google-" + claims.get("email", ""), "iss": "https://accounts.google.com"}
        with mock.patch.object(main, "verify_google_credential", return_value={**base, **claims}):
            return client.post("/api/auth/google", json={"credential": "token"})

    def test_verified_email_signs_in_and_links_existing_account(self):
        account = Account()
        response = self.google(email=account.email, email_verified=True)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["user"]["email"], account.email)
        self.assertEqual(account.user().google_id, "google-" + account.email)

    def test_verified_as_string_is_accepted(self):
        response = self.google(email="new-google-user@example.com", email_verified="true")
        self.assertEqual(response.status_code, 200, response.text)

    def test_unverified_or_missing_claim_neither_links_nor_creates(self):
        account = Account()
        for label, claims in (("false", {"email_verified": False}), ("string false", {"email_verified": "false"}),
                              ("missing", {})):
            with self.subTest(email_verified=label):
                self.assertEqual(self.google(email=account.email, **claims).status_code, 403)
                self.assertIsNone(account.user().google_id)
                fresh = f"unverified-{label.replace(' ', '-')}@example.com"
                self.assertEqual(self.google(email=fresh, **claims).status_code, 403)
                with SessionLocal() as db:
                    self.assertIsNone(db.query(User).filter(User.email == fresh).first())

    def test_google_login_is_refused_without_a_client_id(self):
        from app import auth
        with mock.patch.object(auth, "GOOGLE_CLIENT_ID", ""):
            with self.assertRaises(Exception) as raised:
                auth.verify_google_credential("token")
        self.assertEqual(raised.exception.status_code, 503)


class ThrottleTest(unittest.TestCase):
    def setUp(self):
        reset_limits()

    def test_repeated_failed_logins_for_one_email_are_throttled(self):
        account = Account()
        statuses = [
            client.post("/api/auth/login", json={"email": account.email, "password": "wrong-password"}).status_code
            for _ in range(11)
        ]
        self.assertEqual(statuses, [401] * 10 + [429])
        blocked = client.post("/api/auth/login", json={"email": account.email, "password": PASSWORD})
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("Retry-After", blocked.headers)
        # The refusal is the same for an e-mail with no account
        unknown = [client.post("/api/auth/login", json={"email": "ghost@example.com", "password": "x"}).status_code
                   for _ in range(11)]
        self.assertEqual(unknown[-1], 429)

    def test_successful_login_clears_failures(self):
        account = Account()
        for _ in range(9):
            client.post("/api/auth/login", json={"email": account.email, "password": "wrong-password"})
        self.assertEqual(client.post("/api/auth/login", json={"email": account.email, "password": PASSWORD}).status_code, 200)
        for _ in range(9):
            client.post("/api/auth/login", json={"email": account.email, "password": "wrong-password"})
        self.assertEqual(client.post("/api/auth/login", json={"email": account.email, "password": PASSWORD}).status_code, 200)

    def test_registration_is_throttled_per_client(self):
        statuses = [
            client.post("/api/auth/register", json={"name": "X", "email": f"burst-{i}@example.com", "password": PASSWORD}).status_code
            for i in range(6)
        ]
        self.assertEqual(statuses, [201] * 5 + [429])

    def test_window_expires(self):
        now = [0.0]
        limiter = SlidingWindowLimiter(limit=2, window_seconds=60, clock=lambda: now[0])
        limiter.add("k")
        limiter.add("k")
        self.assertEqual(limiter.retry_after("k"), 60)
        now[0] = 59.5
        self.assertEqual(limiter.retry_after("k"), 1)
        now[0] = 60.0
        self.assertIsNone(limiter.retry_after("k"))


if __name__ == "__main__":
    unittest.main()
