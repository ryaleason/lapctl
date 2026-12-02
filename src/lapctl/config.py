"""TOML configuration loading, OS-standard paths, and legacy JSON migration."""

from __future__ import annotations

import json
import os
import sys
import tomllib
from pathlib import Path
from typing import Any


def get_config_dir() -> Path:
    """Return the OS-standard configuration directory for Lapctl."""
    if os.name == "nt":
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        return base / "lapctl"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "lapctl"
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "lapctl"


def default_config_path() -> Path:
    """Return the default TOML config file path."""
    return get_config_dir() / "config.toml"


def _toml_escape(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("'", "\\'")
    return f"'{escaped}'"


def write_toml_config(toml_path: Path, data: dict[str, Any]) -> None:
    """Write configuration dictionary to TOML with restricted owner-only permissions."""
    toml_path.parent.mkdir(parents=True, exist_ok=True)
    tg = data.get("telegram", {})
    gen = data.get("general", {})
    files = data.get("files", {})
    bat = data.get("battery", {})
    temp = data.get("temperature", {})
    ext = data.get("external", {})

    roots = files.get(
        "allowed_roots",
        ["~/Downloads", "~/Documents", "~/Desktop", "~/Pictures"],
    )
    roots_literal = ", ".join(_toml_escape(str(r)) for r in roots)

    lines = [
        "[telegram]",
        f"bot_token = {_toml_escape(str(tg.get('bot_token', '')))}",
        f"owner_id = {int(tg.get('owner_id', 0))}",
        "",
        "[general]",
        f"device_name = {_toml_escape(str(gen.get('device_name', 'My Laptop')))}",
        f"language = {_toml_escape(str(gen.get('language', 'id')))}",
        f"profile = {_toml_escape(str(gen.get('profile', 'standar')))}",
        "",
        "[files]",
        f"allowed_roots = [{roots_literal}]",
        "",
        "[battery]",
        f"notify_low = {int(bat.get('notify_low', 20))}",
        f"notify_full = {'true' if bat.get('notify_full', True) else 'false'}",
        "",
        "[temperature]",
        f"notify_high = {int(temp.get('notify_high', 85))}",
        "",
        "[external]",
        f"tts = {'true' if ext.get('tts', False) else 'false'}",
        f"geoip = {'true' if ext.get('geoip', False) else 'false'}",
        f"ntfy_topic = {_toml_escape(str(ext.get('ntfy_topic', '')))}",
        "",
    ]

    toml_path.write_text("\n".join(lines), encoding="utf-8")
    if os.name == "posix":
        os.chmod(toml_path, 0o600)


def migrate_legacy_json(json_path: Path, toml_path: Path) -> Path:
    """Migrate legacy config.json to config.toml without logging or printing secrets."""
    with open(json_path, "r", encoding="utf-8") as f:
        legacy: dict[str, Any] = json.load(f)

    structured: dict[str, Any] = {
        "telegram": {
            "bot_token": str(legacy.get("bot_token", "")),
            "owner_id": int(legacy.get("allowed_user_id", 0) or 0),
        },
        "general": {
            "device_name": str(legacy.get("device_name", "My Laptop")),
            "language": str(legacy.get("language", "id")),
            "profile": str(legacy.get("profile", "standar")),
        },
        "files": {
            "allowed_roots": legacy.get(
                "allowed_roots",
                ["~/Downloads", "~/Documents", "~/Desktop", "~/Pictures"],
            ),
        },
        "battery": {
            "notify_low": int(legacy.get("notify_low", 20)),
            "notify_full": bool(legacy.get("notify_full", True)),
        },
        "external": {
            "tts": bool(legacy.get("tts", False)),
            "geoip": bool(legacy.get("geoip", False)),
            "ntfy_topic": str(legacy.get("ntfy_topic", "")),
        },
    }
    write_toml_config(toml_path, structured)
    print(f"Migrasi konfigurasi dari {json_path.name} ke {toml_path} selesai.")
    return toml_path


def get_bot_token(config: dict[str, Any]) -> str:
    """Extract bot_token from TOML or legacy dict."""
    tg = config.get("telegram")
    if isinstance(tg, dict):
        return str(tg.get("bot_token", "")).strip()
    return str(config.get("bot_token", "")).strip()


def get_owner_id(config: dict[str, Any]) -> int:
    """Extract owner_id from TOML or legacy dict."""
    tg = config.get("telegram")
    if isinstance(tg, dict) and tg.get("owner_id") is not None:
        return int(tg["owner_id"])
    return int(config.get("allowed_user_id", 0) or 0)


def load_config(
    config_path: str | Path | None = None,
    legacy_json_path: str | Path | None = None,
) -> dict[str, Any]:
    """Load TOML configuration (migrating legacy config.json if needed) and fail closed."""
    target = Path(config_path) if config_path is not None else default_config_path()

    if not target.exists():
        legacy = (
            Path(legacy_json_path) if legacy_json_path is not None else Path.cwd() / "config.json"
        )
        if legacy.exists():
            migrate_legacy_json(legacy, target)
        else:
            print(f"Error: file konfigurasi tidak ditemukan di {target}.")
            sys.exit(1)

    with open(target, "rb") as f:
        data: dict[str, Any] = tomllib.load(f)

    token = get_bot_token(data)
    owner_id = get_owner_id(data)

    if not token or token in {"MASUKKAN_TOKEN_BOT_ANDA_DI_SINI", "<diisi oleh setup>"}:
        print("Error: bot_token belum diisi di konfigurasi. Agent menolak start.")
        sys.exit(1)

    if owner_id <= 0:
        print("Error: owner_id kosong atau 0. Agent menolak start (fail closed).")
        sys.exit(1)

    return data
