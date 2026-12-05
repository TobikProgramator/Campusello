"""Who may register and sign in. Fails closed: no allowlist means nobody, unless public sign-up is explicit."""
from dataclasses import dataclass
from typing import Mapping

TRUE_VALUES = {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class AccessPolicy:
    allowed_emails: frozenset
    public: bool

    def allows(self, email: str) -> bool:
        return self.public or email.strip().lower() in self.allowed_emails


def load_access_policy(env: Mapping[str, str]) -> AccessPolicy:
    """Return the policy, or raise RuntimeError when the configuration would let anyone in by accident.

    ALLOWED_EMAILS (comma-separated) keeps the app private. ALLOW_PUBLIC_REGISTRATION=true opens it
    to everyone. Setting neither is only accepted for local development (APP_ENV=development outside
    Render), where everyone is admitted as before.
    """
    allowed = frozenset(
        item.strip().lower() for item in env.get("ALLOWED_EMAILS", "").split(",") if item.strip()
    )
    public = env.get("ALLOW_PUBLIC_REGISTRATION", "").strip().lower() in TRUE_VALUES
    if allowed and public:
        raise RuntimeError(
            "ALLOWED_EMAILS and ALLOW_PUBLIC_REGISTRATION are both set. "
            "Choose one: a private allowlist or public registration."
        )
    if allowed or public:
        return AccessPolicy(allowed, public)
    if env.get("APP_ENV") == "development" and not env.get("RENDER"):
        return AccessPolicy(frozenset(), True)
    raise RuntimeError(
        "ALLOWED_EMAILS is empty. Set it to the comma-separated e-mails that may use this "
        "installation, or set ALLOW_PUBLIC_REGISTRATION=true to let anyone register."
    )
