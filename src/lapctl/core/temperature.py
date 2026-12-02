"""CPU temperature monitoring loop emitting high-temperature alert events."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from lapctl.drivers.base import BaseDriver

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TemperatureEvent:
    """Event emitted when CPU temperature crosses high threshold."""

    kind: Literal["high"]
    temperature: float
    threshold: float


class TemperatureMonitor:
    """Polls driver CPU temperature and emits high-temperature events with hysteresis."""

    def __init__(
        self,
        driver: BaseDriver,
        high_threshold: float = 85.0,
        cooldown_delta: float = 5.0,
    ) -> None:
        self.driver = driver
        self.high_threshold = high_threshold
        self.cooldown_delta = cooldown_delta
        self.high_notified = False

    def check_once(self) -> TemperatureEvent | None:
        """Read current CPU temperature and return an event if threshold is crossed."""
        temp = self.driver.get_cpu_temperature()
        if temp is None:
            return None

        if temp >= self.high_threshold:
            if not self.high_notified:
                self.high_notified = True
                return TemperatureEvent(
                    kind="high",
                    temperature=temp,
                    threshold=self.high_threshold,
                )
        elif temp <= self.high_threshold - self.cooldown_delta:
            self.high_notified = False

        return None

    def run(
        self,
        on_event: Callable[[TemperatureEvent], None],
        interval_seconds: int = 60,
    ) -> None:
        """Continuously monitor CPU temperature and invoke on_event when triggered."""
        while True:
            time.sleep(interval_seconds)
            try:
                event = self.check_once()
                if event is not None:
                    on_event(event)
            except Exception as e:
                logger.warning("Error in temperature monitor loop: %s", e)
