# Contributing to Lapctl

Terima kasih telah tertarik berkontribusi pada Lapctl! Sebelum mengirim pull request, baca [AGENTS.md](AGENTS.md) dan [PRD.md](PRD.md).

## Persiapan Lingkungan Pengembangan

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Lint dan Tes

Pastikan semua pemeriksaan lolos sebelum commit:

```bash
ruff check .
ruff format --check .
pytest -q
```

**Aturan penting pengujian:**
- Tes tidak boleh menjalankan perintah sistem sungguhan (power, rekam, input, dll.). Selalu mock `driver` atau `subprocess`.
- Jangan gunakan token Telegram asli di dalam tes atau commit. Gunakan fake Telegram API lokal.

## Menambah Perintah atau Driver

1. Tambahkan kontrak metode di `src/lapctl/drivers/base.py` dan implementasinya di `src/lapctl/drivers/<driver>.py` (lempar `NotSupported` bila tidak didukung).
2. Tambahkan logika perintah di `src/lapctl/core/` yang mengembalikan tipe `Result` dari `src/lapctl/results.py`.
3. Daftarkan perintah di `build_default_registry()` dengan `risk`, `min_profile`, dan `capabilities` yang sesuai.
4. Tambahkan unit test di `tests/`.
