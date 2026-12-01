PROMPT REFAKTOR LAPCTL (salin seluruh isi file ini ke AI CLI)
Sebelum mulai: taruh PRD.md dan AGENTS.md di root folder project, supaya AI membacanya.

================================================================

PERAN
Kamu engineer yang merapikan project bot Telegram remote laptop di folder kerja ini (folder `telegram-remote-bot`, file utama `bot.py`) menjadi paket Python modular bernama `lapctl`. Baca `PRD.md` dan `AGENTS.md` lebih dulu, lalu patuhi keduanya. Jika prompt ini bertentangan dengan AGENTS.md, berhenti dan tanyakan.

TUJUAN
Memecah `bot.py` menjadi `core/`, `channels/telegram/`, `drivers/`, dan `registry`, lalu menutup celah keamanan yang sudah kita identifikasi. Fase 1 sampai 3 adalah refaktor murni: perilaku bot tidak boleh berubah. Perubahan perilaku hanya boleh terjadi di Fase 0 dan Fase 4 untuk hal yang daftarnya disebut eksplisit di bawah.

BATASAN KERAS
1. Bot saat ini berjalan sebagai systemd user service `telegram-remote-bot.service` dengan token asli. JANGAN menghentikan, me-restart, atau menjalankan instance kedua dengan token asli (akan bentrok, Telegram membalas HTTP 409). Jika perlu tes live, berhenti dan minta aku yang menghentikan service dulu.
2. JANGAN menjalankan perintah yang berefek ke sistem saat bekerja: shutdown, reboot, suspend, lock, input mouse/keyboard, rekam layar/kamera/mikrofon, ubah volume atau kecerahan, ubah wallpaper. Semua panggilan OS dimock di tes.
3. JANGAN menampilkan nilai rahasia (token bot, owner ID, topic ntfy, password) di output, log, tes, atau commit. Tulis `[DISEMBUNYIKAN]` bila perlu menyebutnya.
4. JANGAN mengubah isi `config.json` asli dan jangan menghapus file apa pun tanpa izin. File yang tidak terkait bot (`tugas3.html`, `style.css`, `image.png`, `masjid.png`, folder `gedang/`) cukup dilaporkan, jangan disentuh sebelum aku setuju.
5. Setelah menyelesaikan SATU fase: jalankan verifikasi, commit, tulis laporan, lalu BERHENTI dan tunggu persetujuanku sebelum fase berikutnya.
6. Jangan menambah dependensi baru tanpa bertanya.

FORMAT LAPORAN SETIAP FASE
- Apa yang diubah (daftar file)
- Verifikasi yang dijalankan beserta ringkasan hasilnya
- Hal yang tidak bisa diverifikasi dan alasannya
- Risiko atau pertanyaan untukku

================================================================

FASE 0 — PENGAMAN (sebelum commit pertama)
Tujuan: repo bersih dan tidak ada secret yang masuk riwayat git.

1. Inventaris perilaku: buat `docs/baseline-commands.md` berisi SEMUA perintah dan callback tombol di `handle_command()` beserta alias, argumen, dan panggilan OS yang dipakai, ditulis dari kode yang ada. Ini patokan bahwa Fase 1 sampai 3 tidak mengubah perilaku.
2. Hapus nilai fallback `ntfy_topic` yang tertulis langsung di `bot.py`. Perilaku baru yang DIIZINKAN: bila `ntfy_topic` tidak ada di config, `/carihp` membalas bahwa fitur belum dikonfigurasi.
3. Buat `config.example.json` (placeholder saja) dan `.gitignore` yang mengecualikan `config.json`, `.env`, `__pycache__/`, `.venv/`, dan `*.pyc`.
4. `git init`, lalu pastikan `git status` dan `git ls-files` TIDAK memuat `config.json` atau nilai rahasia apa pun. Cari juga nilai rahasia di seluruh file yang akan di-commit.
5. Commit pertama: `chore: snapshot before refactor`.
6. Buat branch `refactor/modular`.
7. Laporkan daftar file di luar lingkup bot dan usulanmu (pindah ke folder lain atau dibiarkan). Jangan dieksekusi sebelum aku setuju.

FASE 1 — PECAH MODUL (refaktor murni)
Target struktur (src layout):

src/lapctl/
├─ __init__.py, __main__.py
├─ config.py
├─ core/            # logika perintah dan monitor baterai
├─ drivers/         # sementara satu file: linux_hyprland.py
└─ channels/telegram/  # api.py, poller.py, auth.py, handlers.py, render.py

Langkah (satu commit per langkah, bot lama tetap bisa dijalankan dari titik masuk yang sama):
1a. Pindahkan klien HTTP Telegram (`send_message`, `send_photo`, `send_video`, `send_document`, `send_voice`, `delete_message`, `getFile`, dll.) ke `channels/telegram/api.py`.
1b. Pindahkan polling loop dan otorisasi pemilik ke `poller.py` dan `auth.py`.
1c. Pindahkan logika tiap perintah dari `handle_command()` ke `core/`. Untuk sekarang boleh tetap memanggil perintah OS dari dalam core; pemindahan ke driver dilakukan di Fase 3.
1d. Pindahkan `battery_monitor_loop()` ke `core/` sebagai monitor yang memicu event, dan channel Telegram yang mengirim notifikasinya. Pertahankan juga `sigterm_handler`.
Aturan: urutan perintah, teks balasan, alias, dan nilai default harus identik dengan `docs/baseline-commands.md`.

FASE 2 — REGISTRY DAN RESULT
1. Buat `results.py`: tipe Result (Text, Image, Video, Audio, File, Buttons). Fungsi di `core/` MENGEMBALIKAN Result, tidak memanggil Telegram.
2. Buat `registry.py`: dataclass Command (name, aliases, handler, risk R/C/S/P/X, min_profile aman/standar/lengkap, capabilities). Daftarkan SEMUA perintah yang ada. Untuk fase ini semua perintah dianggap aktif seperti sekarang (profil dan penyaringan belum diberlakukan, hanya dideklarasikan).
3. `channels/telegram/render.py` memetakan Result menjadi pemanggilan `sendMessage`, `sendPhoto`, dan seterusnya. Menu tombol dan daftar `setMyCommands` dibuat dari registry, hasil tampilannya tetap sama dengan sekarang.

FASE 3 — LAPISAN DRIVER
1. Buat `drivers/base.py`: kontrak (Protocol atau ABC) untuk semua operasi OS: screenshot, rekam layar, webcam, mikrofon, lock, power, volume, mute, kecerahan, media (playerctl), mouse, keyboard, clipboard, notifikasi, wallpaper, daftar proses, info sistem.
2. Pindahkan semua pemanggilan `grim`, `wf-recorder`, `hyprctl`, `hyprlock`, `swww`, `wl-copy`, `wpctl`, `brightnessctl`, `playerctl`, `xdotool`, dan sejenisnya ke `drivers/linux_hyprland.py`. Tambahkan `detect()` dan `capabilities`.
3. Operasi yang tidak didukung driver mengembalikan `NotSupported`; core menerjemahkannya menjadi pesan ramah. Driver lain (X11, Windows) belum dibuat di fase ini.
4. Tidak ada pemanggilan OS yang tersisa di `core/` atau `channels/`. Buktikan dengan pencarian kode (grep) dan tampilkan hasilnya di laporan.

FASE 4 — KEAMANAN (perubahan perilaku yang DIIZINKAN, hanya daftar ini)
1. Hilangkan `shell=True` di `/ps`, `/logs`, `/find`, dan tempat lain; pakai list argumen dengan `timeout`. `/find` mencari di dalam `allowed_roots` saja.
2. Sandbox path untuk `/ls`, `/find`, `/download`, `/upload` (`core/paths.py`): hanya `allowed_roots` (default Downloads, Documents, Desktop, Pictures), tolak `..`, selesaikan symlink. Nama file upload dinormalisasi dengan `basename` dan sanitasi.
3. Alur konfirmasi Ya/Batal untuk `/shutdown`, `/reboot`, `/suspend`: token sekali pakai, kedaluwarsa ±30 detik, terikat ke pemilik dan perintahnya.
4. HAPUS `/unlock` sepenuhnya (jangan sisakan alur meminta password).
5. `/cmd` dinonaktifkan secara default; hanya aktif bila profil `lengkap` dipilih di config.
6. Pesan dari non-pemilik atau chat non-privat diabaikan tanpa balasan (catat ID pengirim saja). Jika `owner_id` kosong, agent menolak start dengan pesan jelas.
7. Periksa status HTTP semua respons Telegram. Tangani batas file ±50 MB: potong atau kompres video bila perlu, atau beri pesan jelas.
8. File sementara memakai `tempfile` dengan nama unik. Perintah berdurasi panjang berjalan di worker terpisah agar polling tidak terblokir.
9. Pembatasan laju (rate limit) sederhana per pemilik.
10. Pindahkan konfigurasi ke format dan lokasi baru sesuai PRD (TOML, folder konfigurasi standar OS) hanya jika langkah 1 sampai 9 sudah selesai dan lulus tes; sediakan migrasi dari `config.json` lama tanpa menampilkan isinya.

FASE 5 — TES, PAKET, DAN CI
1. Buat `pyproject.toml` dengan paket `lapctl`, Python minimal 3.11, entry point `lapctl` yang untuk sementara menjalankan bot (wizard `setup` dan `doctor` BELUM dikerjakan di prompt ini), extras `dev`.
2. Tulis tes `pytest` dengan driver dan `subprocess` dimock, plus fake Telegram API untuk tes integrasi. Wajib ada tes untuk: penolakan non-pemilik, sandbox path (termasuk `..` dan symlink), alur konfirmasi (sukses, kedaluwarsa, dipakai ulang), registry (setiap perintah punya risiko dan profil), render Result, dan penanganan `NotSupported`.
3. Konfigurasi `ruff` dan workflow GitHub Actions (lint dan tes). Jangan push apa pun.
4. Buat `SECURITY.md` dan `CONTRIBUTING.md` singkat, dan `README.md` awal yang memuat pernyataan privasi dari PRD bagian 9.2.

================================================================

MULAI dari Fase 0 saja. Setelah selesai, tampilkan laporan dan berhenti menunggu persetujuanku.
