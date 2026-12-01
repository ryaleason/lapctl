"""Battery monitoring loop emitting low/full events."""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class BatteryEvent:
    """Event emitted when battery crosses low or full threshold."""

    kind: Literal["low", "full"]
    capacity: int


class BatteryMonitor:
    """Polls sysfs battery metrics and emits threshold transition events."""

    def __init__(self, low_threshold: int = 79) -> None:
        self.low_threshold = low_threshold
        self.low_battery_notified = False
        self.full_battery_notified = False

    def check_once(self) -> BatteryEvent | None:
        """Read current battery state and return an event if a threshold crossed."""
        total_energy_now = 0
        total_energy_full = 0
        for b in ["BAT0", "BAT1"]:
            en_path = f"/sys/class/power_supply/{b}/energy_now"
            ef_path = f"/sys/class/power_supply/{b}/energy_full"
            if os.path.exists(en_path) and os.path.exists(ef_path):
                try:
                    with open(en_path, "r") as f:
                        total_energy_now += int(f.read().strip())
                    with open(ef_path, "r") as f:
                        total_energy_full += int(f.read().strip())
                except Exception:
                    pass

        cap: int | None = None
        if total_energy_full > 0:
            cap = int(round((total_energy_now / total_energy_full) * 100))
        else:
            for b in ["BAT0", "BAT1"]:
                cap_path = f"/sys/class/power_supply/{b}/capacity"
                if os.path.exists(cap_path):
                    try:
                        with open(cap_path, "r") as f:
                            cap = int(f.read().strip())
                            break
                    except Exception:
                        pass

        if cap is None:
            return None

        is_discharging = False
        is_charging_or_full = False
        for b in ["BAT0", "BAT1"]:
            status_path = f"/sys/class/power_supply/{b}/status"
            if os.path.exists(status_path):
                try:
                    with open(status_path, "r") as f:
                        state = f.read().strip().lower()
                    if "discharging" in state:
                        is_discharging = True
                    if "charging" in state or "full" in state:
                        is_charging_or_full = True
                except Exception:
                    pass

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
