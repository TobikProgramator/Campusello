"""Loading of the JWT signing key. Fails closed: no built-in or publicly known key."""
import secrets
from typing import Mapping

MIN_LENGTH = 32
MIN_DISTINCT_CHARACTERS = 10
# Values that have been published in this repository. Never valid, whatever their length.
PUBLIC_SECRETS = {
    "local-development-secret-change-before-deploying",
    "replace-with-a-long-random-secret",
}


def _is_safe(secret: str) -> bool:
    value = secret.strip()
    return (
        len(value) >= MIN_LENGTH
        and len(set(value)) >= MIN_DISTINCT_CHARACTERS
        and value not in PUBLIC_SECRETS
    )


def load_jwt_secret(env: Mapping[str, str]) -> str:
    """Return the signing key, or raise RuntimeError when it is unsafe.

    Only APP_ENV=development outside Render counts as local development. There an
    unsafe key is replaced by a random one that lasts until the process exits.
    """
    secret = env.get("JWT_SECRET", "")
    if _is_safe(secret):
        return secret
    if env.get("APP_ENV") == "development" and not env.get("RENDER"):
        return secrets.token_urlsafe(48)
    raise RuntimeError(
        "JWT_SECRET is missing or unsafe. Set a random value of at least "
        f"{MIN_LENGTH} characters, for example the output of "
        "python -c \"import secrets; print(secrets.token_urlsafe(48))\". "
        "For local development only, set APP_ENV=development instead."
    )
