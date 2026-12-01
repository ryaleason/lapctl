"""Telegram update handlers bridging TelegramPoller, Registry, Core, Driver, and Render."""

from __future__ import annotations

import os
import time
from typing import Any

from lapctl.channels.telegram.api import TelegramClient
from lapctl.channels.telegram.render import render_output
from lapctl.core.commands import (
    USER_STATES,
    build_default_registry,
    dispatch_command,
    handle_password_input,
)
from lapctl.drivers.base import BaseDriver, NotSupported
from lapctl.registry import CommandRegistry


class TelegramHandlers:
    """Handles authorized Telegram text, upload, and callback events."""

    def __init__(
        self,
        client: TelegramClient,
        config: dict[str, Any],
        driver: BaseDriver,
        registry: CommandRegistry | None = None,
    ) -> None:
        self.client = client
        self.config = config
        self.driver = driver
        self.registry = registry or build_default_registry()

    def _run_and_render(self, chat_id: int | str, text: str) -> None:
        output = dispatch_command(self.registry, self.config, self.driver, chat_id, text)
        resp = render_output(self.client, chat_id, output)
        state = USER_STATES.get(chat_id)
        if (
            state
            and state.get("state") == "WAITING_PASSWORD"
            and state.get("prompt_msg_id") is None
            and resp
            and resp.get("ok")
        ):
            state["prompt_msg_id"] = resp["result"]["message_id"]

    def on_text(
        self,
        chat_id: int | str,
        text: str,
        message_id: int | None,
        username: str,
    ) -> None:
        """Dispatch incoming text command or pending password state."""
        if chat_id in USER_STATES and USER_STATES[chat_id].get("state") == "WAITING_PASSWORD":
            output = handle_password_input(self.driver, chat_id, text, message_id)
            render_output(self.client, chat_id, output)
        else:
            self._run_and_render(chat_id, text)

    def on_document(
        self,
        chat_id: int | str,
        file_id: str,
        file_name: str,
        username: str,
    ) -> None:
        """Save uploaded document to ~/Downloads/TelegramBot."""
        dest_dir = os.path.expanduser("~/Downloads/TelegramBot")
        dest_path = os.path.join(dest_dir, file_name)
        print(f"[Upload Dokumen] Dari: {username} | File: {file_name}")
        self.client.send_message(chat_id, f"📥 Menerima file `{file_name}`...")
        if self.client.download_file(file_id, dest_path):
            self.client.send_message(chat_id, f"✅ File berhasil disimpan ke:\n`{dest_path}`")
        else:
            self.client.send_message(chat_id, f"❌ Gagal mengunduh file `{file_name}`.")

    def on_photo(
        self,
        chat_id: int | str,
        file_id: str,
        caption: str,
        username: str,
    ) -> None:
        """Save uploaded photo, or apply it as wallpaper when caption is /wallpaper."""
        if caption == "/wallpaper":
            dest_dir = os.path.expanduser("~/Pictures/wallpapers")
            file_name = "telegram_wallpaper.jpg"
            dest_path = os.path.join(dest_dir, file_name)
            print(f"[Upload Wallpaper] Dari: {username} | File: {file_name}")
            self.client.send_message(chat_id, "📥 Mengunduh dan menerapkan wallpaper baru...")
            if self.client.download_file(file_id, dest_path):
                try:
                    self.driver.set_wallpaper(dest_path)
                    self.client.send_message(
                        chat_id,
                        f"✅ Wallpaper berhasil diubah dan disimpan ke:\n`{dest_path}`",
                    )
                except NotSupported as exc:
                    self.client.send_message(chat_id, f"⚠️ {exc.reason}")
                except Exception as e:
                    self.client.send_message(
                        chat_id, f"⚠️ Gagal menerapkan wallpaper dengan swww: {e}"
                    )
            else:
                self.client.send_message(chat_id, "❌ Gagal mengunduh foto.")
        else:
            file_name = f"photo_{int(time.time())}.jpg"
            dest_dir = os.path.expanduser("~/Downloads/TelegramBot")
            dest_path = os.path.join(dest_dir, file_name)
            print(f"[Upload Foto] Dari: {username} | File: {file_name}")
            self.client.send_message(chat_id, "📥 Menerima foto...")
            if self.client.download_file(file_id, dest_path):
                self.client.send_message(chat_id, f"✅ Foto berhasil disimpan ke:\n`{dest_path}`")
            else:
                self.client.send_message(chat_id, "❌ Gagal mengunduh foto.")

    def on_callback(
        self,
        chat_id: int | str,
        cb_data: str,
        username: str,
    ) -> None:
        """Dispatch inline keyboard callback as a command."""
        self._run_and_render(chat_id, cb_data)
