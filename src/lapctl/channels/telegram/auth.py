"""Owner authorization helpers for Telegram updates."""

from __future__ import annotations

from lapctl.channels.telegram.api import TelegramClient


def is_authorized(sender_id: int, allowed_user_id: int) -> bool:
    """Return True if sender_id matches the configured owner ID."""
    return sender_id == allowed_user_id


def send_access_denied_message(
    client: TelegramClient,
    chat_id: int | str,
    sender_id: int,
) -> None:
    """Notify unauthorized message sender (legacy Fase 1 behavior)."""
    client.send_message(
        chat_id,
        f"🔒 *Akses Ditolak!*\n\n"
        f"Akun Anda belum didaftarkan di config.json.\n"
        f"Silakan daftarkan ID Anda:\n"
        f'👉 `"allowed_user_id": {sender_id}`',
    )


def send_access_denied_callback(
    client: TelegramClient,
    chat_id: int | str,
    sender_id: int,
) -> None:
    """Notify unauthorized callback sender (legacy Fase 1 behavior)."""
    client.send_message(
        chat_id,
        f'🔒 *Akses Ditolak!*\n\n👉 `"allowed_user_id": {sender_id}`',
    )
