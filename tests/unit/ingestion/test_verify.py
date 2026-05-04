from __future__ import annotations

import hashlib
import hmac

from src.ingestion.verify import verify_signature


def _sign(body: bytes, secret: str) -> str:
    digest = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def test_valid_signature() -> None:
    body = b'{"action": "completed"}'
    secret = "supersecret"
    sig = _sign(body, secret)
    assert verify_signature(body, secret, sig) is True


def test_wrong_secret() -> None:
    body = b'{"action": "completed"}'
    sig = _sign(body, "correct-secret")
    assert verify_signature(body, "wrong-secret", sig) is False


def test_tampered_body() -> None:
    secret = "mysecret"
    sig = _sign(b"original body", secret)
    assert verify_signature(b"tampered body", secret, sig) is False


def test_missing_sha256_prefix() -> None:
    body = b"hello"
    secret = "s"
    raw_hex = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    # No "sha256=" prefix
    assert verify_signature(body, secret, raw_hex) is False


def test_empty_signature() -> None:
    assert verify_signature(b"body", "secret", "") is False


def test_wrong_prefix() -> None:
    body = b"body"
    secret = "s"
    digest = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    assert verify_signature(body, secret, f"sha1={digest}") is False
