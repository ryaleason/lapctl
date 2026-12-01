"""Battery monitoring loop emitting low/full events."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from lapctl.drivers.base import BaseDriver


@dataclass(frozen=True)
class BatteryEvent:
    """Event emitted when battery crosses low or full threshold."""

    kind: Literal["low", "full"]
    capacity: int


class BatteryMonitor:
    """Polls driver battery metrics and emits threshold transition events."""

    def __init__(self, driver: BaseDriver, low_threshold: int = 79) -> None:
        self.driver = driver
        self.low_threshold = low_threshold
        self.low_battery_notified = False
        self.full_battery_notified = False

    def check_once(self) -> BatteryEvent | None:
        """Read current battery state via driver and return an event if crossed."""
        state = self.driver.get_battery_state()
        if state is None:
            return None

        cap, is_discharging, is_charging_or_full = state

        if cap <= self.low_threshold and is_discharging:
            if not self.low_battery_notified:
                self.low_battery_notified = True
                return BatteryEvent(kind="low", capacity=cap)
        else:
            if cap > self.low_threshold or not is_discharging:
                self.low_battery_notified = False

        if cap == 100 and is_charging_or_full:
            if not self.full_battery_notified:
                self.full_battery_notified = True
                return BatteryEvent(kind="full", capacity=cap)
        else:
            if cap < 100 or not is_charging_or_full:
                self.full_battery_notified = False

        return None

    def run(
        self,
        on_event: Callable[[BatteryEvent], None],
        interval_seconds: int = 60,
    ) -> None:
        """Continuously monitor battery and invoke on_event when triggered."""
        while True:
            time.sleep(interval_seconds)
            try:
                event = self.check_once()
                if event is not None:
                    on_event(event)
            except Exception as e:
                print(f"Error in battery monitor loop: {e}")
