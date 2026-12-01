"""Core command handlers returning Result objects and registering all commands."""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import time
import urllib.parse
from typing import Any

import requests

from lapctl.core.keyboards import (
    get_menu_buttons,
    get_start_buttons,
    get_status_buttons,
)
from lapctl.registry import Command, CommandContext, CommandRegistry
from lapctl.results import (
    Audio,
    Button,
    Buttons,
    CommandOutput,
    DeleteMessage,
    File,
    Image,
    Location,
    Text,
    Video,
)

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


def handle_password_input(
    chat_id: int | str,
    password: str,
    password_msg_id: int | None,
) -> CommandOutput:
    """Handle password input for /unlock (legacy; removed in Fase 4)."""
    results: list[Any] = []
    if password_msg_id:
        results.append(DeleteMessage(message_id=password_msg_id))

    state_data = USER_STATES.pop(chat_id, None)
    if state_data and state_data.get("prompt_msg_id"):
        results.append(DeleteMessage(message_id=state_data["prompt_msg_id"]))

    if not password:
        results.append(Text("❌ *Password kosong!* Gagal membuka kunci."))
        return results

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
                results.append(Text("🔓 *Laptop Anda sudah dalam keadaan tidak terkunci.*"))
                return results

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

            results.append(Text("🔓 *Laptop berhasil dibuka kunci!*"))
        else:
            results.append(Text("❌ *Password salah!* Gagal membuka kunci laptop."))
    except Exception as e:
        results.append(Text(f"⚠️ *Terjadi kesalahan saat verifikasi password:* {e}"))

    return results


def _cmd_start(ctx: CommandContext) -> CommandOutput:
    welcome_text = (
        "👋 *Halo! Selamat datang di Remote Laptop Bot Anda.*\n\n"
        "Bot ini siap membantu Anda untuk mengontrol dan memantau laptop Arch Linux (Hyprland) Anda dari jarak jauh secara aman.\n\n"
        "Silakan ketuk tombol *🤖 Menu Kontrol* di bawah untuk menampilkan seluruh menu kontrol, atau ketik `/help` untuk melihat daftar lengkap perintah tertulis."
    )
    return Buttons(text=welcome_text, rows=get_start_buttons())


def _cmd_help(ctx: CommandContext) -> CommandOutput:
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
    return Buttons(text=help_text, rows=get_start_buttons())


def _cmd_youtube(ctx: CommandContext) -> CommandOutput:
    if not ctx.args:
        return Text("Gunakan format: `/youtube <judul lagu/pencarian>`")
    query = urllib.parse.quote(ctx.args)
    youtube_url = f"https://www.youtube.com/results?search_query={query}"
    try:
        subprocess.Popen(["xdg-open", youtube_url])
        return Text(f"Membuka YouTube untuk pencarian: *{ctx.args}*...")
    except Exception as e:
        return Text(f"Gagal membuka browser: {e}")


def _cmd_ss(ctx: CommandContext) -> CommandOutput:
    photo_path = "/tmp/telegram_ss.png"
    try:
        subprocess.run(["grim", photo_path], check=True)
        return [
            Text("Mengambil screenshot..."),
            Image(path=photo_path, caption="Screenshot layar laptop saat ini", cleanup=True),
        ]
    except Exception as e:
        return Text(f"Gagal mengambil screenshot (pastikan `grim` terinstal): {e}")


def _cmd_cam(ctx: CommandContext) -> CommandOutput:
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
            return [
                Text("Mengambil foto webcam..."),
                Image(path=photo_path, caption="Foto dari webcam laptop", cleanup=True),
            ]
        return Text("Gagal mengambil foto (file output tidak ditemukan).")
    except Exception as e:
        return Text(
            f"Gagal mengambil foto dari webcam (pastikan webcam terhubung dan ffmpeg terinstal): {e}"
        )


def _cmd_vid(ctx: CommandContext) -> CommandOutput:
    duration = 5
    if ctx.args:
        try:
            duration = int(ctx.args)
            if duration < 1 or duration > 15:
                duration = 5
        except Exception:
            pass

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
            return [
                Text(f"📹 Merekam video webcam selama {duration} detik..."),
                Video(path=video_path, caption=f"Video webcam ({duration} detik)", cleanup=True),
            ]
        return Text("Gagal merekam video (file output tidak ditemukan).")
    except Exception as e:
        return Text(f"Gagal merekam video: {e}")


def _cmd_record(ctx: CommandContext) -> CommandOutput:
    duration = 5
    if ctx.args:
        try:
            duration = int(ctx.args)
            if duration < 1 or duration > 30:
                duration = 5
        except Exception:
            pass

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
            return [
                Text(f"🎙️ Merekam suara selama {duration} detik..."),
                Audio(path=voice_path, caption=f"Rekaman suara ({duration} detik)", cleanup=True),
            ]
        return Text("Gagal merekam suara (file output tidak ditemukan).")
    except Exception as e:
        return Text(f"Gagal merekam suara: {e}")


def _cmd_say(ctx: CommandContext) -> CommandOutput:
    if not ctx.args:
        return Text("Gunakan format: `/say <teks>` atau `/say [loop_count] <teks>`")

    parts_say = ctx.args.split()
    if not parts_say:
        return None

    lang = "id"
    loop_count = 1
    if parts_say[0].isdigit():
        loop_count = int(parts_say[0])
        text_to_say = " ".join(parts_say[1:])
        if not text_to_say:
            text_to_say = parts_say[0]
            loop_count = 1
    else:
        text_to_say = ctx.args.strip()

    if not text_to_say:
        return Text("Silakan masukkan teks yang ingin dibacakan.")

    if loop_count > 20:
        loop_count = 20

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
        return Text(f'🗣️ Membacakan teks sebanyak {loop_count} kali: "{text_to_say}"...')
    except Exception as e:
        return Text(f"Gagal membacakan teks: {e}")


def _cmd_status(ctx: CommandContext) -> CommandOutput:
    status_text = get_system_status()
    return Buttons(
        text=status_text if status_text else "Gagal mengambil info status sistem.",
        rows=get_status_buttons(),
    )


def _cmd_menu(ctx: CommandContext) -> CommandOutput:
    return Buttons(text="🤖 *MY LAPTOP* (Menu Kontrol)", rows=get_menu_buttons())


def _cmd_none(ctx: CommandContext) -> CommandOutput:
    return None


def _cmd_health(ctx: CommandContext) -> CommandOutput:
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
        return Text(health_info)
    except Exception as e:
        return Text(f"❌ Gagal mengambil info kesehatan: {e}")


def _cmd_ps(ctx: CommandContext) -> CommandOutput:
    try:
        out = subprocess.check_output(
            "ps -eo pid,%cpu,%mem,comm --sort=-%cpu | head -n 11", shell=True, text=True
        )
        return Text(f"⚙️ *Proses Teratas (Sort CPU):*\n```\n{out}\n```")
    except Exception as e:
        return Text(f"❌ Gagal mendapatkan daftar proses: {e}")


def _cmd_logs(ctx: CommandContext) -> CommandOutput:
    try:
        out = subprocess.check_output(
            "journalctl --user -u telegram-remote-bot.service -n 20 --no-pager",
            shell=True,
            text=True,
        )
        return Text(f"📜 *Log Bot 20 Baris Terakhir:*\n```\n{out}\n```")
    except Exception as e:
        return Text(f"❌ Gagal mengambil log: {e}")


def _cmd_mouse(ctx: CommandContext) -> CommandOutput:
    if not ctx.args:
        try:
            pos = subprocess.check_output(["hyprctl", "cursorpos"], text=True).strip()
            return Text(
                f"🖱 *Posisi Kursor:* `{pos}`\n\n*Penggunaan:*\n"
                "- `/mouse move <x> <y>` - Pindahkan kursor\n"
                "- `/mouse click` - Klik kiri (via xdotool)"
            )
        except Exception as e:
            return Text(f"🖱 Gagal mendapatkan posisi kursor: {e}")

    parts_mouse = ctx.args.split()
    sub = parts_mouse[0].lower()
    if sub == "move" and len(parts_mouse) >= 3:
        try:
            x = int(parts_mouse[1])
            y = int(parts_mouse[2])
            subprocess.run(["hyprctl", "dispatch", "movecursor", f"{x} {y}"], check=True)
            return Text(f"🖱 Kursor dipindahkan ke `{x}, {y}`.")
        except Exception as e:
            return Text(f"❌ Gagal memindahkan kursor: {e}")
    if sub == "click":
        try:
            subprocess.run(["xdotool", "click", "1"], check=True)
            return Text("🖱 Melakukan klik kiri (via xdotool).")
        except Exception as e:
            return Text(
                f"❌ Gagal klik (xdotool tidak berjalan atau sedang di luar XWayland): {e}"
            )
    return None


def _cmd_keyboard(ctx: CommandContext) -> CommandOutput:
    if not ctx.args:
        return Text(
            "Gunakan format: `/keyboard <teks>` untuk mengetik teks, atau `/keyboard key <tombol>` untuk menekan tombol tertentu (misal: Return, space)."
        )
    parts_kb = ctx.args.split(maxsplit=1)
    if parts_kb[0].lower() == "key" and len(parts_kb) > 1:
        key = parts_kb[1]
        try:
            subprocess.run(["xdotool", "key", key], check=True)
            return Text(f"⌨️ Menekan tombol: `{key}`")
        except Exception as e:
            return Text(f"❌ Gagal menekan tombol: {e}")
    try:
        subprocess.run(["xdotool", "type", ctx.args], check=True)
        return Text(f"⌨️ Mengetik teks: `{ctx.args}`")
    except Exception as e:
        return Text(f"❌ Gagal mengetik teks (pastikan xdotool berjalan): {e}")


def _cmd_find(ctx: CommandContext) -> CommandOutput:
    if not ctx.args:
        return Text("Gunakan format: `/find <nama_file>`")
    try:
        cmd_find = f"find ~ -iname '*{ctx.args}*' 2>/dev/null | head -n 15"
        out = subprocess.check_output(cmd_find, shell=True, text=True)
        if out.strip():
            return Text(f"🔎 *Hasil pencarian:*\n```\n{out}\n```")
        return Text("❌ File tidak ditemukan.")
    except Exception as e:
        return Text(f"❌ Gagal mencari file: {e}")


def _cmd_upload(ctx: CommandContext) -> CommandOutput:
    return Text(
        "⬆️ *Cara Upload File/Foto ke Laptop:*\n\n"
        "Kirim saja file atau foto apa saja langsung ke chat bot ini.\n"
        "File tersebut akan otomatis disimpan ke direktori laptop Anda di:\n"
        "`~/Downloads/TelegramBot/`"
    )


def _cmd_screenrecord(ctx: CommandContext) -> CommandOutput:
    duration = 5
    if ctx.args:
        try:
            duration = int(ctx.args)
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
        return Text(
            "⚠️ *Perlu Menginstal wf-recorder*\n\n"
            "Fitur perekaman layar membutuhkan `wf-recorder`. Silakan jalankan perintah ini di terminal laptop Anda:\n"
            "`sudo pacman -S wf-recorder`"
        )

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
            return [
                Text(f"🖥 Merekam layar selama {duration} detik..."),
                Video(
                    path=video_path,
                    caption=f"Perekaman Layar ({duration} detik)",
                    cleanup=True,
                ),
            ]
        return Text("❌ Gagal merekam layar (file output kosong atau tidak ditemukan).")
    except Exception as e:
        return Text(f"❌ Gagal merekam layar: {e}")


def _cmd_network(ctx: CommandContext) -> CommandOutput:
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
        return Text(network_info)
    except Exception as e:
        return Text(f"❌ Gagal mengambil informasi jaringan: {e}")


def _cmd_setclip(ctx: CommandContext) -> CommandOutput:
    if not ctx.args:
        return Text("Gunakan format: `/setclip <teks>` atau `/copy <teks>`")
    try:
        process = subprocess.Popen(["wl-copy"], stdin=subprocess.PIPE, text=True)
        process.communicate(input=ctx.args)
        if process.returncode == 0:
            return Text(f"📋 Teks berhasil disalin ke clipboard laptop:\n`{ctx.args}`")
        return Text(f"❌ Gagal menyalin ke clipboard (exit code: {process.returncode})")
    except Exception as e:
        return Text(f"❌ Gagal menyalin ke clipboard: {e}")


def _cmd_getclip(ctx: CommandContext) -> CommandOutput:
    try:
        out = subprocess.check_output(["wl-paste"], text=True)
        if out.strip():
            return Text(f"📋 *Clipboard laptop saat ini:*\n```\n{out}\n```")
        return Text("📋 Clipboard laptop kosong atau tidak berisi teks.")
    except subprocess.CalledProcessError:
        return Text("📋 Clipboard laptop kosong.")
    except Exception as e:
        return Text(f"❌ Gagal membaca clipboard: {e}")


def _cmd_brightness(ctx: CommandContext) -> CommandOutput:
    if not ctx.args:
        return Buttons(
            text="💡 *Pilih Kecerahan Layar:*",
            rows=[
                [
                    Button(text="☀️ 10%", callback_data="/brightness 10"),
                    Button(text="☀️ 30%", callback_data="/brightness 30"),
                    Button(text="☀️ 50%", callback_data="/brightness 50"),
                    Button(text="☀️ 80%", callback_data="/brightness 80"),
                    Button(text="☀️ 100%", callback_data="/brightness 100"),
                ]
            ],
        )
    try:
        level = int(ctx.args)
        if level < 0 or level > 100:
            raise ValueError
        subprocess.run(["brightnessctl", "set", f"{level}%"], check=True)
        return Text(f"💡 Kecerahan layar diatur ke *{level}%*")
    except Exception as e:
        return Text(
            f"Gagal mengatur kecerahan: {e}. Pastikan format angka benar (0-100)."
        )


def _cmd_lock(ctx: CommandContext) -> CommandOutput:
    try:
        subprocess.Popen(["hyprlock"])
        return Text("Mengunci layar...")
    except Exception as e:
        return Text(f"Gagal mengunci layar: {e}")


def _cmd_unlock(ctx: CommandContext) -> CommandOutput:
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

    USER_STATES[ctx.chat_id] = {
        "state": "WAITING_PASSWORD",
        "time": time.time(),
        "prompt_msg_id": None,
    }
    return Text(msg)


def _cmd_volume(ctx: CommandContext) -> CommandOutput:
    if not ctx.args:
        return Buttons(
            text="🔊 *Pilih Volume Suara:*",
            rows=[
                [
                    Button(text="🔇 Mute", callback_data="/mute"),
                    Button(text="🔉 -10%", callback_data="/voldown"),
                    Button(text="🔊 +10%", callback_data="/volup"),
                    Button(text="🔊 Unmute", callback_data="/unmute"),
                ],
                [
                    Button(text="🔈 20%", callback_data="/volume 20"),
                    Button(text="🔉 50%", callback_data="/volume 50"),
                    Button(text="🔊 80%", callback_data="/volume 80"),
                    Button(text="🔊 100%", callback_data="/volume 100"),
                ],
            ],
        )
    try:
        vol = int(ctx.args)
        if vol < 0 or vol > 100:
            raise ValueError
        vol_scale = vol / 100.0
        subprocess.run(
            ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{vol_scale}"], check=True
        )
        subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"], check=False)
        return Text(f"🔊 Volume berhasil diatur ke *{vol}%*")
    except Exception:
        return Text("Gagal mengatur volume. Pastikan format angka benar (0-100).")


def _cmd_mute(ctx: CommandContext) -> CommandOutput:
    try:
        subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1"], check=True)
        return Text("🔇 Suara laptop berhasil di-mute.")
    except Exception as e:
        return Text(f"Gagal me-mute: {e}")


def _cmd_unmute(ctx: CommandContext) -> CommandOutput:
    try:
        subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"], check=True)
        return Text("🔊 Suara laptop berhasil di-unmute.")
    except Exception as e:
        return Text(f"Gagal meng-unmute: {e}")


def _cmd_volup(ctx: CommandContext) -> CommandOutput:
    try:
        subprocess.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "0.05+"], check=True)
        vol_out = subprocess.check_output(
            ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], text=True
        ).strip()
        return Text(f"🔊 Volume dinaikkan: *{vol_out}*")
    except Exception as e:
        return Text(f"Gagal menaikkan volume: {e}")


def _cmd_voldown(ctx: CommandContext) -> CommandOutput:
    try:
        subprocess.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "0.05-"], check=True)
        vol_out = subprocess.check_output(
            ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], text=True
        ).strip()
        return Text(f"🔉 Volume diturunkan: *{vol_out}*")
    except Exception as e:
        return Text(f"Gagal menurunkan volume: {e}")


def _make_media_handler(action: str):
    def _handler(ctx: CommandContext) -> CommandOutput:
        try:
            subprocess.run(["playerctl", action], check=True)
            return Text(f"🎵 Media: *{action.capitalize()}*")
        except Exception as e:
            return Text(f"Gagal mengontrol media: {e}")

    return _handler


def _cmd_beep(ctx: CommandContext) -> CommandOutput:
    sound_map = {
        "normal": "/usr/share/sounds/freedesktop/stereo/message-new-instant.oga",
        "alert": "/usr/share/sounds/freedesktop/stereo/suspend-error.oga",
        "camera": "/usr/share/sounds/freedesktop/stereo/camera-shutter.oga",
        "success": "/usr/share/sounds/freedesktop/stereo/complete.oga",
    }
    sound_type = ctx.args.lower().strip() if ctx.args else "normal"
    sound_file = sound_map.get(sound_type, sound_map["normal"])
    try:
        subprocess.Popen(["paplay", sound_file])
        return Text(f"🔊 Memutar suara beep ({sound_type})...")
    except Exception as e:
        return Text(f"Gagal memutar suara: {e}")


def _cmd_carihp(ctx: CommandContext) -> CommandOutput:
    topic = str(ctx.config.get("ntfy_topic", "")).strip()
    if not topic:
        return Text(
            "⚠️ Fitur `/carihp` belum dikonfigurasi. Tambahkan `ntfy_topic` di konfigurasi terlebih dahulu."
        )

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

    msg_text = (
        "📱 *PENCARI HP - Google Find My Device*\n\n"
        "Fitur resmi Google untuk membunyikan HP Anda dengan volume *100% MAKSIMAL* selama 5 menit:\n"
        "✅ *Tembus Mode Hening / Silent total*\n"
        "✅ *Tembus Mode Getar & Jangan Ganggu (DND)*\n"
        "✅ *100% Aman untuk M-Banking & E-Wallet*\n\n"
        "👉 Ketuk tombol *🔊 Putar Suara di HP (Google)* di bawah, lalu klik tombol **Putar Suara** (*Play Sound*) untuk membunyikan HP seketika!"
    )
    return Buttons(
        text=msg_text,
        rows=[
            [Button(text="🔊 Putar Suara di HP (Google)", url="https://www.google.com/android/find")],
            [Button(text="💻 Buka di Browser Laptop", callback_data="/openfindmydevice")],
        ],
    )


def _cmd_openfindmydevice(ctx: CommandContext) -> CommandOutput:
    try:
        subprocess.Popen(["xdg-open", "https://www.google.com/android/find"])
        return Text(
            "🌐 *Google Find My Device telah dibuka di browser laptop!*\n\n"
            "Silakan lihat layar laptop Anda, lalu klik tombol **Putar Suara** (*Play Sound*)."
        )
    except Exception as e:
        return Text(f"Gagal membuka browser laptop: {e}")


def _cmd_notify(ctx: CommandContext) -> CommandOutput:
    if not ctx.args:
        return Text("Gunakan format: `/notify [judul] | <pesan>` atau `/notify <pesan>`")

    title = "Remote Bot"
    message = ctx.args
    if "|" in ctx.args:
        parts_notify = ctx.args.split("|", 1)
        title = parts_notify[0].strip()
        message = parts_notify[1].strip()

    try:
        subprocess.run(["notify-send", title, message, "-i", "terminal"], check=True)
        return Text(
            f"💬 Notifikasi dikirim ke laptop:\n*Title:* {title}\n*Message:* {message}"
        )
    except Exception as e:
        return Text(f"Gagal mengirim notifikasi: {e}")


def _cmd_wallpaper(ctx: CommandContext) -> CommandOutput:
    if not ctx.args:
        return Text("Gunakan format: `/wallpaper <path_file_gambar>`")

    path = ctx.args.strip()
    if path.startswith("~"):
        path = os.path.expanduser(path)

    if not os.path.exists(path):
        return Text("❌ Gambar tidak ditemukan di path tersebut.")

    try:
        subprocess.run(["swww", "img", path], check=True)
        return Text("✅ Wallpaper berhasil diubah!")
    except Exception as e:
        return Text(f"Gagal mengganti wallpaper: {e}")


def _cmd_ip(ctx: CommandContext) -> CommandOutput:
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

    return Text(
        "🌐 *Informasi IP Laptop*\n\n"
        f"🏠 *IP Lokal:* `{local_ip}`\n"
        f"🌍 *IP Publik:* `{public_ip}`"
    )


def _cmd_loc(ctx: CommandContext) -> CommandOutput:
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
                return [
                    Text(loc_info),
                    Location(latitude=float(lat), longitude=float(lon)),
                ]
            return Text("❌ Gagal mendapatkan koordinat dari API Geolocation.")
        return Text("❌ Gagal menghubungi server Geolocation.")
    except Exception as e:
        return Text(f"❌ Terjadi kesalahan saat mendeteksi lokasi: {e}")


def _cmd_ls(ctx: CommandContext) -> CommandOutput:
    path = ctx.args.strip() if ctx.args else os.path.expanduser("~")
    if path.startswith("~"):
        path = os.path.expanduser(path)

    try:
        if not os.path.exists(path):
            return Text("❌ Folder tidak ditemukan.")
        if not os.path.isdir(path):
            return Text("❌ Path tersebut bukan sebuah direktori.")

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
            return Text("Folder kosong.")

        out_text = f"📂 *Daftar file di:* `{path}`\n\n" + "\n".join(content[:50])
        if len(content) > 50:
            out_text += f"\n... dan {len(content) - 50} item lainnya."
        return Text(out_text)
    except Exception as e:
        return Text(f"Error: {e}")


def _cmd_download(ctx: CommandContext) -> CommandOutput:
    if not ctx.args:
        return Text("Gunakan format: `/download <path_file>`")

    path = ctx.args.strip()
    if path.startswith("~"):
        path = os.path.expanduser(path)

    if not os.path.exists(path):
        return Text("❌ File tidak ditemukan.")
    if os.path.isdir(path):
        return Text("❌ Path tersebut adalah direktori, bukan file.")

    return [
        Text(f"Mengirim file: `{os.path.basename(path)}`..."),
        File(path=path),
    ]


def _cmd_suspend(ctx: CommandContext) -> CommandOutput:
    time.sleep(1)
    try:
        subprocess.run(["systemctl", "suspend"])
        return Text("💤 Laptop akan ditidurkan (suspend)...")
    except Exception as e:
        return Text(f"Gagal suspend: {e}")


def _cmd_reboot(ctx: CommandContext) -> CommandOutput:
    time.sleep(1)
    try:
        subprocess.run(["systemctl", "reboot"])
        return Text("🔄 Laptop akan di-reboot...")
    except Exception as e:
        return Text(f"Gagal reboot: {e}")


def _cmd_shutdown(ctx: CommandContext) -> CommandOutput:
    time.sleep(1)
    try:
        subprocess.run(["systemctl", "poweroff"])
        return Text("🔌 Laptop akan dimatikan (shutdown)...")
    except Exception as e:
        return Text(f"Gagal mematikan laptop: {e}")


def _cmd_cmd(ctx: CommandContext) -> CommandOutput:
    if not ctx.args:
        return Text("Gunakan format: `/cmd <perintah terminal>`")

    try:
        out = subprocess.check_output(
            ctx.args, shell=True, text=True, stderr=subprocess.STDOUT, timeout=15
        )
        if not out.strip():
            out = "(Perintah selesai dijalankan, tidak ada output)"
        if len(out) > 4000:
            out = out[:4000] + "\n... (output terlalu panjang, dipotong)"
        return Text(f"Output:\n```\n{out}\n```")
    except subprocess.TimeoutExpired:
        return Text("⚠️ Perintah melampaui batas waktu 15 detik.")
    except Exception as e:
        return Text(f"⚠️ Gagal mengeksekusi perintah:\n`{e}`")


def build_default_registry() -> CommandRegistry:
    """Create and populate the default CommandRegistry with all commands."""
    reg = CommandRegistry()

    # Navigation
    reg.register(Command("/start", _cmd_start, "R", "aman", description="Mulai bot"))
    reg.register(Command("/help", _cmd_help, "R", "aman", description="Daftar perintah"))
    reg.register(Command("/menu", _cmd_menu, "R", "aman", description="Menu kontrol"))
    reg.register(Command("/none", _cmd_none, "R", "aman", show_in_commands=False))

    # Info
    reg.register(Command("/status", _cmd_status, "R", "aman", ("system_status",), description="Status laptop"))
    reg.register(Command("/health", _cmd_health, "R", "aman", ("system_health",), description="Kesehatan sistem"))
    reg.register(Command("/ps", _cmd_ps, "R", "aman", ("processes",), aliases=("/processes",), description="Proses teratas"))
    reg.register(Command("/logs", _cmd_logs, "R", "aman", ("logs",), description="Log service bot"))
    reg.register(Command("/network", _cmd_network, "R", "aman", ("network",), description="Info jaringan"))
    reg.register(Command("/ip", _cmd_ip, "R", "aman", ("network_ip",), description="IP lokal dan publik"))

    # Power & Lock
    reg.register(Command("/lock", _cmd_lock, "C", "aman", ("lock",), description="Kunci layar"))
    reg.register(Command("/unlock", _cmd_unlock, "X", "lengkap", ("unlock",), description="Buka kunci layar"))
    reg.register(Command("/suspend", _cmd_suspend, "P", "aman", ("power",), description="Tidurkan laptop"))
    reg.register(Command("/reboot", _cmd_reboot, "P", "aman", ("power",), description="Restart laptop"))
    reg.register(Command("/shutdown", _cmd_shutdown, "P", "aman", ("power",), description="Matikan laptop"))

    # Audio & Media
    reg.register(Command("/volume", _cmd_volume, "C", "aman", ("audio_volume",), description="Atur volume"))
    reg.register(Command("/mute", _cmd_mute, "C", "aman", ("audio_mute",), description="Bisukan suara"))
    reg.register(Command("/unmute", _cmd_unmute, "C", "aman", ("audio_mute",), description="Aktifkan suara"))
    reg.register(Command("/volup", _cmd_volup, "C", "aman", ("audio_volume",), description="Naikkan volume"))
    reg.register(Command("/voldown", _cmd_voldown, "C", "aman", ("audio_volume",), description="Turunkan volume"))
    reg.register(Command("/play", _make_media_handler("play"), "C", "aman", ("media",), description="Putar media"))
    reg.register(Command("/pause", _make_media_handler("pause"), "C", "aman", ("media",), description="Jeda media"))
    reg.register(Command("/next", _make_media_handler("next"), "C", "aman", ("media",), description="Trek berikutnya"))
    reg.register(Command("/prev", _make_media_handler("previous"), "C", "aman", ("media",), description="Trek sebelumnya"))
    reg.register(Command("/beep", _cmd_beep, "C", "aman", ("audio_beep",), description="Putar suara beep"))

    # Screen & Notify
    reg.register(Command("/brightness", _cmd_brightness, "C", "aman", ("brightness",), description="Atur kecerahan"))
    reg.register(Command("/notify", _cmd_notify, "C", "aman", ("notify",), description="Kirim notifikasi desktop"))

    # Capture
    reg.register(Command("/ss", _cmd_ss, "S", "standar", ("screenshot",), aliases=("/screenshot",), description="Ambil screenshot"))
    reg.register(Command("/cam", _cmd_cam, "S", "standar", ("webcam_photo",), aliases=("/camera",), description="Foto webcam"))
    reg.register(Command("/vid", _cmd_vid, "S", "standar", ("webcam_video",), aliases=("/video", "/camvideo"), description="Video webcam"))
    reg.register(Command("/screenrecord", _cmd_screenrecord, "S", "standar", ("screenrecord",), aliases=("/scr",), description="Rekam layar"))
    reg.register(Command("/record", _cmd_record, "S", "standar", ("mic_record",), description="Rekam mikrofon"))

    # Files & Clipboard
    reg.register(Command("/ls", _cmd_ls, "S", "standar", ("files_read",), description="Daftar file folder"))
    reg.register(Command("/find", _cmd_find, "S", "standar", ("files_read",), description="Cari file"))
    reg.register(Command("/download", _cmd_download, "S", "standar", ("files_read",), description="Unduh file"))
    reg.register(Command("/getclip", _cmd_getclip, "S", "standar", ("clipboard_read",), aliases=("/paste",), description="Baca clipboard"))
    reg.register(Command("/upload", _cmd_upload, "X", "lengkap", ("files_write",), description="Info upload file"))
    reg.register(Command("/setclip", _cmd_setclip, "X", "lengkap", ("clipboard_write",), aliases=("/copy",), description="Salin ke clipboard"))

    # Browser & Appearance
    reg.register(Command("/youtube", _cmd_youtube, "C", "standar", ("browser",), description="Cari di YouTube"))
    reg.register(Command("/wallpaper", _cmd_wallpaper, "C", "standar", ("wallpaper",), description="Ubah wallpaper"))

    # External (opt-in)
    reg.register(Command("/say", _cmd_say, "S", "standar", ("tts",), description="Bacakan teks (TTS)"))
    reg.register(Command("/loc", _cmd_loc, "S", "standar", ("geoip",), aliases=("/location",), description="Lokasi laptop"))
    reg.register(Command("/carihp", _cmd_carihp, "S", "standar", ("ntfy",), aliases=("/ringphone", "/bunyikanhp"), description="Cari HP"))
    reg.register(Command("/openfindmydevice", _cmd_openfindmydevice, "C", "standar", ("browser",), show_in_commands=False))

    # Input & Shell
    reg.register(Command("/mouse", _cmd_mouse, "X", "lengkap", ("mouse",), description="Kontrol mouse"))
    reg.register(Command("/keyboard", _cmd_keyboard, "X", "lengkap", ("keyboard",), aliases=("/type",), description="Kontrol keyboard"))
    reg.register(Command("/cmd", _cmd_cmd, "X", "lengkap", ("shell",), description="Jalankan perintah shell"))

    return reg


def dispatch_command(
    registry: CommandRegistry,
    config: dict[str, Any],
    chat_id: int | str,
    text: str,
) -> CommandOutput:
    """Resolve text/alias to a registered Command and return its Result."""
    clean_text = text.strip()
    mapped_text = TEXT_MAP.get(clean_text.lower(), clean_text)

    parts = mapped_text.split(maxsplit=1)
    if not parts:
        return None

    cmd_name = parts[0].lower()
    args = parts[1] if len(parts) > 1 else ""

    command = registry.resolve(cmd_name)
    if command is None:
        return Text("❓ Perintah tidak dikenal. Ketik `/help` untuk bantuan.")

    ctx = CommandContext(
        chat_id=chat_id,
        command=cmd_name,
        args=args,
        config=config,
        registry=registry,
    )
    return command.handler(ctx)
