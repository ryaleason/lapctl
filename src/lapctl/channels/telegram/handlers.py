"""Telegram update handlers bridging TelegramPoller and core."""

from __future__ import annotations

import os
import subprocess
import time
from typing import Any

from lapctl.channels.telegram.api import TelegramClient
from lapctl.core.commands import USER_STATES, handle_command, handle_password_input


class TelegramHandlers:
    """Handles authorized Telegram text, upload, and callback events."""

    def __init__(self, client: TelegramClient, config: dict[str, Any]) -> None:
        self.client = client
        self.config = config

    def on_text(
        self,
        chat_id: int | str,
        text: str,
        message_id: int | None,
        username: str,
    ) -> None:
        """Dispatch incoming text command or pending password state."""
        if chat_id in USER_STATES and USER_STATES[chat_id].get("state") == "WAITING_PASSWORD":
            handle_password_input(self.client, chat_id, text, message_id)
        else:
            handle_command(self.client, self.config, chat_id, text)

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
                    subprocess.run(["swww", "img", dest_path], check=True)
                    self.client.send_message(
                        chat_id,
                        f"✅ Wallpaper berhasil diubah dan disimpan ke:\n`{dest_path}`",
                    )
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
        handle_command(self.client, self.config, chat_id, cb_data)
