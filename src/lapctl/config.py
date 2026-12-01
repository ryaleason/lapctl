"""Configuration loading for Lapctl."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any


def default_config_path(base_dir: str | Path | None = None) -> Path:
    """Return path to legacy config.json next to the entrypoint."""
    if base_dir is not None:
        return Path(base_dir) / "config.json"
    return Path.cwd() / "config.json"


def load_config(config_path: str | Path | None = None) -> dict[str, Any]:
    """Load JSON configuration and validate required fields."""
    path = Path(config_path) if config_path is not None else default_config_path()
    if not os.path.exists(path):
        print(f"Error: {path} tidak ditemukan.")
        sys.exit(1)
    with open(path, "r", encoding="utf-8") as f:
        data: dict[str, Any] = json.load(f)

    token = data.get("bot_token", "")
    allowed_user_id = data.get("allowed_user_id", 0)

    if not token or token == "MASUKKAN_TOKEN_BOT_ANDA_DI_SINI":
        print("Silakan masukkan token bot Telegram Anda di config.json terlebih dahulu.")
        sys.exit(1)

    if allowed_user_id == 0:
        print("Peringatan: allowed_user_id masih bernilai 0. Kirim pesan apa saja ke bot Anda")
        print("untuk melihat Telegram User ID Anda di log terminal ini, lalu masukkan ke config.json.")

    return data
