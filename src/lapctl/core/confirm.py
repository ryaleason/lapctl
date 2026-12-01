"""Single-use expiring confirmation tokens for destructive power commands."""

from __future__ import annotations

import secrets
import threading
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class ConfirmationToken:
    """Pending confirmation bound to a specific owner and action."""

    owner_id: int
    action: str
    expires_at: float


class ConfirmationManager:
    """Thread-safe store for single-use, expiring confirmation tokens."""

    def __init__(self, ttl_seconds: float = 30.0) -> None:
        self.ttl_seconds = ttl_seconds
        self._tokens: dict[str, ConfirmationToken] = {}
        self._lock = threading.Lock()

    def create(self, owner_id: int, action: str) -> str:
        """Issue a new single-use token bound to owner_id and action."""
        token = secrets.token_urlsafe(12)
        expires_at = time.monotonic() + self.ttl_seconds
        with self._lock:
            self._prune_locked()
            self._tokens[token] = ConfirmationToken(
                owner_id=owner_id,
                action=action,
                expires_at=expires_at,
            )
        return token

    def consume(self, token: str, owner_id: int, action: str) -> tuple[bool, str]:
        """Validate and consume a token. Returns (ok, reason_code)."""
        now = time.monotonic()
        with self._lock:
            entry = self._tokens.get(token)
            if entry is None:
                return False, "invalid"
            if entry.owner_id != owner_id or entry.action != action:
                return False, "mismatch"
            self._tokens.pop(token, None)
            if now > entry.expires_at:
                return False, "expired"
            return True, "ok"

    def cancel(self, token: str, owner_id: int) -> bool:
        """Cancel a pending token if owned by owner_id."""
        with self._lock:
            entry = self._tokens.get(token)
            if entry is None or entry.owner_id != owner_id:
                return False
            self._tokens.pop(token, None)
            return True

    def _prune_locked(self) -> None:
        now = time.monotonic()
        expired = [k for k, v in self._tokens.items() if now > v.expires_at]
        for k in expired:
            del self._tokens[k]
