"""The two secret keys: one builds the podcast link, one signs phone alerts.

In Azure they live in Key Vault. On a laptop they are made once and kept with the local data.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from functools import lru_cache

import httpx
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from ..settings import settings

LINK_KEY, ALERT_KEY = "podcast-link-key", "web-alert-key"


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


@lru_cache
def secret(name: str) -> str:
    here = settings()
    if not here.key_vault:
        path = here.local_data / "keys.json"
        keys = json.loads(path.read_text()) if path.exists() else {}
        if name not in keys:
            keys[name] = _b64(secrets.token_bytes(32))
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(keys))
        return keys[name]
    from ..store import credential

    url = f"https://{here.key_vault}.vault.azure.net/secrets/{name}?api-version=7.4"
    problem = ""
    for wait in (0, 2, 5, 10):
        time.sleep(wait)
        try:
            token = credential().get_token("https://vault.azure.net/.default").token
            reply = httpx.get(url, headers={"Authorization": f"Bearer {token}"}, timeout=20)
            if reply.status_code == 200:
                return reply.json()["value"]
            problem = f"Key Vault answered {reply.status_code}"
        except httpx.HTTPError as error:
            problem = type(error).__name__
    raise RuntimeError(f"couldn't read {name}: {problem}")


def podcast_token(version: int) -> str:
    """The secret part of the podcast link. Raising the version makes a new one."""
    mark = hmac.new(secret(LINK_KEY).encode(), f"podcast-{version}".encode(), hashlib.sha256)
    return _b64(mark.digest())


def podcast_token_ok(token: str, version: int) -> bool:
    return hmac.compare_digest(token.encode(), podcast_token(version).encode())


@lru_cache
def alert_public_key() -> str:
    """What a browser needs to accept alerts from this app and no other."""
    raw = secret(ALERT_KEY)
    number = int.from_bytes(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)), "big")
    public = ec.derive_private_key(number, ec.SECP256R1()).public_key()
    return _b64(public.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint))
