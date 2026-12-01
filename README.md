<p align="center">
  <img src="docs/image.png" alt="Lapctl" width="640" />
</p>

Agent open source yang berjalan di laptop untuk mengendalikan laptop dari jarak jauh melalui Telegram (kunci layar, screenshot, kamera, kontrol media, cek status, file, dan kontrol daya) tanpa server tambahan dan tanpa membuka port jaringan masuk.

## Privasi dan Keamanan

- **100% Open Source ([Lisensi MIT](LICENSE)):** seluruh kode sumber terbuka dan dapat diperiksa/diaudit oleh siapa saja.
- **Berjalan di laptop lokal masing-masing:** agent ini berjalan langsung di laptop/PC milik kamu sendiri menggunakan bot Telegram milikmu sendiri, **bukan di server milik developer**. Developer tidak memiliki akses ke token, perintah, file, maupun laptop kamu.
- Pesan, screenshot, foto, dan file **melewati server Telegram**. Bot API tidak terenkripsi end-to-end. Pertimbangkan hal ini sebelum memakai fitur sensitif.
- Lapctl tidak memiliki server, akun, atau telemetri.
- Panggilan jaringan selain ke `api.telegram.org` hanya terjadi pada fitur eksternal yang diaktifkan sendiri oleh pengguna (TTS via Google Translate, geolokasi IP via `ip-api.com`, atau notifikasi `ntfy`).
- Lapctl bukan produk resmi Telegram dan nama "Telegram" tidak dipakai dalam nama proyek.

## Prasyarat

- **Python 3.11** atau lebih baru
- **OS:** Linux (Wayland/Hyprland) dan **Windows 10/11** (driver X11 & macOS direncanakan berikutnya)
- **pipx** (tool untuk menginstal aplikasi CLI Python secara terisolasi tanpa mengganggu Python sistem)

### Cara Pasang `pipx`

**Linux:**
- **Arch Linux:**
  ```bash
  sudo pacman -S python-pipx
  pipx ensurepath
  ```
- **Ubuntu / Debian:**
  ```bash
  sudo apt update && sudo apt install pipx
  pipx ensurepath
  ```
- **Fedora:**
  ```bash
  sudo dnf install pipx
  pipx ensurepath
  ```
*(Setelah `pipx ensurepath`, tutup dan buka terminal baru, atau jalankan `source ~/.bashrc` / `source ~/.zshrc`.)*

**Windows (PowerShell):**
```powershell
python -m pip install --user pipx
python -m pipx ensurepath
```
*(Alternatif jika memakai Scoop: `scoop install pipx`. Setelah selesai, tutup lalu buka kembali PowerShell agar `PATH` aktif.)*

## Cara Instalasi

### Opsi 1: Via `pipx` (Direkomendasikan)

```bash
pipx install lapctl
```

Untuk memperbarui ke versi terbaru nanti:

```bash
pipx upgrade lapctl
```

### Opsi 2: Dari Source (`git clone`)

```bash
git clone https://github.com/ryaleason/lapctl.git
cd lapctl
python3 -m venv .venv
source .venv/bin/activate
pip install .
```

## Setup Awal (Kurang dari 3 Menit)

1. **Buat bot Telegram:** buka [@BotFather](https://t.me/BotFather) di Telegram, kirim `/newbot`, lalu salin **Bot Token** yang diberikan.
2. **Jalankan wizard setup:**
   ```bash
   lapctl setup
   ```
   Wizard akan memandu kamu:
   - Memasukkan **Bot Token** (input disembunyikan) dan memvalidasinya otomatis.
   - Mendeteksi **Owner ID** secara otomatis: kamu cukup mengirim pesan apa saja ke bot barumu dari chat privat Telegram.
   - Memilih profil izin (`aman`, `standar`, atau `lengkap`), bahasa, dan nama perangkat.
   - Menyimpan konfigurasi ke `~/.config/lapctl/config.toml` dengan izin terbatas (`0600`).
   - Memasang auto-start `systemd --user` (`lapctl.service`) agar bot berjalan otomatis saat login.
3. **Cek dependensi alat OS:**
   ```bash
   lapctl doctor
   ```
   Perintah ini memeriksa alat seperti `grim`, `ffmpeg`, `wf-recorder`, `hyprlock`, `wpctl`, `brightnessctl`, `playerctl`, `wl-clipboard`, `swww`, `notify-send`, `xdotool`, dan `mpv`, beserta saran instalasinya jika ada yang kurang.

## Perintah CLI

| Perintah | Fungsi |
|---|---|
| `lapctl setup` | Wizard pemasangan & konfigurasi awal |
| `lapctl doctor` | Cek Python, driver aktif, dan dependensi alat OS |
| `lapctl start` | Jalankan agent di foreground |
| `lapctl stop` / `restart` | Hentikan atau mulai ulang service systemd user |
| `lapctl status` | Cek status service dan koneksi ke Telegram |
| `lapctl logs` | Lihat log terbaru dari service |
| `lapctl config` | Lihat atau ubah pengaturan (`--change-token`, `--profile`, `--language`, `--device-name`, `--ntfy-topic`) |
| `lapctl uninstall` | Hapus service dan file konfigurasi |
| `lapctl --version` | Tampilkan versi |

## Profil Izin

| Profil | Isi |
|---|---|
| `aman` | Info sistem, kontrol media/volume/kecerahan, notifikasi, lock, power (dengan konfirmasi Ya/Batal) |
| `standar` (default) | Profil aman + screenshot, webcam, rekam layar/mic, baca clipboard, `/ls`, `/find`, `/download` dalam `allowed_roots` |
| `lengkap` | Profil standar + `/mouse`, `/keyboard`, `/upload`, `/setclip`, `/cmd` |

## Daftar Perintah Telegram

`/menu` menampilkan menu kategori ringkas dengan nama perangkat (`device_name`) dan otomatis menghapus pesan tombol sebelumnya saat berpindah kategori atau menekan tombol konfirmasi agar riwayat chat tetap bersih.

<p align="center">
  <img src="docs/menu-preview.jpg" alt="Tampilan Menu Lapctl di Telegram" width="480" />
</p>

| Kategori | Perintah | Risiko | Profil minimum |
|---|---|---|---|
| Navigasi | `/start`, `/help`, `/menu` | R | aman |
| Info | `/status`, `/health`, `/ps`, `/network`, `/ip`, `/logs` | R | aman |
| Power | `/lock` | C | aman |
| Power | `/suspend`, `/reboot`, `/shutdown` (wajib konfirmasi) | P | aman |
| Audio/Media | `/volume`, `/mute`, `/unmute`, `/volup`, `/voldown`, `/play`, `/pause`, `/next`, `/prev`, `/beep` | C | aman |
| Layar | `/brightness`, `/notify` | C | aman |
| Capture | `/ss`, `/cam`, `/vid`, `/screenrecord`, `/record` | S | standar |
| File | `/ls`, `/find`, `/download` (hanya `allowed_roots`) | S | standar |
| Clipboard | `/getclip` | S | standar |
| Browser & Tampilan | `/youtube`, `/wallpaper` | C | standar |
| Eksternal | `/say`, `/loc`, `/carihp` | S | standar |
| Input & File | `/mouse`, `/keyboard`, `/upload`, `/setclip` | X | lengkap |
| Shell | `/cmd` | X | lengkap |

## Pengembangan

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
ruff check . && ruff format --check .
pytest -q
```
