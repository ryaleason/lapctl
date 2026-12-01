#!/usr/bin/env python3
import os
import sys
import time
import json
import urllib.parse
import subprocess
import requests
import socket
import signal
import re
import glob
import threading


def auto_detect_gui_env():
    # 1. Try to import environment variables from systemctl --user show-environment
    try:
        out = subprocess.check_output(["systemctl", "--user", "show-environment"], text=True)
        for line in out.splitlines():
            if "=" in line:
                key, val = line.split("=", 1)
                if key in ["WAYLAND_DISPLAY", "DISPLAY", "HYPRLAND_INSTANCE_SIGNATURE", "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR", "XDG_CURRENT_DESKTOP"]:
                    os.environ[key] = val
    except Exception:
        pass

    # 2. Local fallback/self-healing logic
    uid = os.getuid()
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{uid}")
    if not os.path.exists(runtime_dir):
        return

    # Check if currently set WAYLAND_DISPLAY socket actually exists; if not, clear it for re-detection
    w_display = os.environ.get("WAYLAND_DISPLAY")
    if w_display and not os.path.exists(os.path.join(runtime_dir, w_display)):
        del os.environ["WAYLAND_DISPLAY"]

    # Check if currently set HYPRLAND_INSTANCE_SIGNATURE socket actually exists; if not, clear it
    h_signature = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    if h_signature and not os.path.exists(os.path.join(runtime_dir, "hypr", h_signature, ".socket.sock")):
        del os.environ["HYPRLAND_INSTANCE_SIGNATURE"]

    # Check if currently set DISPLAY X11 socket actually exists; if not, clear it
    display = os.environ.get("DISPLAY")
    if display:
        try:
            disp_num = display.replace(":", "")
            if not os.path.exists(f"/tmp/.X11-unix/X{disp_num}"):
                del os.environ["DISPLAY"]
        except Exception:
            pass

    # Detect WAYLAND_DISPLAY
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

    # Detect HYPRLAND_INSTANCE_SIGNATURE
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

    # Detect DISPLAY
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
CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

def load_config():
    if not os.path.exists(CONFIG_PATH):
        print(f"Error: {CONFIG_PATH} tidak ditemukan.")
        sys.exit(1)
    with open(CONFIG_PATH, "r") as f:
        return json.load(f)

config = load_config()
TOKEN = config.get("bot_token", "")
ALLOWED_USER_ID = config.get("allowed_user_id", 0)

if not TOKEN or TOKEN == "MASUKKAN_TOKEN_BOT_ANDA_DI_SINI":
    print("Silakan masukkan token bot Telegram Anda di config.json terlebih dahulu.")
    sys.exit(1)

if ALLOWED_USER_ID == 0:
    print("Peringatan: allowed_user_id masih bernilai 0. Kirim pesan apa saja ke bot Anda")
    print("untuk melihat Telegram User ID Anda di log terminal ini, lalu masukkan ke config.json.")

def set_bot_status_online():
    url_me = f"https://api.telegram.org/bot{TOKEN}/getMe"
    try:
        r = requests.get(url_me, timeout=10)
        if r.status_code == 200:
            res = r.json()
            if res.get("ok"):
                bot_name = res["result"]["first_name"]
                
                # One-time cleanup: Jika nama bot diawali dengan emoji status, bersihkan namanya sekali saja
                if bot_name.startswith("🟢") or bot_name.startswith("🔴"):
                    clean_name = bot_name.lstrip("🟢 ").lstrip("🔴 ")
                    print(f"Membersihkan emoji dari nama bot menjadi: '{clean_name}'")
                    r_name = requests.post(f"https://api.telegram.org/bot{TOKEN}/setMyName", json={"name": clean_name}, timeout=10)
                    if r_name.status_code != 200 or not r_name.json().get("ok"):
                        print(f"Gagal membersihkan emoji dari nama bot (rate limited): {r_name.text}")
                
                # Update bot short description
                short_desc = f"Bot Aktif (Online) 🟢\nTerakhir aktif: {time.strftime('%H:%M:%S')}"
                r_desc = requests.post(f"https://api.telegram.org/bot{TOKEN}/setMyShortDescription", json={"short_description": short_desc}, timeout=10)
                
                desc_ok = r_desc.status_code == 200 and r_desc.json().get("ok")
                if desc_ok:
                    print("Status deskripsi bot berhasil disetel ke ONLINE (🟢).")
                    return True
                else:
                    print(f"Gagal menyetel deskripsi status online (API error): {r_desc.text}")
                    return False
    except Exception as e:
        print(f"Gagal menyetel status online: {e}")
    return False

def set_bot_status_offline():
    try:
        # Update bot short description to offline
        short_desc = f"Bot Nonaktif (Offline) 🔴\nTerakhir aktif: {time.strftime('%d-%m-%Y %H:%M:%S')}"
        r_desc = requests.post(f"https://api.telegram.org/bot{TOKEN}/setMyShortDescription", json={"short_description": short_desc}, timeout=10)
        if r_desc.status_code == 200 and r_desc.json().get("ok"):
            print("Status deskripsi bot berhasil disetel ke OFFLINE (🔴).")
        else:
            print(f"Gagal menyetel deskripsi status offline (API error): {r_desc.text}")
    except Exception as e:
        print(f"Gagal menyetel status offline: {e}")

def send_message(chat_id, text, reply_markup=None):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    payload = {
        "chat_id": chat_id, 
        "text": text,
        "parse_mode": "Markdown"
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        r = requests.post(url, json=payload, timeout=10)
        if r.status_code == 200:
            return r.json()
    except Exception as e:
        print(f"Gagal mengirim pesan: {e}")
    return None

def battery_monitor_loop():
    low_battery_notified = False
    full_battery_notified = False
    
    while True:
        # Check every 60 seconds
        time.sleep(60)
        
        # Only monitor if allowed user ID is configured
        if not ALLOWED_USER_ID or ALLOWED_USER_ID == 0:
            continue
            
        try:
            # 1. Calculate combined percentage (matching the laptop display)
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
                # Fallback to single capacity reading if energy files aren't available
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

            # 2. Check system status (discharging / charging)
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

            # Low battery condition: <= 79% (on laptop display) and discharging
            if cap <= 79 and is_discharging:
                if not low_battery_notified:
                    send_message(ALLOWED_USER_ID, f"⚠️ *Baterai lemah ({cap}%)!* Harap hubungkan pengisi daya.")
                    low_battery_notified = True
            else:
                # Reset low battery notification status if charging or above 79%
                if cap > 79 or not is_discharging:
                    low_battery_notified = False
            
            # Full battery condition: == 100% and charging / full
            if cap == 100 and is_charging_or_full:
                if not full_battery_notified:
                    send_message(ALLOWED_USER_ID, f"✅ *Baterai penuh ({cap}%)!* Silakan cabut charger untuk menjaga kesehatan baterai.")
                    full_battery_notified = True
            else:
                # Reset full battery notification status if battery starts to discharge or drops below 100%
                if cap < 100 or not is_charging_or_full:
                    full_battery_notified = False
                        
        except Exception as e:
            print(f"Error in battery monitor loop: {e}")

def delete_message(chat_id, message_id):
    url = f"https://api.telegram.org/bot{TOKEN}/deleteMessage"
    payload = {
        "chat_id": chat_id,
        "message_id": message_id
    }
    try:
        requests.post(url, json=payload, timeout=10)
    except Exception as e:
        print(f"Gagal menghapus pesan: {e}")

USER_STATES = {}

def send_photo(chat_id, photo_path, caption=None):
    url = f"https://api.telegram.org/bot{TOKEN}/sendPhoto"
    try:
        with open(photo_path, 'rb') as photo:
            files = {'photo': photo}
            payload = {'chat_id': chat_id}
            if caption:
                payload['caption'] = caption
            requests.post(url, data=payload, files=files, timeout=20)
    except Exception as e:
        print(f"Gagal mengirim foto: {e}")

def send_video(chat_id, video_path, caption=None):
    url = f"https://api.telegram.org/bot{TOKEN}/sendVideo"
    try:
        with open(video_path, 'rb') as video:
            files = {'video': video}
            payload = {'chat_id': chat_id}
            if caption:
                payload['caption'] = caption
            requests.post(url, data=payload, files=files, timeout=40)
    except Exception as e:
        print(f"Gagal mengirim video: {e}")

def send_document(chat_id, document_path, caption=None):
    url = f"https://api.telegram.org/bot{TOKEN}/sendDocument"
    try:
        with open(document_path, 'rb') as doc:
            files = {'document': doc}
            payload = {'chat_id': chat_id}
            if caption:
                payload['caption'] = caption
            requests.post(url, data=payload, files=files, timeout=30)
    except Exception as e:
        print(f"Gagal mengirim dokumen: {e}")

def send_voice(chat_id, voice_path, caption=None):
    url = f"https://api.telegram.org/bot{TOKEN}/sendVoice"
    try:
        with open(voice_path, 'rb') as voice:
            files = {'voice': voice}
            payload = {'chat_id': chat_id}
            if caption:
                payload['caption'] = caption
            requests.post(url, data=payload, files=files, timeout=30)
    except Exception as e:
        print(f"Gagal mengirim voice note: {e}")

def send_location(chat_id, lat, lon):
    url = f"https://api.telegram.org/bot{TOKEN}/sendLocation"
    payload = {
        "chat_id": chat_id,
        "latitude": lat,
        "longitude": lon
    }
    try:
        requests.post(url, json=payload, timeout=10)
    except Exception as e:
        print(f"Gagal mengirim lokasi: {e}")

def answer_callback_query(callback_query_id, text=None):
    url = f"https://api.telegram.org/bot{TOKEN}/answerCallbackQuery"
    payload = {"callback_query_id": callback_query_id}
    if text:
        payload["text"] = text
    try:
        requests.post(url, json=payload, timeout=10)
    except Exception as e:
        print(f"Gagal menjawab callback query: {e}")

def download_file_from_telegram(file_id, dest_path):
    url_file_info = f"https://api.telegram.org/bot{TOKEN}/getFile"
    try:
        r = requests.get(url_file_info, params={"file_id": file_id}, timeout=10)
        if r.status_code == 200:
            res = r.json()
            file_path = res.get("result", {}).get("file_path")
            if file_path:
                download_url = f"https://api.telegram.org/file/bot{TOKEN}/{file_path}"
                r_file = requests.get(download_url, stream=True, timeout=30)
                if r_file.status_code == 200:
                    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
                    with open(dest_path, "wb") as f:
                        for chunk in r_file.iter_content(chunk_size=8192):
                            f.write(chunk)
                    return True
    except Exception as e:
        print(f"Gagal mengunduh file dari Telegram: {e}")
    return False

def get_main_keyboard():
    # Menghapus reply keyboard kustom di Telegram agar hanya menggunakan inline keyboard di chat
    return {"remove_keyboard": True}

def get_status_inline_keyboard():
    inline_keyboard = {
        "inline_keyboard": [
            [
                {"text": "📸 Screenshot", "callback_data": "/ss"},
                {"text": "📷 Camera", "callback_data": "/cam"},
                {"text": "📹 Video Cam", "callback_data": "/vid"}
            ],
            [
                {"text": "📍 Lokasi", "callback_data": "/location"},
                {"text": "📱 Cari HP", "callback_data": "/carihp"},
                {"text": "🔇 Mute", "callback_data": "/mute"},
                {"text": "🔒 Lock", "callback_data": "/lock"},
                {"text": "🔓 Unlock", "callback_data": "/unlock"}
            ],
            [
                {"text": "🔄 Refresh Status", "callback_data": "/status"}
            ]
        ]
    }
    return inline_keyboard

def get_menu_inline_keyboard():
    keyboard = {
        "inline_keyboard": [
            # SYSTEM
            [{"text": "🖥 SYSTEM", "callback_data": "/none"}],
            [{"text": "📊 Status", "callback_data": "/status"}, {"text": "🩺 Health", "callback_data": "/health"}],
            [{"text": "⚙️ Processes", "callback_data": "/ps"}, {"text": "📜 Logs", "callback_data": "/logs"}],
            [{"text": "💡 Brightness", "callback_data": "/brightness"}, {"text": "📍 Location", "callback_data": "/location"}],
            
            # CONTROL & AUDIO
            [{"text": "🎮 CONTROL & AUDIO", "callback_data": "/none"}],
            [{"text": "🖱 Mouse", "callback_data": "/mouse"}, {"text": "⌨️ Keyboard", "callback_data": "/keyboard"}],
            [{"text": "📋 Clipboard", "callback_data": "/getclip"}, {"text": "🔊 Volume", "callback_data": "/volume"}],
            [{"text": "🔇 Mute", "callback_data": "/mute"}, {"text": "🗣️ Say TTS", "callback_data": "/say"}],
            
            # MEDIA CONTROLS
            [{"text": "🎵 MEDIA CONTROLS", "callback_data": "/none"}],
            [{"text": "⏮️ Prev", "callback_data": "/prev"}, {"text": "▶️ Play/Pause", "callback_data": "/play"}, {"text": "⏭️ Next", "callback_data": "/next"}],
            [{"text": "📺 YouTube", "callback_data": "/youtube"}, {"text": "🔔 Beep", "callback_data": "/beep"}, {"text": "📱 Cari HP", "callback_data": "/carihp"}],

            # FILES & UTILS
            [{"text": "📁 FILES & UTILS", "callback_data": "/none"}],
            [{"text": "📂 Browse", "callback_data": "/ls"}, {"text": "🔎 Find", "callback_data": "/find"}],
            [{"text": "⬇️ Download", "callback_data": "/download"}, {"text": "⬆️ Upload", "callback_data": "/upload"}],
            [{"text": "🖼️ Wallpaper", "callback_data": "/wallpaper"}, {"text": "🐚 Terminal", "callback_data": "/cmd"}],
            
            # MEDIA CAPTURE
            [{"text": "📷 MEDIA CAPTURE", "callback_data": "/none"}],
            [{"text": "📸 Screenshot", "callback_data": "/ss"}, {"text": "📹 Camera (Foto)", "callback_data": "/cam"}],
            [{"text": "🎥 Cam Video", "callback_data": "/vid"}, {"text": "🎙️ Rec Mic", "callback_data": "/record"}],
            [{"text": "🖥 Screen Record", "callback_data": "/screenrecord"}],
            
            # NETWORK & POWER
            [{"text": "🌐 NETWORK", "callback_data": "/none"}],
            [{"text": "📡 Network", "callback_data": "/network"}, {"text": "🌍 Public IP", "callback_data": "/ip"}],
            
            [{"text": "⚡ POWER", "callback_data": "/none"}],
            [{"text": "🔒 Lock", "callback_data": "/lock"}, {"text": "🔓 Unlock", "callback_data": "/unlock"}, {"text": "💤 Suspend", "callback_data": "/suspend"}],
            [{"text": "🔄 Reboot", "callback_data": "/reboot"}, {"text": "⏻ Shutdown", "callback_data": "/shutdown"}]
        ]
    }
    return keyboard

def get_start_inline_keyboard():
    keyboard = {
        "inline_keyboard": [
            [{"text": "🤖 Menu Kontrol", "callback_data": "/menu"}]
        ]
    }
    return keyboard

def get_system_status():
    status = []
    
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
            status.append(f"🧠 *RAM Terpakai:* {ram_pct}% ({round(ram_used/1024/1024, 2)} GB / {round(mem_total/1024/1024, 2)} GB)")
    except:
        pass

    # 3. CPU Load
    try:
        load = os.getloadavg()
        status.append(f"💻 *Load Avg:* {load[0]}, {load[1]}, {load[2]}")
    except:
        pass
        
    # 4. Volume Suara
    try:
        vol_out = subprocess.check_output(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], text=True).strip()
        status.append(f"🔊 *Audio:* {vol_out}")
    except:
        pass

    # 5. Kecerahan Layar (Brightness)
    try:
        bright_out = subprocess.check_output(["brightnessctl", "-m"], text=True).strip()
        parts = bright_out.split(",")
        if len(parts) >= 4:
            status.append(f"💡 *Kecerahan:* {parts[3]}")
    except:
        pass

    # 6. WiFi
    try:
        wifi_out = subprocess.check_output(["nmcli", "-t", "-f", "active,ssid,signal", "dev", "wifi"], text=True)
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
    except:
        pass

    return "\n".join(status)

def handle_password_input(chat_id, password, password_msg_id):
    if password_msg_id:
        delete_message(chat_id, password_msg_id)
    
    state_data = USER_STATES.pop(chat_id, None)
    if state_data and state_data.get("prompt_msg_id"):
        delete_message(chat_id, state_data["prompt_msg_id"])
        
    if not password:
        send_message(chat_id, "❌ *Password kosong!* Gagal membuka kunci.")
        return

    try:
        proc = subprocess.run(
            ["sudo", "-S", "-k", "true"],
            input=password + "\n",
            capture_output=True,
            text=True,
            timeout=5
        )
        if proc.returncode == 0:
            # Check if it is currently locked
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
                send_message(chat_id, "🔓 *Laptop Anda sudah dalam keadaan tidak terkunci.*")
                return

            if hyprlock_running:
                # Normal unlock: just kill hyprlock
                subprocess.run(["pkill", "-9", "hyprlock"])
            else:
                # Lockdead recovery unlock:
                # Kill any lingering hyprlock
                subprocess.run(["pkill", "-9", "hyprlock"])
                # Allow restore
                subprocess.run(["hyprctl", "keyword", "misc:allow_session_lock_restore", "1"])
                subprocess.run(["hyprctl", "--instance", "0", "keyword", "misc:allow_session_lock_restore", "1"])
                # Launch new hyprlock to transition out of lockdead
                subprocess.run(["hyprctl", "dispatch", "exec", "hyprlock"])
                subprocess.run(["hyprctl", "--instance", "0", "dispatch", "exec", "hyprlock"])
                # Wait for hyprlock to initialize and lock the session
                time.sleep(0.8)
                # Kill the new hyprlock to unlock the session
                subprocess.run(["pkill", "-9", "hyprlock"])

            send_message(chat_id, "🔓 *Laptop berhasil dibuka kunci!*")
        else:
            send_message(chat_id, "❌ *Password salah!* Gagal membuka kunci laptop.")
    except Exception as e:
        send_message(chat_id, f"⚠️ *Terjadi kesalahan saat verifikasi password:* {e}")

def handle_command(chat_id, text):
    # Mapping friendly button text to slash commands
    text_map = {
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
        "🔔 bunyikan hp": "/carihp"
    }
    
    clean_text = text.strip()
    mapped_text = text_map.get(clean_text.lower(), clean_text)
    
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
        send_message(chat_id, welcome_text, reply_markup=get_start_inline_keyboard())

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
        send_message(chat_id, help_text, reply_markup=get_start_inline_keyboard())

    elif cmd == "/youtube":
        if not args:
            send_message(chat_id, "Gunakan format: `/youtube <judul lagu/pencarian>`")
            return
        
        send_message(chat_id, f"Membuka YouTube untuk pencarian: *{args}*...")
        query = urllib.parse.quote(args)
        youtube_url = f"https://www.youtube.com/results?search_query={query}"
        
        try:
            subprocess.Popen(["xdg-open", youtube_url])
        except Exception as e:
            send_message(chat_id, f"Gagal membuka browser: {e}")

    elif cmd in ["/ss", "/screenshot"]:
        send_message(chat_id, "Mengambil screenshot...")
        photo_path = "/tmp/telegram_ss.png"
        try:
            subprocess.run(["grim", photo_path], check=True)
            send_photo(chat_id, photo_path, caption="Screenshot layar laptop saat ini")
            if os.path.exists(photo_path):
                os.remove(photo_path)
        except Exception as e:
            send_message(chat_id, f"Gagal mengambil screenshot (pastikan `grim` terinstal): {e}")

    elif cmd in ["/cam", "/camera"]:
        send_message(chat_id, "Mengambil foto webcam...")
        photo_path = "/tmp/telegram_cam.jpg"
        try:
            # Capture 1 frame after skipping 1 second to allow camera auto-exposure to stabilize
            subprocess.run([
                "ffmpeg", "-f", "v4l2", "-video_size", "640x480", 
                "-i", "/dev/video0", "-ss", "00:00:01", 
                "-frames:v", "1", photo_path, "-y"
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            if os.path.exists(photo_path):
                send_photo(chat_id, photo_path, caption="Foto dari webcam laptop")
                os.remove(photo_path)
            else:
                send_message(chat_id, "Gagal mengambil foto (file output tidak ditemukan).")
        except Exception as e:
            send_message(chat_id, f"Gagal mengambil foto dari webcam (pastikan webcam terhubung dan ffmpeg terinstal): {e}")

    elif cmd in ["/vid", "/video", "/camvideo"]:
        duration = 5
        if args:
            try:
                duration = int(args)
                if duration < 1 or duration > 15:
                    duration = 5
            except:
                pass
                
        send_message(chat_id, f"📹 Merekam video webcam selama {duration} detik...")
        video_path = "/tmp/telegram_webcam.mp4"
        try:
            # Record video using ffmpeg from v4l2
            subprocess.run([
                "ffmpeg", "-f", "v4l2", "-video_size", "640x480", 
                "-i", "/dev/video0", "-t", str(duration), 
                video_path, "-y"
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            if os.path.exists(video_path):
                send_video(chat_id, video_path, caption=f"Video webcam ({duration} detik)")
                os.remove(video_path)
            else:
                send_message(chat_id, "Gagal merekam video (file output tidak ditemukan).")
        except Exception as e:
            send_message(chat_id, f"Gagal merekam video: {e}")

    elif cmd == "/record":
        duration = 5
        if args:
            try:
                duration = int(args)
                if duration < 1 or duration > 30:
                    duration = 5
            except:
                pass
        
        send_message(chat_id, f"🎙️ Merekam suara selama {duration} detik...")
        voice_path = "/tmp/telegram_record.ogg"
        try:
            # Record audio using ffmpeg from pulse/default
            subprocess.run([
                "ffmpeg", "-f", "pulse", "-i", "default", 
                "-t", str(duration), voice_path, "-y"
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            if os.path.exists(voice_path):
                send_voice(chat_id, voice_path, caption=f"Rekaman suara ({duration} detik)")
                os.remove(voice_path)
            else:
                send_message(chat_id, "Gagal merekam suara (file output tidak ditemukan).")
        except Exception as e:
            send_message(chat_id, f"Gagal merekam suara: {e}")

    elif cmd == "/say":
        if not args:
            send_message(chat_id, "Gunakan format: `/say <teks>` atau `/say [loop_count] <teks>`")
            return
            
        parts_say = args.split()
        if not parts_say:
            return
            
        lang = "id"
        loop_count = 1
        
        # Cek jika kata pertama adalah angka (loop count)
        if parts_say[0].isdigit():
            loop_count = int(parts_say[0])
            text_to_say = " ".join(parts_say[1:])
            if not text_to_say:
                text_to_say = parts_say[0]
                loop_count = 1
        else:
            text_to_say = args.strip()
            
        if not text_to_say:
            send_message(chat_id, "Silakan masukkan teks yang ingin dibacakan.")
            return
            
        # Batasi loop maksimal 20 kali
        if loop_count > 20:
            loop_count = 20
            
        send_message(chat_id, f"🗣️ Membacakan teks sebanyak {loop_count} kali: \"{text_to_say}\"...")
        try:
            encoded_text = urllib.parse.quote(text_to_say)
            tts_url = f"https://translate.google.com/translate_tts?ie=UTF-8&tl={lang}&client=tw-ob&q={encoded_text}"
            
            # Play in background using mpv
            mpv_args = ["mpv", "--no-video", "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64)"]
            if loop_count > 1:
                mpv_args.append(f"--loop-file={loop_count - 1}")
            mpv_args.append(tts_url)
            
            subprocess.Popen(mpv_args)
        except Exception as e:
            send_message(chat_id, f"Gagal membacakan teks: {e}")

    elif cmd == "/status":
        status_text = get_system_status()
        send_message(chat_id, status_text if status_text else "Gagal mengambil info status sistem.", reply_markup=get_status_inline_keyboard())

    elif cmd == "/menu":
        send_message(chat_id, "🤖 *MY LAPTOP* (Menu Kontrol)", reply_markup=get_menu_inline_keyboard())

    elif cmd == "/none":
        return

    elif cmd == "/health":
        import shutil
        send_message(chat_id, "🩺 Mengambil informasi kesehatan sistem...")
        try:
            # 1. Uptime
            with open("/proc/uptime", "r") as f:
                uptime_seconds = float(f.readline().split()[0])
            uptime_str = f"{int(uptime_seconds // 3600)}j {int((uptime_seconds % 3600) // 60)}m"

            # 2. Temperature
            temp = "N/A"
            for path in ["/sys/class/thermal/thermal_zone0/temp", "/sys/class/hwmon/hwmon0/temp1_input", "/sys/class/hwmon/hwmon1/temp1_input"]:
                if os.path.exists(path):
                    with open(path, "r") as f:
                        temp = f"{round(int(f.read().strip()) / 1000.0, 1)}°C"
                        break

            # 3. Disk Usage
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
            send_message(chat_id, health_info)
        except Exception as e:
            send_message(chat_id, f"❌ Gagal mengambil info kesehatan: {e}")

    elif cmd in ["/ps", "/processes"]:
        try:
            out = subprocess.check_output("ps -eo pid,%cpu,%mem,comm --sort=-%cpu | head -n 11", shell=True, text=True)
            send_message(chat_id, f"⚙️ *Proses Teratas (Sort CPU):*\n```\n{out}\n```")
        except Exception as e:
            send_message(chat_id, f"❌ Gagal mendapatkan daftar proses: {e}")

    elif cmd == "/logs":
        try:
            out = subprocess.check_output("journalctl --user -u telegram-remote-bot.service -n 20 --no-pager", shell=True, text=True)
            send_message(chat_id, f"📜 *Log Bot 20 Baris Terakhir:*\n```\n{out}\n```")
        except Exception as e:
            send_message(chat_id, f"❌ Gagal mengambil log: {e}")

    elif cmd == "/mouse":
        if not args:
            try:
                pos = subprocess.check_output(["hyprctl", "cursorpos"], text=True).strip()
                send_message(chat_id, f"🖱 *Posisi Kursor:* `{pos}`\n\n*Penggunaan:*\n- `/mouse move <x> <y>` - Pindahkan kursor\n- `/mouse click` - Klik kiri (via xdotool)")
            except Exception as e:
                send_message(chat_id, f"🖱 Gagal mendapatkan posisi kursor: {e}")
            return
        
        parts_mouse = args.split()
        sub = parts_mouse[0].lower()
        if sub == "move" and len(parts_mouse) >= 3:
            try:
                x = int(parts_mouse[1])
                y = int(parts_mouse[2])
                subprocess.run(["hyprctl", "dispatch", "movecursor", f"{x} {y}"], check=True)
                send_message(chat_id, f"🖱 Kursor dipindahkan ke `{x}, {y}`.")
            except Exception as e:
                send_message(chat_id, f"❌ Gagal memindahkan kursor: {e}")
        elif sub == "click":
            try:
                subprocess.run(["xdotool", "click", "1"], check=True)
                send_message(chat_id, f"🖱 Melakukan klik kiri (via xdotool).")
            except Exception as e:
                send_message(chat_id, f"❌ Gagal klik (xdotool tidak berjalan atau sedang di luar XWayland): {e}")

    elif cmd in ["/keyboard", "/type"]:
        if not args:
            send_message(chat_id, "Gunakan format: `/keyboard <teks>` untuk mengetik teks, atau `/keyboard key <tombol>` untuk menekan tombol tertentu (misal: Return, space).")
            return
        parts_kb = args.split(maxsplit=1)
        if parts_kb[0].lower() == "key" and len(parts_kb) > 1:
            key = parts_kb[1]
            try:
                subprocess.run(["xdotool", "key", key], check=True)
                send_message(chat_id, f"⌨️ Menekan tombol: `{key}`")
            except Exception as e:
                send_message(chat_id, f"❌ Gagal menekan tombol: {e}")
        else:
            try:
                subprocess.run(["xdotool", "type", args], check=True)
                send_message(chat_id, f"⌨️ Mengetik teks: `{args}`")
            except Exception as e:
                send_message(chat_id, f"❌ Gagal mengetik teks (pastikan xdotool berjalan): {e}")

    elif cmd == "/find":
        if not args:
            send_message(chat_id, "Gunakan format: `/find <nama_file>`")
            return
        send_message(chat_id, f"🔎 Mencari file yang mengandung kata \"{args}\"...")
        try:
            cmd_find = f"find ~ -iname '*{args}*' 2>/dev/null | head -n 15"
            out = subprocess.check_output(cmd_find, shell=True, text=True)
            if out.strip():
                send_message(chat_id, f"🔎 *Hasil pencarian:*\n```\n{out}\n```")
            else:
                send_message(chat_id, "❌ File tidak ditemukan.")
        except Exception as e:
            send_message(chat_id, f"❌ Gagal mencari file: {e}")

    elif cmd == "/upload":
        send_message(
            chat_id, 
            "⬆️ *Cara Upload File/Foto ke Laptop:*\n\n"
            "Kirim saja file atau foto apa saja langsung ke chat bot ini.\n"
            "File tersebut akan otomatis disimpan ke direktori laptop Anda di:\n"
            "`~/Downloads/TelegramBot/`"
        )

    elif cmd in ["/screenrecord", "/scr"]:
        duration = 5
        if args:
            try:
                duration = int(args)
                if duration < 1 or duration > 30:
                    duration = 5
            except:
                pass
        
        # Check if wf-recorder is installed
        if subprocess.run(["which", "wf-recorder"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0:
            send_message(
                chat_id, 
                "⚠️ *Perlu Menginstal wf-recorder*\n\n"
                "Fitur perekaman layar membutuhkan `wf-recorder`. Silakan jalankan perintah ini di terminal laptop Anda:\n"
                "`sudo pacman -S wf-recorder`"
            )
            return
            
        send_message(chat_id, f"🖥 Merekam layar selama {duration} detik...")
        video_path = "/tmp/telegram_screen.mp4"
        try:
            if os.path.exists(video_path):
                os.remove(video_path)
                
            subprocess.run([
                "timeout", "--signal=SIGINT", str(duration), 
                "wf-recorder", "-f", video_path
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            time.sleep(0.5)
            
            if os.path.exists(video_path) and os.path.getsize(video_path) > 0:
                send_video(chat_id, video_path, caption=f"Perekaman Layar ({duration} detik)")
                os.remove(video_path)
            else:
                send_message(chat_id, "❌ Gagal merekam layar (file output kosong atau tidak ditemukan).")
        except Exception as e:
            send_message(chat_id, f"❌ Gagal merekam layar: {e}")

    elif cmd == "/network":
        send_message(chat_id, "📡 Mengambil informasi jaringan...")
        try:
            ping_out = "N/A"
            try:
                ping_res = subprocess.check_output(["ping", "-c", "1", "8.8.8.8"], text=True)
                for line in ping_res.splitlines():
                    if "time=" in line:
                        ping_out = line.split("time=")[1].split()[0] + " ms"
            except:
                ping_out = "RTO / Tidak terhubung internet"
                
            interfaces = subprocess.check_output(["ip", "-br", "addr", "show", "up"], text=True)
            
            network_info = (
                f"📡 *Informasi Jaringan:*\n\n"
                f"⚡ *Ping Latency:* {ping_out}\n\n"
                f"🔗 *Antarmuka Aktif:* \n```\n{interfaces}\n```"
            )
            send_message(chat_id, network_info)
        except Exception as e:
            send_message(chat_id, f"❌ Gagal mengambil informasi jaringan: {e}")

    elif cmd in ["/setclip", "/copy"]:
        if not args:
            send_message(chat_id, "Gunakan format: `/setclip <teks>` atau `/copy <teks>`")
            return
        try:
            process = subprocess.Popen(["wl-copy"], stdin=subprocess.PIPE, text=True)
            process.communicate(input=args)
            if process.returncode == 0:
                send_message(chat_id, f"📋 Teks berhasil disalin ke clipboard laptop:\n`{args}`")
            else:
                send_message(chat_id, f"❌ Gagal menyalin ke clipboard (exit code: {process.returncode})")
        except Exception as e:
            send_message(chat_id, f"❌ Gagal menyalin ke clipboard: {e}")

    elif cmd in ["/getclip", "/paste"]:
        try:
            out = subprocess.check_output(["wl-paste"], text=True)
            if out.strip():
                send_message(chat_id, f"📋 *Clipboard laptop saat ini:*\n```\n{out}\n```")
            else:
                send_message(chat_id, "📋 Clipboard laptop kosong atau tidak berisi teks.")
        except subprocess.CalledProcessError as e:
            send_message(chat_id, "📋 Clipboard laptop kosong.")
        except Exception as e:
            send_message(chat_id, f"❌ Gagal membaca clipboard: {e}")

    elif cmd == "/brightness":
        if not args:
            keyboard = {
                "inline_keyboard": [
                    [
                        {"text": "☀️ 10%", "callback_data": "/brightness 10"},
                        {"text": "☀️ 30%", "callback_data": "/brightness 30"},
                        {"text": "☀️ 50%", "callback_data": "/brightness 50"},
                        {"text": "☀️ 80%", "callback_data": "/brightness 80"},
                        {"text": "☀️ 100%", "callback_data": "/brightness 100"}
                    ]
                ]
            }
            send_message(chat_id, "💡 *Pilih Kecerahan Layar:*", reply_markup=keyboard)
            return
        try:
            level = int(args)
            if level < 0 or level > 100:
                raise ValueError
            subprocess.run(["brightnessctl", "set", f"{level}%"], check=True)
            send_message(chat_id, f"💡 Kecerahan layar diatur ke *{level}%*")
        except Exception as e:
            send_message(chat_id, f"Gagal mengatur kecerahan: {e}. Pastikan format angka benar (0-100).")

    elif cmd == "/lock":
        send_message(chat_id, "Mengunci layar...")
        try:
            subprocess.Popen(["hyprlock"])
        except Exception as e:
            send_message(chat_id, f"Gagal mengunci layar: {e}")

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
            "prompt_msg_id": None
        }
        res_msg = send_message(chat_id, msg)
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
                        {"text": "🔊 Unmute", "callback_data": "/unmute"}
                    ],
                    [
                        {"text": "🔈 20%", "callback_data": "/volume 20"},
                        {"text": "🔉 50%", "callback_data": "/volume 50"},
                        {"text": "🔊 80%", "callback_data": "/volume 80"},
                        {"text": "🔊 100%", "callback_data": "/volume 100"}
                    ]
                ]
            }
            send_message(chat_id, "🔊 *Pilih Volume Suara:*", reply_markup=keyboard)
            return
        try:
            vol = int(args)
            if vol < 0 or vol > 100:
                raise ValueError
            vol_scale = vol / 100.0
            subprocess.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{vol_scale}"], check=True)
            subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"], check=False)
            send_message(chat_id, f"🔊 Volume berhasil diatur ke *{vol}%*")
        except Exception as e:
            send_message(chat_id, "Gagal mengatur volume. Pastikan format angka benar (0-100).")

    elif cmd == "/mute":
        try:
            subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1"], check=True)
            send_message(chat_id, "🔇 Suara laptop berhasil di-mute.")
        except Exception as e:
            send_message(chat_id, f"Gagal me-mute: {e}")
            
    elif cmd == "/unmute":
        try:
            subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"], check=True)
            send_message(chat_id, "🔊 Suara laptop berhasil di-unmute.")
        except Exception as e:
            send_message(chat_id, f"Gagal meng-unmute: {e}")

    elif cmd == "/volup":
        try:
            subprocess.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "0.05+"], check=True)
            vol_out = subprocess.check_output(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], text=True).strip()
            send_message(chat_id, f"🔊 Volume dinaikkan: *{vol_out}*")
        except Exception as e:
            send_message(chat_id, f"Gagal menaikkan volume: {e}")
            
    elif cmd == "/voldown":
        try:
            subprocess.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "0.05-"], check=True)
            vol_out = subprocess.check_output(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], text=True).strip()
            send_message(chat_id, f"🔉 Volume diturunkan: *{vol_out}*")
        except Exception as e:
            send_message(chat_id, f"Gagal menurunkan volume: {e}")

    elif cmd in ["/play", "/pause", "/next", "/prev"]:
        action_map = {
            "/play": "play",
            "/pause": "pause",
            "/next": "next",
            "/prev": "previous"
        }
        action = action_map[cmd]
        try:
            subprocess.run(["playerctl", action], check=True)
            send_message(chat_id, f"🎵 Media: *{action.capitalize()}*")
        except Exception as e:
            send_message(chat_id, f"Gagal mengontrol media: {e}")

    elif cmd == "/beep":
        sound_map = {
            "normal": "/usr/share/sounds/freedesktop/stereo/message-new-instant.oga",
            "alert": "/usr/share/sounds/freedesktop/stereo/suspend-error.oga",
            "camera": "/usr/share/sounds/freedesktop/stereo/camera-shutter.oga",
            "success": "/usr/share/sounds/freedesktop/stereo/complete.oga"
        }
        
        sound_type = args.lower().strip() if args else "normal"
        sound_file = sound_map.get(sound_type, sound_map["normal"])
        
        send_message(chat_id, f"🔊 Memutar suara beep ({sound_type})...")
        try:
            subprocess.Popen(["paplay", sound_file])
        except Exception as e:
            send_message(chat_id, f"Gagal memutar suara: {e}")

    elif cmd in ["/carihp", "/ringphone", "/bunyikanhp"]:
        topic = str(config.get("ntfy_topic", "")).strip()
        if not topic:
            send_message(
                chat_id,
                "⚠️ Fitur `/carihp` belum dikonfigurasi. Tambahkan `ntfy_topic` di konfigurasi terlebih dahulu.",
            )
            return

        # Coba kirim juga ke ntfy sebagai notifikasi pendamping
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
                        "url": "https://www.google.com/android/find"
                    }
                ],
                [
                    {
                        "text": "💻 Buka di Browser Laptop",
                        "callback_data": "/openfindmydevice"
                    }
                ]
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
        send_message(chat_id, msg_text, reply_markup=keyboard)

    elif cmd == "/openfindmydevice":
        try:
            subprocess.Popen(["xdg-open", "https://www.google.com/android/find"])
            send_message(
                chat_id, 
                "🌐 *Google Find My Device telah dibuka di browser laptop!*\n\n"
                "Silakan lihat layar laptop Anda, lalu klik tombol **Putar Suara** (*Play Sound*)."
            )
        except Exception as e:
            send_message(chat_id, f"Gagal membuka browser laptop: {e}")

    elif cmd == "/notify":
        if not args:
            send_message(chat_id, "Gunakan format: `/notify [judul] | <pesan>` atau `/notify <pesan>`")
            return
            
        title = "Remote Bot"
        message = args
        if "|" in args:
            parts_notify = args.split("|", 1)
            title = parts_notify[0].strip()
            message = parts_notify[1].strip()
            
        try:
            subprocess.run(["notify-send", title, message, "-i", "terminal"], check=True)
            send_message(chat_id, f"💬 Notifikasi dikirim ke laptop:\n*Title:* {title}\n*Message:* {message}")
        except Exception as e:
            send_message(chat_id, f"Gagal mengirim notifikasi: {e}")

    elif cmd == "/wallpaper":
        if not args:
            send_message(chat_id, "Gunakan format: `/wallpaper <path_file_gambar>`")
            return
            
        path = args.strip()
        if path.startswith("~"):
            path = os.path.expanduser(path)
            
        if not os.path.exists(path):
            send_message(chat_id, "❌ Gambar tidak ditemukan di path tersebut.")
            return
            
        send_message(chat_id, "🖼️ Mengganti wallpaper laptop...")
        try:
            subprocess.run(["swww", "img", path], check=True)
            send_message(chat_id, "✅ Wallpaper berhasil diubah!")
        except Exception as e:
            send_message(chat_id, f"Gagal mengganti wallpaper: {e}")

    elif cmd == "/ip":
        send_message(chat_id, "Mendeteksi alamat IP...")
        local_ip = "Tidak diketahui"
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(('10.255.255.255', 1))
            local_ip = s.getsockname()[0]
            s.close()
        except:
            pass
            
        public_ip = "Tidak diketahui"
        try:
            public_ip = requests.get("https://api.ipify.org", timeout=5).text.strip()
        except:
            pass
            
        ip_text = (
            "🌐 *Informasi IP Laptop*\n\n"
            f"🏠 *IP Lokal:* `{local_ip}`\n"
            f"🌍 *IP Publik:* `{public_ip}`"
        )
        send_message(chat_id, ip_text)

    elif cmd in ["/loc", "/location"]:
        send_message(chat_id, "📍 Mendeteksi lokasi laptop via IP Geolocation...")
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
                    send_message(chat_id, loc_info)
                    send_location(chat_id, lat, lon)
                else:
                    send_message(chat_id, "❌ Gagal mendapatkan koordinat dari API Geolocation.")
            else:
                send_message(chat_id, "❌ Gagal menghubungi server Geolocation.")
        except Exception as e:
            send_message(chat_id, f"❌ Terjadi kesalahan saat mendeteksi lokasi: {e}")

    elif cmd == "/ls":
        path = args.strip() if args else os.path.expanduser("~")
        if path.startswith("~"):
            path = os.path.expanduser(path)
            
        send_message(chat_id, f"Listing folder: `{path}`...")
        try:
            if not os.path.exists(path):
                send_message(chat_id, "❌ Folder tidak ditemukan.")
                return
            if not os.path.isdir(path):
                send_message(chat_id, "❌ Path tersebut bukan sebuah direktori.")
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
                            size_str = f"{round(size/(1024*1024), 1)} MB"
                        else:
                            size_str = f"{round(size/1024, 1)} KB"
                    except:
                        size_str = "Error size"
                    files.append(f"📄 {item} ({size_str})")
            
            content = folders + files
            if not content:
                send_message(chat_id, "Folder kosong.")
                return
                
            out_text = f"📂 *Daftar file di:* `{path}`\n\n" + "\n".join(content[:50])
            if len(content) > 50:
                out_text += f"\n... dan {len(content) - 50} item lainnya."
            send_message(chat_id, out_text)
        except Exception as e:
            send_message(chat_id, f"Error: {e}")

    elif cmd == "/download":
        if not args:
            send_message(chat_id, "Gunakan format: `/download <path_file>`")
            return
            
        path = args.strip()
        if path.startswith("~"):
            path = os.path.expanduser(path)
            
        if not os.path.exists(path):
            send_message(chat_id, "❌ File tidak ditemukan.")
            return
        if os.path.isdir(path):
            send_message(chat_id, "❌ Path tersebut adalah direktori, bukan file.")
            return
            
        send_message(chat_id, f"Mengirim file: `{os.path.basename(path)}`...")
        send_document(chat_id, path)

    elif cmd == "/suspend":
        send_message(chat_id, "💤 Laptop akan ditidurkan (suspend)...")
        time.sleep(1)
        try:
            subprocess.run(["systemctl", "suspend"])
        except Exception as e:
            send_message(chat_id, f"Gagal suspend: {e}")
             
    elif cmd == "/reboot":
        send_message(chat_id, "🔄 Laptop akan di-reboot...")
        time.sleep(1)
        try:
            subprocess.run(["systemctl", "reboot"])
        except Exception as e:
            send_message(chat_id, f"Gagal reboot: {e}")
             
    elif cmd == "/shutdown":
        send_message(chat_id, "🔌 Laptop akan dimatikan (shutdown)...")
        time.sleep(1)
        try:
            subprocess.run(["systemctl", "poweroff"])
        except Exception as e:
            send_message(chat_id, f"Gagal mematikan laptop: {e}")

    elif cmd == "/cmd":
        if not args:
            send_message(chat_id, "Gunakan format: `/cmd <perintah terminal>`")
            return
        
        send_message(chat_id, f"Menjalankan perintah: `{args}`...")
        try:
            out = subprocess.check_output(args, shell=True, text=True, stderr=subprocess.STDOUT, timeout=15)
            if not out.strip():
                out = "(Perintah selesai dijalankan, tidak ada output)"
            if len(out) > 4000:
                out = out[:4000] + "\n... (output terlalu panjang, dipotong)"
            send_message(chat_id, f"Output:\n```\n{out}\n```")
        except subprocess.TimeoutExpired:
            send_message(chat_id, "⚠️ Perintah melampaui batas waktu 15 detik.")
        except Exception as e:
            send_message(chat_id, f"⚠️ Gagal mengeksekusi perintah:\n`{e}`")

    else:
        send_message(chat_id, "❓ Perintah tidak dikenal. Ketik `/help` untuk bantuan.")

def sigterm_handler(signum, frame):
    print("\nMenerima sinyal stop, menyetel status offline...")
    set_bot_status_offline()
    sys.exit(0)

# Register signals
signal.signal(signal.SIGTERM, sigterm_handler)
signal.signal(signal.SIGINT, sigterm_handler)

def main():
    # Set status online
    is_online_status_set = set_bot_status_online()
    last_online_attempt = time.time()
    
    offset = None
    print("="*40)
    print("Telegram Remote Bot sedang berjalan...")
    print("Tekan Ctrl+C untuk menghentikan.")
    print("="*40)
    
    # Jalankan monitoring baterai di background thread
    threading.Thread(target=battery_monitor_loop, daemon=True).start()
    
    try:
        while True:
            url = f"https://api.telegram.org/bot{TOKEN}/getUpdates"
            params = {"timeout": 30}
            if offset:
                params["offset"] = offset
            try:
                r = requests.get(url, params=params, timeout=35)
                if r.status_code == 200:
                    # If polling is successful but status is not set online, try setting it
                    if not is_online_status_set:
                        current_time = time.time()
                        if current_time - last_online_attempt > 60:
                            is_online_status_set = set_bot_status_online()
                            last_online_attempt = current_time
                    data = r.json()
                    if "result" in data:
                        for update in data["result"]:
                            auto_detect_gui_env()
                            offset = update["update_id"] + 1
                            
                            # 1. Handle Message Updates
                            message = update.get("message")
                            if message:
                                sender_id = message["from"]["id"]
                                chat_id = message["chat"]["id"]
                                username = message["from"].get("username", "Unknown")

                                if sender_id == ALLOWED_USER_ID:
                                    # Handle Text Commands
                                    if "text" in message:
                                        text = message["text"]
                                        print(f"[Pesan Masuk] Dari: {username} (ID: {sender_id}) | Isi: {text}")
                                        if chat_id in USER_STATES and USER_STATES[chat_id].get("state") == "WAITING_PASSWORD":
                                            handle_password_input(chat_id, text, message.get("message_id"))
                                        else:
                                            handle_command(chat_id, text)
                                    
                                    # Handle Document Uploads
                                    elif "document" in message:
                                        doc = message["document"]
                                        file_id = doc["file_id"]
                                        file_name = doc.get("file_name", "upload")
                                        dest_dir = os.path.expanduser("~/Downloads/TelegramBot")
                                        dest_path = os.path.join(dest_dir, file_name)
                                        print(f"[Upload Dokumen] Dari: {username} | File: {file_name}")
                                        send_message(chat_id, f"📥 Menerima file `{file_name}`...")
                                        if download_file_from_telegram(file_id, dest_path):
                                            send_message(chat_id, f"✅ File berhasil disimpan ke:\n`{dest_path}`")
                                        else:
                                            send_message(chat_id, f"❌ Gagal mengunduh file `{file_name}`.")
                                    
                                    # Handle Photo Uploads
                                    elif "photo" in message:
                                        photo_list = message["photo"]
                                        if photo_list:
                                            largest_photo = photo_list[-1]
                                            file_id = largest_photo["file_id"]
                                            caption = message.get("caption", "").strip().lower()
                                            
                                            if caption == "/wallpaper":
                                                dest_dir = os.path.expanduser("~/Pictures/wallpapers")
                                                file_name = "telegram_wallpaper.jpg"
                                                dest_path = os.path.join(dest_dir, file_name)
                                                print(f"[Upload Wallpaper] Dari: {username} | File: {file_name}")
                                                send_message(chat_id, "📥 Mengunduh dan menerapkan wallpaper baru...")
                                                if download_file_from_telegram(file_id, dest_path):
                                                    try:
                                                        subprocess.run(["swww", "img", dest_path], check=True)
                                                        send_message(chat_id, f"✅ Wallpaper berhasil diubah dan disimpan ke:\n`{dest_path}`")
                                                    except Exception as e:
                                                        send_message(chat_id, f"⚠️ Gagal menerapkan wallpaper dengan swww: {e}")
                                                else:
                                                    send_message(chat_id, "❌ Gagal mengunduh foto.")
                                            else:
                                                file_name = f"photo_{int(time.time())}.jpg"
                                                dest_dir = os.path.expanduser("~/Downloads/TelegramBot")
                                                dest_path = os.path.join(dest_dir, file_name)
                                                print(f"[Upload Foto] Dari: {username} | File: {file_name}")
                                                send_message(chat_id, "📥 Menerima foto...")
                                                if download_file_from_telegram(file_id, dest_path):
                                                    send_message(chat_id, f"✅ Foto berhasil disimpan ke:\n`{dest_path}`")
                                                else:
                                                    send_message(chat_id, "❌ Gagal mengunduh foto.")
                                else:
                                    text = message.get("text", "(bukan teks)")
                                    print(f"[Akses Ditolak] Percobaan dari ID tidak dikenal: {sender_id} | Isi: {text}")
                                    send_message(
                                        chat_id, 
                                        f"🔒 *Akses Ditolak!*\n\n"
                                        f"Akun Anda belum didaftarkan di config.json.\n"
                                        f"Silakan daftarkan ID Anda:\n"
                                        f"👉 `\"allowed_user_id\": {sender_id}`"
                                    )
                            
                            # 2. Handle Callback Query Updates
                            elif "callback_query" in update:
                                cb = update["callback_query"]
                                sender_id = cb["from"]["id"]
                                chat_id = cb["message"]["chat"]["id"]
                                cb_data = cb.get("data", "")
                                
                                answer_callback_query(cb["id"])
                                
                                if sender_id == ALLOWED_USER_ID:
                                    print(f"[Callback Query] Dari: {cb['from'].get('username', 'Unknown')} | Data: {cb_data}")
                                    handle_command(chat_id, cb_data)
                                else:
                                    print(f"[Callback Query Akses Ditolak] Dari: {sender_id}")
                                    send_message(
                                        chat_id, 
                                        f"🔒 *Akses Ditolak!*\n\n👉 `\"allowed_user_id\": {sender_id}`"
                                    )
            except Exception as e:
                print(f"Error polling: {e}")
                time.sleep(5)
    finally:
        set_bot_status_offline()

if __name__ == "__main__":
    main()
