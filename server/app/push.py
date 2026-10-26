from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Optional

from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from py_vapid import Vapid
import pywebpush
from sqlalchemy.orm import Session

# Keys must survive redeploys: regenerated keys silently invalidate every stored subscription.
# On Render point VAPID_KEYS_FILE at the persistent disk (see render.yaml).
KEYS_FILE = Path(os.environ.get("VAPID_KEYS_FILE") or Path(__file__).resolve().parent.parent / "vapid_keys.json")
VAPID_CLAIM_EMAIL = os.environ.get("VAPID_CLAIM_EMAIL", "mailto:podpora@campusello.cz")

_cached_pub_b64: Optional[str] = None
_cached_vapid: Optional[Vapid] = None


def get_vapid_instance() -> tuple[str, Vapid]:
    """Returns (public_key_b64, vapid_object)."""
    global _cached_pub_b64, _cached_vapid
    if _cached_pub_b64 and _cached_vapid:
        return _cached_pub_b64, _cached_vapid

    env_pub = os.environ.get("VAPID_PUBLIC_KEY")
    env_priv = os.environ.get("VAPID_PRIVATE_KEY")
    if env_pub and env_priv:
        env_pub = env_pub.strip()
        env_priv = env_priv.strip()
        try:
            if "-----BEGIN" in env_priv:
                v = Vapid.from_pem(env_priv.encode("utf-8"))
            else:
                v = Vapid.from_string(private_key=env_priv)
            _cached_pub_b64 = env_pub
            _cached_vapid = v
            return _cached_pub_b64, _cached_vapid
        except Exception as e:
            print(f"Warning: could not parse VAPID keys from environment: {e}")

    if KEYS_FILE.exists():
        try:
            with open(KEYS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if data.get("public_key") and data.get("private_key"):
                    priv_str = data["private_key"]
                    if "-----BEGIN" in priv_str:
                        v = Vapid.from_pem(priv_str.encode("utf-8"))
                    else:
                        v = Vapid.from_string(private_key=priv_str)
                    _cached_pub_b64 = data["public_key"]
                    _cached_vapid = v
                    return _cached_pub_b64, _cached_vapid
        except Exception as e:
            print(f"Warning: could not load VAPID keys from {KEYS_FILE}: {e}")

    v = Vapid()
    v.generate_keys()
    raw_pub = v.public_key.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    pub_b64 = base64.urlsafe_b64encode(raw_pub).decode("utf-8").rstrip("=")
    priv_pem = v.private_pem().decode("utf-8")

    try:
        KEYS_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(KEYS_FILE, "w", encoding="utf-8") as f:
            json.dump({"public_key": pub_b64, "private_key": priv_pem}, f, indent=2)
    except Exception as e:
        print(f"Warning: could not write VAPID keys file: {e}")

    _cached_pub_b64 = pub_b64
    _cached_vapid = v
    return _cached_pub_b64, _cached_vapid


def get_vapid_public_key() -> str:
    pub_b64, _ = get_vapid_instance()
    return pub_b64


def send_web_push(
    endpoint: str,
    p256dh: str,
    auth: str,
    title: str,
    body: str,
    url: str = "/",
    tag: Optional[str] = None,
) -> tuple[bool, bool]:
    """Sends a web push notification.

    Returns:
        (success: bool, is_expired: bool)
        is_expired is True ONLY if the push service returned HTTP 404 or 410 (unsubscribed).
    """
    _, vapid_obj = get_vapid_instance()
    payload = json.dumps({
        "title": title,
        "body": body,
        "url": url,
        "tag": tag or "campusello",
        "icon": "/icons/campusello-192.png",
        "badge": "/icons/campusello-192.png",
    })

    sub_info = {
        "endpoint": endpoint,
        "keys": {
            "p256dh": p256dh,
            "auth": auth,
        },
    }

    try:
        pywebpush.webpush(
            subscription_info=sub_info,
            data=payload,
            vapid_private_key=vapid_obj,
            vapid_claims={"sub": VAPID_CLAIM_EMAIL},
            ttl=86400,
        )
        return True, False
    except pywebpush.WebPushException as ex:
        status = ex.response.status_code if ex.response is not None else None
        print(f"Web push error (status {status}): {ex}")
        is_expired = status in (404, 410)
        return False, is_expired
    except Exception as ex:
        print(f"Unexpected push error: {ex}")
        return False, False
