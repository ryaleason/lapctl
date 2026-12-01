"""Core command handlers with security controls (Fase 4)."""

from __future__ import annotations

import os
import socket
import tempfile
import time
import urllib.parse
from typing import Any, Literal

import requests

from lapctl.core.confirm import ConfirmationManager
from lapctl.core.keyboards import (
    get_menu_content,
    get_start_buttons,
    get_status_buttons,
)
from lapctl.core.paths import (
    PathAccessError,
    resolve_allowed_roots,
    validate_path,
)
from lapctl.core.ratelimit import RateLimiter
from lapctl.drivers.base import BaseDriver, NotSupported
from lapctl.registry import Command, CommandContext, CommandRegistry
from lapctl.results import (
    Audio,
    Button,
    Buttons,
    CommandOutput,
    File,
    Image,
    Location,
    Text,
    Video,
)

TEXT_MAP: dict[str, str] = {
    "🤖 menu": "/menu",
    "📊 status": "/status",
    "📸 screenshot": "/ss",
    "📷 camera": "/cam",
    "📹 video cam": "/vid",
    "🎙️ rekam 5s": "/record 5",
    "🔒 lock screen": "/lock",
    "🌐 info ip": "/ip",
    "📋 get clipboard": "/getclip",
    "❓ help": "/help",
    "🔊 vol up": "/volup",
    "🔉 vol down": "/voldown",
    "📍 lokasi": "/location",
    "📱 cari hp": "/carihp",
    "🔔 bunyikan hp": "/carihp",
}


def _make_temp_path(suffix: str) -> str:
    fd, path = tempfile.mkstemp(prefix="lapctl_", suffix=suffix)
    os.close(fd)
    return path


def _get_ntfy_topic(config: dict[str, Any]) -> str:
    external = config.get("external")
    if isinstance(external, dict) and external.get("ntfy_topic") is not None:
        return str(external.get("ntfy_topic", "")).strip()
    return str(config.get("ntfy_topic", "")).strip()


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
        "🔊 `/volume <0-100>` - Mengatur volume suara laptop\n"
        "🔇 `/mute` | `/unmute` - Mematikan/mengaktifkan suara laptop\n"
        "🎵 `/play` | `/pause` | `/next` | `/prev` - Kontrol musik/video\n"
        "🔔 `/beep <normal|alert|camera|success>` - Memutar suara beep di laptop\n"
        "📱 `/carihp` atau `/ringphone` - Membunyikan HP (deras & tembus silent via ntfy)\n"
        "💬 `/notify [judul] | <pesan>` - Mengirim popup notifikasi ke laptop\n"
        "🖼️ `/wallpaper <path>` - Mengubah wallpaper laptop\n"
        "🌐 `/ip` - Melihat IP lokal dan publik laptop\n"
        "📍 `/loc` atau `/location` - Mengirim koordinat peta lokasi laptop Anda\n"
        "📂 `/ls <path>` - List file/folder di folder yang diizinkan\n"
        "📄 `/download <path>` - Mengunduh file dari laptop ke Telegram\n"
        "📥 *Upload file/foto* langsung ke chat ini untuk disimpan ke laptop (`~/Downloads/TelegramBot/`)\n"
        "🖼️ *Upload foto dengan caption* `/wallpaper` untuk mengubah wallpaper\n"
        "⚡ `/suspend` | `/reboot` | `/shutdown` - Kontrol daya laptop (dengan konfirmasi)\n"
        "🐚 `/cmd <perintah>` - Menjalankan perintah (khusus profil lengkap)"
    )
    return Buttons(text=help_text, rows=get_start_buttons())


def _cmd_youtube(ctx: CommandContext) -> CommandOutput:
    if not ctx.args:
        return Text("Gunakan format: `/youtube <judul lagu/pencarian>`")
    query = urllib.parse.quote(ctx.args)
    youtube_url = f"https://www.youtube.com/results?search_query={query}"
    try:
        ctx.driver.open_url(youtube_url)
        return Text(f"Membuka YouTube untuk pencarian: *{ctx.args}*...")
    except NotSupported:
        raise
    except Exception as e:
        return Text(f"Gagal membuka browser: {e}")


def _cmd_ss(ctx: CommandContext) -> CommandOutput:
    photo_path = _make_temp_path(".png")
    try:
        ctx.driver.screenshot(photo_path)
        return [
            Text("Mengambil screenshot..."),
            Image(path=photo_path, caption="Screenshot layar laptop saat ini", cleanup=True),
        ]
    except NotSupported:
        if os.path.exists(photo_path):
            os.remove(photo_path)
        raise
    except Exception as e:
        if os.path.exists(photo_path):
            os.remove(photo_path)
        return Text(f"Gagal mengambil screenshot (pastikan `grim` terinstal): {e}")


def _cmd_cam(ctx: CommandContext) -> CommandOutput:
    photo_path = _make_temp_path(".jpg")
    try:
        ctx.driver.webcam_photo(photo_path)
        if os.path.exists(photo_path) and os.path.getsize(photo_path) > 0:
            return [
                Text("Mengambil foto webcam..."),
                Image(path=photo_path, caption="Foto dari webcam laptop", cleanup=True),
            ]
        if os.path.exists(photo_path):
            os.remove(photo_path)
        return Text("Gagal mengambil foto (file output tidak ditemukan).")
    except NotSupported:
        if os.path.exists(photo_path):
            os.remove(photo_path)
        raise
    except Exception as e:
        if os.path.exists(photo_path):
            os.remove(photo_path)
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

    video_path = _make_temp_path(".mp4")
    try:
        ctx.driver.webcam_video(video_path, duration)
        if os.path.exists(video_path) and os.path.getsize(video_path) > 0:
            return [
                Text(f"📹 Merekam video webcam selama {duration} detik..."),
                Video(path=video_path, caption=f"Video webcam ({duration} detik)", cleanup=True),
            ]
        if os.path.exists(video_path):
            os.remove(video_path)
        return Text("Gagal merekam video (file output tidak ditemukan).")
    except NotSupported:
        if os.path.exists(video_path):
            os.remove(video_path)
        raise
    except Exception as e:
        if os.path.exists(video_path):
            os.remove(video_path)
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

    voice_path = _make_temp_path(".ogg")
    try:
        ctx.driver.record_audio(voice_path, duration)
        if os.path.exists(voice_path) and os.path.getsize(voice_path) > 0:
            return [
                Text(f"🎙️ Merekam suara selama {duration} detik..."),
                Audio(path=voice_path, caption=f"Rekaman suara ({duration} detik)", cleanup=True),
            ]
        if os.path.exists(voice_path):
            os.remove(voice_path)
        return Text("Gagal merekam suara (file output tidak ditemukan).")
    except NotSupported:
        if os.path.exists(voice_path):
            os.remove(voice_path)
        raise
    except Exception as e:
        if os.path.exists(voice_path):
            os.remove(voice_path)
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
        ctx.driver.play_audio_url(tts_url, loop_count=loop_count)
        return Text(f'🗣️ Membacakan teks sebanyak {loop_count} kali: "{text_to_say}"...')
    except NotSupported:
        raise
    except Exception as e:
        return Text(f"Gagal membacakan teks: {e}")


def _cmd_status(ctx: CommandContext) -> CommandOutput:
    status_text = ctx.driver.get_system_status()
    return Buttons(
        text=status_text if status_text else "Gagal mengambil info status sistem.",
        rows=get_status_buttons(),
    )


def _cmd_menu(ctx: CommandContext) -> CommandOutput:
    header, rows = get_menu_content(
        registry=ctx.registry,
        config=ctx.config,
        section=ctx.args,
    )
    return Buttons(text=header, rows=rows)


def _cmd_none(ctx: CommandContext) -> CommandOutput:
    return None


def _cmd_health(ctx: CommandContext) -> CommandOutput:
    try:
        uptime_str, temp, disk_used_pct, disk_free_gb, disk_total_gb = (
            ctx.driver.get_system_health()
        )
        health_info = (
            f"🩺 *Kesehatan Sistem:*\n\n"
            f"⏱️ *Uptime:* {uptime_str}\n"
            f"🌡️ *Suhu CPU:* {temp}\n"
            f"💾 *Penyimpanan (/):* {disk_used_pct}% terpakai ({disk_free_gb} GB bebas dari {disk_total_gb} GB)"
        )
        return Text(health_info)
    except NotSupported:
        raise
    except Exception as e:
        return Text(f"❌ Gagal mengambil info kesehatan: {e}")


def _cmd_ps(ctx: CommandContext) -> CommandOutput:
    try:
        out = ctx.driver.list_processes()
        return Text(f"⚙️ *Proses Teratas (Sort CPU):*\n```\n{out}\n```")
    except NotSupported:
        raise
    except Exception as e:
        return Text(f"❌ Gagal mendapatkan daftar proses: {e}")


def _cmd_logs(ctx: CommandContext) -> CommandOutput:
    try:
        out = ctx.driver.get_logs()
        return Text(f"📜 *Log Bot 20 Baris Terakhir:*\n```\n{out}\n```")
    except NotSupported:
        raise
    except Exception as e:
        return Text(f"❌ Gagal mengambil log: {e}")


def _cmd_mouse(ctx: CommandContext) -> CommandOutput:
    if not ctx.args:
        try:
            pos = ctx.driver.get_cursor_pos()
            return Text(
                f"🖱 *Posisi Kursor:* `{pos}`\n\n*Penggunaan:*\n"
                "- `/mouse move <x> <y>` - Pindahkan kursor\n"
                "- `/mouse click` - Klik kiri (via xdotool)"
            )
        except NotSupported:
            raise
        except Exception as e:
            return Text(f"🖱 Gagal mendapatkan posisi kursor: {e}")

    parts_mouse = ctx.args.split()
    sub = parts_mouse[0].lower()
    if sub == "move" and len(parts_mouse) >= 3:
        try:
            x = int(parts_mouse[1])
            y = int(parts_mouse[2])
            ctx.driver.move_cursor(x, y)
            return Text(f"🖱 Kursor dipindahkan ke `{x}, {y}`.")
        except NotSupported:
            raise
        except Exception as e:
            return Text(f"❌ Gagal memindahkan kursor: {e}")
    if sub == "click":
        try:
            ctx.driver.mouse_click()
            return Text("🖱 Melakukan klik kiri (via xdotool).")
        except NotSupported:
            raise
        except Exception as e:
            return Text(f"❌ Gagal klik (xdotool tidak berjalan atau sedang di luar XWayland): {e}")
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
            ctx.driver.keyboard_key(key)
            return Text(f"⌨️ Menekan tombol: `{key}`")
        except NotSupported:
            raise
        except Exception as e:
            return Text(f"❌ Gagal menekan tombol: {e}")
    try:
        ctx.driver.keyboard_type(ctx.args)
        return Text(f"⌨️ Mengetik teks: `{ctx.args}`")
    except NotSupported:
        raise
    except Exception as e:
        return Text(f"❌ Gagal mengetik teks (pastikan xdotool berjalan): {e}")


def _cmd_find(ctx: CommandContext) -> CommandOutput:
    if not ctx.args:
        return Text("Gunakan format: `/find <nama_file>`")
    roots = resolve_allowed_roots(ctx.config)
    try:
        out = ctx.driver.find_files(ctx.args.strip(), roots)
        if out.strip():
            return Text(f"🔎 *Hasil pencarian:*\n```\n{out}\n```")
        return Text("❌ File tidak ditemukan.")
    except NotSupported:
        raise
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

    video_path = _make_temp_path(".mp4")
    try:
        ctx.driver.screenrecord(video_path, duration)
        if os.path.exists(video_path) and os.path.getsize(video_path) > 0:
            return [
                Text(f"🖥 Merekam layar selama {duration} detik..."),
                Video(
                    path=video_path,
                    caption=f"Perekaman Layar ({duration} detik)",
                    cleanup=True,
                ),
            ]
        if os.path.exists(video_path):
            os.remove(video_path)
        return Text("❌ Gagal merekam layar (file output kosong atau tidak ditemukan).")
    except NotSupported as exc:
        if os.path.exists(video_path):
            os.remove(video_path)
        return Text(exc.reason)
    except Exception as e:
        if os.path.exists(video_path):
            os.remove(video_path)
        return Text(f"❌ Gagal merekam layar: {e}")


def _cmd_network(ctx: CommandContext) -> CommandOutput:
    try:
        ping_out, interfaces = ctx.driver.get_network_info()
        network_info = (
            f"📡 *Informasi Jaringan:*\n\n"
            f"⚡ *Ping Latency:* {ping_out}\n\n"
            f"🔗 *Antarmuka Aktif:* \n```\n{interfaces}\n```"
        )
        return Text(network_info)
    except NotSupported:
        raise
    except Exception as e:
        return Text(f"❌ Gagal mengambil informasi jaringan: {e}")


def _cmd_setclip(ctx: CommandContext) -> CommandOutput:
    if not ctx.args:
        return Text("Gunakan format: `/setclip <teks>` atau `/copy <teks>`")
    try:
        rc = ctx.driver.set_clipboard(ctx.args)
        if rc == 0:
            return Text(f"📋 Teks berhasil disalin ke clipboard laptop:\n`{ctx.args}`")
        return Text(f"❌ Gagal menyalin ke clipboard (exit code: {rc})")
    except NotSupported:
        raise
    except Exception as e:
        return Text(f"❌ Gagal menyalin ke clipboard: {e}")


def _cmd_getclip(ctx: CommandContext) -> CommandOutput:
    try:
        out = ctx.driver.get_clipboard()
        if out == "":
            return Text("📋 Clipboard laptop kosong.")
        if out.strip():
            return Text(f"📋 *Clipboard laptop saat ini:*\n```\n{out}\n```")
        return Text("📋 Clipboard laptop kosong atau tidak berisi teks.")
    except NotSupported:
        raise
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
        ctx.driver.set_brightness(level)
        return Text(f"💡 Kecerahan layar diatur ke *{level}%*")
    except NotSupported:
        raise
    except Exception as e:
        return Text(f"Gagal mengatur kecerahan: {e}. Pastikan format angka benar (0-100).")


def _cmd_lock(ctx: CommandContext) -> CommandOutput:
    try:
        ctx.driver.lock_screen()
        return Text("Mengunci layar...")
    except NotSupported:
        raise
    except Exception as e:
        return Text(f"Gagal mengunci layar: {e}")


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
        ctx.driver.set_volume(vol)
        return Text(f"🔊 Volume berhasil diatur ke *{vol}%*")
    except NotSupported:
        raise
    except Exception:
        return Text("Gagal mengatur volume. Pastikan format angka benar (0-100).")


def _cmd_mute(ctx: CommandContext) -> CommandOutput:
    try:
        ctx.driver.set_mute(True)
        return Text("🔇 Suara laptop berhasil di-mute.")
    except NotSupported:
        raise
    except Exception as e:
        return Text(f"Gagal me-mute: {e}")


def _cmd_unmute(ctx: CommandContext) -> CommandOutput:
    try:
        ctx.driver.set_mute(False)
        return Text("🔊 Suara laptop berhasil di-unmute.")
    except NotSupported:
        raise
    except Exception as e:
        return Text(f"Gagal meng-unmute: {e}")


def _cmd_volup(ctx: CommandContext) -> CommandOutput:
    try:
        vol_out = ctx.driver.step_volume("0.05+")
        return Text(f"🔊 Volume dinaikkan: *{vol_out}*")
    except NotSupported:
        raise
    except Exception as e:
        return Text(f"Gagal menaikkan volume: {e}")


def _cmd_voldown(ctx: CommandContext) -> CommandOutput:
    try:
        vol_out = ctx.driver.step_volume("0.05-")
        return Text(f"🔉 Volume diturunkan: *{vol_out}*")
    except NotSupported:
        raise
    except Exception as e:
        return Text(f"Gagal menurunkan volume: {e}")


def _make_media_handler(action: str):
    def _handler(ctx: CommandContext) -> CommandOutput:
        try:
            ctx.driver.media_control(action)  # type: ignore[arg-type]
            return Text(f"🎵 Media: *{action.capitalize()}*")
        except NotSupported:
            raise
        except Exception as e:
            return Text(f"Gagal mengontrol media: {e}")

    return _handler


def _cmd_beep(ctx: CommandContext) -> CommandOutput:
    sound_type = ctx.args.lower().strip() if ctx.args else "normal"
    try:
        ctx.driver.play_beep(sound_type)
        return Text(f"🔊 Memutar suara beep ({sound_type})...")
    except NotSupported:
        raise
    except Exception as e:
        return Text(f"Gagal memutar suara: {e}")


def _cmd_carihp(ctx: CommandContext) -> CommandOutput:
    topic = _get_ntfy_topic(ctx.config)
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
            [
                Button(
                    text="🔊 Putar Suara di HP (Google)", url="https://www.google.com/android/find"
                )
            ],
            [Button(text="💻 Buka di Browser Laptop", callback_data="/openfindmydevice")],
        ],
    )


def _cmd_openfindmydevice(ctx: CommandContext) -> CommandOutput:
    try:
        ctx.driver.open_url("https://www.google.com/android/find")
        return Text(
            "🌐 *Google Find My Device telah dibuka di browser laptop!*\n\n"
            "Silakan lihat layar laptop Anda, lalu klik tombol **Putar Suara** (*Play Sound*)."
        )
    except NotSupported:
        raise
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
        ctx.driver.notify(title, message)
        return Text(f"💬 Notifikasi dikirim ke laptop:\n*Title:* {title}\n*Message:* {message}")
    except NotSupported:
        raise
    except Exception as e:
        return Text(f"Gagal mengirim notifikasi: {e}")


def _cmd_wallpaper(ctx: CommandContext) -> CommandOutput:
    if not ctx.args:
        return Text("Gunakan format: `/wallpaper <path_file_gambar>`")

    roots = resolve_allowed_roots(ctx.config)
    try:
        safe_path = validate_path(ctx.args, roots)
    except PathAccessError as exc:
        return Text(f"❌ {exc}")

    if not safe_path.exists():
        return Text("❌ Gambar tidak ditemukan di path tersebut.")

    try:
        ctx.driver.set_wallpaper(str(safe_path))
        return Text("✅ Wallpaper berhasil diubah!")
    except NotSupported:
        raise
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
        f"🌐 *Informasi IP Laptop*\n\n🏠 *IP Lokal:* `{local_ip}`\n🌍 *IP Publik:* `{public_ip}`"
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
    roots = resolve_allowed_roots(ctx.config)
    if not ctx.args:
        lines = [f"📁 `{r}`" for r in roots if r.exists()]
        if not lines:
            return Text("❌ Tidak ada folder yang diizinkan yang tersedia.")
        return Text("📂 *Folder yang diizinkan:*\n\n" + "\n".join(lines))

    try:
        target = validate_path(ctx.args, roots)
    except PathAccessError as exc:
        return Text(f"❌ {exc}")

    try:
        if not target.exists():
            return Text("❌ Folder tidak ditemukan.")
        if not target.is_dir():
            return Text("❌ Path tersebut bukan sebuah direktori.")

        items = os.listdir(target)
        folders = []
        files = []
        for item in sorted(items):
            full_path = target / item
            if full_path.is_dir():
                folders.append(f"📁 {item}/")
            else:
                try:
                    size = full_path.stat().st_size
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

        out_text = f"📂 *Daftar file di:* `{target}`\n\n" + "\n".join(content[:50])
        if len(content) > 50:
            out_text += f"\n... dan {len(content) - 50} item lainnya."
        return Text(out_text)
    except Exception as e:
        return Text(f"Error: {e}")


def _cmd_download(ctx: CommandContext) -> CommandOutput:
    if not ctx.args:
        return Text("Gunakan format: `/download <path_file>`")

    roots = resolve_allowed_roots(ctx.config)
    try:
        target = validate_path(ctx.args, roots)
    except PathAccessError as exc:
        return Text(f"❌ {exc}")

    if not target.exists():
        return Text("❌ File tidak ditemukan.")
    if target.is_dir():
        return Text("❌ Path tersebut adalah direktori, bukan file.")

    return [
        Text(f"Mengirim file: `{target.name}`..."),
        File(path=str(target)),
    ]


def _make_power_prompt_handler(action: Literal["suspend", "reboot", "shutdown"], label: str):
    def _handler(ctx: CommandContext) -> CommandOutput:
        if ctx.confirmations is None:
            return Text("⚠️ Sistem konfirmasi belum tersedia.")
        token = ctx.confirmations.create(ctx.owner_id, action)
        return Buttons(
            text=f"⚠️ *Konfirmasi {label}*\n\nYakin ingin menjalankan `{action}`? (berlaku 30 detik)",
            rows=[
                [
                    Button(text=f"✅ Ya, {label}", callback_data=f"/confirm {action} {token}"),
                    Button(text="❌ Batal", callback_data=f"/cancel {token}"),
                ]
            ],
        )

    return _handler


def _cmd_confirm(ctx: CommandContext) -> CommandOutput:
    if ctx.confirmations is None:
        return Text("⚠️ Sistem konfirmasi belum tersedia.")
    parts = ctx.args.split()
    if len(parts) != 2:
        return Text("❌ Format konfirmasi tidak valid.")
    action, token = parts[0].lower(), parts[1]
    if action not in {"suspend", "reboot", "shutdown"}:
        return Text("❌ Aksi power tidak valid.")

    ok, reason = ctx.confirmations.consume(token, ctx.owner_id, action)
    if not ok:
        if reason == "expired":
            return Text("⌛ Token konfirmasi sudah kedaluwarsa. Silakan ulangi perintah.")
        return Text("❌ Token konfirmasi tidak valid atau sudah digunakan.")

    time.sleep(1)
    try:
        ctx.driver.power_action(action)  # type: ignore[arg-type]
        return Text(f"✅ Menjalankan *{action}*...")
    except NotSupported:
        raise
    except Exception as e:
        return Text(f"Gagal menjalankan {action}: {e}")


def _cmd_cancel(ctx: CommandContext) -> CommandOutput:
    if ctx.confirmations is None or not ctx.args.strip():
        return Text("❌ Dibatalkan.")
    ctx.confirmations.cancel(ctx.args.strip(), ctx.owner_id)
    return Text("❌ Perintah power dibatalkan.")


def _cmd_cmd(ctx: CommandContext) -> CommandOutput:
    if not ctx.args:
        return Text("Gunakan format: `/cmd <perintah>`")

    try:
        out = ctx.driver.run_command(ctx.args, timeout=15)
        if not out.strip():
            out = "(Perintah selesai dijalankan, tidak ada output)"
        if len(out) > 4000:
            out = out[:4000] + "\n... (output terlalu panjang, dipotong)"
        return Text(f"Output:\n```\n{out}\n```")
    except TimeoutError:
        return Text("⚠️ Perintah melampaui batas waktu 15 detik.")
    except ValueError as e:
        return Text(f"⚠️ Format perintah tidak valid: {e}")
    except NotSupported:
        raise
    except Exception as e:
        return Text(f"⚠️ Gagal mengeksekusi perintah:\n`{e}`")


def build_default_registry() -> CommandRegistry:
    """Create and populate the default CommandRegistry with all commands."""
    reg = CommandRegistry()

    reg.register(Command("/start", _cmd_start, "R", "aman", description="Mulai bot"))
    reg.register(Command("/help", _cmd_help, "R", "aman", description="Daftar perintah"))
    reg.register(Command("/menu", _cmd_menu, "R", "aman", description="Menu kontrol"))
    reg.register(Command("/none", _cmd_none, "R", "aman", show_in_commands=False))

    reg.register(
        Command(
            "/status", _cmd_status, "R", "aman", ("system_status",), description="Status laptop"
        )
    )
    reg.register(
        Command(
            "/health", _cmd_health, "R", "aman", ("system_health",), description="Kesehatan sistem"
        )
    )
    reg.register(
        Command(
            "/ps",
            _cmd_ps,
            "R",
            "aman",
            ("processes",),
            aliases=("/processes",),
            description="Proses teratas",
        )
    )
    reg.register(Command("/logs", _cmd_logs, "R", "aman", ("logs",), description="Log service bot"))
    reg.register(
        Command("/network", _cmd_network, "R", "aman", ("network",), description="Info jaringan")
    )
    reg.register(
        Command("/ip", _cmd_ip, "R", "aman", ("network_ip",), description="IP lokal dan publik")
    )

    reg.register(Command("/lock", _cmd_lock, "C", "aman", ("lock",), description="Kunci layar"))
    reg.register(
        Command(
            "/suspend",
            _make_power_prompt_handler("suspend", "Suspend"),
            "P",
            "aman",
            ("power",),
            description="Tidurkan laptop",
        )
    )
    reg.register(
        Command(
            "/reboot",
            _make_power_prompt_handler("reboot", "Reboot"),
            "P",
            "aman",
            ("power",),
            description="Restart laptop",
        )
    )
    reg.register(
        Command(
            "/shutdown",
            _make_power_prompt_handler("shutdown", "Shutdown"),
            "P",
            "aman",
            ("power",),
            description="Matikan laptop",
        )
    )
    reg.register(Command("/confirm", _cmd_confirm, "P", "aman", ("power",), show_in_commands=False))
    reg.register(Command("/cancel", _cmd_cancel, "P", "aman", show_in_commands=False))

    reg.register(
        Command("/volume", _cmd_volume, "C", "aman", ("audio_volume",), description="Atur volume")
    )
    reg.register(
        Command("/mute", _cmd_mute, "C", "aman", ("audio_mute",), description="Bisukan suara")
    )
    reg.register(
        Command("/unmute", _cmd_unmute, "C", "aman", ("audio_mute",), description="Aktifkan suara")
    )
    reg.register(
        Command("/volup", _cmd_volup, "C", "aman", ("audio_volume",), description="Naikkan volume")
    )
    reg.register(
        Command(
            "/voldown", _cmd_voldown, "C", "aman", ("audio_volume",), description="Turunkan volume"
        )
    )
    reg.register(
        Command(
            "/play", _make_media_handler("play"), "C", "aman", ("media",), description="Putar media"
        )
    )
    reg.register(
        Command(
            "/pause",
            _make_media_handler("pause"),
            "C",
            "aman",
            ("media",),
            description="Jeda media",
        )
    )
    reg.register(
        Command(
            "/next",
            _make_media_handler("next"),
            "C",
            "aman",
            ("media",),
            description="Trek berikutnya",
        )
    )
    reg.register(
        Command(
            "/prev",
            _make_media_handler("previous"),
            "C",
            "aman",
            ("media",),
            description="Trek sebelumnya",
        )
    )
    reg.register(
        Command("/beep", _cmd_beep, "C", "aman", ("audio_beep",), description="Putar suara beep")
    )

    reg.register(
        Command(
            "/brightness",
            _cmd_brightness,
            "C",
            "aman",
            ("brightness",),
            description="Atur kecerahan",
        )
    )
    reg.register(
        Command(
            "/notify", _cmd_notify, "C", "aman", ("notify",), description="Kirim notifikasi desktop"
        )
    )

    reg.register(
        Command(
            "/ss",
            _cmd_ss,
            "S",
            "standar",
            ("screenshot",),
            aliases=("/screenshot",),
            description="Ambil screenshot",
        )
    )
    reg.register(
        Command(
            "/cam",
            _cmd_cam,
            "S",
            "standar",
            ("webcam_photo",),
            aliases=("/camera",),
            description="Foto webcam",
        )
    )
    reg.register(
        Command(
            "/vid",
            _cmd_vid,
            "S",
            "standar",
            ("webcam_video",),
            aliases=("/video", "/camvideo"),
            description="Video webcam",
        )
    )
    reg.register(
        Command(
            "/screenrecord",
            _cmd_screenrecord,
            "S",
            "standar",
            ("screenrecord",),
            aliases=("/scr",),
            description="Rekam layar",
        )
    )
    reg.register(
        Command(
            "/record", _cmd_record, "S", "standar", ("mic_record",), description="Rekam mikrofon"
        )
    )

    reg.register(
        Command("/ls", _cmd_ls, "S", "standar", ("files_read",), description="Daftar file folder")
    )
    reg.register(
        Command("/find", _cmd_find, "S", "standar", ("files_read",), description="Cari file")
    )
    reg.register(
        Command(
            "/download", _cmd_download, "S", "standar", ("files_read",), description="Unduh file"
        )
    )
    reg.register(
        Command(
            "/getclip",
            _cmd_getclip,
            "S",
            "standar",
            ("clipboard_read",),
            aliases=("/paste",),
            description="Baca clipboard",
        )
    )
    reg.register(
        Command(
            "/upload", _cmd_upload, "X", "lengkap", ("files_write",), description="Info upload file"
        )
    )
    reg.register(
        Command(
            "/setclip",
            _cmd_setclip,
            "X",
            "lengkap",
            ("clipboard_write",),
            aliases=("/copy",),
            description="Salin ke clipboard",
        )
    )

    reg.register(
        Command(
            "/youtube", _cmd_youtube, "C", "standar", ("browser",), description="Cari di YouTube"
        )
    )
    reg.register(
        Command(
            "/wallpaper",
            _cmd_wallpaper,
            "C",
            "standar",
            ("wallpaper",),
            description="Ubah wallpaper",
        )
    )

    reg.register(
        Command("/say", _cmd_say, "S", "standar", ("tts",), description="Bacakan teks (TTS)")
    )
    reg.register(
        Command(
            "/loc",
            _cmd_loc,
            "S",
            "standar",
            ("geoip",),
            aliases=("/location",),
            description="Lokasi laptop",
        )
    )
    reg.register(
        Command(
            "/carihp",
            _cmd_carihp,
            "S",
            "standar",
            ("ntfy",),
            aliases=("/ringphone", "/bunyikanhp"),
            description="Cari HP",
        )
    )
    reg.register(
        Command(
            "/openfindmydevice",
            _cmd_openfindmydevice,
            "C",
            "standar",
            ("browser",),
            show_in_commands=False,
        )
    )

    reg.register(
        Command("/mouse", _cmd_mouse, "X", "lengkap", ("mouse",), description="Kontrol mouse")
    )
    reg.register(
        Command(
            "/keyboard",
            _cmd_keyboard,
            "X",
            "lengkap",
            ("keyboard",),
            aliases=("/type",),
            description="Kontrol keyboard",
        )
    )
    reg.register(
        Command("/cmd", _cmd_cmd, "X", "lengkap", ("shell",), description="Jalankan perintah")
    )

    return reg


def dispatch_command(
    registry: CommandRegistry,
    config: dict[str, Any],
    driver: BaseDriver,
    chat_id: int | str,
    text: str,
    owner_id: int = 0,
    confirmations: ConfirmationManager | None = None,
    rate_limiter: RateLimiter | None = None,
) -> CommandOutput:
    """Resolve text/alias, enforce rate limit & profile, and run handler."""
    if rate_limiter is not None and not rate_limiter.allow(owner_id):
        return Text("⏳ Terlalu banyak perintah dalam waktu singkat. Coba lagi sebentar.")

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

    if not registry.is_allowed(command, config):
        return Text("🔒 Perintah ini tidak aktif pada profil izin saat ini.")

    ctx = CommandContext(
        chat_id=chat_id,
        command=cmd_name,
        args=args,
        config=config,
        driver=driver,
        owner_id=owner_id,
        registry=registry,
        confirmations=confirmations,
    )
    try:
        return command.handler(ctx)
    except NotSupported as exc:
        return Text(f"⚠️ {exc.reason}")
