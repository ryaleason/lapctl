"""Long-polling loop for Telegram Bot API updates."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from lapctl.channels.telegram.api import TelegramClient
from lapctl.channels.telegram.auth import (
    is_authorized,
    send_access_denied_callback,
    send_access_denied_message,
)


class TelegramPoller:
    """Runs Telegram long-polling and dispatches authorized updates."""

    def __init__(
        self,
        client: TelegramClient,
        allowed_user_id: int,
        on_text: Callable[[int | str, str, int | None, str], None],
        on_document: Callable[[int | str, str, str, str], None],
        on_photo: Callable[[int | str, str, str, str], None],
        on_callback: Callable[[int | str, str, str], None],
        on_before_update: Callable[[], None] | None = None,
    ) -> None:
        self.client = client
        self.allowed_user_id = allowed_user_id
        self.on_text = on_text
        self.on_document = on_document
        self.on_photo = on_photo
        self.on_callback = on_callback
        self.on_before_update = on_before_update

    def _process_update(self, update: dict[str, Any]) -> None:
        if self.on_before_update is not None:
            self.on_before_update()

        message = update.get("message")
        if message:
            sender_id = message["from"]["id"]
            chat_id = message["chat"]["id"]
            username = message["from"].get("username", "Unknown")

            if is_authorized(sender_id, self.allowed_user_id):
                if "text" in message:
                    text = message["text"]
                    print(f"[Pesan Masuk] Dari: {username} (ID: {sender_id}) | Isi: {text}")
                    self.on_text(chat_id, text, message.get("message_id"), username)
                elif "document" in message:
                    doc = message["document"]
                    file_id = doc["file_id"]
                    file_name = doc.get("file_name", "upload")
                    self.on_document(chat_id, file_id, file_name, username)
                elif "photo" in message:
                    photo_list = message["photo"]
                    if photo_list:
                        largest_photo = photo_list[-1]
                        file_id = largest_photo["file_id"]
                        caption = message.get("caption", "").strip().lower()
                        self.on_photo(chat_id, file_id, caption, username)
            else:
                text = message.get("text", "(bukan teks)")
                print(
                    f"[Akses Ditolak] Percobaan dari ID tidak dikenal: {sender_id} | Isi: {text}"
                )
                send_access_denied_message(self.client, chat_id, sender_id)
            return

        cb = update.get("callback_query")
        if cb:
            sender_id = cb["from"]["id"]
            chat_id = cb["message"]["chat"]["id"]
            cb_data = cb.get("data", "")
            self.client.answer_callback_query(cb["id"])

            if is_authorized(sender_id, self.allowed_user_id):
                username = cb["from"].get("username", "Unknown")
                print(f"[Callback Query] Dari: {username} | Data: {cb_data}")
                self.on_callback(chat_id, cb_data, username)
            else:
                print(f"[Callback Query Akses Ditolak] Dari: {sender_id}")
                send_access_denied_callback(self.client, chat_id, sender_id)

    def run(self) -> None:
        """Start the blocking long-polling loop."""
        is_online_status_set = self.client.set_bot_status_online()
        last_online_attempt = time.time()
        offset: int | None = None

        print("=" * 40)
        print("Telegram Remote Bot sedang berjalan...")
        print("Tekan Ctrl+C untuk menghentikan.")
        print("=" * 40)

        try:
            while True:
                try:
                    data = self.client.get_updates(offset=offset, timeout=30)
                    if data is not None:
                        if not is_online_status_set:
                            current_time = time.time()
                            if current_time - last_online_attempt > 60:
                                is_online_status_set = self.client.set_bot_status_online()
                                last_online_attempt = current_time
                        if "result" in data:
                            for update in data["result"]:
                                offset = update["update_id"] + 1
                                self._process_update(update)
                except Exception as e:
                    print(f"Error polling: {e}")
                    time.sleep(5)
        finally:
            self.client.set_bot_status_offline()
