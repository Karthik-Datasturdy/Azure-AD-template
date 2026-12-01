"""Tamper-proof, expiring blobs (HMAC-SHA256) for the state cookie and the one-time ticket.

Not encrypted: only the user's own browser ever holds them, and it may read its own PKCE verifier.
`purpose` keeps a cookie from being replayed as a ticket and vice versa.
"""
import base64
import hashlib
import hmac
import json
import time


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _mac(secret: str, purpose: str, body: str) -> str:
    return _b64(hmac.new(secret.encode(), f"{purpose}.{body}".encode(), hashlib.sha256).digest())


def sign(data: dict, secret: str, purpose: str) -> str:
    body = _b64(json.dumps({**data, "_iat": int(time.time())}, separators=(",", ":")).encode())
    return f"{body}.{_mac(secret, purpose, body)}"


def unsign(token: str | None, secret: str, purpose: str, max_age: int) -> dict | None:
    """The original dict, or None when missing, tampered with, for another purpose, or expired."""
    if not token or "." not in token:
        return None
    body, mac = token.rsplit(".", 1)
    if not hmac.compare_digest(mac, _mac(secret, purpose, body)):
        return None
    try:
        data = json.loads(_unb64(body))
    except ValueError:
        return None
    if not isinstance(data, dict) or time.time() - data.pop("_iat", 0) > max_age:
        return None
    return data
