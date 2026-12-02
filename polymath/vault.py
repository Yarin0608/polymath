"""Encryption for API keys that signed-in users choose to save to their account.

The app owner sets one secret, POLYMATH_ENCRYPTION_KEY (at least 32 random characters), in the app's
secrets. Each account gets its own encryption key derived from that secret and the account's email, so
a saved key can only be decrypted for the account that saved it, and the database alone is not enough
to read any key. Saved keys are never sent back to the browser; the app only shows a short hint.

Generate a secret with:  python -c "import secrets; print(secrets.token_urlsafe(48))"
"""

import base64
import json
import os
import re

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

ENV = "POLYMATH_ENCRYPTION_KEY"
MIN_SECRET = 32


def _secret() -> str:
    return os.environ.get(ENV, "").strip()


def enabled() -> bool:
    """True when the owner has set a long enough secret for saving keys."""
    return len(_secret()) >= MIN_SECRET


def _fernet(account: str) -> Fernet:
    hk = HKDF(algorithm=hashes.SHA256(), length=32, salt=account.strip().lower().encode(),
              info=b"polymath saved api key v1")
    return Fernet(base64.urlsafe_b64encode(hk.derive(_secret().encode())))


def seal(account: str, record: dict) -> str:
    """Encrypt {provider, key, model, base_url} for one account."""
    if not enabled():
        raise RuntimeError(f"{ENV} is not set")
    return _fernet(account).encrypt(json.dumps(record).encode()).decode()


def open_(account: str, token: str):
    """Decrypt a saved record, or None if it can't be read (another account, or the secret changed)."""
    if not enabled() or not token:
        return None
    try:
        rec = json.loads(_fernet(account).decrypt(token.encode()))
    except (InvalidToken, ValueError):
        return None
    return rec if isinstance(rec, dict) and rec.get("key") else None


def hint(key: str) -> str:
    """A recognisable but useless fragment of a key, such as sk-ant-…a1b2."""
    key = (key or "").strip()
    m = re.match(r"(sk-ant-|sk-or-v1-|sk-or-|sk-proj-|sk-)", key)
    return f"{m.group(1) if m else ''}…{key[-4:]}" if len(key) > 8 else "…"
