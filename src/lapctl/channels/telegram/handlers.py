"""Telegram update handlers bridging TelegramPoller, Registry, Core, Driver, and Render."""

from __future__ import annotations

import logging
import time
from typing import Any

from lapctl.channels.telegram.api import TelegramClient
from lapctl.channels.telegram.render import render_output
from lapctl.core.commands import build_default_registry, dispatch_command
from lapctl.core.confirm import ConfirmationManager
from lapctl.core.paths import (
    default_upload_dir,
    resolve_allowed_roots,
    sanitize_upload_filename,
)
from lapctl.core.ratelimit import RateLimiter
from lapctl.drivers.base import BaseDriver, NotSupported
from lapctl.registry import CommandRegistry, get_active_profile

logger = logging.getLogger(__name__)


class TelegramHandlers:
    """Handles authorized Telegram text, upload, and callback events."""

    def __init__(
        self,
        client: TelegramClient,
        config: dict[str, Any],
        driver: BaseDriver,
        registry: CommandRegistry | None = None,
        confirmations: ConfirmationManager | None = None,
        rate_limiter: RateLimiter | None = None,
    ) -> None:
        self.client = client
        self.config = config
        self.driver = driver
        self.registry = registry or build_default_registry()
        self.confirmations = confirmations or ConfirmationManager(ttl_seconds=30.0)
        self.rate_limiter = rate_limiter or RateLimiter(max_requests=20, window_seconds=60.0)

    def _run_and_render(self, chat_id: int | str, text: str, owner_id: int) -> None:
        output = dispatch_command(
            self.registry,
            self.config,
            self.driver,
            chat_id,
            text,
            owner_id=owner_id,
            confirmations=self.confirmations,
            rate_limiter=self.rate_limiter,
        )
        render_output(self.client, chat_id, output, driver=self.driver)

    def on_text(
        self,
        chat_id: int | str,
        text: str,
        message_id: int | None,
        username: str,
        owner_id: int = 0,
    ) -> None:
        """Dispatch incoming text command."""
        logger.info("Command from owner_id=%s", owner_id)
        self._run_and_render(chat_id, text, owner_id=owner_id)

    def on_document(
        self,
        chat_id: int | str,
        file_id: str,
        file_name: str,
        username: str,
        owner_id: int = 0,
    ) -> None:
        """Save uploaded document into sanitized path inside allowed_roots."""
        if not self.rate_limiter.allow(owner_id):
            self.client.send_message(
                chat_id, "⏳ Terlalu banyak perintah dalam waktu singkat. Coba lagi sebentar."
            )
            return
        if get_active_profile(self.config) != "lengkap":
            self.client.send_message(
                chat_id, "🔒 Upload file dinonaktifkan pada profil izin saat ini."
            )
            return

        safe_name = sanitize_upload_filename(file_name)
        roots = resolve_allowed_roots(self.config)
        dest_dir = default_upload_dir(roots, "TelegramBot")
        dest_path = str(dest_dir / safe_name)

        self.client.send_message(chat_id, f"📥 Menerima file `{safe_name}`...")
        if self.client.download_file(file_id, dest_path):
            self.client.send_message(chat_id, f"✅ File berhasil disimpan ke:\n`{dest_path}`")
        else:
            self.client.send_message(chat_id, f"❌ Gagal mengunduh file `{safe_name}`.")

    def on_photo(
        self,
        chat_id: int | str,
        file_id: str,
        caption: str,
        username: str,
        owner_id: int = 0,
    ) -> None:
        """Save uploaded photo, or apply it as wallpaper when caption is /wallpaper."""
        if not self.rate_limiter.allow(owner_id):
            self.client.send_message(
                chat_id, "⏳ Terlalu banyak perintah dalam waktu singkat. Coba lagi sebentar."
            )
            return

        roots = resolve_allowed_roots(self.config)
        if caption == "/wallpaper":
            if get_active_profile(self.config) == "aman":
                self.client.send_message(
                    chat_id, "🔒 Ubah wallpaper dinonaktifkan pada profil aman."
                )
                return
            pictures_dir = default_upload_dir(roots, "wallpapers")
            dest_path = str(pictures_dir / "telegram_wallpaper.jpg")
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
                    self.client.send_message(chat_id, f"⚠️ Gagal menerapkan wallpaper: {e}")
            else:
                self.client.send_message(chat_id, "❌ Gagal mengunduh foto.")
        else:
            if get_active_profile(self.config) != "lengkap":
                self.client.send_message(
                    chat_id, "🔒 Upload foto dinonaktifkan pada profil izin saat ini."
                )
                return
            file_name = sanitize_upload_filename(f"photo_{int(time.time())}.jpg")
            dest_dir = default_upload_dir(roots, "TelegramBot")
            dest_path = str(dest_dir / file_name)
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
        owner_id: int = 0,
        message_id: int | None = None,
    ) -> None:
        """Delete previous inline message (unless no-op) and dispatch callback."""
        if message_id is not None and cb_data.strip().lower() != "/none":
            self.client.delete_message(chat_id, message_id)
        self._run_and_render(chat_id, cb_data, owner_id=owner_id)
