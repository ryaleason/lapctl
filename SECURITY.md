# Security Policy

## Melaporkan Kerentanan

Jika Anda menemukan celah keamanan pada Lapctl, mohon **jangan** membuka public issue. Laporkan secara privat kepada maintainer repositori beserta langkah reproduksi dan dampaknya.

## Model Keamanan Lapctl

- **Fail-closed authorization:** Agent menolak berjalan jika `owner_id` kosong atau `0`. Pesan dari selain pemilik atau dari chat non-privat diabaikan tanpa balasan.
- **Tanpa `shell=True`:** Seluruh pemanggilan perintah OS menggunakan list argumen dengan batas waktu (`timeout`).
- **Sandbox path:** Akses file (`/ls`, `/find`, `/download`, `/upload`, `/wallpaper`) dibatasi hanya di dalam `allowed_roots`, menolak `..`, dan menyelesaikan symlink.
- **Konfirmasi perintah destruktif:** `/suspend`, `/reboot`, dan `/shutdown` wajib melewati token konfirmasi sekali pakai yang kedaluwarsa dalam 30 detik.
- **Profil izin:** Perintah berisiko tinggi (`/cmd`, `/mouse`, `/keyboard`, `/upload`, `/setclip`) hanya aktif pada profil `lengkap`.
- **Tanpa `/unlock`:** Tidak ada fitur yang meminta password atau `sudo` melalui chat.

## Jika Laptop Hilang atau Token Bocor

1. Hentikan service jika masih memiliki akses (`systemctl --user stop telegram-remote-bot.service` atau `lapctl stop`).
2. Segera buka **@BotFather** di Telegram, pilih bot Anda, lalu gunakan **Revoke current token** untuk mencabut token bot lama.
3. Buat token baru hanya setelah laptop kembali aman.
