"""Telegram Bot API HTTP client."""

from __future__ import annotations

import os
import time
from typing import Any

import requests


class TelegramClient:
    """Thin HTTP client for the Telegram Bot API."""

    def __init__(self, token: str) -> None:
        self.token = token
        self.base_url = f"https://api.telegram.org/bot{token}"
        self.file_base_url = f"https://api.telegram.org/file/bot{token}"

    def set_bot_status_online(self) -> bool:
        """Verify bot identity and update short description to online."""
        url_me = f"{self.base_url}/getMe"
        try:
            r = requests.get(url_me, timeout=10)
            if r.status_code == 200:
                res = r.json()
                if res.get("ok"):
                    bot_name = res["result"]["first_name"]

                    if bot_name.startswith("🟢") or bot_name.startswith("🔴"):
                        clean_name = bot_name.lstrip("🟢 ").lstrip("🔴 ")
                        print(f"Membersihkan emoji dari nama bot menjadi: '{clean_name}'")
                        r_name = requests.post(
                            f"{self.base_url}/setMyName",
                            json={"name": clean_name},
                            timeout=10,
                        )
                        if r_name.status_code != 200 or not r_name.json().get("ok"):
                            print(
                                "Gagal membersihkan emoji dari nama bot (rate limited): "
                                f"{r_name.text}"
                            )

                    short_desc = (
                        f"Bot Aktif (Online) 🟢\nTerakhir aktif: {time.strftime('%H:%M:%S')}"
                    )
                    r_desc = requests.post(
                        f"{self.base_url}/setMyShortDescription",
                        json={"short_description": short_desc},
                        timeout=10,
                    )
                    desc_ok = r_desc.status_code == 200 and r_desc.json().get("ok")
                    if desc_ok:
                        print("Status deskripsi bot berhasil disetel ke ONLINE (🟢).")
                        return True
                    print(f"Gagal menyetel deskripsi status online (API error): {r_desc.text}")
                    return False
        except Exception as e:
            print(f"Gagal menyetel status online: {e}")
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
            if r_desc.status_code == 200 and r_desc.json().get("ok"):
                print("Status deskripsi bot berhasil disetel ke OFFLINE (🔴).")
            else:
                print(f"Gagal menyetel deskripsi status offline (API error): {r_desc.text}")
        except Exception as e:
            print(f"Gagal menyetel status offline: {e}")

    def send_message(
        self,
        chat_id: int | str,
        text: str,
        reply_markup: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        """Send a Markdown text message."""
        url = f"{self.base_url}/sendMessage"
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "Markdown",
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        try:
            r = requests.post(url, json=payload, timeout=10)
            if r.status_code == 200:
                return r.json()
        except Exception as e:
            print(f"Gagal mengirim pesan: {e}")
        return None

    def delete_message(self, chat_id: int | str, message_id: int) -> None:
        """Delete a message by ID."""
        url = f"{self.base_url}/deleteMessage"
        payload = {"chat_id": chat_id, "message_id": message_id}
        try:
            requests.post(url, json=payload, timeout=10)
        except Exception as e:
            print(f"Gagal menghapus pesan: {e}")

    def send_photo(
        self,
        chat_id: int | str,
        photo_path: str,
        caption: str | None = None,
    ) -> None:
        """Upload and send a photo file."""
        url = f"{self.base_url}/sendPhoto"
        try:
            with open(photo_path, "rb") as photo:
                files = {"photo": photo}
                payload: dict[str, Any] = {"chat_id": chat_id}
                if caption:
                    payload["caption"] = caption
                requests.post(url, data=payload, files=files, timeout=20)
        except Exception as e:
            print(f"Gagal mengirim foto: {e}")

    def send_video(
        self,
        chat_id: int | str,
        video_path: str,
        caption: str | None = None,
    ) -> None:
        """Upload and send a video file."""
        url = f"{self.base_url}/sendVideo"
        try:
            with open(video_path, "rb") as video:
                files = {"video": video}
                payload: dict[str, Any] = {"chat_id": chat_id}
                if caption:
                    payload["caption"] = caption
                requests.post(url, data=payload, files=files, timeout=40)
        except Exception as e:
            print(f"Gagal mengirim video: {e}")

    def send_document(
        self,
        chat_id: int | str,
        document_path: str,
        caption: str | None = None,
    ) -> None:
        """Upload and send a document file."""
        url = f"{self.base_url}/sendDocument"
        try:
            with open(document_path, "rb") as doc:
                files = {"document": doc}
                payload: dict[str, Any] = {"chat_id": chat_id}
                if caption:
                    payload["caption"] = caption
                requests.post(url, data=payload, files=files, timeout=30)
        except Exception as e:
            print(f"Gagal mengirim dokumen: {e}")

    def send_voice(
        self,
        chat_id: int | str,
        voice_path: str,
        caption: str | None = None,
    ) -> None:
        """Upload and send a voice note."""
        url = f"{self.base_url}/sendVoice"
        try:
            with open(voice_path, "rb") as voice:
                files = {"voice": voice}
                payload: dict[str, Any] = {"chat_id": chat_id}
                if caption:
                    payload["caption"] = caption
                requests.post(url, data=payload, files=files, timeout=30)
        except Exception as e:
            print(f"Gagal mengirim voice note: {e}")

    def send_location(self, chat_id: int | str, lat: float, lon: float) -> None:
        """Send map coordinates."""
        url = f"{self.base_url}/sendLocation"
        payload = {"chat_id": chat_id, "latitude": lat, "longitude": lon}
        try:
            requests.post(url, json=payload, timeout=10)
        except Exception as e:
            print(f"Gagal mengirim lokasi: {e}")

    def answer_callback_query(
        self,
        callback_query_id: str,
        text: str | None = None,
    ) -> None:
        """Acknowledge an inline keyboard callback query."""
        url = f"{self.base_url}/answerCallbackQuery"
        payload: dict[str, Any] = {"callback_query_id": callback_query_id}
        if text:
            payload["text"] = text
        try:
            requests.post(url, json=payload, timeout=10)
        except Exception as e:
            print(f"Gagal menjawab callback query: {e}")

    def download_file(self, file_id: str, dest_path: str) -> bool:
        """Fetch file metadata via getFile and stream-download it to dest_path."""
        url_file_info = f"{self.base_url}/getFile"
        try:
            r = requests.get(url_file_info, params={"file_id": file_id}, timeout=10)
            if r.status_code == 200:
                res = r.json()
                file_path = res.get("result", {}).get("file_path")
                if file_path:
                    download_url = f"{self.file_base_url}/{file_path}"
                    r_file = requests.get(download_url, stream=True, timeout=30)
                    if r_file.status_code == 200:
                        os.makedirs(os.path.dirname(dest_path), exist_ok=True)
                        with open(dest_path, "wb") as f:
                            for chunk in r_file.iter_content(chunk_size=8192):
                                f.write(chunk)
                        return True
        except Exception as e:
            print(f"Gagal mengunduh file dari Telegram: {e}")
        return False

    def get_updates(
        self,
        offset: int | None = None,
        timeout: int = 30,
    ) -> dict[str, Any] | None:
        """Long-poll updates from Telegram."""
        url = f"{self.base_url}/getUpdates"
        params: dict[str, Any] = {"timeout": timeout}
        if offset is not None:
            params["offset"] = offset
        r = requests.get(url, params=params, timeout=timeout + 5)
        if r.status_code == 200:
            return r.json()
        return None

    def set_my_commands(self, commands: list[dict[str, str]]) -> bool:
        """Register bot command list via Telegram setMyCommands."""
        url = f"{self.base_url}/setMyCommands"
        try:
            r = requests.post(url, json={"commands": commands}, timeout=10)
            return r.status_code == 200 and bool(r.json().get("ok"))
        except Exception as e:
            print(f"Gagal menyetel setMyCommands: {e}")
            return False
