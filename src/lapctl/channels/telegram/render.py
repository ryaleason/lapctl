"""Render core Result objects to Telegram API calls with 50 MB size checks."""

from __future__ import annotations

import os
import tempfile
from typing import Any

from lapctl.channels.telegram.api import TelegramClient
from lapctl.drivers.base import BaseDriver
from lapctl.registry import CommandRegistry
from lapctl.results import (
    Audio,
    Button,
    Buttons,
    CommandOutput,
    DeleteMessage,
    File,
    Image,
    Location,
    Result,
    Text,
    Video,
)

MAX_TELEGRAM_UPLOAD_BYTES = 50 * 1024 * 1024


def _button_to_dict(btn: Button) -> dict[str, str]:
    data: dict[str, str] = {"text": btn.text}
    if btn.url is not None:
        data["url"] = btn.url
    elif btn.callback_data is not None:
        data["callback_data"] = btn.callback_data
    return data


def buttons_to_reply_markup(buttons: Buttons) -> dict[str, Any]:
    """Convert a Buttons Result into Telegram inline_keyboard markup."""
    return {
        "inline_keyboard": [
            [_button_to_dict(btn) for btn in row]
            for row in buttons.rows
        ]
    }


def _cleanup_if_needed(path: str, cleanup: bool) -> None:
    if cleanup and os.path.exists(path):
        try:
            os.remove(path)
        except OSError:
            pass


def _render_video(
    client: TelegramClient,
    chat_id: int | str,
    item: Video,
    driver: BaseDriver | None,
) -> None:
    send_path = item.path
    compressed_path: str | None = None
    try:
        size = os.path.getsize(send_path) if os.path.exists(send_path) else 0
        if size > MAX_TELEGRAM_UPLOAD_BYTES:
            if driver is not None:
                fd, compressed_path = tempfile.mkstemp(prefix="lapctl_cmp_", suffix=".mp4")
                os.close(fd)
                if (
                    driver.compress_video(send_path, compressed_path)
                    and os.path.getsize(compressed_path) <= MAX_TELEGRAM_UPLOAD_BYTES
                ):
                    send_path = compressed_path
                else:
                    client.send_message(
                        chat_id,
                        "❌ Video melebihi batas Telegram (±50 MB) dan gagal dikompres.",
                    )
                    return
            else:
                client.send_message(
                    chat_id,
                    "❌ Video melebihi batas Telegram (±50 MB) dan tidak dapat dikirim.",
                )
                return
        client.send_video(chat_id, send_path, caption=item.caption)
    finally:
        _cleanup_if_needed(item.path, item.cleanup)
        if compressed_path is not None:
            _cleanup_if_needed(compressed_path, True)


def render_single(
    client: TelegramClient,
    chat_id: int | str,
    item: Result,
    driver: BaseDriver | None = None,
) -> dict[str, Any] | None:
    """Render a single Result item via TelegramClient."""
    if isinstance(item, Text):
        return client.send_message(chat_id, item.text)
    if isinstance(item, Buttons):
        return client.send_message(
            chat_id, item.text, reply_markup=buttons_to_reply_markup(item)
        )
    if isinstance(item, Image):
        try:
            if os.path.exists(item.path) and os.path.getsize(item.path) > MAX_TELEGRAM_UPLOAD_BYTES:
                client.send_message(chat_id, "❌ Ukuran gambar melebihi batas Telegram (±50 MB).")
                return None
            client.send_photo(chat_id, item.path, caption=item.caption)
        finally:
            _cleanup_if_needed(item.path, item.cleanup)
        return None
    if isinstance(item, Video):
        _render_video(client, chat_id, item, driver)
        return None
    if isinstance(item, Audio):
        try:
            if os.path.exists(item.path) and os.path.getsize(item.path) > MAX_TELEGRAM_UPLOAD_BYTES:
                client.send_message(chat_id, "❌ Ukuran audio melebihi batas Telegram (±50 MB).")
                return None
            client.send_voice(chat_id, item.path, caption=item.caption)
        finally:
            _cleanup_if_needed(item.path, item.cleanup)
        return None
    if isinstance(item, File):
        try:
            if os.path.exists(item.path) and os.path.getsize(item.path) > MAX_TELEGRAM_UPLOAD_BYTES:
                client.send_message(
                    chat_id,
                    "❌ Ukuran file melebihi batas Telegram (±50 MB) dan tidak dapat dikirim.",
                )
                return None
            client.send_document(chat_id, item.path, caption=item.caption)
        finally:
            _cleanup_if_needed(item.path, item.cleanup)
        return None
    if isinstance(item, Location):
        client.send_location(chat_id, item.latitude, item.longitude)
        return None
    if isinstance(item, DeleteMessage):
        client.delete_message(chat_id, item.message_id)
        return None
    return None


def render_output(
    client: TelegramClient,
    chat_id: int | str,
    output: CommandOutput,
    driver: BaseDriver | None = None,
) -> dict[str, Any] | None:
    """Render a CommandOutput (single Result, list of Results, or None)."""
    if output is None:
        return None
    items = output if isinstance(output, list) else [output]
    last_response: dict[str, Any] | None = None
    for item in items:
        resp = render_single(client, chat_id, item, driver=driver)
        if resp is not None:
            last_response = resp
    return last_response


def sync_bot_commands(
    client: TelegramClient,
    registry: CommandRegistry,
    config: dict[str, Any] | None = None,
) -> bool:
    """Sync registered commands (filtered by profile) to Telegram's setMyCommands."""
    return client.set_my_commands(registry.list_telegram_commands(config=config))
