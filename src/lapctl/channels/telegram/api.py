"""Telegram Bot API HTTP client with response status checking."""

from __future__ import annotations

import logging
import os
import time
from typing import Any

import requests

logger = logging.getLogger(__name__)

MAX_TELEGRAM_DOWNLOAD_BYTES = 20 * 1024 * 1024


class TelegramAPIError(RuntimeError):
    """Raised or logged when a Telegram Bot API HTTP call fails."""


class TelegramClient:
    """Thin HTTP client for the Telegram Bot API."""

    def __init__(self, token: str) -> None:
        self.token = token
        self.base_url = f"https://api.telegram.org/bot{token}"
        self.file_base_url = f"https://api.telegram.org/file/bot{token}"

    @staticmethod
    def _check_response(resp: requests.Response, action: str) -> dict[str, Any] | None:
        if resp.status_code != 200:
            logger.warning("Telegram %s failed with HTTP %s", action, resp.status_code)
            return None
        try:
            data: dict[str, Any] = resp.json()
        except ValueError:
            logger.warning("Telegram %s returned invalid JSON", action)
            return None
        if not data.get("ok"):
            logger.warning(
                "Telegram %s returned ok=false: %s",
                action,
                data.get("description", "unknown error"),
            )
            return None
        return data

    @staticmethod
    def _post_with_retry(
        url: str,
        *,
        retries: int = 2,
        **kwargs: Any,
    ) -> requests.Response:
        last_exc: Exception | None = None
        for attempt in range(retries):
            try:
                return requests.post(url, **kwargs)
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as exc:
                last_exc = exc
                if attempt + 1 < retries:
                    time.sleep(0.5)
        assert last_exc is not None
        raise last_exc

    def get_me(self) -> dict[str, Any] | None:
        """Fetch bot profile metadata via getMe."""
        try:
            r = requests.get(f"{self.base_url}/getMe", timeout=10)
            res = self._check_response(r, "getMe")
            return res.get("result") if res else None
        except Exception as e:
            logger.warning("getMe error: %s", e)
            return None

    def delete_webhook(self, drop_pending_updates: bool = False) -> bool:
        """Clear any configured webhook so long polling can run."""
        try:
            r = self._post_with_retry(
                f"{self.base_url}/deleteWebhook",
                json={"drop_pending_updates": drop_pending_updates},
                timeout=10,
            )
            return self._check_response(r, "deleteWebhook") is not None
        except Exception as e:
            logger.warning("deleteWebhook error: %s", e)
            return False

    def set_bot_status_online(self) -> bool:
        """Verify bot identity and update short description to online."""
        try:
            r = requests.get(f"{self.base_url}/getMe", timeout=10)
            res = self._check_response(r, "getMe")
            if not res:
                return False

            bot_name = res["result"]["first_name"]
            if bot_name.startswith("🟢") or bot_name.startswith("🔴"):
                clean_name = bot_name.lstrip("🟢 ").lstrip("🔴 ")
                r_name = self._post_with_retry(
                    f"{self.base_url}/setMyName",
                    json={"name": clean_name},
                    timeout=10,
                )
                self._check_response(r_name, "setMyName")

            short_desc = f"Bot Aktif (Online) 🟢\nTerakhir aktif: {time.strftime('%H:%M:%S')}"
            r_desc = self._post_with_retry(
                f"{self.base_url}/setMyShortDescription",
                json={"short_description": short_desc},
                timeout=10,
            )
            return self._check_response(r_desc, "setMyShortDescription") is not None
        except Exception as e:
            logger.warning("Failed to set bot status online: %s", e)
            return False

    def set_bot_status_offline(self) -> None:
        """Update bot short description to offline."""
        try:
            short_desc = (
                f"Bot Nonaktif (Offline) 🔴\nTerakhir aktif: {time.strftime('%d-%m-%Y %H:%M:%S')}"
            )
            r_desc = requests.post(
                f"{self.base_url}/setMyShortDescription",
                json={"short_description": short_desc},
                timeout=10,
            )
            self._check_response(r_desc, "setMyShortDescription(offline)")
        except Exception as e:
            logger.warning("Failed to set bot status offline: %s", e)

    def send_message(
        self,
        chat_id: int | str,
        text: str,
        reply_markup: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        """Send a Markdown text message."""
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "Markdown",
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        try:
            r = self._post_with_retry(f"{self.base_url}/sendMessage", json=payload, timeout=10)
            return self._check_response(r, "sendMessage")
        except Exception as e:
            logger.warning("sendMessage error: %s", e)
            return None

    def delete_message(self, chat_id: int | str, message_id: int) -> bool:
        """Delete a message by ID."""
        payload = {"chat_id": chat_id, "message_id": message_id}
        try:
            r = requests.post(f"{self.base_url}/deleteMessage", json=payload, timeout=10)
            return self._check_response(r, "deleteMessage") is not None
        except Exception as e:
            logger.warning("deleteMessage error: %s", e)
            return False

    def send_photo(
        self,
        chat_id: int | str,
        photo_path: str,
        caption: str | None = None,
    ) -> bool:
        """Upload and send a photo file."""
        try:
            with open(photo_path, "rb") as photo:
                payload: dict[str, Any] = {"chat_id": chat_id}
                if caption:
                    payload["caption"] = caption
                r = requests.post(
                    f"{self.base_url}/sendPhoto",
                    data=payload,
                    files={"photo": photo},
                    timeout=20,
                )
                return self._check_response(r, "sendPhoto") is not None
        except Exception as e:
            logger.warning("sendPhoto error: %s", e)
            return False

    def send_video(
        self,
        chat_id: int | str,
        video_path: str,
        caption: str | None = None,
    ) -> bool:
        """Upload and send a video file."""
        try:
            with open(video_path, "rb") as video:
                payload: dict[str, Any] = {"chat_id": chat_id}
                if caption:
                    payload["caption"] = caption
                r = requests.post(
                    f"{self.base_url}/sendVideo",
                    data=payload,
                    files={"video": video},
                    timeout=40,
                )
                return self._check_response(r, "sendVideo") is not None
        except Exception as e:
            logger.warning("sendVideo error: %s", e)
            return False

    def send_document(
        self,
        chat_id: int | str,
        document_path: str,
        caption: str | None = None,
    ) -> bool:
        """Upload and send a document file."""
        try:
            with open(document_path, "rb") as doc:
                payload: dict[str, Any] = {"chat_id": chat_id}
                if caption:
                    payload["caption"] = caption
                r = requests.post(
                    f"{self.base_url}/sendDocument",
                    data=payload,
                    files={"document": doc},
                    timeout=30,
                )
                return self._check_response(r, "sendDocument") is not None
        except Exception as e:
            logger.warning("sendDocument error: %s", e)
            return False

    def send_voice(
        self,
        chat_id: int | str,
        voice_path: str,
        caption: str | None = None,
    ) -> bool:
        """Upload and send a voice note."""
        try:
            with open(voice_path, "rb") as voice:
                payload: dict[str, Any] = {"chat_id": chat_id}
                if caption:
                    payload["caption"] = caption
                r = requests.post(
                    f"{self.base_url}/sendVoice",
                    data=payload,
                    files={"voice": voice},
                    timeout=30,
                )
                return self._check_response(r, "sendVoice") is not None
        except Exception as e:
            logger.warning("sendVoice error: %s", e)
            return False

    def send_location(self, chat_id: int | str, lat: float, lon: float) -> bool:
        """Send map coordinates."""
        payload = {"chat_id": chat_id, "latitude": lat, "longitude": lon}
        try:
            r = requests.post(f"{self.base_url}/sendLocation", json=payload, timeout=10)
            return self._check_response(r, "sendLocation") is not None
        except Exception as e:
            logger.warning("sendLocation error: %s", e)
            return False

    def answer_callback_query(
        self,
        callback_query_id: str,
        text: str | None = None,
    ) -> bool:
        """Acknowledge an inline keyboard callback query."""
        payload: dict[str, Any] = {"callback_query_id": callback_query_id}
        if text:
            payload["text"] = text
        try:
            r = requests.post(f"{self.base_url}/answerCallbackQuery", json=payload, timeout=10)
            return self._check_response(r, "answerCallbackQuery") is not None
        except Exception as e:
            logger.warning("answerCallbackQuery error: %s", e)
            return False

    def download_file(self, file_id: str, dest_path: str) -> bool:
        """Fetch file metadata via getFile and stream-download it to dest_path."""
        try:
            r = requests.get(f"{self.base_url}/getFile", params={"file_id": file_id}, timeout=10)
            res = self._check_response(r, "getFile")
            if not res:
                return False
            result = res.get("result", {})
            file_size = result.get("file_size", 0)
            if isinstance(file_size, int) and file_size > MAX_TELEGRAM_DOWNLOAD_BYTES:
                logger.warning("Telegram file exceeds 20 MB download limit (%s bytes)", file_size)
                return False
            file_path = result.get("file_path")
            if not file_path:
                return False

            download_url = f"{self.file_base_url}/{file_path}"
            r_file = requests.get(download_url, stream=True, timeout=30)
            if r_file.status_code != 200:
                logger.warning("File download failed with HTTP %s", r_file.status_code)
                return False

            os.makedirs(os.path.dirname(dest_path), exist_ok=True)
            with open(dest_path, "wb") as f:
                for chunk in r_file.iter_content(chunk_size=8192):
                    f.write(chunk)
            return True
        except Exception as e:
            logger.warning("download_file error: %s", e)
            return False

    def get_updates(
        self,
        offset: int | None = None,
        timeout: int = 30,
    ) -> dict[str, Any] | None:
        """Long-poll updates from Telegram."""
        params: dict[str, Any] = {"timeout": timeout}
        if offset is not None:
            params["offset"] = offset
        r = requests.get(f"{self.base_url}/getUpdates", params=params, timeout=timeout + 5)
        return self._check_response(r, "getUpdates")

    def set_my_commands(self, commands: list[dict[str, str]]) -> bool:
        """Register bot command list via Telegram setMyCommands."""
        try:
            r = requests.post(
                f"{self.base_url}/setMyCommands",
                json={"commands": commands},
                timeout=10,
            )
            return self._check_response(r, "setMyCommands") is not None
        except Exception as e:
            logger.warning("setMyCommands error: %s", e)
            return False
