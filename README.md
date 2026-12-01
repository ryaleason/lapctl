# Lapctl

Agent open source yang berjalan di laptop untuk mengendalikan laptop dari jarak jauh melalui Telegram (kunci layar, screenshot, kamera, kontrol media, cek status, file, dan kontrol daya) tanpa server tambahan dan tanpa membuka port jaringan masuk.

## Privasi dan Keamanan

- Pesan, screenshot, foto, dan file **melewati server Telegram**. Bot API tidak terenkripsi end-to-end. Pertimbangkan hal ini sebelum memakai fitur sensitif.
- Lapctl tidak memiliki server, akun, atau telemetri.
- Panggilan jaringan selain ke `api.telegram.org` hanya terjadi pada fitur eksternal yang diaktifkan sendiri oleh pengguna (TTS via Google Translate, geolokasi IP via `ip-api.com`, atau notifikasi `ntfy`).
- Lapctl bukan produk resmi Telegram dan nama "Telegram" tidak dipakai dalam nama proyek.

## Pemasangan Cepat

```bash
pipx install lapctl
lapctl setup
```

*(Catatan: untuk pengembangan saat ini, `lapctl` menjalankan agent menggunakan konfigurasi TOML di `~/.config/lapctl/config.toml` atau memigrasi `config.json` lama secara otomatis. Contoh konfigurasi tersedia di `config.example.toml`.)*

## Profil Izin

| Profil | Isi |
|---|---|
| `aman` | Info sistem, kontrol media/volume/kecerahan, notifikasi, lock, power (dengan konfirmasi Ya/Batal) |
| `standar` (default) | Profil aman + screenshot, webcam, rekam layar/mic, baca clipboard, `/ls`, `/find`, `/download` dalam `allowed_roots` |
| `lengkap` | Profil standar + `/mouse`, `/keyboard`, `/upload`, `/setclip`, `/cmd` |

## Daftar Perintah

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
