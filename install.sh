#!/usr/bin/env bash
set -euo pipefail

echo "=== Lapctl Installer (Linux) ==="

if ! command -v pipx >/dev/null 2>&1; then
  echo "pipx belum terpasang, memasang pipx..."
  if command -v pacman >/dev/null 2>&1; then
    sudo pacman -S --needed --noconfirm python-pipx
  elif command -v apt-get >/dev/null 2>&1; then
    sudo apt-get update && sudo apt-get install -y pipx
  elif command -v dnf >/dev/null 2>&1; then
    sudo dnf install -y pipx
  else
    python3 -m pip install --user pipx
  fi
fi

PIPX_BIN="$(command -v pipx || echo "$HOME/.local/bin/pipx")"
"$PIPX_BIN" ensurepath || true

echo "Memasang lapctl..."
if "$PIPX_BIN" list --short 2>/dev/null | grep -q "^lapctl "; then
  "$PIPX_BIN" upgrade lapctl
else
  "$PIPX_BIN" install lapctl
fi

echo ""
echo "Selesai! Buka terminal baru (atau jalankan 'source ~/.bashrc' / 'source ~/.zshrc'), lalu jalankan:"
echo "  lapctl setup"
