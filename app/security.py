from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from typing import Any, Mapping

import jwt


PASSWORD_ALGORITHM = "pbkdf2_sha256"
PASSWORD_ITERATIONS = 600000


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS)
    return f"{PASSWORD_ALGORITHM}${PASSWORD_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded_password: str) -> bool:
    try:
        algorithm, iterations, salt_hex, digest_hex = encoded_password.split("$", maxsplit=3)
    except ValueError:
        return False

    if algorithm != PASSWORD_ALGORITHM:
        return False

    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt_hex),
        int(iterations),
    )
    return hmac.compare_digest(digest.hex(), digest_hex)


def create_access_token(user_id: int, role: str, secret: str, expires_minutes: int) -> str:
    payload = {
        "sub": str(user_id),
        "role": role,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=expires_minutes),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def decode_access_token(token: str, secret: str) -> dict[str, Any]:
    return jwt.decode(token, secret, algorithms=["HS256"])


def build_webhook_signature(payload: Mapping[str, Any], secret: str) -> str:
    keys = sorted(key for key in payload.keys() if key != "signature")
    raw = "".join(str(payload[key]) for key in keys) + secret
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def verify_webhook_signature(payload: Mapping[str, Any], secret: str) -> bool:
    actual = str(payload.get("signature", ""))
    expected = build_webhook_signature(payload, secret)
    return hmac.compare_digest(actual, expected)
