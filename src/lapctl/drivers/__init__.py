"""OS/desktop environment drivers and auto-detection for Lapctl."""

from __future__ import annotations

from lapctl.drivers.base import BaseDriver
from lapctl.drivers.linux_hyprland import LinuxHyprlandDriver
from lapctl.drivers.windows import WindowsDriver


def get_active_driver() -> BaseDriver:
    """Detect and instantiate the matching OS driver."""
    if WindowsDriver.detect():
        return WindowsDriver()
    return LinuxHyprlandDriver()
