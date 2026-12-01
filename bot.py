#!/usr/bin/env python3
import glob
import os
import re
import signal
import subprocess
import sys
import threading
import time


def auto_detect_gui_env():
    # 1. Try to import environment variables from systemctl --user show-environment
    try:
        out = subprocess.check_output(["systemctl", "--user", "show-environment"], text=True)
        for line in out.splitlines():
            if "=" in line:
                key, val = line.split("=", 1)
                if key in [
                    "WAYLAND_DISPLAY",
                    "DISPLAY",
                    "HYPRLAND_INSTANCE_SIGNATURE",
                    "DBUS_SESSION_BUS_ADDRESS",
                    "XDG_RUNTIME_DIR",
                    "XDG_CURRENT_DESKTOP",
                ]:
                    os.environ[key] = val
    except Exception:
        pass

    # 2. Local fallback/self-healing logic
    uid = os.getuid()
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{uid}")
    if not os.path.exists(runtime_dir):
        return

    w_display = os.environ.get("WAYLAND_DISPLAY")
    if w_display and not os.path.exists(os.path.join(runtime_dir, w_display)):
        del os.environ["WAYLAND_DISPLAY"]

    h_signature = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    if h_signature and not os.path.exists(
        os.path.join(runtime_dir, "hypr", h_signature, ".socket.sock")
    ):
        del os.environ["HYPRLAND_INSTANCE_SIGNATURE"]

    display = os.environ.get("DISPLAY")
    if display:
        try:
            disp_num = display.replace(":", "")
            if not os.path.exists(f"/tmp/.X11-unix/X{disp_num}"):
                del os.environ["DISPLAY"]
        except Exception:
            pass

    if "WAYLAND_DISPLAY" not in os.environ:
        wayland_sockets = []
        try:
            for name in os.listdir(runtime_dir):
                if re.match(r"^wayland-\d+$", name):
                    wayland_sockets.append(name)
        except Exception:
            pass
        if wayland_sockets:
            wayland_sockets.sort()
            os.environ["WAYLAND_DISPLAY"] = wayland_sockets[0]

    if "HYPRLAND_INSTANCE_SIGNATURE" not in os.environ:
        hypr_dir = os.path.join(runtime_dir, "hypr")
        if os.path.exists(hypr_dir):
            try:
                for entry in os.listdir(hypr_dir):
                    entry_path = os.path.join(hypr_dir, entry)
                    if os.path.isdir(entry_path):
                        if os.path.exists(os.path.join(entry_path, ".socket.sock")):
                            os.environ["HYPRLAND_INSTANCE_SIGNATURE"] = entry
                            break
            except Exception:
                pass

    if "DISPLAY" not in os.environ:
        x11_displays = glob.glob("/tmp/.X11-unix/X*")
        if x11_displays:
            try:
                disp_num = x11_displays[0].split("/X")[-1]
                os.environ["DISPLAY"] = f":{disp_num}"
            except Exception:
                pass


# Run automatic detection
auto_detect_gui_env()

# Load Configuration
SRC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from lapctl.channels.telegram.api import TelegramClient  # noqa: E402
from lapctl.channels.telegram.handlers import TelegramHandlers  # noqa: E402
from lapctl.channels.telegram.poller import TelegramPoller  # noqa: E402
from lapctl.config import load_config  # noqa: E402

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
config = load_config(CONFIG_PATH)
TOKEN = config.get("bot_token", "")
ALLOWED_USER_ID = config.get("allowed_user_id", 0)
client = TelegramClient(TOKEN)


def battery_monitor_loop():
    low_battery_notified = False
    full_battery_notified = False

    while True:
        time.sleep(60)

        if not ALLOWED_USER_ID or ALLOWED_USER_ID == 0:
            continue

        try:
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

            cap = None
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
                continue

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

            if cap <= 79 and is_discharging:
                if not low_battery_notified:
                    client.send_message(
                        ALLOWED_USER_ID,
                        f"⚠️ *Baterai lemah ({cap}%)!* Harap hubungkan pengisi daya.",
                    )
                    low_battery_notified = True
            else:
                if cap > 79 or not is_discharging:
                    low_battery_notified = False

            if cap == 100 and is_charging_or_full:
                if not full_battery_notified:
                    client.send_message(
                        ALLOWED_USER_ID,
                        f"✅ *Baterai penuh ({cap}%)!* Silakan cabut charger untuk menjaga kesehatan baterai.",
                    )
                    full_battery_notified = True
            else:
                if cap < 100 or not is_charging_or_full:
                    full_battery_notified = False

        except Exception as e:
            print(f"Error in battery monitor loop: {e}")


def sigterm_handler(signum, frame):
    print("\nMenerima sinyal stop, menyetel status offline...")
    client.set_bot_status_offline()
    sys.exit(0)


signal.signal(signal.SIGTERM, sigterm_handler)
signal.signal(signal.SIGINT, sigterm_handler)


def main():
    threading.Thread(target=battery_monitor_loop, daemon=True).start()

    handlers = TelegramHandlers(client=client, config=config)
    poller = TelegramPoller(
        client=client,
        allowed_user_id=ALLOWED_USER_ID,
        on_text=handlers.on_text,
        on_document=handlers.on_document,
        on_photo=handlers.on_photo,
        on_callback=handlers.on_callback,
        on_before_update=auto_detect_gui_env,
    )
    poller.run()


if __name__ == "__main__":
    main()
