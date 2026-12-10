import hashlib
import hmac
import secrets


def generate_secure_token(nbytes: int = 32) -> str:
    """Generate a cryptographically strong URL-safe random token."""
    return secrets.token_urlsafe(nbytes)


def hash_token(raw_token: str) -> str:
    """Return SHA-256 hex digest of a raw token for safe database storage."""
    if not raw_token:
        raise ValueError("Token must not be empty.")
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    if not a or not b:
        return False
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))
