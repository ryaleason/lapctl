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
    assert "lapctl 0.1.0" in out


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
