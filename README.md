# Telegram Remote Laptop Bot

Bot Telegram ini memungkinkan Anda untuk mengontrol laptop Arch Linux (Hyprland) Anda dari jarak jauh lewat chat Telegram secara aman.

## Fitur Utama & Perintah

- 📺 `/youtube <judul>` - Membuka browser Chrome/Brave dan mencari/memutar video.
- 📸 `/ss` atau `/screenshot` - Mengambil screenshot layar laptop (`grim`) dan mengirimkannya kembali ke chat Telegram.
- 📷 `/cam` atau `/camera` - Mengambil foto menggunakan webcam laptop (`ffmpeg`) dan mengirimkannya ke chat Telegram.
- 📹 `/vid` atau `/video` - Merekam video dari webcam laptop (1-15 detik, default 5 detik) dan mengirimkan file `.mp4` ke obrolan Telegram (seperti live camera).
- 🎙️ `/record <detik>` - Merekam suara dari mikrofon laptop (1-30 detik, default 5 detik) dan mengirimkan hasilnya kembali sebagai voice note.
- 🗣️ `/say [id|en] [loop_count] <teks>` - Membacakan teks suara di laptop speaker (Text-to-Speech) menggunakan Google Translate TTS (dimainkan via `mpv`). Maksimal loop 20 kali.
- 📊 `/status` - Menampilkan sisa baterai, penggunaan RAM, load CPU, volume suara, kecerahan layar, dan SSID WiFi yang terhubung.
- 💡 `/brightness <0-100>` - Mengatur tingkat kecerahan layar laptop (`brightnessctl`).
- 🔒 `/lock` - Mengunci layar laptop (`hyprlock`).
- 🔊 `/volume <0-100>` - Mengatur volume suara laptop (`wpctl`).
- 🔇 `/mute` | `/unmute` - Mematikan atau mengaktifkan kembali volume suara laptop.
- 🎵 `/play` | `/pause` | `/next` | `/prev` - Kontrol musik/video (`playerctl`).
- 🔔 `/beep <normal|alert|camera|success>` - Memutar suara notifikasi di laptop (sangat membantu jika laptop terselip/hilang di dalam kamar).
- 📱 `/carihp` atau `/ringphone` - Membunyikan HP Android dari jarak jauh dengan suara alarm keras (menembus mode hening via ntfy, aman tanpa mengganggu e-wallet/m-banking).
- 💬 `/notify [judul] | <pesan>` - Mengirim notifikasi desktop pop-up (toast notification) ke layar laptop (`notify-send`).
- 🖼️ `/wallpaper <path>` - Mengubah wallpaper laptop secara langsung (`swww img`).
- 🌐 `/ip` - Menampilkan alamat IP lokal dan IP publik laptop.
- 📍 `/loc` atau `/location` - Melacak lokasi laptop Anda berdasarkan IP Geolocation dan mengirimkannya sebagai peta interaktif di Telegram.
- 📂 `/ls <path>` - Menampilkan daftar file dan folder di direktori tertentu (default: home directory).
- 📄 `/download <path>` - Mengunduh file dari laptop secara langsung ke Telegram.
- 📥 **Upload File/Foto** - Kirim file atau foto langsung ke obrolan Telegram dengan bot, dan file tersebut akan disimpan secara otomatis ke folder `~/Downloads/TelegramBot/` di laptop Anda.
- 🖼️ **Upload Foto dengan caption `/wallpaper`** - Cukup kirim foto dan beri caption `/wallpaper` untuk mengganti wallpaper laptop Anda secara otomatis!
- ⚡ `/suspend` | `/reboot` | `/shutdown` - Kontrol daya laptop (tidur, restart, atau matikan).
- 🐚 `/cmd <perintah>` - Menjalankan perintah terminal apa pun (CLI) dan melihat outputnya.

---

## Langkah Setup & Konfigurasi

### Langkah 1: Buat Bot Telegram & Dapatkan Token
1. Buka Telegram, cari akun resmi **@BotFather**.
2. Kirim pesan `/newbot`.
3. Masukkan nama bot Anda (misal: `My Remote Laptop`) dan username bot Anda (misal: `my_remote_laptop_bot` - harus diakhiri dengan kata `bot`).
4. **@BotFather** akan mengirimkan pesan berisi **HTTP API Access Token**. Salin token tersebut.

### Langkah 2: Isi Token ke `config.json`
1. Buka file `config.json` (salin dari `config.example.json` jika belum ada).
2. Tempel token bot Anda pada nilai `"bot_token"`.
3. Biarkan `"allowed_user_id"` bernilai `0` atau `1` untuk sementara.

### Langkah 3: Cari Tahu Telegram User ID Anda & Daftarkan
Untuk keamanan agar tidak ada orang lain yang bisa mengontrol laptop Anda, bot ini hanya merespons ID Anda.
1. Jalankan bot secara manual melalui terminal:
   ```bash
   python3 bot.py
   ```
2. Buka Telegram, cari username bot Anda yang baru dibuat, lalu kirim pesan apa saja (misal: `halo`).
3. Bot akan mengirimkan pesan balasan berisi pesan akses ditolak dan menampilkan **Telegram User ID Anda**.
4. Salin angka ID tersebut, buka kembali `config.json`, lalu tempel angka tersebut di `"allowed_user_id"`.
5. Hentikan bot di terminal dengan menekan `Ctrl+C`.

---

## Cara Menjalankan Bot di Latar Belakang (Background Service)

Agar bot ini berjalan otomatis saat laptop Anda menyala dan Anda login (tanpa perlu membuka terminal secara manual), saya telah menyiapkan service systemd user:

1. Muat ulang konfigurasi systemd user:
   ```bash
   systemctl --user daemon-reload
   ```
2. Aktifkan dan jalankan bot:
   ```bash
   systemctl --user enable --now telegram-remote-bot.service
   ```

Sekarang bot Anda akan selalu aktif di latar belakang dan siap menerima perintah dari HP Anda kapan saja!

### Perintah Berguna untuk Service:
- **Melihat Log/Status Bot:** `systemctl --user status telegram-remote-bot.service`
- **Merestart Bot:** `systemctl --user restart telegram-remote-bot.service`
- **Menghentikan Bot:** `systemctl --user stop telegram-remote-bot.service`
