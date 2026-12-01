$ErrorActionPreference = "Stop"

Write-Host "=== Lapctl Installer (Windows) ==="

if (-not (Get-Command pipx -ErrorAction SilentlyContinue)) {
    Write-Host "pipx belum terpasang, memasang pipx..."
    python -m pip install --user pipx
    python -m pipx ensurepath
}

Write-Host "Memasang lapctl..."
if (Get-Command pipx -ErrorAction SilentlyContinue) {
    pipx install lapctl
} else {
    python -m pipx install lapctl
}

Write-Host ""
Write-Host "Selesai! Tutup dan buka kembali PowerShell, lalu jalankan:"
Write-Host "  lapctl setup"
