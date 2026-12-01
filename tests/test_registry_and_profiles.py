"""Tests for CommandRegistry metadata, profile enforcement, and rate limiting."""

from __future__ import annotations

from lapctl.core.commands import build_default_registry, dispatch_command
from lapctl.core.ratelimit import RateLimiter
from lapctl.results import Buttons, Text


def test_registry_commands_have_valid_risk_and_profile() -> None:
    reg = build_default_registry()
    cmds = reg.all_commands()
    assert len(cmds) > 0
    assert reg.resolve("/unlock") is None

    for cmd in cmds:
        assert cmd.risk in {"R", "C", "S", "P", "X"}
        assert cmd.min_profile in {"aman", "standar", "lengkap"}


def test_cmd_disabled_unless_lengkap_profile(fake_driver) -> None:
    reg = build_default_registry()

    for profile in ("aman", "standar"):
        out = dispatch_command(
            reg, {"general": {"profile": profile}}, fake_driver, 1, "/cmd echo hi", owner_id=1
        )
        assert isinstance(out, Text) and "tidak aktif" in out.text
        assert fake_driver.calls == []

    out_full = dispatch_command(
        reg, {"general": {"profile": "lengkap"}}, fake_driver, 1, "/cmd echo hi", owner_id=1
    )
    assert isinstance(out_full, Text) and "ran: echo hi" in out_full.text


def test_set_my_commands_filters_by_profile() -> None:
    reg = build_default_registry()
    aman_names = {
        c["command"] for c in reg.list_telegram_commands({"general": {"profile": "aman"}})
    }
    standar_names = {
        c["command"] for c in reg.list_telegram_commands({"general": {"profile": "standar"}})
    }
    lengkap_names = {
        c["command"] for c in reg.list_telegram_commands({"general": {"profile": "lengkap"}})
    }

    assert "status" in aman_names
    assert "ss" not in aman_names
    assert "ss" in standar_names
    assert "cmd" not in standar_names
    assert "cmd" in lengkap_names


def test_rate_limiter_blocks_excess_requests(fake_driver) -> None:
    reg = build_default_registry()
    rl = RateLimiter(max_requests=2, window_seconds=60.0)
    cfg = {"general": {"profile": "standar"}}

    assert isinstance(
        dispatch_command(reg, cfg, fake_driver, 1, "/ip", owner_id=1, rate_limiter=rl), Text
    )
    assert isinstance(
        dispatch_command(reg, cfg, fake_driver, 1, "/ip", owner_id=1, rate_limiter=rl), Text
    )
    limited = dispatch_command(reg, cfg, fake_driver, 1, "/ip", owner_id=1, rate_limiter=rl)
    assert isinstance(limited, Text) and "terlalu banyak" in limited.text.lower()


def test_menu_uses_device_name_and_category_navigation(fake_driver) -> None:
    reg = build_default_registry()
    cfg = {"general": {"device_name": "Workstation", "profile": "standar"}}

    main_menu = dispatch_command(reg, cfg, fake_driver, 1, "/menu", owner_id=1)
    assert isinstance(main_menu, Buttons)
    assert "Workstation" in main_menu.text
    assert len(main_menu.rows) <= 5

    sub = dispatch_command(reg, cfg, fake_driver, 1, "/menu sistem", owner_id=1)
    assert isinstance(sub, Buttons)
    assert any(btn.callback_data == "/menu" for row in sub.rows for btn in row)
