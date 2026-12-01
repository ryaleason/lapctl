"""Tests for WindowsDriver (with subprocess mocked) and driver auto-selection."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from lapctl.drivers import get_active_driver
from lapctl.drivers.base import NotSupported
from lapctl.drivers.linux_hyprland import LinuxHyprlandDriver
from lapctl.drivers.windows import WindowsDriver


def test_get_active_driver_selects_windows(monkeypatch) -> None:
    monkeypatch.setattr(
        "lapctl.drivers.windows.WindowsDriver.detect", classmethod(lambda cls: True)
    )
    drv = get_active_driver()
    assert isinstance(drv, WindowsDriver)


def test_get_active_driver_selects_linux_hyprland(monkeypatch) -> None:
    monkeypatch.setattr(
        "lapctl.drivers.windows.WindowsDriver.detect", classmethod(lambda cls: False)
    )
    drv = get_active_driver()
    assert isinstance(drv, LinuxHyprlandDriver)


def test_windows_driver_lock_and_power_mocked(monkeypatch) -> None:
    calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr("lapctl.drivers.windows.subprocess.run", fake_run)
    drv = WindowsDriver()

    drv.lock_screen()
    drv.power_action("shutdown")
    drv.power_action("reboot")
    drv.power_action("suspend")

    assert calls[0][0] == "rundll32.exe"
    assert calls[1] == ["shutdown", "/s", "/t", "0"]
    assert calls[2] == ["shutdown", "/r", "/t", "0"]
    assert calls[3][0] == "rundll32.exe"


def test_windows_driver_find_files_and_notsupported(tmp_path: Path) -> None:
    root = tmp_path / "Downloads"
    root.mkdir()
    (root / "laporan_akhir.pdf").write_text("x", encoding="utf-8")

    drv = WindowsDriver()
    found = drv.find_files("laporan", [root])
    assert "laporan_akhir.pdf" in found

    with pytest.raises(NotSupported):
        drv.get_logs()
    with pytest.raises(NotSupported):
        drv.set_volume(50)
