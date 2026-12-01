# Lapctl — Product Requirements Document

Versi 0.1 (draf) · 1 Desember 2026 · Pemilik: Gabyrrr

---

## 1. Ringkasan

**Lapctl** adalah agent open source yang berjalan di laptop dan membuat laptop bisa dikendalikan dari Telegram: matikan, kunci, screenshot, kamera, kontrol media, cek status, dan lainnya.

- Tanpa server, tanpa buka port, tanpa domain. Biaya $0.
- Jalan di WiFi mana pun, karena laptop hanya membuat koneksi **keluar** ke Telegram (long polling).
- Dipasang dengan tiga langkah: `pipx install lapctl`, `lapctl setup`, selesai.

**Asal-usul.** Lapctl berawal dari bot pribadi Python satu file (±1.567 baris) yang sudah berjalan di Arch Linux + Hyprland (Wayland) sebagai systemd user service. Proyek ini merapikannya menjadi produk yang aman, modular, dan bisa dipakai orang lain di berbagai sistem operasi.

## 2. Tujuan dan non-tujuan

### Tujuan

| ID | Tujuan |
|---|---|
| G1 | Pemasangan di bawah 3 menit, tanpa edit file manual. |
| G2 | Aman secara default: whitelist pemilik wajib, konfirmasi untuk perintah destruktif, perintah berbahaya mati. |
| G3 | Berjalan di Linux, Windows, dan macOS lewat lapisan driver. Fitur yang tidak didukung disembunyikan, bukan error. |
| G4 | Kode modular (core, channel Telegram, driver) sehingga channel lain bisa ditambah kelak tanpa menulis ulang. |
| G5 | Mudah dikontribusi: dokumentasi jelas, tes, dan aturan kontribusi. |

### Non-tujuan (versi 1)

- Tidak ada relay server, web dashboard, atau aplikasi Android. Keputusan: **Telegram saja**.
- Bukan remote desktop real-time atau streaming layar.
- Satu bot = satu laptop = satu pemilik. Tanpa multi-user dan tanpa dukungan grup.
- Tanpa akun, cloud, atau telemetri milik Lapctl.
- Tidak ada akses jaringan masuk ke laptop.
- Tidak ada perintah yang meminta password atau sudo lewat chat (`/unlock` pada bot lama **dihapus**).

## 3. Pengguna dan skenario

**Persona**

- **Pengguna biasa-teknis** (mahasiswa, pekerja): nyaman dengan terminal dasar, ingin mematikan atau mengecek laptop dari HP tanpa belajar tool rumit.
- **Developer/tinkerer**: pakai Linux, ingin kontrol lebih, siap menulis driver atau perintah tambahan.

**Skenario utama**

1. Lupa mematikan laptop di kampus, matikan dari HP.
2. Butuh file dari laptop di rumah, ambil lewat `/download`.
3. Ingin tahu apa yang tampil di layar atau di sekitar laptop (`/ss`, `/cam`).
4. Kontrol musik dan volume dari jauh.
5. Dapat notifikasi saat baterai hampir habis atau penuh.

## 4. Prinsip produk

1. **Aman sebelum nyaman.** Default yang aman, risiko dijelaskan terang.
2. **Nol konfigurasi manual.** Semua lewat `lapctl setup`.
3. **Gagal dengan pesan jelas.** "Webcam tidak ditemukan di laptop ini", bukan stack trace.
4. **Tanpa kejutan.** Transparan soal data yang melewati Telegram dan layanan pihak ketiga.
5. **Ringan.** Dependensi minimal, pemakaian CPU dan memori idle rendah.

## 5. Fitur

### 5.1 Profil izin

Pengguna memilih satu profil saat `setup` dan bisa mengubahnya lewat `lapctl config`.

| Profil | Isi | Catatan |
|---|---|---|
| **aman** | Info sistem, kontrol media/volume/kecerahan, notifikasi, lock, power (dengan konfirmasi) | Tidak ada perintah yang membaca data privasi |
| **standar** (default) | Profil aman + screenshot, webcam, rekam layar/mic, baca clipboard, ls/find/download di folder yang diizinkan | Perintah eksternal tetap mati sampai diaktifkan |
| **lengkap** | Profil standar + mouse/keyboard, upload file, tulis clipboard, `/cmd` (shell) | Peringatan eksplisit saat dipilih |

### 5.2 Katalog perintah

Tingkat risiko: **R** baca info · **C** kontrol reversibel · **S** sensitif/privasi · **P** power (wajib konfirmasi) · **X** berbahaya.

| Kategori | Perintah | Risiko | Profil minimum |
|---|---|---|---|
| Navigasi | `/start`, `/help`, `/menu` | R | aman |
| Info | `/status`, `/health`, `/ps`, `/network`, `/ip`, `/logs` | R | aman |
| Power | `/lock` | C | aman |
| Power | `/suspend`, `/reboot`, `/shutdown` | P | aman |
| Audio/media | `/volume`, `/mute`, `/unmute`, `/volup`, `/voldown`, `/play`, `/pause`, `/next`, `/prev`, `/beep` | C | aman |
| Layar | `/brightness`, `/notify` | C | aman |
| Capture | `/ss`, `/cam`, `/vid`, `/screenrecord`, `/record` | S | standar |
| File | `/ls`, `/find`, `/download` (hanya folder yang diizinkan) | S | standar |
| Clipboard | `/getclip` | S | standar |
| Browser | `/youtube` | C | standar |
| Tampilan | `/wallpaper` (jika driver mendukung) | C | standar |
| Input | `/mouse`, `/keyboard` | X | lengkap |
| File | `/upload` | X | lengkap |
| Clipboard | `/setclip` | X | lengkap |
| Shell | `/cmd` | X | lengkap (nonaktif default) |
| Eksternal (opt-in) | `/say` (Google TTS), `/loc` (geolokasi IP), `/carihp` (ntfy) | S | standar + diaktifkan di config |

**Dihapus dari bot lama:** `/unlock` (mengirim password sudo lewat chat tidak bisa dibuat aman).

### 5.3 Perilaku umum

- **Menu tombol** sebagai antarmuka utama, ditambah daftar perintah otomatis lewat `setMyCommands`.
- **Konfirmasi tombol Ya/Batal** untuk perintah tipe P. Token konfirmasi kedaluwarsa (±30 detik) dan terikat ke pemilik.
- **Notifikasi baterai** dengan ambang yang bisa diatur. Default: baterai rendah 20% dan penuh 100%.
- **Batas file Telegram:** bot hanya bisa mengirim file sampai ±50 MB dan mengunduh file sampai ±20 MB. Lapctl memotong durasi atau mengompres video bila perlu, dan memberi pesan jelas bila tetap terlalu besar.
- **Perintah lama tidak memblokir.** Perintah berdurasi panjang berjalan di worker terpisah, loop polling tetap responsif.
- **Bahasa:** Indonesia dan Inggris lewat katalog i18n.
- **Judul menu** memuat `device_name` agar pengguna yang menjalankan beberapa bot bisa membedakan laptopnya.

### 5.4 Dukungan platform

| Tahap | Platform | Status |
|---|---|---|
| Rilis 0.1 | Linux Wayland/Hyprland | Fitur sudah ada, dipindah ke driver |
| Rilis 0.2 | Linux X11 (driver generik), Windows | Direncanakan |
| Kemudian | macOS | Kontribusi komunitas |

`lapctl doctor` memeriksa kemampuan tiap driver di OS pengguna dan menyarankan perintah instalasi dependensi yang kurang.

## 6. Alur `lapctl setup`

1. **Pemeriksaan awal:** versi Python, deteksi OS dan driver, cek apakah sudah ada konfigurasi (tawarkan ubah/ulang).
2. **Panduan membuat bot:** instruksi singkat di terminal (buka `t.me/BotFather`, kirim `/newbot`, salin token).
3. **Input token** (disembunyikan saat mengetik). Validasi langsung lewat `getMe`. Jika salah, jelaskan dan minta ulang.
4. **Bersihkan webhook** (`deleteWebhook`) agar long polling bisa berjalan.
5. **Deteksi pemilik otomatis:** tampilkan "Kirim pesan apa saja ke @namabot sekarang". Tunggu pesan pertama dari **chat privat**, tampilkan `@username` dan ID, lalu minta konfirmasi di terminal sebelum disimpan sebagai pemilik.
6. **Pilih profil izin** (aman / standar / lengkap) dengan penjelasan satu baris tiap pilihan.
7. **Pilih bahasa** dan `device_name`.
8. **Simpan konfigurasi** di lokasi standar OS dengan izin file terbatas.
9. **Pasang auto-start:** systemd user service (Linux), Task Scheduler (Windows), launchd (macOS).
10. **Tes akhir:** bot mengirim "Terhubung ✅" ke Telegram pemilik. Tampilkan ringkasan dan perintah berikutnya.

**Penanganan error**

| Kondisi | Respons |
|---|---|
| Token tidak valid | Pesan jelas, minta ulang |
| Bot sudah dipoll proses lain (HTTP 409) | Jelaskan ada instance lain, tawarkan menghentikannya |
| Tidak ada pesan masuk dalam 2 menit | Tawarkan ulang atau batal |
| Tidak ada internet | Pesan jelas, tidak menyimpan setengah konfigurasi |
| Auto-start gagal dipasang | Konfigurasi tetap tersimpan, tampilkan cara menjalankan manual (`lapctl start`) |

## 7. Perintah CLI

| Perintah | Fungsi |
|---|---|
| `lapctl setup` | Wizard pemasangan awal |
| `lapctl start` | Jalankan di foreground (untuk debug) |
| `lapctl stop` / `restart` | Hentikan atau mulai ulang service |
| `lapctl status` | Status service dan koneksi ke Telegram |
| `lapctl logs` | Lihat log terbaru |
| `lapctl doctor` | Cek dependensi dan kemampuan per fitur |
| `lapctl config` | Lihat atau ubah pengaturan (profil, bahasa, folder diizinkan, fitur eksternal) |
| `lapctl uninstall` | Hapus service dan konfigurasi sampai bersih |
| `lapctl --version` | Versi |

## 8. Arsitektur

```
Telegram (channel)  ──>  Command Registry  ──>  Core  ──>  Drivers
  api / poller /           nama, risiko,         hasil       linux_hyprland
  auth / render            profil, kemampuan     terstruktur linux_x11 / windows / ...
```

**Prinsip**

- `core/` tidak mengenal Telegram dan tidak memanggil OS langsung. Fungsinya menerima argumen terstruktur dan mengembalikan **Result** (teks, gambar, video, audio, berkas, tombol).
- `channels/telegram/` menangani transport, otorisasi, dan merender Result menjadi `sendMessage`, `sendPhoto`, dan seterusnya.
- `drivers/` adalah satu-satunya tempat yang memanggil perintah/API khusus OS.
- **Command registry** mendeklarasikan tiap perintah sekali: nama, alias, handler, risiko, profil minimum, kemampuan driver yang dibutuhkan. Menu dan daftar perintah Telegram dibuat dari registry ini.

**Struktur repo**

```
lapctl/
├─ src/lapctl/
│  ├─ cli.py            # lapctl setup | start | doctor | ...
│  ├─ config.py
│  ├─ registry.py
│  ├─ results.py
│  ├─ i18n/             # id.toml, en.toml
│  ├─ core/             # logika perintah, monitor baterai, sandbox path
│  ├─ drivers/          # base.py, linux_hyprland.py, linux_x11.py, windows.py
│  └─ channels/telegram/  # api.py, poller.py, auth.py, handlers.py, render.py
├─ tests/
├─ docs/
├─ AGENTS.md  PRD.md  SECURITY.md  CONTRIBUTING.md  README.md
└─ pyproject.toml
```

## 9. Keamanan dan privasi

### 9.1 Model ancaman

| Ancaman | Mitigasi |
|---|---|
| Token bot bocor | Disimpan di file dengan izin terbatas, tidak pernah masuk log atau repo. Panduan mencabut token lewat @BotFather. |
| Orang lain mengirim perintah ke bot | Whitelist owner ID wajib. Agent menolak start bila kosong. Pesan dari non-owner atau bukan chat privat diabaikan (hanya dicatat tanpa isi). |
| Command injection | Tanpa `shell=True` untuk input apa pun. Argumen selalu berupa list dengan timeout. |
| Path traversal dan akses file bebas | Semua path lewat sandbox: hanya `allowed_roots`, tolak `..`, selesaikan symlink. Nama file upload dinormalisasi. |
| Tombol konfirmasi dipakai ulang | Token konfirmasi sekali pakai, kedaluwarsa, terikat ke pemilik dan perintahnya. |
| Perintah berbahaya aktif tanpa sadar | `/cmd`, input, dan upload hanya di profil lengkap, dengan peringatan. |
| Spam atau penyalahgunaan | Pembatasan laju (rate limit) per pemilik. |
| Laptop dipakai pencuri setelah bot aktif | `lapctl stop`, cabut token lewat BotFather, panduan di SECURITY.md. |

### 9.2 Pernyataan privasi (wajib di README)

- Pesan, screenshot, foto, dan file **melewati server Telegram**. Bot API tidak terenkripsi end-to-end. Pengguna harus tahu ini sebelum memakai fitur sensitif.
- Lapctl tidak punya server, akun, atau telemetri.
- Panggilan jaringan selain `api.telegram.org` hanya terjadi pada fitur eksternal yang diaktifkan sendiri oleh pengguna (TTS, geolokasi IP, ntfy).
- Lapctl bukan produk resmi Telegram dan nama "Telegram" tidak dipakai dalam nama proyek.

### 9.3 Audit

Log aktivitas lokal (perintah dan waktu, tanpa isi sensitif) untuk `lapctl logs`.

## 10. Konfigurasi dan penyimpanan

- Lokasi standar OS: `~/.config/lapctl/` (Linux), `%APPDATA%\lapctl\` (Windows), `~/Library/Application Support/lapctl/` (macOS).
- Izin file konfigurasi dibatasi ke pemilik (0600 di Linux/macOS).
- Format TOML. Contoh:

```toml
[telegram]
bot_token = '<diisi oleh setup>'
owner_id = 0                    # diisi oleh setup, 0 = agent menolak start

[general]
device_name = 'My Laptop'
language = 'id'
profile = 'standar'

[files]
allowed_roots = ['~/Downloads', '~/Documents', '~/Desktop', '~/Pictures']

[battery]
notify_low = 20
notify_full = true

[external]
tts = false
geoip = false
ntfy_topic = ''
```

Repo hanya memuat `config.example.toml`. Konfigurasi asli tidak pernah ada di repo.

## 11. Distribusi

| Jalur | Untuk | Catatan |
|---|---|---|
| `pipx install lapctl` | Pengguna umum | Jalur utama |
| `git clone` + `pip install -e .` | Developer | Hasil sama dengan jalur utama |
| Installer satu baris (curl / PowerShell) | Pemasangan cepat | Setelah rilis stabil, sediakan cara memeriksa skrip |
| AUR | Pengguna Arch | Setelah proyek stabil |
| Biner mandiri (.exe) | Windows tanpa Python | Lewat GitHub Releases |

Dependensi dibuat seminimal mungkin. Fitur opsional (media, input) berupa extras, misalnya `pipx install 'lapctl[media]'`.

## 12. Kebutuhan non-fungsional

- **Keandalan:** reconnect otomatis saat internet putus, restart otomatis oleh service manager.
- **Performa:** idle hemat CPU dan memori, polling tidak diblokir perintah panjang.
- **Kompatibilitas:** Python 3.11 atau lebih baru.
- **Kemampuan diuji:** tes tidak pernah menjalankan perintah sistem sungguhan (semua dimock), ada fake Telegram API untuk tes integrasi.
- **Dokumentasi:** README dengan GIF demo tiga langkah, SECURITY.md, CONTRIBUTING.md.

## 13. Roadmap

| Milestone | Isi | Kriteria selesai |
|---|---|---|
| **M0 — Bersih-bersih** | git init, `.gitignore`, contoh konfigurasi, hapus nilai pribadi dari kode, pisahkan file di luar proyek | Tidak ada secret di repo atau riwayat git |
| **M1 — Refaktor** | Pecah `bot.py` jadi core, channel Telegram, driver, registry. Perilaku tidak berubah | Semua perintah lama berfungsi sama di Linux Hyprland |
| **M2 — Keamanan** | Sandbox path, konfirmasi, hapus `shell=True`, hapus `/unlock`, cek status HTTP, file temp unik | Daftar ancaman 9.1 tertutup dan teruji |
| **M3 — Paket dan setup** | `pyproject.toml`, entry point, `setup`, `doctor`, auto-start Linux, i18n | Instalasi bersih lewat pipx berhasil dalam 3 menit |
| **M4 — Rilis 0.1.0** | README, SECURITY.md, CI, rilis PyPI dan GitHub | Pengguna lain berhasil memasang dari nol |
| **M5 — Lintas platform** | Driver Linux X11 dan Windows, auto-start Windows | Fitur inti jalan di Windows |

## 14. Metrik keberhasilan

- Pengguna baru selesai `setup` dalam kurang dari 3 menit.
- Nol secret ikut ter-publish.
- Fitur inti (status, power, screenshot, media) berjalan di setidaknya dua OS pada rilis 0.2.
- Kontributor luar berhasil menambah satu perintah atau driver mengikuti AGENTS.md.

## 15. Risiko

| Risiko | Dampak | Penanganan |
|---|---|---|
| Fitur sensitif disalahgunakan jika token bocor | Tinggi | Whitelist, profil izin, konfirmasi, panduan cabut token |
| Bot Telegram bisa dilarang atau dibatasi | Sedang | Arsitektur channel modular sehingga channel lain bisa ditambah |
| Driver per OS memakan waktu | Sedang | Rilis bertahap, tandai fitur tidak didukung |
| Instalasi gagal karena dependensi sistem | Sedang | `doctor` dengan saran perintah per distro |
| Klaim keamanan berlebihan | Tinggi | Pernyataan privasi jujur di README |

## 16. Pertanyaan terbuka

1. **Lisensi:** MIT/Apache-2.0 (bebas dipakai) atau AGPL-3.0 (turunan harus tetap terbuka)? Belum diputuskan.
2. **Bahasa default** README dan pesan bot: Indonesia atau Inggris?
3. **Penyimpanan token:** cukup file berizin terbatas, atau tambahkan opsi keyring OS?
4. **Rilis 0.1** hanya Linux (Hyprland), atau tunggu driver X11 dan Windows?
5. **Multi-laptop:** cukup satu bot per laptop, atau perlu dukungan beberapa laptop dalam satu bot di versi berikutnya?
