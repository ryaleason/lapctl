"""Render core Result objects to Telegram API calls."""

from __future__ import annotations

import os
from typing import Any

from lapctl.channels.telegram.api import TelegramClient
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


def render_single(
    client: TelegramClient,
    chat_id: int | str,
    item: Result,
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
            client.send_photo(chat_id, item.path, caption=item.caption)
        finally:
            _cleanup_if_needed(item.path, item.cleanup)
        return None
    if isinstance(item, Video):
        try:
            client.send_video(chat_id, item.path, caption=item.caption)
        finally:
            _cleanup_if_needed(item.path, item.cleanup)
        return None
    if isinstance(item, Audio):
        try:
            client.send_voice(chat_id, item.path, caption=item.caption)
        finally:
            _cleanup_if_needed(item.path, item.cleanup)
        return None
    if isinstance(item, File):
        try:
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
) -> dict[str, Any] | None:
    """Render a CommandOutput (single Result, list of Results, or None)."""
    if output is None:
        return None
    items = output if isinstance(output, list) else [output]
    last_response: dict[str, Any] | None = None
    for item in items:
        resp = render_single(client, chat_id, item)
        if resp is not None:
            last_response = resp
    return last_response


def sync_bot_commands(client: TelegramClient, registry: CommandRegistry) -> bool:
    """Sync registered commands to Telegram's setMyCommands."""
    return client.set_my_commands(registry.list_telegram_commands())
