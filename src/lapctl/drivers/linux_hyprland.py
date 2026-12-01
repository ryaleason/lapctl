"""Linux Wayland/Hyprland driver implementation."""

from __future__ import annotations

import glob
import os
import re
import shutil
import subprocess
import sys
import time
from typing import Literal

from lapctl.drivers.base import BaseDriver, NotSupported


def auto_detect_gui_env() -> None:
    """Import or detect Wayland/Hyprland/X11 GUI environment variables."""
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


class LinuxHyprlandDriver(BaseDriver):
    """Driver for Arch Linux / Wayland / Hyprland."""

    name = "linux_hyprland"
    capabilities = frozenset(
        {
            "system_status",
            "system_health",
            "processes",
            "logs",
            "network",
            "network_ip",
            "lock",
            "unlock",
            "power",
            "audio_volume",
            "audio_mute",
            "audio_beep",
            "media",
            "brightness",
            "notify",
            "screenshot",
            "webcam_photo",
            "webcam_video",
            "screenrecord",
            "mic_record",
            "files_read",
            "files_write",
            "clipboard_read",
            "clipboard_write",
            "browser",
            "wallpaper",
            "tts",
            "geoip",
            "ntfy",
            "mouse",
            "keyboard",
            "shell",
        }
    )

    @classmethod
    def detect(cls) -> bool:
        """Return True on Linux when a Hyprland session is detected."""
        if not sys.platform.startswith("linux"):
            return False
        if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
            return True
        desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
        if "hyprland" in desktop:
            return True
        runtime_dir = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
        return os.path.isdir(os.path.join(runtime_dir, "hypr"))

    def prepare_env(self) -> None:
        auto_detect_gui_env()

    def get_battery_state(self) -> tuple[int, bool, bool] | None:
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

        return cap, is_discharging, is_charging_or_full

    def get_system_status(self) -> str:
        status: list[str] = []

        bat_path = "/sys/class/power_supply/BAT0/capacity"
        if os.path.exists(bat_path):
            with open(bat_path, "r") as f:
                cap = f.read().strip()
            status_path = "/sys/class/power_supply/BAT0/status"
            state = ""
            if os.path.exists(status_path):
                with open(status_path, "r") as f:
                    state = f" ({f.read().strip()})"
            status.append(f"🔋 *Baterai:* {cap}%{state}")

        try:
            mem_total = 0
            mem_avail = 0
            with open("/proc/meminfo", "r") as f:
                for line in f:
                    if "MemTotal" in line:
                        mem_total = int(line.split()[1])
                    if "MemAvailable" in line:
                        mem_avail = int(line.split()[1])
            if mem_total > 0:
                ram_used = mem_total - mem_avail
                ram_pct = round((ram_used / mem_total) * 100, 1)
                status.append(
                    f"🧠 *RAM Terpakai:* {ram_pct}% "
                    f"({round(ram_used / 1024 / 1024, 2)} GB / {round(mem_total / 1024 / 1024, 2)} GB)"
                )
        except Exception:
            pass

        try:
            load = os.getloadavg()
            status.append(f"💻 *Load Avg:* {load[0]}, {load[1]}, {load[2]}")
        except Exception:
            pass

        try:
            vol_out = subprocess.check_output(
                ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], text=True
            ).strip()
            status.append(f"🔊 *Audio:* {vol_out}")
        except Exception:
            pass

        try:
            bright_out = subprocess.check_output(["brightnessctl", "-m"], text=True).strip()
            parts = bright_out.split(",")
            if len(parts) >= 4:
                status.append(f"💡 *Kecerahan:* {parts[3]}")
        except Exception:
            pass

        try:
            wifi_out = subprocess.check_output(
                ["nmcli", "-t", "-f", "active,ssid,signal", "dev", "wifi"], text=True
            )
            connected_wifi = ""
            for line in wifi_out.splitlines():
                if line.startswith("yes:"):
                    parts = line.split(":")
                    if len(parts) >= 3:
                        connected_wifi = f"📶 *WiFi:* {parts[1]} ({parts[2]}%)"
                        break
            if connected_wifi:
                status.append(connected_wifi)
            else:
                status.append("📶 *WiFi:* Terputus")
        except Exception:
            pass

        return "\n".join(status)

    def get_system_health(self) -> tuple[str, str, float, float, float]:
        with open("/proc/uptime", "r") as f:
            uptime_seconds = float(f.readline().split()[0])
        uptime_str = f"{int(uptime_seconds // 3600)}j {int((uptime_seconds % 3600) // 60)}m"

        temp = "N/A"
        for path in [
            "/sys/class/thermal/thermal_zone0/temp",
            "/sys/class/hwmon/hwmon0/temp1_input",
            "/sys/class/hwmon/hwmon1/temp1_input",
        ]:
            if os.path.exists(path):
                with open(path, "r") as f:
                    temp = f"{round(int(f.read().strip()) / 1000.0, 1)}°C"
                    break

        total, used, free = shutil.disk_usage("/")
        disk_used_pct = round((used / total) * 100, 1)
        disk_free_gb = round(free / (1024**3), 1)
        disk_total_gb = round(total / (1024**3), 1)
        return uptime_str, temp, disk_used_pct, disk_free_gb, disk_total_gb

    def list_processes(self) -> str:
        return subprocess.check_output(
            "ps -eo pid,%cpu,%mem,comm --sort=-%cpu | head -n 11", shell=True, text=True
        )

    def get_logs(self) -> str:
        return subprocess.check_output(
            "journalctl --user -u telegram-remote-bot.service -n 20 --no-pager",
            shell=True,
            text=True,
        )

    def get_network_info(self) -> tuple[str, str]:
        ping_out = "N/A"
        try:
            ping_res = subprocess.check_output(["ping", "-c", "1", "8.8.8.8"], text=True)
            for line in ping_res.splitlines():
                if "time=" in line:
                    ping_out = line.split("time=")[1].split()[0] + " ms"
        except Exception:
            ping_out = "RTO / Tidak terhubung internet"

        interfaces = subprocess.check_output(["ip", "-br", "addr", "show", "up"], text=True)
        return ping_out, interfaces

    def screenshot(self, output_path: str) -> None:
        subprocess.run(["grim", output_path], check=True)

    def webcam_photo(self, output_path: str) -> None:
        subprocess.run(
            [
                "ffmpeg",
                "-f",
                "v4l2",
                "-video_size",
                "640x480",
                "-i",
                "/dev/video0",
                "-ss",
                "00:00:01",
                "-frames:v",
                "1",
                output_path,
                "-y",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def webcam_video(self, output_path: str, duration: int) -> None:
        subprocess.run(
            [
                "ffmpeg",
                "-f",
                "v4l2",
                "-video_size",
                "640x480",
                "-i",
                "/dev/video0",
                "-t",
                str(duration),
                output_path,
                "-y",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def record_audio(self, output_path: str, duration: int) -> None:
        subprocess.run(
            [
                "ffmpeg",
                "-f",
                "pulse",
                "-i",
                "default",
                "-t",
                str(duration),
                output_path,
                "-y",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def screenrecord(self, output_path: str, duration: int) -> None:
        if (
            subprocess.run(
                ["which", "wf-recorder"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            ).returncode
            != 0
        ):
            raise NotSupported(
                "screenrecord",
                "⚠️ *Perlu Menginstal wf-recorder*\n\n"
                "Fitur perekaman layar membutuhkan `wf-recorder`. Silakan jalankan perintah ini di terminal laptop Anda:\n"
                "`sudo pacman -S wf-recorder`",
            )
        if os.path.exists(output_path):
            os.remove(output_path)
        subprocess.run(
            [
                "timeout",
                "--signal=SIGINT",
                str(duration),
                "wf-recorder",
                "-f",
                output_path,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        time.sleep(0.5)

    def play_audio_url(self, url: str, loop_count: int = 1) -> None:
        mpv_args = [
            "mpv",
            "--no-video",
            "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        ]
        if loop_count > 1:
            mpv_args.append(f"--loop-file={loop_count - 1}")
        mpv_args.append(url)
        subprocess.Popen(mpv_args)

    def open_url(self, url: str) -> None:
        subprocess.Popen(["xdg-open", url])

    def lock_screen(self) -> None:
        subprocess.Popen(["hyprlock"])

    def is_screen_locked(self) -> bool:
        try:
            res_locked = subprocess.run(["hyprctl", "locked"], capture_output=True, text=True)
            if res_locked.returncode == 0 and "true" in res_locked.stdout.lower():
                return True
        except Exception:
            pass
        try:
            res_pgrep = subprocess.run(["pgrep", "hyprlock"], capture_output=True)
            if res_pgrep.returncode == 0:
                return True
        except Exception:
            pass
        return False

    def unlock_with_password(self, password: str) -> tuple[bool, str]:
        proc = subprocess.run(
            ["sudo", "-S", "-k", "true"],
            input=password + "\n",
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode != 0:
            return False, "wrong_password"

        is_locked = False
        try:
            res_locked = subprocess.run(["hyprctl", "locked"], capture_output=True, text=True)
            if res_locked.returncode == 0 and "true" in res_locked.stdout.lower():
                is_locked = True
        except Exception:
            pass

        hyprlock_running = False
        try:
            res_pgrep = subprocess.run(["pgrep", "hyprlock"], capture_output=True)
            if res_pgrep.returncode == 0:
                hyprlock_running = True
        except Exception:
            pass

        if not is_locked and not hyprlock_running:
            return True, "already_unlocked"

        if hyprlock_running:
            subprocess.run(["pkill", "-9", "hyprlock"])
        else:
            subprocess.run(["pkill", "-9", "hyprlock"])
            subprocess.run(["hyprctl", "keyword", "misc:allow_session_lock_restore", "1"])
            subprocess.run(
                ["hyprctl", "--instance", "0", "keyword", "misc:allow_session_lock_restore", "1"]
            )
            subprocess.run(["hyprctl", "dispatch", "exec", "hyprlock"])
            subprocess.run(["hyprctl", "--instance", "0", "dispatch", "exec", "hyprlock"])
            time.sleep(0.8)
            subprocess.run(["pkill", "-9", "hyprlock"])

        return True, "unlocked"

    def power_action(self, action: Literal["suspend", "reboot", "shutdown"]) -> None:
        unit_map = {
            "suspend": "suspend",
            "reboot": "reboot",
            "shutdown": "poweroff",
        }
        subprocess.run(["systemctl", unit_map[action]])

    def set_volume(self, level: int) -> None:
        vol_scale = level / 100.0
        subprocess.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{vol_scale}"], check=True)
        subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"], check=False)

    def set_mute(self, muted: bool) -> None:
        subprocess.run(
            ["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1" if muted else "0"], check=True
        )

    def step_volume(self, delta: str) -> str:
        subprocess.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", delta], check=True)
        return subprocess.check_output(
            ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], text=True
        ).strip()

    def media_control(self, action: Literal["play", "pause", "next", "previous"]) -> None:
        subprocess.run(["playerctl", action], check=True)

    def play_beep(self, sound_type: str) -> None:
        sound_map = {
            "normal": "/usr/share/sounds/freedesktop/stereo/message-new-instant.oga",
            "alert": "/usr/share/sounds/freedesktop/stereo/suspend-error.oga",
            "camera": "/usr/share/sounds/freedesktop/stereo/camera-shutter.oga",
            "success": "/usr/share/sounds/freedesktop/stereo/complete.oga",
        }
        sound_file = sound_map.get(sound_type, sound_map["normal"])
        subprocess.Popen(["paplay", sound_file])

    def set_brightness(self, level: int) -> None:
        subprocess.run(["brightnessctl", "set", f"{level}%"], check=True)

    def notify(self, title: str, message: str) -> None:
        subprocess.run(["notify-send", title, message, "-i", "terminal"], check=True)

    def set_wallpaper(self, path: str) -> None:
        subprocess.run(["swww", "img", path], check=True)

    def get_clipboard(self) -> str:
        try:
            return subprocess.check_output(["wl-paste"], text=True)
        except subprocess.CalledProcessError:
            return ""

    def set_clipboard(self, text: str) -> int:
        process = subprocess.Popen(["wl-copy"], stdin=subprocess.PIPE, text=True)
        process.communicate(input=text)
        return process.returncode

    def get_cursor_pos(self) -> str:
        return subprocess.check_output(["hyprctl", "cursorpos"], text=True).strip()

    def move_cursor(self, x: int, y: int) -> None:
        subprocess.run(["hyprctl", "dispatch", "movecursor", f"{x} {y}"], check=True)

    def mouse_click(self) -> None:
        subprocess.run(["xdotool", "click", "1"], check=True)

    def keyboard_type(self, text: str) -> None:
        subprocess.run(["xdotool", "type", text], check=True)

    def keyboard_key(self, key: str) -> None:
        subprocess.run(["xdotool", "key", key], check=True)

    def find_files(self, query: str) -> str:
        cmd_find = f"find ~ -iname '*{query}*' 2>/dev/null | head -n 15"
        return subprocess.check_output(cmd_find, shell=True, text=True)

    def run_shell(self, command: str, timeout: int = 15) -> str:
        try:
            return subprocess.check_output(
                command, shell=True, text=True, stderr=subprocess.STDOUT, timeout=timeout
            )
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError(f"Command timed out after {timeout}s") from exc
