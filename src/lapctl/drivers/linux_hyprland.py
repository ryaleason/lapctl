"""Linux Hyprland environment helpers and driver (expanded in Fase 3)."""

from __future__ import annotations

import glob
import os
import re
import subprocess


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
