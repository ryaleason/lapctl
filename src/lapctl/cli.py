"""Command-line interface for Lapctl."""

from __future__ import annotations

import argparse
import getpass
import os
import shutil
import socket
import subprocess
import sys
import time
import tomllib
import webbrowser
from pathlib import Path
from typing import Any

import requests

from lapctl import __version__
from lapctl.channels.telegram.api import TelegramClient
from lapctl.config import (
    default_config_path,
    get_bot_token,
    get_owner_id,
    write_toml_config,
)
from lapctl.drivers import get_active_driver
from lapctl.drivers.linux_hyprland import LinuxHyprlandDriver
from lapctl.drivers.windows import WindowsDriver
from lapctl.main import main as run_agent

SERVICE_NAME = "lapctl.service"

BANNER_PARTS: list[tuple[str, str]] = [
    ("░██░░░░░░█████░░██████░░", "░██████░██████░██░░░░░"),
    ("░██░░░░░██░░░██░██░░░██░", "██░░░░░░░░██░░░██░░░░░"),
    ("░██░░░░░███████░██████░░", "██░░░░░░░░██░░░██░░░░░"),
    ("░██░░░░░██░░░██░██░░░░░░", "██░░░░░░░░██░░░██░░░░░"),
    ("░██████░██░░░██░██░░░░░░", "░██████░░░██░░░██████░"),
]


def print_banner() -> None:
    """Clear terminal on TTY and print the Lapctl banner with top spacing."""
    is_tty = sys.stdout.isatty()
    if is_tty:
        print("\033[2J\033[H", end="")
    print("\n")
    use_color = is_tty and not os.environ.get("NO_COLOR")
    gray = "\033[38;2;145;145;152m" if use_color else ""
    white = "\033[38;2;255;255;255m" if use_color else ""
    reset = "\033[0m" if use_color else ""
    for left, right in BANNER_PARTS:
        print(f"{gray}{left}{white}{right}{reset}")
    print()


DOCTOR_TOOLS: list[tuple[str, str, str, dict[str, str]]] = [
    (
        "grim",
        "Screenshot (/ss)",
        "sudo pacman -S grim  |  sudo apt install grim",
        {"pacman": "grim", "apt": "grim", "dnf": "grim"},
    ),
    (
        "ffmpeg",
        "Webcam & audio (/cam, /vid, /record)",
        "sudo pacman -S ffmpeg  |  sudo apt install ffmpeg",
        {"pacman": "ffmpeg", "apt": "ffmpeg", "dnf": "ffmpeg"},
    ),
    (
        "wf-recorder",
        "Rekam layar (/screenrecord)",
        "sudo pacman -S wf-recorder",
        {"pacman": "wf-recorder", "apt": "wf-recorder", "dnf": "wf-recorder"},
    ),
    ("hyprlock", "Kunci layar (/lock)", "sudo pacman -S hyprlock", {"pacman": "hyprlock"}),
    ("hyprctl", "Kontrol Hyprland & kursor", "Bagian dari paket hyprland", {}),
    (
        "wpctl",
        "Kontrol volume & mute",
        "sudo pacman -S wireplumber  |  sudo apt install wireplumber",
        {"pacman": "wireplumber", "apt": "wireplumber", "dnf": "wireplumber"},
    ),
    (
        "brightnessctl",
        "Kecerahan layar (/brightness)",
        "sudo pacman -S brightnessctl  |  sudo apt install brightnessctl",
        {"pacman": "brightnessctl", "apt": "brightnessctl", "dnf": "brightnessctl"},
    ),
    (
        "playerctl",
        "Kontrol media (/play, /pause, /next)",
        "sudo pacman -S playerctl  |  sudo apt install playerctl",
        {"pacman": "playerctl", "apt": "playerctl", "dnf": "playerctl"},
    ),
    (
        "wl-copy",
        "Clipboard tulis (/setclip)",
        "sudo pacman -S wl-clipboard  |  sudo apt install wl-clipboard",
        {"pacman": "wl-clipboard", "apt": "wl-clipboard", "dnf": "wl-clipboard"},
    ),
    (
        "wl-paste",
        "Clipboard baca (/getclip)",
        "sudo pacman -S wl-clipboard  |  sudo apt install wl-clipboard",
        {"pacman": "wl-clipboard", "apt": "wl-clipboard", "dnf": "wl-clipboard"},
    ),
    ("swww", "Wallpaper (/wallpaper)", "sudo pacman -S swww", {"pacman": "swww"}),
    (
        "notify-send",
        "Notifikasi desktop (/notify)",
        "sudo pacman -S libnotify  |  sudo apt install libnotify-bin",
        {"pacman": "libnotify", "apt": "libnotify-bin", "dnf": "libnotify"},
    ),
    (
        "xdotool",
        "Input mouse/keyboard (/mouse, /keyboard)",
        "sudo pacman -S xdotool  |  sudo apt install xdotool",
        {"pacman": "xdotool", "apt": "xdotool", "dnf": "xdotool"},
    ),
    (
        "mpv",
        "Pemutar TTS (/say)",
        "sudo pacman -S mpv  |  sudo apt install mpv",
        {"pacman": "mpv", "apt": "mpv", "dnf": "mpv"},
    ),
    (
        "paplay",
        "Suara beep (/beep)",
        "sudo pacman -S libpulse  |  sudo apt install pulseaudio-utils",
        {"pacman": "libpulse", "apt": "pulseaudio-utils", "dnf": "pulseaudio-utils"},
    ),
    (
        "nmcli",
        "Info WiFi (/status)",
        "sudo pacman -S networkmanager  |  sudo apt install network-manager",
        {"pacman": "networkmanager", "apt": "network-manager", "dnf": "NetworkManager"},
    ),
]

WINDOWS_TOOLS: list[tuple[str, str, str, str]] = [
    ("ffmpeg", "Rekam layar (/screenrecord)", "winget install Gyan.FFmpeg", "Gyan.FFmpeg"),
    ("mpv", "Pemutar TTS (/say)", "winget install mpv.net", "mpv.net"),
]


def _install_missing_windows_packages(ask_confirm: bool = True) -> bool:
    missing = [(tool, pkg_id) for tool, _, _, pkg_id in WINDOWS_TOOLS if shutil.which(tool) is None]
    if not missing:
        return True
    if shutil.which("winget") is None:
        print("\nAlat opsional Windows belum terpasang (winget tidak ditemukan):")
        for _, pkg_id in missing:
            print(f"  - winget install -e --id {pkg_id}")
        return False

    print("\nPerintah instalasi alat opsional Windows:")
    for _, pkg_id in missing:
        print(f"  winget install -e --id {pkg_id}")

    if ask_confirm:
        ans = input("Pasang alat opsional yang kurang via winget sekarang? [y/N]: ").strip().lower()
        if ans not in {"y", "ya", "yes"}:
            return False

    ok = True
    for _, pkg_id in missing:
        try:
            res = subprocess.run(["winget", "install", "-e", "--id", pkg_id])
            if res.returncode != 0:
                ok = False
        except Exception as e:
            print(f"⚠️ Gagal memasang {pkg_id}: {e}")
            ok = False
    return ok


def _detect_pkg_manager() -> str | None:
    for mgr, exe in (("pacman", "pacman"), ("apt", "apt-get"), ("dnf", "dnf")):
        if shutil.which(exe) is not None:
            return mgr
    return None


def _missing_packages(pkg_mgr: str) -> list[str]:
    pkgs: list[str] = []
    seen: set[str] = set()
    for tool, _, _, pkg_map in DOCTOR_TOOLS:
        if shutil.which(tool) is None:
            pkg = pkg_map.get(pkg_mgr)
            if pkg and pkg not in seen:
                seen.add(pkg)
                pkgs.append(pkg)
    return pkgs


def _install_missing_packages(ask_confirm: bool = True) -> bool:
    pkg_mgr = _detect_pkg_manager()
    if pkg_mgr is None:
        return False
    pkgs = _missing_packages(pkg_mgr)
    if not pkgs:
        return True

    if pkg_mgr == "pacman":
        cmd = ["sudo", "pacman", "-S", "--needed", *pkgs]
    elif pkg_mgr == "apt":
        cmd = ["sudo", "apt-get", "install", "-y", *pkgs]
    else:
        cmd = ["sudo", "dnf", "install", "-y", *pkgs]

    print(f"\nPerintah instalasi dependensi:\n  {' '.join(cmd)}")
    if ask_confirm:
        ans = input("Pasang paket yang kurang sekarang? [y/N]: ").strip().lower()
        if ans not in {"y", "ya", "yes"}:
            return False

    try:
        res = subprocess.run(cmd)
        return res.returncode == 0
    except Exception as e:
        print(f"⚠️ Gagal menjalankan instalasi paket: {e}")
        return False


def _systemd_service_path() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "systemd" / "user" / SERVICE_NAME


def _wait_for_owner_message(
    token: str,
    bot_username: str,
    timeout_seconds: int = 120,
) -> tuple[int, str] | None:
    """Poll getUpdates for the first private message to detect owner_id."""
    url = f"https://api.telegram.org/bot{token}/getUpdates"
    deadline = time.monotonic() + timeout_seconds
    offset: int | None = None

    print(
        f"\nKirim pesan apa saja ke @{bot_username} dari chat privat Telegram sekarang "
        f"(menunggu maksimal {timeout_seconds} detik)..."
    )

    while time.monotonic() < deadline:
        remaining = max(1, min(15, int(deadline - time.monotonic())))
        params: dict[str, Any] = {"timeout": remaining}
        if offset is not None:
            params["offset"] = offset
        try:
            r = requests.get(url, params=params, timeout=remaining + 5)
            if r.status_code == 409:
                print(
                    "\n⚠️ Konflik (HTTP 409): bot ini sedang dipoll proses lain. "
                    "Hentikan instance lain terlebih dahulu lalu coba lagi."
                )
                return None
            if r.status_code != 200:
                time.sleep(2)
                continue
            data = r.json()
            for update in data.get("result", []):
                offset = update["update_id"] + 1
                msg = update.get("message")
                if not msg:
                    continue
                chat_type = msg.get("chat", {}).get("type")
                if chat_type != "private":
                    continue
                sender = msg.get("from", {})
                sender_id = int(sender.get("id", 0))
                username = sender.get("username") or sender.get("first_name") or "Unknown"
                if sender_id > 0:
                    return sender_id, str(username)
        except requests.exceptions.RequestException:
            time.sleep(2)
    return None


def _install_autostart() -> bool:
    """Create and enable OS-appropriate auto-start service."""
    if WindowsDriver.detect() and shutil.which("schtasks") is not None:
        exe = shutil.which("lapctl") or f'"{sys.executable}" -m lapctl.cli'
        tr = f'"{exe}" start' if " " not in exe else f"{exe} start"
        try:
            subprocess.run(
                ["schtasks", "/Create", "/TN", "Lapctl", "/TR", tr, "/SC", "ONLOGON", "/F"],
                check=True,
                timeout=10,
            )
            return True
        except Exception:
            return False

    if not sys.platform.startswith("linux") or shutil.which("systemctl") is None:
        return False

    exe = shutil.which("lapctl") or f"{sys.executable} -m lapctl.cli"
    exec_start = f"{exe} start" if " " not in exe else f"{sys.executable} -m lapctl.cli start"

    service_path = _systemd_service_path()
    service_path.parent.mkdir(parents=True, exist_ok=True)
    service_content = (
        "[Unit]\n"
        "Description=Lapctl Remote Laptop Agent\n"
        "After=network-online.target graphical-session.target\n"
        "\n"
        "[Service]\n"
        f"ExecStart={exec_start}\n"
        "Restart=on-failure\n"
        "RestartSec=5\n"
        "\n"
        "[Install]\n"
        "WantedBy=default.target\n"
    )
    service_path.write_text(service_content, encoding="utf-8")

    try:
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=True, timeout=10)
        subprocess.run(
            ["systemctl", "--user", "enable", "--now", SERVICE_NAME], check=True, timeout=10
        )
        return True
    except Exception:
        return False


def cmd_setup() -> int:
    """Interactive setup wizard for first-time configuration."""
    print_banner()
    print(f"Python: {sys.version.split()[0]} | Platform: {sys.platform}")
    driver = get_active_driver()
    detected = driver.name if driver.detect() else "belum terdeteksi (mode generik)"
    print(f"Driver terdeteksi: {detected}")

    cfg_path = default_config_path()
    if cfg_path.exists():
        ans = input(f"\nKonfigurasi sudah ada di {cfg_path}. Timpa ulang? [y/N]: ").strip().lower()
        if ans not in {"y", "ya", "yes"}:
            print("Setup dibatalkan.")
            return 0

    print("\nLangkah 1: Buat bot Telegram")
    print("1. Buka https://t.me/BotFather di Telegram")
    print("2. Kirim /newbot dan ikuti petunjuk hingga mendapat Bot Token.\n")

    open_bf = input("Buka https://t.me/BotFather di browser sekarang? [Y/n]: ").strip().lower()
    if open_bf not in {"n", "no", "tidak"}:
        try:
            if not webbrowser.open("https://t.me/BotFather"):
                print("Silakan buka https://t.me/BotFather secara manual di browser/Telegram.")
        except Exception:
            print("Silakan buka https://t.me/BotFather secara manual di browser/Telegram.")

    client: TelegramClient | None = None
    bot_info: dict[str, Any] | None = None
    token = ""

    while True:
        try:
            token = getpass.getpass("Masukkan Bot Token (input disembunyikan): ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nSetup dibatalkan.")
            return 1
        if not token:
            print("Token tidak boleh kosong.")
            continue

        candidate = TelegramClient(token)
        info = candidate.get_me()
        if info:
            client = candidate
            bot_info = info
            break
        print("❌ Token tidak valid atau gagal menghubungi api.telegram.org. Coba lagi.")

    assert client is not None and bot_info is not None
    bot_username = str(bot_info.get("username", "bot"))
    print(f"✅ Terhubung ke bot @{bot_username}")

    client.delete_webhook(drop_pending_updates=False)

    detected = _wait_for_owner_message(token, bot_username, timeout_seconds=120)
    if detected is None:
        print("❌ Tidak menerima pesan privat dalam batas waktu atau terjadi konflik.")
        return 1

    owner_id, owner_username = detected
    confirm = (
        input(f"Terdeteksi @{owner_username} (ID: {owner_id}). Simpan sebagai pemilik? [Y/n]: ")
        .strip()
        .lower()
    )
    if confirm in {"n", "no", "tidak"}:
        print("Setup dibatalkan.")
        return 1

    print("\nPilih profil izin:")
    print("  1) aman    - Info sistem, media/volume/kecerahan, lock, power (konfirmasi)")
    print("  2) standar - (Default) Aman + screenshot, kamera, rekam, file allowed_roots")
    print("  3) lengkap - Standar + mouse/keyboard, upload file, clipboard tulis, /cmd")
    prof_choice = input("Pilih [1/2/3] (default 2): ").strip()
    profile_map = {"1": "aman", "2": "standar", "3": "lengkap"}
    profile = profile_map.get(prof_choice, "standar")
    if profile == "lengkap":
        print("⚠️ Profil 'lengkap' mengaktifkan /cmd dan kontrol input penuh.")

    lang_choice = input("Bahasa bot [id/en] (default id): ").strip().lower()
    language = lang_choice if lang_choice in {"id", "en"} else "id"

    default_name = socket.gethostname() or "My Laptop"
    device_name = input(f"Nama perangkat (default '{default_name}'): ").strip() or default_name

    data: dict[str, Any] = {
        "telegram": {"bot_token": token, "owner_id": owner_id},
        "general": {"device_name": device_name, "language": language, "profile": profile},
        "files": {"allowed_roots": ["~/Downloads", "~/Documents", "~/Desktop", "~/Pictures"]},
        "battery": {"notify_low": 20, "notify_full": True},
        "external": {"tts": False, "geoip": False, "ntfy_topic": ""},
    }
    write_toml_config(cfg_path, data)
    print(f"\n✅ Konfigurasi disimpan ke {cfg_path} (izin owner-only).")

    if WindowsDriver.detect():
        _install_missing_windows_packages(ask_confirm=True)
    else:
        _install_missing_packages(ask_confirm=True)

    install_svc = input("Pasang auto-start otomatis saat login? [Y/n]: ").strip().lower()
    if install_svc not in {"n", "no", "tidak"}:
        if _install_autostart():
            print("✅ Auto-start berhasil dipasang.")
        else:
            print("⚠️ Gagal memasang auto-start otomatis. Jalankan manual dengan: lapctl start")

    client.send_message(owner_id, "Terhubung ✅")
    print("\nSetup selesai! Kirim /menu ke bot Anda di Telegram.")
    return 0


def cmd_doctor(install: bool = False) -> int:
    """Check Python, active driver, and system tool dependencies."""
    print(f"Lapctl v{__version__}")
    print(
        f"Python: {sys.version.split()[0]} ({'OK' if sys.version_info >= (3, 11) else 'Perlu >= 3.11'})"
    )
    print(f"Platform: {sys.platform}")
    if WindowsDriver.detect():
        print("Driver aktif: windows (menggunakan PowerShell/.NET bawaan)")
    else:
        print(
            f"Driver linux_hyprland: {'terdeteksi' if LinuxHyprlandDriver.detect() else 'tidak terdeteksi'}"
        )
    cfg_path = default_config_path()
    print(
        f"Konfigurasi ({cfg_path}): {'ada' if cfg_path.exists() else 'belum ada (jalankan lapctl setup)'}"
    )
    if WindowsDriver.detect():
        print("\nPemeriksaan alat opsional Windows:")
        win_missing = 0
        for tool, desc, hint, _ in WINDOWS_TOOLS:
            found = shutil.which(tool) is not None
            status = "OK" if found else "TIDAK ADA"
            print(f"  - {tool:<14} [{status:<9}] {desc}")
            if not found:
                win_missing += 1
                print(f"      Saran instalasi: {hint}")
        if win_missing > 0:
            if install:
                _install_missing_windows_packages(ask_confirm=True)
            else:
                print("Jalankan 'lapctl doctor --install' untuk memasang alat opsional via winget.")
        else:
            print("\nSemua alat opsional Windows tersedia.")
        return 0
    print("\nPemeriksaan dependensi alat:")

    missing = 0
    for tool, desc, hint, _ in DOCTOR_TOOLS:
        found = shutil.which(tool) is not None
        status = "OK" if found else "TIDAK ADA"
        print(f"  - {tool:<14} [{status:<9}] {desc}")
        if not found:
            missing += 1
            print(f"      Saran instalasi: {hint}")

    if missing == 0:
        print("\nSemua alat tersedia.")
    else:
        print(f"\n{missing} alat opsional/fitur tidak ditemukan.")
        if install:
            _install_missing_packages(ask_confirm=True)
        else:
            print("Jalankan 'lapctl doctor --install' untuk memasang dependensi yang kurang.")
    return 0


def _systemctl_user(action: str) -> int:
    if shutil.which("systemctl") is None:
        print("systemctl tidak tersedia di OS ini.")
        return 1
    res = subprocess.run(["systemctl", "--user", action, SERVICE_NAME], timeout=10)
    return res.returncode


def cmd_status() -> int:
    """Show service and Telegram connection status."""
    cfg_path = default_config_path()
    if not cfg_path.exists():
        print(f"Konfigurasi belum ada di {cfg_path}. Jalankan 'lapctl setup'.")
        return 1

    with open(cfg_path, "rb") as f:
        cfg = tomllib.load(f)
    token = get_bot_token(cfg)
    owner_id = get_owner_id(cfg)
    print(f"Konfigurasi: {cfg_path}")
    print(f"Profil     : {cfg.get('general', {}).get('profile', 'standar')}")
    print(f"Owner ID   : {'terkonfigurasi' if owner_id > 0 else 'kosong (invalid)'}")

    if shutil.which("systemctl") is not None:
        res = subprocess.run(
            ["systemctl", "--user", "is-active", SERVICE_NAME],
            capture_output=True,
            text=True,
            timeout=5,
        )
        print(f"Service    : {res.stdout.strip() or 'inactive'}")

    if token:
        info = TelegramClient(token).get_me()
        if info:
            print(f"Telegram   : terhubung (@{info.get('username', 'unknown')})")
        else:
            print("Telegram   : gagal terhubung ke api.telegram.org")
    return 0


def cmd_logs(lines: int = 30) -> int:
    """Show recent journalctl logs for lapctl.service."""
    if shutil.which("journalctl") is None:
        print("journalctl tidak tersedia di OS ini.")
        return 1
    res = subprocess.run(
        ["journalctl", "--user", "-u", SERVICE_NAME, "-n", str(lines), "--no-pager"],
        timeout=10,
    )
    return res.returncode


def cmd_config(args: argparse.Namespace) -> int:
    """View or update configuration without ever printing secret tokens."""
    cfg_path = default_config_path()
    if not cfg_path.exists():
        print(f"Konfigurasi belum ada di {cfg_path}. Jalankan 'lapctl setup'.")
        return 1

    with open(cfg_path, "rb") as f:
        cfg = tomllib.load(f)

    changed = False
    if getattr(args, "change_token", False):
        try:
            new_token = getpass.getpass("Masukkan Bot Token baru (input disembunyikan): ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nDibatalkan.")
            return 1
        if not new_token:
            print("❌ Token tidak boleh kosong.")
            return 1
        client = TelegramClient(new_token)
        info = client.get_me()
        if not info:
            print("❌ Token baru tidak valid atau gagal menghubungi api.telegram.org.")
            return 1
        client.delete_webhook(drop_pending_updates=False)
        cfg.setdefault("telegram", {})["bot_token"] = new_token
        changed = True
        print(f"✅ Token terhubung ke bot @{info.get('username', 'unknown')}.")
    if args.profile:
        cfg.setdefault("general", {})["profile"] = args.profile
        changed = True
    if args.language:
        cfg.setdefault("general", {})["language"] = args.language
        changed = True
    if args.device_name:
        cfg.setdefault("general", {})["device_name"] = args.device_name
        changed = True
    if args.ntfy_topic is not None:
        cfg.setdefault("external", {})["ntfy_topic"] = args.ntfy_topic
        changed = True

    if changed:
        write_toml_config(cfg_path, cfg)
        print(f"Konfigurasi diperbarui di {cfg_path}.")

    gen = cfg.get("general", {})
    ext = cfg.get("external", {})
    print(f"Path        : {cfg_path}")
    print("bot_token   : [DISEMBUNYIKAN]")
    print(f"owner_id    : {'[DISEMBUNYIKAN]' if get_owner_id(cfg) > 0 else '0'}")
    print(f"device_name : {gen.get('device_name', 'My Laptop')}")
    print(f"language    : {gen.get('language', 'id')}")
    print(f"profile     : {gen.get('profile', 'standar')}")
    print(f"ntfy_topic  : {'[DISEMBUNYIKAN]' if ext.get('ntfy_topic') else '(kosong)'}")
    return 0


def cmd_uninstall() -> int:
    """Stop/disable user service and remove service + config files."""
    ans = input("Hapus service dan konfigurasi Lapctl? [y/N]: ").strip().lower()
    if ans not in {"y", "ya", "yes"}:
        print("Dibatalkan.")
        return 0

    if shutil.which("systemctl") is not None:
        subprocess.run(["systemctl", "--user", "disable", "--now", SERVICE_NAME], timeout=10)
        svc_path = _systemd_service_path()
        if svc_path.exists():
            svc_path.unlink()
        subprocess.run(["systemctl", "--user", "daemon-reload"], timeout=10)

    cfg_path = default_config_path()
    if cfg_path.exists():
        cfg_path.unlink()
    print("✅ Service dan konfigurasi Lapctl telah dihapus.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="lapctl",
        description="Lapctl — remote laptop control agent via Telegram",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"lapctl {__version__}",
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("setup", help="Wizard pemasangan awal")
    sub.add_parser("start", help="Jalankan agent di foreground")
    sub.add_parser("stop", help="Hentikan service lapctl")
    sub.add_parser("restart", help="Mulai ulang service lapctl")
    sub.add_parser("status", help="Status service dan koneksi Telegram")
    logs_p = sub.add_parser("logs", help="Lihat log terbaru")
    logs_p.add_argument("-n", "--lines", type=int, default=30, help="Jumlah baris log")
    doc_p = sub.add_parser("doctor", help="Cek dependensi dan kemampuan driver")
    doc_p.add_argument(
        "--install",
        action="store_true",
        help="Tawarkan instalasi otomatis dependensi yang kurang (Linux)",
    )

    cfg_p = sub.add_parser("config", help="Lihat atau ubah pengaturan")
    cfg_p.add_argument("--change-token", action="store_true", help="Ganti Bot Token Telegram")
    cfg_p.add_argument("--profile", choices=["aman", "standar", "lengkap"])
    cfg_p.add_argument("--language", choices=["id", "en"])
    cfg_p.add_argument("--device-name")
    cfg_p.add_argument("--ntfy-topic")

    sub.add_parser("uninstall", help="Hapus service dan konfigurasi")
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        print_banner()
        parser.print_help()
        return 0
    if args.command == "setup":
        return cmd_setup()
    if args.command == "start":
        run_agent()
        return 0
    if args.command == "stop":
        return _systemctl_user("stop")
    if args.command == "restart":
        return _systemctl_user("restart")
    if args.command == "status":
        return cmd_status()
    if args.command == "logs":
        return cmd_logs(lines=args.lines)
    if args.command == "doctor":
        return cmd_doctor(install=args.install)
    if args.command == "config":
        return cmd_config(args)
    if args.command == "uninstall":
        return cmd_uninstall()

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
