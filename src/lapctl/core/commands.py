"""Command handling logic (Fase 1 pure refactor; OS calls move to drivers in Fase 3)."""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import time
import urllib.parse
from typing import Any, Protocol

import requests

from lapctl.core.keyboards import (
    get_menu_inline_keyboard,
    get_start_inline_keyboard,
    get_status_inline_keyboard,
)


class Messenger(Protocol):
    """Channel-agnostic messaging interface used by core."""

    def send_message(
        self,
        chat_id: int | str,
        text: str,
        reply_markup: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None: ...

    def delete_message(self, chat_id: int | str, message_id: int) -> None: ...

    def send_photo(
        self,
        chat_id: int | str,
        photo_path: str,
        caption: str | None = None,
    ) -> None: ...

    def send_video(
        self,
        chat_id: int | str,
        video_path: str,
        caption: str | None = None,
    ) -> None: ...

    def send_document(
        self,
        chat_id: int | str,
        document_path: str,
        caption: str | None = None,
    ) -> None: ...

    def send_voice(
        self,
        chat_id: int | str,
        voice_path: str,
        caption: str | None = None,
    ) -> None: ...

    def send_location(self, chat_id: int | str, lat: float, lon: float) -> None: ...


USER_STATES: dict[int | str, dict[str, Any]] = {}

TEXT_MAP: dict[str, str] = {
    "🤖 menu": "/menu",
    "📊 status": "/status",
    "📸 screenshot": "/ss",
    "📷 camera": "/cam",
    "📹 video cam": "/vid",
    "🎙️ rekam 5s": "/record 5",
    "🔒 lock screen": "/lock",
    "🔓 unlock screen": "/unlock",
    "🌐 info ip": "/ip",
    "📋 get clipboard": "/getclip",
    "❓ help": "/help",
    "🔊 vol up": "/volup",
    "🔉 vol down": "/voldown",
    "📍 lokasi": "/location",
    "📱 cari hp": "/carihp",
    "🔔 bunyikan hp": "/carihp",
}


def get_system_status() -> str:
    """Collect battery, RAM, CPU load, volume, brightness, and WiFi status."""
    status: list[str] = []

    # 1. Baterai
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

    # 2. RAM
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

    # 3. CPU Load
    try:
        load = os.getloadavg()
        status.append(f"💻 *Load Avg:* {load[0]}, {load[1]}, {load[2]}")
    except Exception:
        pass

    # 4. Volume Suara
    try:
        vol_out = subprocess.check_output(
            ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], text=True
        ).strip()
        status.append(f"🔊 *Audio:* {vol_out}")
    except Exception:
        pass

    # 5. Kecerahan Layar (Brightness)
    try:
        bright_out = subprocess.check_output(["brightnessctl", "-m"], text=True).strip()
        parts = bright_out.split(",")
        if len(parts) >= 4:
            status.append(f"💡 *Kecerahan:* {parts[3]}")
    except Exception:
        pass

    # 6. WiFi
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


def handle_password_input(
    messenger: Messenger,
    chat_id: int | str,
    password: str,
    password_msg_id: int | None,
) -> None:
    """Handle password input for /unlock (legacy; removed in Fase 4)."""
    if password_msg_id:
        messenger.delete_message(chat_id, password_msg_id)

    state_data = USER_STATES.pop(chat_id, None)
    if state_data and state_data.get("prompt_msg_id"):
        messenger.delete_message(chat_id, state_data["prompt_msg_id"])

    if not password:
        messenger.send_message(chat_id, "❌ *Password kosong!* Gagal membuka kunci.")
        return

    try:
        proc = subprocess.run(
            ["sudo", "-S", "-k", "true"],
            input=password + "\n",
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode == 0:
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
                messenger.send_message(
                    chat_id, "🔓 *Laptop Anda sudah dalam keadaan tidak terkunci.*"
                )
                return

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

            messenger.send_message(chat_id, "🔓 *Laptop berhasil dibuka kunci!*")
        else:
            messenger.send_message(chat_id, "❌ *Password salah!* Gagal membuka kunci laptop.")
    except Exception as e:
        messenger.send_message(chat_id, f"⚠️ *Terjadi kesalahan saat verifikasi password:* {e}")


def handle_command(
    messenger: Messenger,
    config: dict[str, Any],
    chat_id: int | str,
    text: str,
) -> None:
    """Parse and execute a bot command or inline button callback."""
    clean_text = text.strip()
    mapped_text = TEXT_MAP.get(clean_text.lower(), clean_text)

    parts = mapped_text.split(maxsplit=1)
    if not parts:
        return

    cmd = parts[0].lower()
    args = parts[1] if len(parts) > 1 else ""

    if cmd == "/start":
        welcome_text = (
            "👋 *Halo! Selamat datang di Remote Laptop Bot Anda.*\n\n"
            "Bot ini siap membantu Anda untuk mengontrol dan memantau laptop Arch Linux (Hyprland) Anda dari jarak jauh secara aman.\n\n"
            "Silakan ketuk tombol *🤖 Menu Kontrol* di bawah untuk menampilkan seluruh menu kontrol, atau ketik `/help` untuk melihat daftar lengkap perintah tertulis."
        )
        messenger.send_message(chat_id, welcome_text, reply_markup=get_start_inline_keyboard())

    elif cmd == "/help":
        help_text = (
            "🤖 *Remote Laptop Bot - Daftar Perintah*\n\n"
            "Berikut perintah yang bisa Anda gunakan:\n"
            "📺 `/youtube <judul>` - Membuka browser & mencari/memutar video\n"
            "📸 `/ss` atau `/screenshot` - Mengambil screenshot layar laptop\n"
            "📷 `/cam` atau `/camera` - Mengambil foto lewat webcam laptop\n"
            "📹 `/vid` atau `/video` - Merekam video webcam laptop (1-15s, default 5s)\n"
            "🎙️ `/record <detik>` - Rekam suara mic laptop (1-30s, default 5s)\n"
            "🗣️ `/say [loop_count] <teks>` - Membacakan teks bahasa Indonesia di laptop speaker (maksimal loop 20)\n"
            "📋 `/setclip <teks>` atau `/copy <teks>` - Menyalin teks ke clipboard laptop\n"
            "📋 `/getclip` atau `/paste` - Mengambil teks dari clipboard laptop\n"
            "📊 `/status` - Melihat status baterai, RAM, CPU, volume, kecerahan, & WiFi\n"
            "💡 `/brightness <0-100>` - Mengatur tingkat kecerahan layar\n"
            "🔒 `/lock` - Mengunci layar laptop (`hyprlock`)\n"
            "🔓 `/unlock` - Membuka kunci layar laptop dengan password\n"
            "🔊 `/volume <0-100>` - Mengatur volume suara laptop\n"
            "🔇 `/mute` | `/unmute` - Mematikan/mengaktifkan suara laptop\n"
            "🎵 `/play` | `/pause` | `/next` | `/prev` - Kontrol musik/video\n"
            "🔔 `/beep <normal|alert|camera|success>` - Memutar suara beep di laptop\n"
            "📱 `/carihp` atau `/ringphone` - Membunyikan HP (deras & tembus silent via ntfy)\n"
            "💬 `/notify [judul] | <pesan>` - Mengirim popup notifikasi ke laptop\n"
            "🖼️ `/wallpaper <path>` - Mengubah wallpaper laptop\n"
            "🌐 `/ip` - Melihat IP lokal dan publik laptop\n"
            "📍 `/loc` atau `/location` - Mengirim koordinat peta lokasi laptop Anda\n"
            "📂 `/ls <path>` - List file/folder (default: home)\n"
            "📄 `/download <path>` - Mengunduh file dari laptop ke Telegram\n"
            "📥 *Upload file/foto* langsung ke chat ini untuk disimpan ke laptop (`~/Downloads/TelegramBot/`)\n"
            "🖼️ *Upload foto dengan caption* `/wallpaper` untuk mengubah wallpaper\n"
            "⚡ `/suspend` | `/reboot` | `/shutdown` - Kontrol daya laptop\n"
            "🐚 `/cmd <perintah>` - Menjalankan perintah terminal (CLI)"
        )
        messenger.send_message(chat_id, help_text, reply_markup=get_start_inline_keyboard())

    elif cmd == "/youtube":
        if not args:
            messenger.send_message(chat_id, "Gunakan format: `/youtube <judul lagu/pencarian>`")
            return

        messenger.send_message(chat_id, f"Membuka YouTube untuk pencarian: *{args}*...")
        query = urllib.parse.quote(args)
        youtube_url = f"https://www.youtube.com/results?search_query={query}"

        try:
            subprocess.Popen(["xdg-open", youtube_url])
        except Exception as e:
            messenger.send_message(chat_id, f"Gagal membuka browser: {e}")

    elif cmd in ["/ss", "/screenshot"]:
        messenger.send_message(chat_id, "Mengambil screenshot...")
        photo_path = "/tmp/telegram_ss.png"
        try:
            subprocess.run(["grim", photo_path], check=True)
            messenger.send_photo(chat_id, photo_path, caption="Screenshot layar laptop saat ini")
            if os.path.exists(photo_path):
                os.remove(photo_path)
        except Exception as e:
            messenger.send_message(
                chat_id, f"Gagal mengambil screenshot (pastikan `grim` terinstal): {e}"
            )

    elif cmd in ["/cam", "/camera"]:
        messenger.send_message(chat_id, "Mengambil foto webcam...")
        photo_path = "/tmp/telegram_cam.jpg"
        try:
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
                    photo_path,
                    "-y",
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

            if os.path.exists(photo_path):
                messenger.send_photo(chat_id, photo_path, caption="Foto dari webcam laptop")
                os.remove(photo_path)
            else:
                messenger.send_message(
                    chat_id, "Gagal mengambil foto (file output tidak ditemukan)."
                )
        except Exception as e:
            messenger.send_message(
                chat_id,
                f"Gagal mengambil foto dari webcam (pastikan webcam terhubung dan ffmpeg terinstal): {e}",
            )

    elif cmd in ["/vid", "/video", "/camvideo"]:
        duration = 5
        if args:
            try:
                duration = int(args)
                if duration < 1 or duration > 15:
                    duration = 5
            except Exception:
                pass

        messenger.send_message(chat_id, f"📹 Merekam video webcam selama {duration} detik...")
        video_path = "/tmp/telegram_webcam.mp4"
        try:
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
                    video_path,
                    "-y",
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

            if os.path.exists(video_path):
                messenger.send_video(chat_id, video_path, caption=f"Video webcam ({duration} detik)")
                os.remove(video_path)
            else:
                messenger.send_message(
                    chat_id, "Gagal merekam video (file output tidak ditemukan)."
                )
        except Exception as e:
            messenger.send_message(chat_id, f"Gagal merekam video: {e}")

    elif cmd == "/record":
        duration = 5
        if args:
            try:
                duration = int(args)
                if duration < 1 or duration > 30:
                    duration = 5
            except Exception:
                pass

        messenger.send_message(chat_id, f"🎙️ Merekam suara selama {duration} detik...")
        voice_path = "/tmp/telegram_record.ogg"
        try:
            subprocess.run(
                [
                    "ffmpeg",
                    "-f",
                    "pulse",
                    "-i",
                    "default",
                    "-t",
                    str(duration),
                    voice_path,
                    "-y",
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

            if os.path.exists(voice_path):
                messenger.send_voice(
                    chat_id, voice_path, caption=f"Rekaman suara ({duration} detik)"
                )
                os.remove(voice_path)
            else:
                messenger.send_message(
                    chat_id, "Gagal merekam suara (file output tidak ditemukan)."
                )
        except Exception as e:
            messenger.send_message(chat_id, f"Gagal merekam suara: {e}")

    elif cmd == "/say":
        if not args:
            messenger.send_message(
                chat_id, "Gunakan format: `/say <teks>` atau `/say [loop_count] <teks>`"
            )
            return

        parts_say = args.split()
        if not parts_say:
            return

        lang = "id"
        loop_count = 1

        if parts_say[0].isdigit():
            loop_count = int(parts_say[0])
            text_to_say = " ".join(parts_say[1:])
            if not text_to_say:
                text_to_say = parts_say[0]
                loop_count = 1
        else:
            text_to_say = args.strip()

        if not text_to_say:
            messenger.send_message(chat_id, "Silakan masukkan teks yang ingin dibacakan.")
            return

        if loop_count > 20:
            loop_count = 20

        messenger.send_message(
            chat_id, f'🗣️ Membacakan teks sebanyak {loop_count} kali: "{text_to_say}"...'
        )
        try:
            encoded_text = urllib.parse.quote(text_to_say)
            tts_url = f"https://translate.google.com/translate_tts?ie=UTF-8&tl={lang}&client=tw-ob&q={encoded_text}"

            mpv_args = [
                "mpv",
                "--no-video",
                "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            ]
            if loop_count > 1:
                mpv_args.append(f"--loop-file={loop_count - 1}")
            mpv_args.append(tts_url)

            subprocess.Popen(mpv_args)
        except Exception as e:
            messenger.send_message(chat_id, f"Gagal membacakan teks: {e}")

    elif cmd == "/status":
        status_text = get_system_status()
        messenger.send_message(
            chat_id,
            status_text if status_text else "Gagal mengambil info status sistem.",
            reply_markup=get_status_inline_keyboard(),
        )

    elif cmd == "/menu":
        messenger.send_message(
            chat_id,
            "🤖 *MY LAPTOP* (Menu Kontrol)",
            reply_markup=get_menu_inline_keyboard(),
        )

    elif cmd == "/none":
        return

    elif cmd == "/health":
        messenger.send_message(chat_id, "🩺 Mengambil informasi kesehatan sistem...")
        try:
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

            health_info = (
                f"🩺 *Kesehatan Sistem:*\n\n"
                f"⏱️ *Uptime:* {uptime_str}\n"
                f"🌡️ *Suhu CPU:* {temp}\n"
                f"💾 *Penyimpanan (/):* {disk_used_pct}% terpakai ({disk_free_gb} GB bebas dari {disk_total_gb} GB)"
            )
            messenger.send_message(chat_id, health_info)
        except Exception as e:
            messenger.send_message(chat_id, f"❌ Gagal mengambil info kesehatan: {e}")

    elif cmd in ["/ps", "/processes"]:
        try:
            out = subprocess.check_output(
                "ps -eo pid,%cpu,%mem,comm --sort=-%cpu | head -n 11", shell=True, text=True
            )
            messenger.send_message(
                chat_id, f"⚙️ *Proses Teratas (Sort CPU):*\n```\n{out}\n```"
            )
        except Exception as e:
            messenger.send_message(chat_id, f"❌ Gagal mendapatkan daftar proses: {e}")

    elif cmd == "/logs":
        try:
            out = subprocess.check_output(
                "journalctl --user -u telegram-remote-bot.service -n 20 --no-pager",
                shell=True,
                text=True,
            )
            messenger.send_message(
                chat_id, f"📜 *Log Bot 20 Baris Terakhir:*\n```\n{out}\n```"
            )
        except Exception as e:
            messenger.send_message(chat_id, f"❌ Gagal mengambil log: {e}")

    elif cmd == "/mouse":
        if not args:
            try:
                pos = subprocess.check_output(["hyprctl", "cursorpos"], text=True).strip()
                messenger.send_message(
                    chat_id,
                    f"🖱 *Posisi Kursor:* `{pos}`\n\n*Penggunaan:*\n"
                    "- `/mouse move <x> <y>` - Pindahkan kursor\n"
                    "- `/mouse click` - Klik kiri (via xdotool)",
                )
            except Exception as e:
                messenger.send_message(chat_id, f"🖱 Gagal mendapatkan posisi kursor: {e}")
            return

        parts_mouse = args.split()
        sub = parts_mouse[0].lower()
        if sub == "move" and len(parts_mouse) >= 3:
            try:
                x = int(parts_mouse[1])
                y = int(parts_mouse[2])
                subprocess.run(["hyprctl", "dispatch", "movecursor", f"{x} {y}"], check=True)
                messenger.send_message(chat_id, f"🖱 Kursor dipindahkan ke `{x}, {y}`.")
            except Exception as e:
                messenger.send_message(chat_id, f"❌ Gagal memindahkan kursor: {e}")
        elif sub == "click":
            try:
                subprocess.run(["xdotool", "click", "1"], check=True)
                messenger.send_message(chat_id, "🖱 Melakukan klik kiri (via xdotool).")
            except Exception as e:
                messenger.send_message(
                    chat_id,
                    f"❌ Gagal klik (xdotool tidak berjalan atau sedang di luar XWayland): {e}",
                )

    elif cmd in ["/keyboard", "/type"]:
        if not args:
            messenger.send_message(
                chat_id,
                "Gunakan format: `/keyboard <teks>` untuk mengetik teks, atau `/keyboard key <tombol>` untuk menekan tombol tertentu (misal: Return, space).",
            )
            return
        parts_kb = args.split(maxsplit=1)
        if parts_kb[0].lower() == "key" and len(parts_kb) > 1:
            key = parts_kb[1]
            try:
                subprocess.run(["xdotool", "key", key], check=True)
                messenger.send_message(chat_id, f"⌨️ Menekan tombol: `{key}`")
            except Exception as e:
                messenger.send_message(chat_id, f"❌ Gagal menekan tombol: {e}")
        else:
            try:
                subprocess.run(["xdotool", "type", args], check=True)
                messenger.send_message(chat_id, f"⌨️ Mengetik teks: `{args}`")
            except Exception as e:
                messenger.send_message(
                    chat_id, f"❌ Gagal mengetik teks (pastikan xdotool berjalan): {e}"
                )

    elif cmd == "/find":
        if not args:
            messenger.send_message(chat_id, "Gunakan format: `/find <nama_file>`")
            return
        messenger.send_message(chat_id, f'🔎 Mencari file yang mengandung kata "{args}"...')
        try:
            cmd_find = f"find ~ -iname '*{args}*' 2>/dev/null | head -n 15"
            out = subprocess.check_output(cmd_find, shell=True, text=True)
            if out.strip():
                messenger.send_message(chat_id, f"🔎 *Hasil pencarian:*\n```\n{out}\n```")
            else:
                messenger.send_message(chat_id, "❌ File tidak ditemukan.")
        except Exception as e:
            messenger.send_message(chat_id, f"❌ Gagal mencari file: {e}")

    elif cmd == "/upload":
        messenger.send_message(
            chat_id,
            "⬆️ *Cara Upload File/Foto ke Laptop:*\n\n"
            "Kirim saja file atau foto apa saja langsung ke chat bot ini.\n"
            "File tersebut akan otomatis disimpan ke direktori laptop Anda di:\n"
            "`~/Downloads/TelegramBot/`",
        )

    elif cmd in ["/screenrecord", "/scr"]:
        duration = 5
        if args:
            try:
                duration = int(args)
                if duration < 1 or duration > 30:
                    duration = 5
            except Exception:
                pass

        if (
            subprocess.run(
                ["which", "wf-recorder"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            ).returncode
            != 0
        ):
            messenger.send_message(
                chat_id,
                "⚠️ *Perlu Menginstal wf-recorder*\n\n"
                "Fitur perekaman layar membutuhkan `wf-recorder`. Silakan jalankan perintah ini di terminal laptop Anda:\n"
                "`sudo pacman -S wf-recorder`",
            )
            return

        messenger.send_message(chat_id, f"🖥 Merekam layar selama {duration} detik...")
        video_path = "/tmp/telegram_screen.mp4"
        try:
            if os.path.exists(video_path):
                os.remove(video_path)

            subprocess.run(
                [
                    "timeout",
                    "--signal=SIGINT",
                    str(duration),
                    "wf-recorder",
                    "-f",
                    video_path,
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

            time.sleep(0.5)

            if os.path.exists(video_path) and os.path.getsize(video_path) > 0:
                messenger.send_video(
                    chat_id, video_path, caption=f"Perekaman Layar ({duration} detik)"
                )
                os.remove(video_path)
            else:
                messenger.send_message(
                    chat_id, "❌ Gagal merekam layar (file output kosong atau tidak ditemukan)."
                )
        except Exception as e:
            messenger.send_message(chat_id, f"❌ Gagal merekam layar: {e}")

    elif cmd == "/network":
        messenger.send_message(chat_id, "📡 Mengambil informasi jaringan...")
        try:
            ping_out = "N/A"
            try:
                ping_res = subprocess.check_output(["ping", "-c", "1", "8.8.8.8"], text=True)
                for line in ping_res.splitlines():
                    if "time=" in line:
                        ping_out = line.split("time=")[1].split()[0] + " ms"
            except Exception:
                ping_out = "RTO / Tidak terhubung internet"

            interfaces = subprocess.check_output(["ip", "-br", "addr", "show", "up"], text=True)

            network_info = (
                f"📡 *Informasi Jaringan:*\n\n"
                f"⚡ *Ping Latency:* {ping_out}\n\n"
                f"🔗 *Antarmuka Aktif:* \n```\n{interfaces}\n```"
            )
            messenger.send_message(chat_id, network_info)
        except Exception as e:
            messenger.send_message(chat_id, f"❌ Gagal mengambil informasi jaringan: {e}")

    elif cmd in ["/setclip", "/copy"]:
        if not args:
            messenger.send_message(
                chat_id, "Gunakan format: `/setclip <teks>` atau `/copy <teks>`"
            )
            return
        try:
            process = subprocess.Popen(["wl-copy"], stdin=subprocess.PIPE, text=True)
            process.communicate(input=args)
            if process.returncode == 0:
                messenger.send_message(
                    chat_id, f"📋 Teks berhasil disalin ke clipboard laptop:\n`{args}`"
                )
            else:
                messenger.send_message(
                    chat_id,
                    f"❌ Gagal menyalin ke clipboard (exit code: {process.returncode})",
                )
        except Exception as e:
            messenger.send_message(chat_id, f"❌ Gagal menyalin ke clipboard: {e}")

    elif cmd in ["/getclip", "/paste"]:
        try:
            out = subprocess.check_output(["wl-paste"], text=True)
            if out.strip():
                messenger.send_message(
                    chat_id, f"📋 *Clipboard laptop saat ini:*\n```\n{out}\n```"
                )
            else:
                messenger.send_message(
                    chat_id, "📋 Clipboard laptop kosong atau tidak berisi teks."
                )
        except subprocess.CalledProcessError:
            messenger.send_message(chat_id, "📋 Clipboard laptop kosong.")
        except Exception as e:
            messenger.send_message(chat_id, f"❌ Gagal membaca clipboard: {e}")

    elif cmd == "/brightness":
        if not args:
            keyboard = {
                "inline_keyboard": [
                    [
                        {"text": "☀️ 10%", "callback_data": "/brightness 10"},
                        {"text": "☀️ 30%", "callback_data": "/brightness 30"},
                        {"text": "☀️ 50%", "callback_data": "/brightness 50"},
                        {"text": "☀️ 80%", "callback_data": "/brightness 80"},
                        {"text": "☀️ 100%", "callback_data": "/brightness 100"},
                    ]
                ]
            }
            messenger.send_message(chat_id, "💡 *Pilih Kecerahan Layar:*", reply_markup=keyboard)
            return
        try:
            level = int(args)
            if level < 0 or level > 100:
                raise ValueError
            subprocess.run(["brightnessctl", "set", f"{level}%"], check=True)
            messenger.send_message(chat_id, f"💡 Kecerahan layar diatur ke *{level}%*")
        except Exception as e:
            messenger.send_message(
                chat_id, f"Gagal mengatur kecerahan: {e}. Pastikan format angka benar (0-100)."
            )

    elif cmd == "/lock":
        messenger.send_message(chat_id, "Mengunci layar...")
        try:
            subprocess.Popen(["hyprlock"])
        except Exception as e:
            messenger.send_message(chat_id, f"Gagal mengunci layar: {e}")

    elif cmd == "/unlock":
        locked = False
        try:
            res_locked = subprocess.run(["hyprctl", "locked"], capture_output=True, text=True)
            if res_locked.returncode == 0 and "true" in res_locked.stdout.lower():
                locked = True
        except Exception:
            pass

        if not locked:
            try:
                res_pgrep = subprocess.run(["pgrep", "hyprlock"], capture_output=True)
                if res_pgrep.returncode == 0:
                    locked = True
            except Exception:
                pass

        msg = "🔑 *Silakan masukkan password laptop Anda untuk membuka kunci:*"
        if not locked:
            msg = "🔑 *Silakan masukkan password laptop Anda untuk membuka kunci (Catatan: Layar tidak terdeteksi terkunci secara normal, kemungkinan lockscreen crash/lockdead):*"

        USER_STATES[chat_id] = {
            "state": "WAITING_PASSWORD",
            "time": time.time(),
            "prompt_msg_id": None,
        }
        res_msg = messenger.send_message(chat_id, msg)
        if res_msg and res_msg.get("ok"):
            USER_STATES[chat_id]["prompt_msg_id"] = res_msg["result"]["message_id"]

    elif cmd == "/volume":
        if not args:
            keyboard = {
                "inline_keyboard": [
                    [
                        {"text": "🔇 Mute", "callback_data": "/mute"},
                        {"text": "🔉 -10%", "callback_data": "/voldown"},
                        {"text": "🔊 +10%", "callback_data": "/volup"},
                        {"text": "🔊 Unmute", "callback_data": "/unmute"},
                    ],
                    [
                        {"text": "🔈 20%", "callback_data": "/volume 20"},
                        {"text": "🔉 50%", "callback_data": "/volume 50"},
                        {"text": "🔊 80%", "callback_data": "/volume 80"},
                        {"text": "🔊 100%", "callback_data": "/volume 100"},
                    ],
                ]
            }
            messenger.send_message(chat_id, "🔊 *Pilih Volume Suara:*", reply_markup=keyboard)
            return
        try:
            vol = int(args)
            if vol < 0 or vol > 100:
                raise ValueError
            vol_scale = vol / 100.0
            subprocess.run(
                ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{vol_scale}"], check=True
            )
            subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"], check=False)
            messenger.send_message(chat_id, f"🔊 Volume berhasil diatur ke *{vol}%*")
        except Exception:
            messenger.send_message(
                chat_id, "Gagal mengatur volume. Pastikan format angka benar (0-100)."
            )

    elif cmd == "/mute":
        try:
            subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1"], check=True)
            messenger.send_message(chat_id, "🔇 Suara laptop berhasil di-mute.")
        except Exception as e:
            messenger.send_message(chat_id, f"Gagal me-mute: {e}")

    elif cmd == "/unmute":
        try:
            subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"], check=True)
            messenger.send_message(chat_id, "🔊 Suara laptop berhasil di-unmute.")
        except Exception as e:
            messenger.send_message(chat_id, f"Gagal meng-unmute: {e}")

    elif cmd == "/volup":
        try:
            subprocess.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "0.05+"], check=True)
            vol_out = subprocess.check_output(
                ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], text=True
            ).strip()
            messenger.send_message(chat_id, f"🔊 Volume dinaikkan: *{vol_out}*")
        except Exception as e:
            messenger.send_message(chat_id, f"Gagal menaikkan volume: {e}")

    elif cmd == "/voldown":
        try:
            subprocess.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "0.05-"], check=True)
            vol_out = subprocess.check_output(
                ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], text=True
            ).strip()
            messenger.send_message(chat_id, f"🔉 Volume diturunkan: *{vol_out}*")
        except Exception as e:
            messenger.send_message(chat_id, f"Gagal menurunkan volume: {e}")

    elif cmd in ["/play", "/pause", "/next", "/prev"]:
        action_map = {
            "/play": "play",
            "/pause": "pause",
            "/next": "next",
            "/prev": "previous",
        }
        action = action_map[cmd]
        try:
            subprocess.run(["playerctl", action], check=True)
            messenger.send_message(chat_id, f"🎵 Media: *{action.capitalize()}*")
        except Exception as e:
            messenger.send_message(chat_id, f"Gagal mengontrol media: {e}")

    elif cmd == "/beep":
        sound_map = {
            "normal": "/usr/share/sounds/freedesktop/stereo/message-new-instant.oga",
            "alert": "/usr/share/sounds/freedesktop/stereo/suspend-error.oga",
            "camera": "/usr/share/sounds/freedesktop/stereo/camera-shutter.oga",
            "success": "/usr/share/sounds/freedesktop/stereo/complete.oga",
        }

        sound_type = args.lower().strip() if args else "normal"
        sound_file = sound_map.get(sound_type, sound_map["normal"])

        messenger.send_message(chat_id, f"🔊 Memutar suara beep ({sound_type})...")
        try:
            subprocess.Popen(["paplay", sound_file])
        except Exception as e:
            messenger.send_message(chat_id, f"Gagal memutar suara: {e}")

    elif cmd in ["/carihp", "/ringphone", "/bunyikanhp"]:
        topic = str(config.get("ntfy_topic", "")).strip()
        if not topic:
            messenger.send_message(
                chat_id,
                "⚠️ Fitur `/carihp` belum dikonfigurasi. Tambahkan `ntfy_topic` di konfigurasi terlebih dahulu.",
            )
            return

        try:
            requests.post(
                f"https://ntfy.sh/{topic}",
                data="🚨 HP KAMU DI SINI! SEGERA AMBIL! 🚨".encode("utf-8"),
                headers={
                    "Title": "PENCARI HP AKTIF!",
                    "Priority": "urgent",
                    "Tags": "rotating_light,loudspeaker,warning,bell",
                },
                timeout=5,
            )
        except Exception:
            pass

        keyboard = {
            "inline_keyboard": [
                [
                    {
                        "text": "🔊 Putar Suara di HP (Google)",
                        "url": "https://www.google.com/android/find",
                    }
                ],
                [
                    {
                        "text": "💻 Buka di Browser Laptop",
                        "callback_data": "/openfindmydevice",
                    }
                ],
            ]
        }

        msg_text = (
            "📱 *PENCARI HP - Google Find My Device*\n\n"
            "Fitur resmi Google untuk membunyikan HP Anda dengan volume *100% MAKSIMAL* selama 5 menit:\n"
            "✅ *Tembus Mode Hening / Silent total*\n"
            "✅ *Tembus Mode Getar & Jangan Ganggu (DND)*\n"
            "✅ *100% Aman untuk M-Banking & E-Wallet*\n\n"
            "👉 Ketuk tombol *🔊 Putar Suara di HP (Google)* di bawah, lalu klik tombol **Putar Suara** (*Play Sound*) untuk membunyikan HP seketika!"
        )
        messenger.send_message(chat_id, msg_text, reply_markup=keyboard)

    elif cmd == "/openfindmydevice":
        try:
            subprocess.Popen(["xdg-open", "https://www.google.com/android/find"])
            messenger.send_message(
                chat_id,
                "🌐 *Google Find My Device telah dibuka di browser laptop!*\n\n"
                "Silakan lihat layar laptop Anda, lalu klik tombol **Putar Suara** (*Play Sound*).",
            )
        except Exception as e:
            messenger.send_message(chat_id, f"Gagal membuka browser laptop: {e}")

    elif cmd == "/notify":
        if not args:
            messenger.send_message(
                chat_id, "Gunakan format: `/notify [judul] | <pesan>` atau `/notify <pesan>`"
            )
            return

        title = "Remote Bot"
        message = args
        if "|" in args:
            parts_notify = args.split("|", 1)
            title = parts_notify[0].strip()
            message = parts_notify[1].strip()

        try:
            subprocess.run(["notify-send", title, message, "-i", "terminal"], check=True)
            messenger.send_message(
                chat_id,
                f"💬 Notifikasi dikirim ke laptop:\n*Title:* {title}\n*Message:* {message}",
            )
        except Exception as e:
            messenger.send_message(chat_id, f"Gagal mengirim notifikasi: {e}")

    elif cmd == "/wallpaper":
        if not args:
            messenger.send_message(chat_id, "Gunakan format: `/wallpaper <path_file_gambar>`")
            return

        path = args.strip()
        if path.startswith("~"):
            path = os.path.expanduser(path)

        if not os.path.exists(path):
            messenger.send_message(chat_id, "❌ Gambar tidak ditemukan di path tersebut.")
            return

        messenger.send_message(chat_id, "🖼️ Mengganti wallpaper laptop...")
        try:
            subprocess.run(["swww", "img", path], check=True)
            messenger.send_message(chat_id, "✅ Wallpaper berhasil diubah!")
        except Exception as e:
            messenger.send_message(chat_id, f"Gagal mengganti wallpaper: {e}")

    elif cmd == "/ip":
        messenger.send_message(chat_id, "Mendeteksi alamat IP...")
        local_ip = "Tidak diketahui"
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("10.255.255.255", 1))
            local_ip = s.getsockname()[0]
            s.close()
        except Exception:
            pass

        public_ip = "Tidak diketahui"
        try:
            public_ip = requests.get("https://api.ipify.org", timeout=5).text.strip()
        except Exception:
            pass

        ip_text = (
            "🌐 *Informasi IP Laptop*\n\n"
            f"🏠 *IP Lokal:* `{local_ip}`\n"
            f"🌍 *IP Publik:* `{public_ip}`"
        )
        messenger.send_message(chat_id, ip_text)

    elif cmd in ["/loc", "/location"]:
        messenger.send_message(chat_id, "📍 Mendeteksi lokasi laptop via IP Geolocation...")
        try:
            r = requests.get("http://ip-api.com/json", timeout=10)
            if r.status_code == 200:
                data = r.json()
                if data.get("status") == "success":
                    lat = data.get("lat")
                    lon = data.get("lon")
                    city = data.get("city")
                    region = data.get("regionName")
                    country = data.get("country")
                    isp = data.get("isp")

                    loc_info = (
                        "📍 *Lokasi Terdeteksi (IP Geolocation)*\n\n"
                        f"🌍 *Negara:* {country}\n"
                        f"🏙️ *Kota/Wilayah:* {city}, {region}\n"
                        f"📡 *Provider/ISP:* {isp}\n"
                        f"📐 *Koordinat:* `{lat}, {lon}`"
                    )
                    messenger.send_message(chat_id, loc_info)
                    messenger.send_location(chat_id, lat, lon)
                else:
                    messenger.send_message(
                        chat_id, "❌ Gagal mendapatkan koordinat dari API Geolocation."
                    )
            else:
                messenger.send_message(chat_id, "❌ Gagal menghubungi server Geolocation.")
        except Exception as e:
            messenger.send_message(chat_id, f"❌ Terjadi kesalahan saat mendeteksi lokasi: {e}")

    elif cmd == "/ls":
        path = args.strip() if args else os.path.expanduser("~")
        if path.startswith("~"):
            path = os.path.expanduser(path)

        messenger.send_message(chat_id, f"Listing folder: `{path}`...")
        try:
            if not os.path.exists(path):
                messenger.send_message(chat_id, "❌ Folder tidak ditemukan.")
                return
            if not os.path.isdir(path):
                messenger.send_message(chat_id, "❌ Path tersebut bukan sebuah direktori.")
                return

            items = os.listdir(path)
            folders = []
            files = []
            for item in sorted(items):
                full_path = os.path.join(path, item)
                if os.path.isdir(full_path):
                    folders.append(f"📁 {item}/")
                else:
                    try:
                        size = os.path.getsize(full_path)
                        if size > 1024 * 1024:
                            size_str = f"{round(size / (1024 * 1024), 1)} MB"
                        else:
                            size_str = f"{round(size / 1024, 1)} KB"
                    except Exception:
                        size_str = "Error size"
                    files.append(f"📄 {item} ({size_str})")

            content = folders + files
            if not content:
                messenger.send_message(chat_id, "Folder kosong.")
                return

            out_text = f"📂 *Daftar file di:* `{path}`\n\n" + "\n".join(content[:50])
            if len(content) > 50:
                out_text += f"\n... dan {len(content) - 50} item lainnya."
            messenger.send_message(chat_id, out_text)
        except Exception as e:
            messenger.send_message(chat_id, f"Error: {e}")

    elif cmd == "/download":
        if not args:
            messenger.send_message(chat_id, "Gunakan format: `/download <path_file>`")
            return

        path = args.strip()
        if path.startswith("~"):
            path = os.path.expanduser(path)

        if not os.path.exists(path):
            messenger.send_message(chat_id, "❌ File tidak ditemukan.")
            return
        if os.path.isdir(path):
            messenger.send_message(chat_id, "❌ Path tersebut adalah direktori, bukan file.")
            return

        messenger.send_message(chat_id, f"Mengirim file: `{os.path.basename(path)}`...")
        messenger.send_document(chat_id, path)

    elif cmd == "/suspend":
        messenger.send_message(chat_id, "💤 Laptop akan ditidurkan (suspend)...")
        time.sleep(1)
        try:
            subprocess.run(["systemctl", "suspend"])
        except Exception as e:
            messenger.send_message(chat_id, f"Gagal suspend: {e}")

    elif cmd == "/reboot":
        messenger.send_message(chat_id, "🔄 Laptop akan di-reboot...")
        time.sleep(1)
        try:
            subprocess.run(["systemctl", "reboot"])
        except Exception as e:
            messenger.send_message(chat_id, f"Gagal reboot: {e}")

    elif cmd == "/shutdown":
        messenger.send_message(chat_id, "🔌 Laptop akan dimatikan (shutdown)...")
        time.sleep(1)
        try:
            subprocess.run(["systemctl", "poweroff"])
        except Exception as e:
            messenger.send_message(chat_id, f"Gagal mematikan laptop: {e}")

    elif cmd == "/cmd":
        if not args:
            messenger.send_message(chat_id, "Gunakan format: `/cmd <perintah terminal>`")
            return

        messenger.send_message(chat_id, f"Menjalankan perintah: `{args}`...")
        try:
            out = subprocess.check_output(
                args, shell=True, text=True, stderr=subprocess.STDOUT, timeout=15
            )
            if not out.strip():
                out = "(Perintah selesai dijalankan, tidak ada output)"
            if len(out) > 4000:
                out = out[:4000] + "\n... (output terlalu panjang, dipotong)"
            messenger.send_message(chat_id, f"Output:\n```\n{out}\n```")
        except subprocess.TimeoutExpired:
            messenger.send_message(chat_id, "⚠️ Perintah melampaui batas waktu 15 detik.")
        except Exception as e:
            messenger.send_message(chat_id, f"⚠️ Gagal mengeksekusi perintah:\n`{e}`")

    else:
        messenger.send_message(chat_id, "❓ Perintah tidak dikenal. Ketik `/help` untuk bantuan.")
