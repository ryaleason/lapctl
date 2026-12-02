"""Tests for CPU temperature monitor and alert hysteresis."""

from __future__ import annotations

from lapctl.core.temperature import TemperatureEvent, TemperatureMonitor
from lapctl.main import _notify_temperature_event


def test_temperature_monitor_hysteresis(fake_driver) -> None:
    current_temp: list[float | None] = [60.0]
    fake_driver.get_cpu_temperature = lambda: current_temp[0]  # type: ignore[method-assign]

    monitor = TemperatureMonitor(driver=fake_driver, high_threshold=85.0, cooldown_delta=5.0)

    # Normal temp -> no event
    assert monitor.check_once() is None

    # Sensor unavailable -> no event
    current_temp[0] = None
    assert monitor.check_once() is None

    # Spike >= 85 -> emits once
    current_temp[0] = 86.5
    ev = monitor.check_once()
    assert ev == TemperatureEvent(kind="high", temperature=86.5, threshold=85.0)

    # Still high -> no duplicate spam
    current_temp[0] = 88.0
    assert monitor.check_once() is None

    # Drops slightly (82°C, above 80°C cooldown) -> still suppressed
    current_temp[0] = 82.0
    assert monitor.check_once() is None

    # Drops below cooldown (79°C) -> resets, then spikes again
    current_temp[0] = 79.0
    assert monitor.check_once() is None
    current_temp[0] = 85.0
    ev2 = monitor.check_once()
    assert ev2 == TemperatureEvent(kind="high", temperature=85.0, threshold=85.0)


def test_notify_temperature_event_sends_telegram_message(fake_telegram) -> None:
    client = fake_telegram.make_client()
    ev = TemperatureEvent(kind="high", temperature=87.3, threshold=85.0)
    _notify_temperature_event(client, 100, ev)
    assert len(fake_telegram.requests) == 1
    assert fake_telegram.requests[0][0].endswith("/sendMessage")
    assert b"87.3" in fake_telegram.requests[0][1]
