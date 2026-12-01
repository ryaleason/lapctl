"""Tests for single-use expiring power confirmation flow."""

from __future__ import annotations

import time

from lapctl.core.commands import build_default_registry, dispatch_command
from lapctl.core.confirm import ConfirmationManager
from lapctl.results import Buttons, Text


def test_confirmation_manager_lifecycle() -> None:
    cm = ConfirmationManager(ttl_seconds=0.05)
    token = cm.create(owner_id=100, action="shutdown")

    assert cm.consume(token, owner_id=999, action="shutdown") == (False, "mismatch")
    assert cm.consume(token, owner_id=100, action="reboot") == (False, "mismatch")
    assert cm.consume(token, owner_id=100, action="shutdown") == (True, "ok")
    # Replay must fail
    assert cm.consume(token, owner_id=100, action="shutdown") == (False, "invalid")

    expired_token = cm.create(owner_id=100, action="reboot")
    time.sleep(0.06)
    assert cm.consume(expired_token, owner_id=100, action="reboot") == (False, "expired")


def test_shutdown_requires_confirmation_and_prevents_replay(fake_driver) -> None:
    reg = build_default_registry()
    cm = ConfirmationManager(ttl_seconds=30.0)
    cfg = {"general": {"profile": "aman"}}

    prompt = dispatch_command(reg, cfg, fake_driver, 1, "/shutdown", owner_id=100, confirmations=cm)
    assert isinstance(prompt, Buttons)
    confirm_cb = prompt.rows[0][0].callback_data
    assert confirm_cb is not None and confirm_cb.startswith("/confirm shutdown ")

    # Execute confirmation
    res = dispatch_command(reg, cfg, fake_driver, 1, confirm_cb, owner_id=100, confirmations=cm)
    assert isinstance(res, Text) and "shutdown" in res.text.lower()
    assert ("power_action", "shutdown") in fake_driver.calls

    # Replay must be rejected and not call driver again
    fake_driver.calls.clear()
    replay = dispatch_command(reg, cfg, fake_driver, 1, confirm_cb, owner_id=100, confirmations=cm)
    assert isinstance(replay, Text) and "tidak valid" in replay.text.lower()
    assert fake_driver.calls == []


def test_cancel_power_confirmation(fake_driver) -> None:
    reg = build_default_registry()
    cm = ConfirmationManager(ttl_seconds=30.0)
    cfg = {"general": {"profile": "aman"}}

    prompt = dispatch_command(reg, cfg, fake_driver, 1, "/reboot", owner_id=100, confirmations=cm)
    assert isinstance(prompt, Buttons)
    confirm_cb = prompt.rows[0][0].callback_data
    cancel_cb = prompt.rows[0][1].callback_data
    assert cancel_cb is not None and confirm_cb is not None

    cancelled = dispatch_command(
        reg, cfg, fake_driver, 1, cancel_cb, owner_id=100, confirmations=cm
    )
    assert isinstance(cancelled, Text) and "dibatalkan" in cancelled.text.lower()

    after_cancel = dispatch_command(
        reg, cfg, fake_driver, 1, confirm_cb, owner_id=100, confirmations=cm
    )
    assert isinstance(after_cancel, Text) and "tidak valid" in after_cancel.text.lower()
    assert fake_driver.calls == []
