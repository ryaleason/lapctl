"""Tests for Lapctl CLI subcommands and TelegramClient setup helpers."""

from __future__ import annotations

from pathlib import Path

import pytest

from lapctl import cli
from lapctl.config import write_toml_config


def test_cli_version(capsys) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "lapctl 0.1.4" in out


def test_cli_doctor_reports_missing_tools(monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        "lapctl.cli.shutil.which", lambda name: "/usr/bin/grim" if name == "grim" else None
    )
    monkeypatch.setattr("lapctl.cli.LinuxHyprlandDriver.detect", lambda: True)
    rc = cli.main(["doctor"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "grim" in out
    assert "[OK" in out
    assert "[TIDAK ADA" in out


def test_cli_config_masks_secrets_and_updates_profile(tmp_path: Path, monkeypatch, capsys) -> None:
    cfg_path = tmp_path / "config.toml"
    write_toml_config(
        cfg_path,
        {
            "telegram": {"bot_token": "SUPER_SECRET_BOT_TOKEN", "owner_id": 123456},
            "general": {"device_name": "ThinkPad", "language": "id", "profile": "standar"},
            "files": {"allowed_roots": ["~/Downloads"]},
            "battery": {"notify_low": 20, "notify_full": True},
            "external": {"tts": False, "geoip": False, "ntfy_topic": "my-secret-ntfy"},
        },
    )
    monkeypatch.setattr("lapctl.cli.default_config_path", lambda: cfg_path)

    rc = cli.main(["config", "--profile", "aman"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "SUPER_SECRET_BOT_TOKEN" not in out
    assert "123456" not in out
    assert "my-secret-ntfy" not in out
    assert "[DISEMBUNYIKAN]" in out
    assert "aman" in out


def test_telegram_client_get_me_and_delete_webhook(fake_telegram) -> None:
    client = fake_telegram.make_client()
    me = client.get_me()
    assert me is not None and me["first_name"] == "FakeBot"
    assert client.delete_webhook() is True


def test_cli_config_change_token(tmp_path: Path, monkeypatch, capsys) -> None:
    cfg_path = tmp_path / "config.toml"
    write_toml_config(
        cfg_path,
        {
            "telegram": {"bot_token": "OLD_TOKEN", "owner_id": 123456},
            "general": {"device_name": "ThinkPad", "language": "id", "profile": "standar"},
            "files": {"allowed_roots": ["~/Downloads"]},
            "battery": {"notify_low": 20, "notify_full": True},
            "external": {"tts": False, "geoip": False, "ntfy_topic": ""},
        },
    )
    monkeypatch.setattr("lapctl.cli.default_config_path", lambda: cfg_path)
    monkeypatch.setattr("lapctl.cli.getpass.getpass", lambda _prompt: "NEW_SECRET_TOKEN")
    monkeypatch.setattr(
        "lapctl.cli.TelegramClient.get_me",
        lambda self: {"username": "new_lapctl_bot"} if self.token == "NEW_SECRET_TOKEN" else None,
    )
    monkeypatch.setattr("lapctl.cli.TelegramClient.delete_webhook", lambda self, **kw: True)

    rc = cli.main(["config", "--change-token"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "NEW_SECRET_TOKEN" not in out
    assert "new_lapctl_bot" in out
    assert "NEW_SECRET_TOKEN" in cfg_path.read_text(encoding="utf-8")


def test_cli_doctor_install_runs_pacman(monkeypatch) -> None:
    calls: list[list[str]] = []

    def fake_which(name: str) -> str | None:
        if name == "pacman":
            return "/usr/bin/pacman"
        if name == "grim":
            return "/usr/bin/grim"
        return None

    monkeypatch.setattr("lapctl.cli.shutil.which", fake_which)
    monkeypatch.setattr("lapctl.cli.LinuxHyprlandDriver.detect", lambda: True)
    monkeypatch.setattr("builtins.input", lambda _prompt: "y")
    monkeypatch.setattr(
        "lapctl.cli.subprocess.run",
        lambda cmd, **kw: calls.append(cmd) or type("R", (), {"returncode": 0})(),
    )

    rc = cli.main(["doctor", "--install"])
    assert rc == 0
    assert len(calls) == 1
    assert calls[0][:4] == ["sudo", "pacman", "-S", "--needed"]
    assert "brightnessctl" in calls[0]
    assert "grim" not in calls[0]


def test_cli_doctor_install_windows_runs_winget(monkeypatch) -> None:
    calls: list[list[str]] = []

    def fake_which(name: str) -> str | None:
        if name == "winget":
            return "C:\\Windows\\System32\\winget.exe"
        return None

    monkeypatch.setattr("lapctl.cli.shutil.which", fake_which)
    monkeypatch.setattr("lapctl.cli.WindowsDriver.detect", classmethod(lambda cls: True))
    monkeypatch.setattr("builtins.input", lambda _prompt: "y")
    monkeypatch.setattr(
        "lapctl.cli.subprocess.run",
        lambda cmd, **kw: calls.append(cmd) or type("R", (), {"returncode": 0})(),
    )

    rc = cli.main(["doctor", "--install"])
    assert rc == 0
    assert calls == [
        ["winget", "install", "-e", "--id", "Gyan.FFmpeg"],
        ["winget", "install", "-e", "--id", "mpv.net"],
    ]
