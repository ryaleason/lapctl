"""Application entrypoint for Lapctl."""

from __future__ import annotations

import signal
import sys
import threading
from pathlib import Path
from typing import Any

from lapctl.channels.telegram.api import TelegramClient
from lapctl.channels.telegram.handlers import TelegramHandlers
from lapctl.channels.telegram.poller import TelegramPoller
from lapctl.channels.telegram.render import sync_bot_commands
from lapctl.config import get_bot_token, get_owner_id, load_config
from lapctl.core.battery import BatteryEvent, BatteryMonitor
from lapctl.core.commands import build_default_registry
from lapctl.drivers.linux_hyprland import LinuxHyprlandDriver


def _notify_battery_event(
    client: TelegramClient,
    allowed_user_id: int,
    event: BatteryEvent,
) -> None:
    if not allowed_user_id or allowed_user_id == 0:
        return
    if event.kind == "low":
        client.send_message(
            allowed_user_id,
            f"⚠️ *Baterai lemah ({event.capacity}%)!* Harap hubungkan pengisi daya.",
        )
    elif event.kind == "full":
        client.send_message(
            allowed_user_id,
            f"✅ *Baterai penuh ({event.capacity}%)!* Silakan cabut charger untuk menjaga kesehatan baterai.",
        )


def main(
    config_path: str | Path | None = None,
    legacy_json_path: str | Path | None = None,
) -> None:
    """Initialize driver, config, monitors, signal handlers, and polling."""
    driver = LinuxHyprlandDriver()
    driver.prepare_env()

    config = load_config(config_path=config_path, legacy_json_path=legacy_json_path)
    token = get_bot_token(config)
    allowed_user_id = get_owner_id(config)
    client = TelegramClient(token)

    def sigterm_handler(signum: int, frame: Any) -> None:
        print("\nMenerima sinyal stop, menyetel status offline...")
        client.set_bot_status_offline()
        sys.exit(0)

    signal.signal(signal.SIGTERM, sigterm_handler)
    signal.signal(signal.SIGINT, sigterm_handler)

    monitor = BatteryMonitor(driver=driver)
    if allowed_user_id and allowed_user_id != 0:
        threading.Thread(
            target=monitor.run,
            args=(lambda ev: _notify_battery_event(client, allowed_user_id, ev),),
            daemon=True,
        ).start()

    registry = build_default_registry()
    sync_bot_commands(client, registry, config=config)

    handlers = TelegramHandlers(client=client, config=config, driver=driver, registry=registry)
    poller = TelegramPoller(
        client=client,
        allowed_user_id=allowed_user_id,
        on_text=handlers.on_text,
        on_document=handlers.on_document,
        on_photo=handlers.on_photo,
        on_callback=handlers.on_callback,
        on_before_update=driver.prepare_env,
    )
    poller.run()


if __name__ == "__main__":
    main()
