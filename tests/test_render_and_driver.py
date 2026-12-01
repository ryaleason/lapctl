"""Tests for Result rendering, 50 MB limit, NotSupported, and fake Telegram integration."""

from __future__ import annotations

import json
from pathlib import Path

from lapctl.channels.telegram.handlers import TelegramHandlers
from lapctl.channels.telegram.poller import TelegramPoller
from lapctl.channels.telegram.render import MAX_TELEGRAM_UPLOAD_BYTES, render_output
from lapctl.core.commands import build_default_registry, dispatch_command
from lapctl.drivers.base import NotSupported
from lapctl.results import (
    Audio,
    Button,
    Buttons,
    DeleteMessage,
    File,
    Image,
    Location,
    Text,
    Video,
)


def test_render_all_result_types_and_cleanup(fake_telegram, fake_driver, tmp_path: Path) -> None:
    client = fake_telegram.make_client()

    img = tmp_path / "ss.png"
    img.write_bytes(b"PNG")
    vid = tmp_path / "vid.mp4"
    vid.write_bytes(b"MP4")
    aud = tmp_path / "rec.ogg"
    aud.write_bytes(b"OGG")
    doc = tmp_path / "doc.txt"
    doc.write_text("hello", encoding="utf-8")

    render_output(
        client,
        100,
        [
            Text("hello"),
            Buttons("pick", [[Button(text="Go", callback_data="/status")]]),
            Image(path=str(img), caption="cap", cleanup=True),
            Video(path=str(vid), caption="v", cleanup=True),
            Audio(path=str(aud), caption="a", cleanup=True),
            File(path=str(doc), caption="d", cleanup=False),
            Location(latitude=-6.2, longitude=106.8),
            DeleteMessage(message_id=55),
        ],
        driver=fake_driver,
    )

    paths = [req[0] for req in fake_telegram.requests]
    assert "/botTEST_TOKEN/sendMessage" in paths
    assert "/botTEST_TOKEN/sendPhoto" in paths
    assert "/botTEST_TOKEN/sendVideo" in paths
    assert "/botTEST_TOKEN/sendVoice" in paths
    assert "/botTEST_TOKEN/sendDocument" in paths
    assert "/botTEST_TOKEN/sendLocation" in paths
    assert "/botTEST_TOKEN/deleteMessage" in paths

    assert not img.exists()
    assert not vid.exists()
    assert not aud.exists()
    assert doc.exists()


def test_render_rejects_oversized_file(fake_telegram, tmp_path: Path, monkeypatch) -> None:
    client = fake_telegram.make_client()
    big = tmp_path / "huge.bin"
    big.write_bytes(b"x")

    monkeypatch.setattr(
        "lapctl.channels.telegram.render.os.path.getsize",
        lambda _p: MAX_TELEGRAM_UPLOAD_BYTES + 1,
    )
    render_output(client, 100, File(path=str(big)))

    assert len(fake_telegram.requests) == 1
    path, body = fake_telegram.requests[0]
    assert path.endswith("/sendMessage")
    assert "50 MB" in json.loads(body.decode("utf-8"))["text"]


def test_notsupported_translated_to_friendly_message(fake_driver) -> None:
    def _unsupported(_path: str) -> None:
        raise NotSupported("screenshot")

    fake_driver.screenshot = _unsupported  # type: ignore[method-assign]
    reg = build_default_registry()
    out = dispatch_command(reg, {"general": {"profile": "standar"}}, fake_driver, 1, "/ss")
    assert isinstance(out, Text)
    assert "tidak didukung" in out.text.lower()


def test_fake_telegram_end_to_end_integration(fake_telegram, fake_driver) -> None:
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

    poller.process_update(
        {
            "update_id": 42,
            "message": {
                "message_id": 7,
                "from": {"id": 100, "username": "owner"},
                "chat": {"id": 100, "type": "private"},
                "text": "/status",
            },
        },
        async_dispatch=False,
    )

    assert len(fake_telegram.requests) == 1
    path, body = fake_telegram.requests[0]
    assert path.endswith("/sendMessage")
    payload = json.loads(body.decode("utf-8"))
    assert "85%" in payload["text"]
    assert "inline_keyboard" in payload["reply_markup"]


def test_callback_deletes_previous_message_before_reply(fake_telegram, fake_driver) -> None:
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

    poller.process_update(
        {
            "update_id": 43,
            "callback_query": {
                "id": "cb99",
                "from": {"id": 100, "username": "owner"},
                "message": {"message_id": 77, "chat": {"id": 100, "type": "private"}},
                "data": "/menu sistem",
            },
        },
        async_dispatch=False,
    )

    paths = [req[0] for req in fake_telegram.requests]
    assert paths == [
        "/botTEST_TOKEN/answerCallbackQuery",
        "/botTEST_TOKEN/deleteMessage",
        "/botTEST_TOKEN/sendMessage",
    ]
    del_body = json.loads(fake_telegram.requests[1][1].decode("utf-8"))
    assert del_body["message_id"] == 77
