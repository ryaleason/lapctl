"""Driver contract and NotSupported error for OS/desktop operations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Literal


class NotSupported(Exception):
    """Raised when the active driver does not support a requested operation."""

    def __init__(self, feature: str, reason: str | None = None) -> None:
        self.feature = feature
        self.reason = reason or f"Fitur '{feature}' tidak didukung pada platform/driver ini."
        super().__init__(self.reason)


class BaseDriver(ABC):
    """Abstract contract for all OS and desktop environment operations."""

    name: str = "base"
    capabilities: frozenset[str] = frozenset()

    @classmethod
    @abstractmethod
    def detect(cls) -> bool:
        """Return True if this driver matches the current OS and desktop session."""

    def prepare_env(self) -> None:
        """Refresh GUI/session environment variables if needed."""

    @abstractmethod
    def get_battery_state(self) -> tuple[int, bool, bool] | None:
        """Return (capacity_pct, is_discharging, is_charging_or_full) or None."""

    def get_cpu_temperature(self) -> float | None:
        """Return current CPU temperature in Celsius, or None if unavailable."""
        return None

    @abstractmethod
    def get_system_status(self) -> str:
        """Return formatted system status summary."""

    @abstractmethod
    def get_system_health(self) -> tuple[str, str, float, float, float]:
        """Return (uptime_str, temp_str, disk_used_pct, disk_free_gb, disk_total_gb)."""

    @abstractmethod
    def list_processes(self) -> str:
        """Return top processes output."""

    @abstractmethod
    def get_logs(self) -> str:
        """Return recent service logs."""

    @abstractmethod
    def get_network_info(self) -> tuple[str, str]:
        """Return (ping_latency_str, active_interfaces_str)."""

    @abstractmethod
    def screenshot(self, output_path: str) -> None:
        """Capture a screenshot to output_path."""

    @abstractmethod
    def webcam_photo(self, output_path: str) -> None:
        """Capture a webcam photo to output_path."""

    @abstractmethod
    def webcam_video(self, output_path: str, duration: int) -> None:
        """Record webcam video for duration seconds to output_path."""

    @abstractmethod
    def record_audio(self, output_path: str, duration: int) -> None:
        """Record microphone audio for duration seconds to output_path."""

    @abstractmethod
    def screenrecord(self, output_path: str, duration: int) -> None:
        """Record the screen for duration seconds to output_path."""

    @abstractmethod
    def play_audio_url(self, url: str, loop_count: int = 1) -> None:
        """Play an audio stream URL in the background."""

    @abstractmethod
    def open_url(self, url: str) -> None:
        """Open a URL in the default browser."""

    @abstractmethod
    def lock_screen(self) -> None:
        """Lock the desktop session."""

    @abstractmethod
    def power_action(self, action: Literal["suspend", "reboot", "shutdown"]) -> None:
        """Execute a system power action."""

    @abstractmethod
    def set_volume(self, level: int) -> None:
        """Set default audio sink volume (0-100) and unmute."""

    @abstractmethod
    def set_mute(self, muted: bool) -> None:
        """Mute or unmute default audio sink."""

    @abstractmethod
    def step_volume(self, delta: str) -> str:
        """Adjust volume by delta (e.g. '0.05+', '0.05-') and return new reading."""

    @abstractmethod
    def media_control(self, action: Literal["play", "pause", "next", "previous"]) -> None:
        """Control active media player."""

    @abstractmethod
    def play_beep(self, sound_type: str) -> None:
        """Play a local notification sound."""

    @abstractmethod
    def set_brightness(self, level: int) -> None:
        """Set display brightness percentage (0-100)."""

    @abstractmethod
    def notify(self, title: str, message: str) -> None:
        """Display a desktop notification."""

    @abstractmethod
    def set_wallpaper(self, path: str) -> None:
        """Set desktop wallpaper from an image file path."""

    @abstractmethod
    def get_clipboard(self) -> str:
        """Read current text from clipboard."""

    @abstractmethod
    def set_clipboard(self, text: str) -> int:
        """Write text to clipboard and return exit code."""

    @abstractmethod
    def get_cursor_pos(self) -> str:
        """Return current cursor coordinates."""

    @abstractmethod
    def move_cursor(self, x: int, y: int) -> None:
        """Move cursor to (x, y)."""

    @abstractmethod
    def mouse_click(self) -> None:
        """Perform a left mouse click."""

    @abstractmethod
    def keyboard_type(self, text: str) -> None:
        """Type text via virtual keyboard."""

    @abstractmethod
    def keyboard_key(self, key: str) -> None:
        """Press a single key via virtual keyboard."""

    @abstractmethod
    def find_files(self, query: str, roots: list[Path]) -> str:
        """Search files matching query within allowed roots."""

    @abstractmethod
    def run_command(self, command: str, timeout: int = 15) -> str:
        """Execute a command (without shell=True) and return combined output."""

    def compress_video(self, input_path: str, output_path: str, target_mb: int = 45) -> bool:
        """Compress a video file to fit under target_mb. Return True on success."""
        return False
