# Baseline Commands & Callbacks Inventory

Dokumen ini mencatat seluruh perilaku `bot.py` sebelum refaktor modular (Fase 0). Menjadi patokan agar Fase 1 sampai Fase 3 tidak mengubah perilaku bot.

---

## 1. Pemetaan Tombol Teks (`text_map` di `handle_command()`)

| Teks input (lowercase) | Perintah tujuan |
|---|---|
| `🤖 menu` | `/menu` |
| `📊 status` | `/status` |
| `📸 screenshot` | `/ss` |
| `📷 camera` | `/cam` |
| `📹 video cam` | `/vid` |
| `🎙️ rekam 5s` | `/record 5` |
| `🔒 lock screen` | `/lock` |
| `🔓 unlock screen` | `/unlock` |
| `🌐 info ip` | `/ip` |
| `📋 get clipboard` | `/getclip` |
| `❓ help` | `/help` |
| `🔊 vol up` | `/volup` |
| `🔉 vol down` | `/voldown` |
| `📍 lokasi` | `/location` |
| `📱 cari hp` | `/carihp` |
| `🔔 bunyikan hp` | `/carihp` |

---

## 2. Daftar Perintah di `handle_command()`

| Perintah | Alias | Argumen & Default | Panggilan OS / Eksternal | Respons / Perilaku |
|---|---|---|---|---|
| `/start` | - | Tidak ada | - | Mengirim pesan selamat datang + `get_start_inline_keyboard()` (`🤖 Menu Kontrol` -> `/menu`). |
| `/help` | - | Tidak ada | - | Mengirim daftar perintah tertulis + `get_start_inline_keyboard()`. |
| `/youtube` | - | `<judul>` (wajib) | `subprocess.Popen(["xdg-open", youtube_url])` | Membuka pencarian YouTube di browser. Jika kosong, balas format penggunaan. |
| `/ss` | `/screenshot` | Tidak ada | `subprocess.run(["grim", "/tmp/telegram_ss.png"], check=True)` | Mengirim foto via `sendPhoto`, lalu menghapus file temp. |
| `/cam` | `/camera` | Tidak ada | `subprocess.run(["ffmpeg", "-f", "v4l2", "-video_size", "640x480", "-i", "/dev/video0", "-ss", "00:00:01", "-frames:v", "1", "/tmp/telegram_cam.jpg", "-y"], check=True)` | Mengambil 1 frame webcam, kirim via `sendPhoto`, lalu hapus file temp. |
| `/vid` | `/video`, `/camvideo` | `[detik]` (1-15, default `5`) | `subprocess.run(["ffmpeg", "-f", "v4l2", "-video_size", "640x480", "-i", "/dev/video0", "-t", str(duration), "/tmp/telegram_webcam.mp4", "-y"], check=True)` | Merekam video webcam, kirim via `sendVideo`, lalu hapus file temp. |
| `/record` | - | `[detik]` (1-30, default `5`) | `subprocess.run(["ffmpeg", "-f", "pulse", "-i", "default", "-t", str(duration), "/tmp/telegram_record.ogg", "-y"], check=True)` | Merekam audio mic, kirim via `sendVoice`, lalu hapus file temp. |
| `/say` | - | `[loop_count] <teks>` (maks loop `20`, default `1`, `lang="id"`) | `subprocess.Popen(["mpv", "--no-video", "--user-agent=...", ...])` | Membacakan teks via Google Translate TTS (`https://translate.google.com/translate_tts?...`). |
| `/status` | - | Tidak ada | Baca `/sys/class/power_supply/BAT0/{capacity,status}`, `/proc/meminfo`, `os.getloadavg()`, `wpctl get-volume @DEFAULT_AUDIO_SINK@`, `brightnessctl -m`, `nmcli -t -f active,ssid,signal dev wifi` | Mengirim ringkasan status + `get_status_inline_keyboard()`. |
| `/menu` | - | Tidak ada | - | Mengirim `"🤖 *MY LAPTOP* (Menu Kontrol)"` + `get_menu_inline_keyboard()`. |
| `/none` | - | Tidak ada | - | No-op (dipakai oleh tombol header kategori di menu). |
| `/health` | - | Tidak ada | Baca `/proc/uptime`, `/sys/class/thermal/thermal_zone0/temp` atau `hwmon{0,1}/temp1_input`, `shutil.disk_usage("/")` | Mengirim uptime, suhu CPU, dan pemakaian disk `/`. |
| `/ps` | `/processes` | Tidak ada | `subprocess.check_output("ps -eo pid,%cpu,%mem,comm --sort=-%cpu \| head -n 11", shell=True, text=True)` | Mengirim 10 proses teratas berdasarkan CPU. |
| `/logs` | - | Tidak ada | `subprocess.check_output("journalctl --user -u telegram-remote-bot.service -n 20 --no-pager", shell=True, text=True)` | Mengirim 20 baris log terakhir service systemd user. |
| `/mouse` | - | Tanpa argumen / `move <x> <y>` / `click` | `hyprctl cursorpos`, `hyprctl dispatch movecursor <x> <y>`, `xdotool click 1` | Menampilkan posisi kursor atau menggerakkan/klik mouse. |
| `/keyboard` | `/type` | `<teks>` / `key <tombol>` | `xdotool key <tombol>` atau `xdotool type <teks>` | Menekan tombol atau mengetik teks. |
| `/find` | - | `<nama_file>` (wajib) | `subprocess.check_output(f"find ~ -iname '*{args}*' 2>/dev/null \| head -n 15", shell=True, text=True)` | Mengirim maksimal 15 hasil pencarian file. |
| `/upload` | - | Tidak ada | - | Mengirim petunjuk upload file/foto ke `~/Downloads/TelegramBot/`. |
| `/screenrecord` | `/scr` | `[detik]` (1-30, default `5`) | `which wf-recorder`, `subprocess.run(["timeout", "--signal=SIGINT", str(duration), "wf-recorder", "-f", "/tmp/telegram_screen.mp4"])` | Merekam layar, kirim via `sendVideo`, lalu hapus file temp. |
| `/network` | - | Tidak ada | `ping -c 1 8.8.8.8`, `ip -br addr show up` | Mengirim latency ping dan daftar antarmuka aktif. |
| `/setclip` | `/copy` | `<teks>` (wajib) | `subprocess.Popen(["wl-copy"], stdin=subprocess.PIPE, text=True)` | Menyalin teks ke clipboard Wayland. |
| `/getclip` | `/paste` | Tidak ada | `subprocess.check_output(["wl-paste"], text=True)` | Membaca dan mengirim isi clipboard Wayland. |
| `/brightness` | - | Tanpa argumen / `<0-100>` | `subprocess.run(["brightnessctl", "set", f"{level}%"], check=True)` | Tanpa argumen: kirim inline keyboard (10%, 30%, 50%, 80%, 100%). Dengan argumen: atur kecerahan. |
| `/lock` | - | Tidak ada | `subprocess.Popen(["hyprlock"])` | Mengunci layar laptop. |
| `/unlock` | - | Tidak ada | `hyprctl locked`, `pgrep hyprlock`, `sudo -S -k true`, `pkill -9 hyprlock`, `hyprctl keyword ...`, `hyprctl dispatch exec hyprlock` | Meminta password via state `WAITING_PASSWORD` (Catatan: di Fase 0 perilaku inventaris dicatat apa adanya; akan dihapus di Fase 4). |
| `/volume` | - | Tanpa argumen / `<0-100>` | `wpctl set-volume @DEFAULT_AUDIO_SINK@ <scale>`, `wpctl set-mute @DEFAULT_AUDIO_SINK@ 0` | Tanpa argumen: kirim inline keyboard kontrol volume. Dengan argumen: atur volume. |
| `/mute` | - | Tidak ada | `subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1"], check=True)` | Mute audio sink default. |
| `/unmute` | - | Tidak ada | `subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"], check=True)` | Unmute audio sink default. |
| `/volup` | - | Tidak ada | `wpctl set-volume @DEFAULT_AUDIO_SINK@ 0.05+`, `wpctl get-volume @DEFAULT_AUDIO_SINK@` | Naikkan volume 5% dan tampilkan volume saat ini. |
| `/voldown` | - | Tidak ada | `wpctl set-volume @DEFAULT_AUDIO_SINK@ 0.05-`, `wpctl get-volume @DEFAULT_AUDIO_SINK@` | Turunkan volume 5% dan tampilkan volume saat ini. |
| `/play` | - | Tidak ada | `subprocess.run(["playerctl", "play"], check=True)` | Play media. |
| `/pause` | - | Tidak ada | `subprocess.run(["playerctl", "pause"], check=True)` | Pause media. |
| `/next` | - | Tidak ada | `subprocess.run(["playerctl", "next"], check=True)` | Next track. |
| `/prev` | - | Tidak ada | `subprocess.run(["playerctl", "previous"], check=True)` | Previous track. |
| `/beep` | - | `[normal\|alert\|camera\|success]` (default `normal`) | `subprocess.Popen(["paplay", sound_file])` | Memutar file `.oga` dari `/usr/share/sounds/freedesktop/stereo/`. |
| `/carihp` | `/ringphone`, `/bunyikanhp` | Tidak ada | `requests.post(f"https://ntfy.sh/{topic}", ...)` (jika `ntfy_topic` dikonfigurasi) | Mengirim notifikasi ntfy (jika terkonfigurasi) dan/atau pesan Find My Device + tombol URL & callback `/openfindmydevice`. |
| `/openfindmydevice` | - | Tidak ada | `subprocess.Popen(["xdg-open", "https://www.google.com/android/find"])` | Membuka Google Find My Device di browser laptop. |
| `/notify` | - | `[judul] \| <pesan>` atau `<pesan>` | `subprocess.run(["notify-send", title, message, "-i", "terminal"], check=True)` | Mengirim notifikasi desktop. |
| `/wallpaper` | - | `<path_file_gambar>` (wajib) | `subprocess.run(["swww", "img", path], check=True)` | Mengubah wallpaper via `swww`. |
| `/ip` | - | Tidak ada | Socket UDP ke `10.255.255.255:1`, `requests.get("https://api.ipify.org", timeout=5)` | Mengirim IP lokal dan IP publik. |
| `/loc` | `/location` | Tidak ada | `requests.get("http://ip-api.com/json", timeout=10)` | Mengirim detail lokasi + koordinat via `sendLocation`. |
| `/ls` | - | `[path]` (default `~`) | `os.listdir`, `os.path.isdir`, `os.path.getsize` | Menampilkan daftar folder & file (maks 50 item). |
| `/download` | - | `<path_file>` (wajib) | `os.path.exists`, `os.path.isdir` | Mengirim file via `sendDocument`. |
| `/suspend` | - | Tidak ada | `subprocess.run(["systemctl", "suspend"])` | Menidurkan laptop setelah jeda 1 detik. |
| `/reboot` | - | Tidak ada | `subprocess.run(["systemctl", "reboot"])` | Me-reboot laptop setelah jeda 1 detik. |
| `/shutdown` | - | Tidak ada | `subprocess.run(["systemctl", "poweroff"])` | Mematikan laptop setelah jeda 1 detik. |
| `/cmd` | - | `<perintah terminal>` (wajib) | `subprocess.check_output(args, shell=True, text=True, stderr=subprocess.STDOUT, timeout=15)` | Menjalankan perintah shell dan mengirim output (dipotong 4000 karakter). |
| (lainnya) | - | - | - | Balas `"❓ Perintah tidak dikenal. Ketik `/help` untuk bantuan."` |

---

## 3. Callback Tombol Inline (`callback_data`)

### `get_start_inline_keyboard()`
- `🤖 Menu Kontrol` -> `/menu`

### `get_status_inline_keyboard()`
- `📸 Screenshot` -> `/ss`
- `📷 Camera` -> `/cam`
- `📹 Video Cam` -> `/vid`
- `📍 Lokasi` -> `/location`
- `📱 Cari HP` -> `/carihp`
- `🔇 Mute` -> `/mute`
- `🔒 Lock` -> `/lock`
- `🔓 Unlock` -> `/unlock`
- `🔄 Refresh Status` -> `/status`

### `get_menu_inline_keyboard()`
- Header kategori (non-interaktif): `/none`
- System: `/status`, `/health`, `/ps`, `/logs`, `/brightness`, `/location`
- Control & Audio: `/mouse`, `/keyboard`, `/getclip`, `/volume`, `/mute`, `/say`
- Media Controls: `/prev`, `/play`, `/next`, `/youtube`, `/beep`, `/carihp`
- Files & Utils: `/ls`, `/find`, `/download`, `/upload`, `/wallpaper`, `/cmd`
- Media Capture: `/ss`, `/cam`, `/vid`, `/record`, `/screenrecord`
- Network & Power: `/network`, `/ip`, `/lock`, `/unlock`, `/suspend`, `/reboot`, `/shutdown`

### Keyboard Inline Khusus di `handle_command()`
- `/brightness` (tanpa argumen): `/brightness 10`, `/brightness 30`, `/brightness 50`, `/brightness 80`, `/brightness 100`
- `/volume` (tanpa argumen): `/mute`, `/voldown`, `/volup`, `/unmute`, `/volume 20`, `/volume 50`, `/volume 80`, `/volume 100`
- `/carihp`: URL `https://www.google.com/android/find`, callback `/openfindmydevice`

---

## 4. Handler Non-Perintah di `main()` & Background Loop

- **Upload dokumen** (`message["document"]`): unduh ke `~/Downloads/TelegramBot/<file_name>`.
- **Upload foto dengan caption `/wallpaper`**: unduh ke `~/Pictures/wallpapers/telegram_wallpaper.jpg`, jalankan `subprocess.run(["swww", "img", dest_path], check=True)`.
- **Upload foto tanpa caption `/wallpaper`**: unduh ke `~/Downloads/TelegramBot/photo_<timestamp>.jpg`.
- **State `WAITING_PASSWORD`**: memanggil `handle_password_input()` dan menghapus pesan password + prompt.
- **Non-owner**: mengirim balasan `"🔒 *Akses Ditolak!*"` beserta `sender_id` (untuk pesan dan callback query).
- **`battery_monitor_loop()`**: cek tiap 60 detik `/sys/class/power_supply/BAT{0,1}`, kirim notifikasi baterai lemah (`<= 79%` dan `discharging`) dan penuh (`== 100%` dan `charging`/`full`).
- **`sigterm_handler()`**: memanggil `set_bot_status_offline()` lalu `sys.exit(0)`.
