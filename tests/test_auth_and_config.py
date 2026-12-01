"""Tests for fail-closed owner authorization and TOML config migration."""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest

from lapctl.channels.telegram.auth import is_authorized
from lapctl.channels.telegram.handlers import TelegramHandlers
from lapctl.channels.telegram.poller import TelegramPoller
from lapctl.config import get_bot_token, get_owner_id, load_config


def test_is_authorized_fail_closed() -> None:
    assert is_authorized(12345, 12345, "private") is True
    assert is_authorized(99999, 12345, "private") is False
    assert is_authorized(12345, 12345, "group") is False
    assert is_authorized(12345, 12345, "supergroup") is False
    assert is_authorized(0, 0, "private") is False


def test_poller_ignores_non_owner_and_non_private_without_reply(fake_telegram, fake_driver) -> None:
    client = fake_telegram.make_client()
    config = {"telegram": {"owner_id": 100}, "general": {"profile": "standar"}}
    handlers = TelegramHandlers(client=client, config=config, driver=fake_driver)
    poller = TelegramPoller(
        client=client,
        allowed_user_id=100,
        on_text=handlers.on_text,
        on_document=handlers.on_document,
        on_photo=handlers.on_photo,
        on_callback=handlers.on_callback,
    )

    # Unauthorized sender in private chat -> silently ignored
    poller.process_update(
        {
            "update_id": 1,
            "message": {
                "message_id": 10,
                "from": {"id": 999, "username": "intruder"},
                "chat": {"id": 999, "type": "private"},
                "text": "/status",
            },
        },
        async_dispatch=False,
    )
    # Owner in a group chat -> silently ignored
    poller.process_update(
        {
            "update_id": 2,
            "message": {
                "message_id": 11,
                "from": {"id": 100, "username": "owner"},
                "chat": {"id": -555, "type": "group"},
                "text": "/status",
            },
        },
        async_dispatch=False,
    )
    # Unauthorized callback -> silently ignored
    poller.process_update(
        {
            "update_id": 3,
            "callback_query": {
                "id": "cb1",
                "from": {"id": 999},
                "message": {"chat": {"id": 999, "type": "private"}},
                "data": "/status",
            },
        },
        async_dispatch=False,
    )

    assert fake_telegram.requests == []


def test_config_migration_and_zero_owner_rejection(tmp_path: Path, capsys) -> None:
    legacy = tmp_path / "config.json"
    toml_path = tmp_path / "lapctl" / "config.toml"
    legacy.write_text(
        json.dumps(
            {
                "bot_token": "FAKE_SECRET_TOKEN",
                "allowed_user_id": 424242,
                "ntfy_topic": "secret-topic",
            }
        ),
        encoding="utf-8",
    )

    cfg = load_config(config_path=toml_path, legacy_json_path=legacy)
    assert toml_path.exists()
    if os.name == "posix":
        assert stat.S_IMODE(toml_path.stat().st_mode) == 0o600
    assert get_bot_token(cfg) == "FAKE_SECRET_TOKEN"
    assert get_owner_id(cfg) == 424242

    captured = capsys.readouterr()
    assert "FAKE_SECRET_TOKEN" not in captured.out
    assert "424242" not in captured.out
    assert "secret-topic" not in captured.out

    zero_toml = tmp_path / "zero.toml"
    zero_toml.write_text('[telegram]\nbot_token = "FAKE"\nowner_id = 0\n', encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        load_config(config_path=zero_toml)
    assert exc.value.code == 1
