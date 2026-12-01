# AGENTS.md — Panduan untuk AI agent di repo Lapctl

Dokumen ini wajib dibaca sebelum mengubah apa pun. Rencana produk lengkap ada di `PRD.md`.

## Tentang proyek

**Lapctl** adalah agent open source yang berjalan di laptop dan dikendalikan lewat Telegram (matikan, kunci, screenshot, kamera, media, dll). Tanpa server: laptop hanya melakukan koneksi keluar ke `api.telegram.org` (long polling). Dipasang lewat `pipx install lapctl` dan `lapctl setup`.

Asalnya dari bot pribadi satu file (`bot.py`, ±1.567 baris) di Arch Linux + Hyprland. Repo ini merapikannya menjadi paket modular dan aman untuk publik.

## Aturan keras (tidak boleh dilanggar)

1. **Secret tidak boleh bocor.** Jangan commit, cetak, atau log token bot, owner ID, topic ntfy, password, atau path pribadi. Repo hanya berisi `config.example.toml`. Cek `git status` dan `git diff --staged` sebelum commit.
2. **Dilarang `shell=True`** dengan input apa pun yang berasal dari pengguna. Pakai `subprocess.run([...])` berupa list argumen, dengan `timeout`.
3. **Batas lapisan:**
   - `core/` tidak boleh meng-import `channels/` dan tidak memanggil OS langsung.
   - `channels/` tidak memanggil OS langsung.
   - Semua pemanggilan perintah atau API khusus OS hanya di `drivers/`.
4. **Semua perintah lewat registry.** Setiap perintah dideklarasikan di `registry.py` dengan `risk`, `min_profile`, dan `capabilities`. Tidak ada handler di luar registry.
5. **Perintah power (`shutdown`, `reboot`, `suspend`) wajib lewat alur konfirmasi** dengan token sekali pakai yang kedaluwarsa dan terikat ke pemilik.
6. **Path dari pengguna wajib lewat sandbox** (`core/paths.py`): hanya `allowed_roots`, tolak `..`, selesaikan symlink. Nama file upload dinormalisasi dengan `basename` dan sanitasi.
7. **Tidak ada perintah yang meminta password atau sudo lewat chat.** Fitur `/unlock` dihapus dan tidak boleh dikembalikan.
8. **Fail closed.** `owner_id` kosong berarti agent menolak start. Pesan dari selain pemilik, atau dari chat non-privat, diabaikan tanpa balasan (cukup dicatat ID pengirimnya, tanpa isi pesan).
9. **Tes tidak boleh menjalankan perintah sistem sungguhan** (power, rekam, input, dll). Mock `subprocess` dan driver. Jangan pernah memanggil `systemctl poweroff` dan sejenisnya di tes.
10. **Jangan menjalankan bot dengan token asli** saat ada instance lain yang berjalan (Telegram akan mengembalikan HTTP 409 dan kedua proses saling berebut update). Gunakan fake Telegram API untuk tes.
11. **Tanpa telemetri.** Tidak ada panggilan jaringan selain ke `api.telegram.org`, kecuali fitur eksternal yang diaktifkan sendiri oleh pengguna (TTS, geolokasi IP, ntfy).
12. **Jangan mengarang hasil.** Laporkan apa yang benar-benar diverifikasi dan apa yang tidak bisa diverifikasi.

## Struktur

```
src/lapctl/
├─ cli.py              # lapctl setup | start | stop | status | logs | doctor | config | uninstall
├─ config.py           # baca/tulis config (TOML), lokasi standar per OS
├─ registry.py         # definisi perintah (nama, alias, risk, profil, capabilities)
├─ results.py          # tipe Result: Text, Image, Video, Audio, File, Buttons
├─ i18n/               # id.toml, en.toml
├─ core/               # logika perintah, monitor baterai, sandbox path, rate limit
├─ drivers/            # base.py (kontrak), linux_hyprland.py, linux_x11.py, windows.py
└─ channels/telegram/  # api.py, poller.py, auth.py, handlers.py, render.py
tests/
docs/
```

## Tingkat risiko dan profil

| Risiko | Arti | Contoh |
|---|---|---|
| R | Baca info | `/status`, `/ps` |
| C | Kontrol reversibel | `/volume`, `/lock` |
| S | Sensitif/privasi | `/ss`, `/cam`, `/download` |
| P | Power, wajib konfirmasi | `/shutdown`, `/reboot`, `/suspend` |
| X | Berbahaya | `/cmd`, `/keyboard`, `/upload` |

Profil: **aman** (R, C, P) · **standar** (+ S, default) · **lengkap** (+ X). Perintah di atas profil aktif tidak muncul di menu dan ditolak saat dipanggil.

## Cara menambah perintah

1. Tentukan `risk` dan `min_profile` (pilih yang paling ketat yang masuk akal).
2. Tambahkan fungsi di `core/` yang menerima argumen terstruktur dan **mengembalikan `Result`**, tidak mengirim apa pun ke Telegram.
3. Jika butuh OS, tambah metode di kontrak `drivers/base.py` dan implementasinya per driver. Driver yang belum mendukung mengembalikan `NotSupported`.
4. Daftarkan di `registry.py` beserta `capabilities` yang dibutuhkan.
5. Tambah teks pengguna di `i18n/id.toml` dan `i18n/en.toml`. Jangan hardcode string yang dilihat pengguna.
6. Tulis tes (driver di-mock) termasuk kasus gagal, argumen salah, dan profil yang tidak cukup.
7. Perbarui tabel perintah di `PRD.md` dan `README.md`.

## Cara menambah driver

1. Buat `drivers/<nama>.py` yang mengimplementasikan kontrak di `drivers/base.py`.
2. Implementasikan `detect()` yang mengembalikan apakah driver cocok dengan lingkungan saat ini (OS, sesi desktop).
3. Deklarasikan `capabilities` yang benar-benar didukung. Jangan berbohong, karena menu dan `lapctl doctor` bergantung pada ini.
4. Tangani dependensi yang kurang dengan pesan jelas dan saran instalasi, bukan crash.

## Gaya kode

- Python 3.11 atau lebih baru, type hints di semua fungsi publik.
- `ruff` untuk lint dan format, `pytest` untuk tes.
- Nama identifier, komentar, dan pesan commit dalam bahasa Inggris. Teks yang dilihat pengguna lewat katalog i18n (id dan en).
- Fungsi kecil dan satu tujuan. Hindari global state selain konfigurasi yang dimuat sekali.
- Logging lewat modul `logging`, tanpa secret dan tanpa isi pesan sensitif.
- **Tanya dulu sebelum menambah dependensi baru.** Dependensi dijaga minimal. Fitur opsional berupa extras.
- Setiap panggilan HTTP periksa status respons dan tangani error dengan pesan yang jelas.
- Perintah berdurasi panjang tidak boleh memblokir polling. File sementara memakai `tempfile` dengan nama unik, bukan nama statis di `/tmp`.

## Perintah pengembangan

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
ruff check . && ruff format --check .
pytest -q
```

## Git

- Satu perubahan logis per commit, pesan mengikuti Conventional Commits (`feat:`, `fix:`, `refactor:`, `chore:`, `docs:`, `test:`).
- Bekerja di branch terpisah. Jangan force push dan jangan mengubah konfigurasi git global.
- Jangan commit bila tes belum lulus. Jangan commit file di luar lingkup proyek.

## Definition of done

- Tes lulus dan `ruff` bersih.
- Tidak ada secret atau path pribadi di diff.
- Perintah baru terdaftar di registry dengan risiko yang benar dan punya tes.
- Dokumentasi (`README.md`, `PRD.md` bila relevan) diperbarui.
- Ringkasan perubahan menyebut apa yang diverifikasi dan apa yang tidak.

## Di luar lingkup (versi 1)

Relay server, web dashboard, aplikasi Android, multi-user, dukungan grup Telegram, streaming layar real-time, dan akun atau cloud milik Lapctl. Jangan mengerjakannya tanpa permintaan eksplisit.

## Saat ragu

Berhenti dan tanyakan. Untuk perubahan yang menyentuh keamanan (otorisasi, sandbox, konfirmasi, penyimpanan token), jelaskan alasan dan dampaknya sebelum mengubah.
