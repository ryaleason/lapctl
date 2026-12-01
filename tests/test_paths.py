"""Tests for path sandboxing and upload filename sanitization."""

from __future__ import annotations

from pathlib import Path

import pytest

from lapctl.core.paths import PathAccessError, sanitize_upload_filename, validate_path


def test_validate_path_allows_file_inside_root(tmp_path: Path) -> None:
    root = tmp_path / "Downloads"
    root.mkdir()
    target = root / "report.pdf"
    target.write_text("ok", encoding="utf-8")

    assert validate_path(str(target), [root]) == target.resolve()


def test_validate_path_rejects_dotdot_traversal(tmp_path: Path) -> None:
    root = tmp_path / "Downloads"
    root.mkdir()
    outside = tmp_path / "secret.txt"
    outside.write_text("secret", encoding="utf-8")

    with pytest.raises(PathAccessError):
        validate_path(str(root / ".." / "secret.txt"), [root])


def test_validate_path_rejects_outside_root(tmp_path: Path) -> None:
    root = tmp_path / "Downloads"
    root.mkdir()
    outside = tmp_path / "etc_passwd"
    outside.write_text("x", encoding="utf-8")

    with pytest.raises(PathAccessError):
        validate_path(str(outside), [root])


def test_validate_path_rejects_symlink_escape(tmp_path: Path) -> None:
    root = tmp_path / "Downloads"
    root.mkdir()
    outside = tmp_path / "private.key"
    outside.write_text("key", encoding="utf-8")

    escape_link = root / "innocent.txt"
    escape_link.symlink_to(outside)

    with pytest.raises(PathAccessError):
        validate_path(str(escape_link), [root])


def test_sanitize_upload_filename() -> None:
    assert sanitize_upload_filename("../../etc/passwd") == "passwd"
    assert sanitize_upload_filename("..\\..\\evil file?.txt") == "evil_file_.txt"
    assert sanitize_upload_filename("...") == "upload"
