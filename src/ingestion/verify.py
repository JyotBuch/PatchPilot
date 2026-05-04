from __future__ import annotations

import hashlib
import hmac


def verify_signature(body: bytes, secret: str, signature_header: str) -> bool:
    """Return True iff the X-Hub-Signature-256 header matches the HMAC of the body."""
    if not signature_header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(
        secret.encode(), body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature_header)
