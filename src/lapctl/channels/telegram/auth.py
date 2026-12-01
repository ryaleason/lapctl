"""Owner and private-chat authorization helpers for Telegram updates."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def is_authorized(
    sender_id: int,
    owner_id: int,
    chat_type: str = "private",
) -> bool:
    """Fail-closed check: only private chats from the configured non-zero owner_id."""
    if owner_id <= 0:
        return False
    if chat_type != "private":
        return False
    return sender_id == owner_id


def log_ignored_update(sender_id: int | None, chat_type: str | None) -> None:
    """Log ignored sender ID and chat type without any message content."""
    logger.warning(
        "Ignored unauthorized/non-private update (sender_id=%s, chat_type=%s)",
        sender_id,
        chat_type,
    )
