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

KEYS_FILE = Path(__file__).resolve().parent.parent / "vapid_keys.json"
VAPID_CLAIM_EMAIL = os.environ.get("VAPID_CLAIM_EMAIL", "mailto:podpora@campusledger.cz")


def get_or_create_vapid_keys() -> tuple[str, str]:
    """Returns (public_key_b64, private_key_pem)."""
    env_pub = os.environ.get("VAPID_PUBLIC_KEY")
    env_priv = os.environ.get("VAPID_PRIVATE_KEY")
    if env_pub and env_priv:
        return env_pub.strip(), env_priv.strip()

    if KEYS_FILE.exists():
        try:
            with open(KEYS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if data.get("public_key") and data.get("private_key"):
                    return data["public_key"], data["private_key"]
        except Exception:
            pass

    vapid = Vapid()
    vapid.generate_keys()
    raw_pub = vapid.public_key.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    pub_b64 = base64.urlsafe_b64encode(raw_pub).decode("utf-8").rstrip("=")
    priv_pem = vapid.private_pem().decode("utf-8")

    try:
        with open(KEYS_FILE, "w", encoding="utf-8") as f:
            json.dump({"public_key": pub_b64, "private_key": priv_pem}, f, indent=2)
    except Exception as e:
        print(f"Warning: could not write VAPID keys file: {e}")

    return pub_b64, priv_pem


def get_vapid_public_key() -> str:
    pub_b64, _ = get_or_create_vapid_keys()
    return pub_b64


def send_web_push(
    endpoint: str,
    p256dh: str,
    auth: str,
    title: str,
    body: str,
    url: str = "/",
    tag: Optional[str] = None,
) -> bool:
    _, priv_pem = get_or_create_vapid_keys()
    payload = json.dumps({
        "title": title,
        "body": body,
        "url": url,
        "tag": tag or "campusledger",
        "icon": "/icons/campusledger-192.png",
        "badge": "/icons/campusledger-192.png",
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
            vapid_private_key=priv_pem,
            vapid_claims={"sub": VAPID_CLAIM_EMAIL},
            ttl=86400,
        )
        return True
    except pywebpush.WebPushException as ex:
        print(f"Web push error: {ex}")
        # If subscription has expired or is unsubscribed (404/410)
        if ex.response is not None and ex.response.status_code in (404, 410):
            return False
        return False
    except Exception as ex:
        print(f"Unexpected push error: {ex}")
        return False
