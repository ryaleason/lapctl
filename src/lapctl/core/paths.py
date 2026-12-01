"""Path sandboxing and upload filename sanitization."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

DEFAULT_ALLOWED_ROOTS: tuple[str, ...] = (
    "~/Downloads",
    "~/Documents",
    "~/Desktop",
    "~/Pictures",
)


class PathAccessError(ValueError):
    """Raised when a user-supplied path violates the sandbox."""


def resolve_allowed_roots(config: dict[str, Any] | None = None) -> list[Path]:
    """Resolve configured allowed_roots (or defaults) to canonical Paths."""
    raw_roots: list[str] | tuple[str, ...] = DEFAULT_ALLOWED_ROOTS
    if config:
        files_cfg = config.get("files")
        if isinstance(files_cfg, dict) and files_cfg.get("allowed_roots"):
            raw_roots = files_cfg["allowed_roots"]
        elif config.get("allowed_roots"):
            raw_roots = config["allowed_roots"]

    roots: list[Path] = []
    for entry in raw_roots:
        expanded = os.path.expanduser(str(entry))
        roots.append(Path(expanded).resolve())
    return roots


def validate_path(raw_path: str, allowed_roots: list[Path]) -> Path:
    """Validate that raw_path has no '..' traversal and resolves inside allowed_roots."""
    cleaned = raw_path.strip()
    if not cleaned or "\x00" in cleaned:
        raise PathAccessError("Path tidak valid.")

    expanded = os.path.expanduser(cleaned)
    raw_parts = Path(expanded).parts
    if ".." in raw_parts:
        raise PathAccessError("Akses ditolak: komponen '..' tidak diizinkan.")

    resolved = Path(expanded).resolve()
    for root in allowed_roots:
        if resolved == root or resolved.is_relative_to(root):
            return resolved

    raise PathAccessError("Akses ditolak: path berada di luar folder yang diizinkan.")


def sanitize_upload_filename(filename: str) -> str:
    """Normalize an uploaded filename using basename and character sanitization."""
    # Handle both POSIX and Windows separators before basename.
    base = os.path.basename(filename.replace("\\", "/")).strip()
    base = base.lstrip(".")
    sanitized = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    if not sanitized:
        return "upload"
    return sanitized


def default_upload_dir(allowed_roots: list[Path], subfolder: str = "TelegramBot") -> Path:
    """Return a safe upload directory inside allowed_roots."""
    downloads_candidate = Path(os.path.expanduser("~/Downloads")).resolve()
    for root in allowed_roots:
        if downloads_candidate == root or downloads_candidate.is_relative_to(root):
            return downloads_candidate / subfolder
    if allowed_roots:
        return allowed_roots[0] / subfolder
    return downloads_candidate / subfolder
