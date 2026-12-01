"""Shared test fixtures: FakeDriver (no real OS calls) and local FakeTelegramServer."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Literal

import pytest

from lapctl.channels.telegram.api import TelegramClient
from lapctl.drivers.base import BaseDriver


class FakeDriver(BaseDriver):
    """In-memory mock driver that never executes real OS commands."""

    name = "fake"
    capabilities = frozenset({"system_status", "screenshot", "power", "shell", "wallpaper"})

    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []
        self.battery_state: tuple[int, bool, bool] | None = (85, False, True)
        self.compress_ok = False

    @classmethod
    def detect(cls) -> bool:
        return True

    def get_battery_state(self) -> tuple[int, bool, bool] | None:
        return self.battery_state

    def get_system_status(self) -> str:
        self.calls.append(("get_system_status", None))
        return "🔋 *Baterai:* 85% (Charging)"

    def get_system_health(self) -> tuple[str, str, float, float, float]:
        return "1j 5m", "45.0°C", 40.0, 100.0, 200.0

    def list_processes(self) -> str:
        return "  PID %CPU %MEM COMMAND\n    1  0.1  0.1 init\n"

    def get_logs(self) -> str:
        return "log line 1\n"

    def get_network_info(self) -> tuple[str, str]:
        return "10 ms", "wlan0 UP"

    def screenshot(self, output_path: str) -> None:
        self.calls.append(("screenshot", output_path))
        Path(output_path).write_bytes(b"PNGDATA")

    def webcam_photo(self, output_path: str) -> None:
        self.calls.append(("webcam_photo", output_path))
        Path(output_path).write_bytes(b"JPGDATA")

    def webcam_video(self, output_path: str, duration: int) -> None:
        self.calls.append(("webcam_video", (output_path, duration)))
        Path(output_path).write_bytes(b"MP4DATA")

    def record_audio(self, output_path: str, duration: int) -> None:
        self.calls.append(("record_audio", (output_path, duration)))
        Path(output_path).write_bytes(b"OGGDATA")

    def screenrecord(self, output_path: str, duration: int) -> None:
        self.calls.append(("screenrecord", (output_path, duration)))
        Path(output_path).write_bytes(b"MP4DATA")

    def play_audio_url(self, url: str, loop_count: int = 1) -> None:
        self.calls.append(("play_audio_url", (url, loop_count)))

    def open_url(self, url: str) -> None:
        self.calls.append(("open_url", url))

    def lock_screen(self) -> None:
        self.calls.append(("lock_screen", None))

    def power_action(self, action: Literal["suspend", "reboot", "shutdown"]) -> None:
        self.calls.append(("power_action", action))

    def set_volume(self, level: int) -> None:
        self.calls.append(("set_volume", level))

    def set_mute(self, muted: bool) -> None:
        self.calls.append(("set_mute", muted))

    def step_volume(self, delta: str) -> str:
        self.calls.append(("step_volume", delta))
        return "Volume: 0.50"

    def media_control(self, action: Literal["play", "pause", "next", "previous"]) -> None:
        self.calls.append(("media_control", action))

    def play_beep(self, sound_type: str) -> None:
        self.calls.append(("play_beep", sound_type))

    def set_brightness(self, level: int) -> None:
        self.calls.append(("set_brightness", level))

    def notify(self, title: str, message: str) -> None:
        self.calls.append(("notify", (title, message)))

    def set_wallpaper(self, path: str) -> None:
        self.calls.append(("set_wallpaper", path))

    def get_clipboard(self) -> str:
        return "clipboard-text"

    def set_clipboard(self, text: str) -> int:
        self.calls.append(("set_clipboard", text))
        return 0

    def get_cursor_pos(self) -> str:
        return "100, 200"

    def move_cursor(self, x: int, y: int) -> None:
        self.calls.append(("move_cursor", (x, y)))

    def mouse_click(self) -> None:
        self.calls.append(("mouse_click", None))

    def keyboard_type(self, text: str) -> None:
        self.calls.append(("keyboard_type", text))

    def keyboard_key(self, key: str) -> None:
        self.calls.append(("keyboard_key", key))

    def find_files(self, query: str, roots: list[Path]) -> str:
        self.calls.append(("find_files", (query, roots)))
        return ""

    def run_command(self, command: str, timeout: int = 15) -> str:
        self.calls.append(("run_command", command))
        return f"ran: {command}"

    def compress_video(self, input_path: str, output_path: str, target_mb: int = 45) -> bool:
        self.calls.append(("compress_video", (input_path, output_path, target_mb)))
        if self.compress_ok:
            Path(output_path).write_bytes(b"SMALLMP4")
            return True
        return False


class FakeTelegramServer:
    """Local HTTP server mimicking Telegram Bot API endpoints."""

    def __init__(self) -> None:
        self.requests: list[tuple[str, bytes]] = []
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(length) if length else b""
                parent.requests.append((self.path, body))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                resp = {"ok": True, "result": {"message_id": len(parent.requests)}}
                self.wfile.write(json.dumps(resp).encode("utf-8"))

            def do_GET(self) -> None:
                parent.requests.append((self.path, b""))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                resp = {"ok": True, "result": {"first_name": "FakeBot"}}
                self.wfile.write(json.dumps(resp).encode("utf-8"))

            def log_message(self, format: str, *args: Any) -> None:
                return

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self._thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self._thread.start()

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}/botTEST_TOKEN"

    def make_client(self) -> TelegramClient:
        client = TelegramClient("TEST_TOKEN")
        client.base_url = self.base_url
        client.file_base_url = f"http://127.0.0.1:{self.port}/file/botTEST_TOKEN"
        return client

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def fake_driver() -> FakeDriver:
    return FakeDriver()


@pytest.fixture
def fake_telegram() -> FakeTelegramServer:
    srv = FakeTelegramServer()
    try:
        yield srv
    finally:
        srv.close()
