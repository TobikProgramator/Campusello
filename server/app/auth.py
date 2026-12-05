import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from .access import load_access_policy
from .database import get_db
from .jwt_secret import load_jwt_secret
from .models import User

load_dotenv()
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

password_hash = PasswordHash.recommended()
bearer_scheme = HTTPBearer(auto_error=False)
JWT_SECRET = load_jwt_secret(os.environ)
ACCESS_POLICY = load_access_policy(os.environ)
JWT_ALGORITHM = "HS256"
TOKEN_TTL = timedelta(days=7)
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()


def verify_google_credential(credential: str) -> dict:
    # Without an audience any app's Google ID token would be accepted, so refuse instead.
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=503, detail="Přihlášení přes Google není na serveru nastavené.")
    try:
        claims = id_token.verify_oauth2_token(
            credential, google_requests.Request(), audience=GOOGLE_CLIENT_ID
        )
        if claims.get("iss") not in ["accounts.google.com", "https://accounts.google.com"]:
            raise ValueError("Neplatný vydavatel Google tokenu.")
        return claims
    except Exception as exc:
        raise HTTPException(
            status_code=401,
            detail=f"Ověření Google účtu se nezdařilo: {str(exc)}",
        )


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return password_hash.verify(password, hashed)
    except Exception:
        # Accounts created through Google store a marker, not a hash
        return False


# Verified when no account matches, so a login takes about as long whether or not the e-mail exists.
DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(32))


def create_access_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": str(user_id), "iat": now, "exp": now + TOKEN_TTL},
        JWT_SECRET,
        algorithm=JWT_ALGORITHM,
    )


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    unauthorized = HTTPException(
        status_code=401,
        detail="Přihlas se ke svému účtu.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise unauthorized
    user = db.get(User, user_id)
    if user is None:
        raise unauthorized
    return user
