"""Long-polling loop with fail-closed auth and non-blocking worker pool."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from lapctl.channels.telegram.api import TelegramClient
from lapctl.channels.telegram.auth import is_authorized, log_ignored_update

logger = logging.getLogger(__name__)


class TelegramPoller:
    """Runs Telegram long-polling and dispatches authorized private updates."""

    def __init__(
        self,
        client: TelegramClient,
        allowed_user_id: int,
        on_text: Callable[[int | str, str, int | None, str, int], None],
        on_document: Callable[[int | str, str, str, str, int], None],
        on_photo: Callable[[int | str, str, str, str, int], None],
        on_callback: Callable[[int | str, str, str, int, int | None], None],
        on_before_update: Callable[[], None] | None = None,
        max_workers: int = 4,
    ) -> None:
        self.client = client
        self.allowed_user_id = allowed_user_id
        self.on_text = on_text
        self.on_document = on_document
        self.on_photo = on_photo
        self.on_callback = on_callback
        self.on_before_update = on_before_update
        self._executor = ThreadPoolExecutor(
            max_workers=max_workers, thread_name_prefix="lapctl-worker"
        )

    def process_update(self, update: dict[str, Any], async_dispatch: bool = True) -> None:
        """Authorize and dispatch a single Telegram update."""
        if self.on_before_update is not None:
            self.on_before_update()

        message = update.get("message")
        if message:
            sender_id = message.get("from", {}).get("id", 0)
            chat = message.get("chat", {})
            chat_id = chat.get("id", 0)
            chat_type = chat.get("type", "")
            username = message.get("from", {}).get("username", "Unknown")

            if not is_authorized(sender_id, self.allowed_user_id, chat_type=chat_type):
                log_ignored_update(sender_id, chat_type)
                return

            if "text" in message:
                self._dispatch(
                    async_dispatch,
                    self.on_text,
                    chat_id,
                    message["text"],
                    message.get("message_id"),
                    username,
                    sender_id,
                )
            elif "document" in message:
                doc = message["document"]
                self._dispatch(
                    async_dispatch,
                    self.on_document,
                    chat_id,
                    doc["file_id"],
                    doc.get("file_name", "upload"),
                    username,
                    sender_id,
                )
            elif "photo" in message:
                photo_list = message["photo"]
                if photo_list:
                    largest_photo = photo_list[-1]
                    caption = message.get("caption", "").strip().lower()
                    self._dispatch(
                        async_dispatch,
                        self.on_photo,
                        chat_id,
                        largest_photo["file_id"],
                        caption,
                        username,
                        sender_id,
                    )
            return

        cb = update.get("callback_query")
        if cb:
            sender_id = cb.get("from", {}).get("id", 0)
            msg = cb.get("message") or {}
            chat = msg.get("chat", {})
            chat_id = chat.get("id", 0)
            chat_type = chat.get("type", "")
            cb_data = cb.get("data", "")

            if not is_authorized(sender_id, self.allowed_user_id, chat_type=chat_type):
                log_ignored_update(sender_id, chat_type)
                return

            self.client.answer_callback_query(cb["id"])
            username = cb.get("from", {}).get("username", "Unknown")
            message_id = msg.get("message_id")
            self._dispatch(
                async_dispatch,
                self.on_callback,
                chat_id,
                cb_data,
                username,
                sender_id,
                message_id,
            )

    def _dispatch(self, async_dispatch: bool, fn: Callable[..., None], *args: Any) -> None:
        if async_dispatch:
            self._executor.submit(self._safe_call, fn, *args)
        else:
            self._safe_call(fn, *args)

    @staticmethod
    def _safe_call(fn: Callable[..., None], *args: Any) -> None:
        try:
            fn(*args)
        except Exception as e:
            logger.exception("Unhandled error in worker: %s", e)

    def run(self) -> None:
        """Start the blocking long-polling loop."""
        is_online_status_set = self.client.set_bot_status_online()
        last_online_attempt = time.time()
        offset: int | None = None

        print("=" * 40)
        print("Lapctl agent sedang berjalan...")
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
                                self.process_update(update, async_dispatch=True)
                except Exception as e:
                    logger.warning("Polling error: %s", e)
                    time.sleep(5)
        finally:
            self._executor.shutdown(wait=False)
            self.client.set_bot_status_offline()
