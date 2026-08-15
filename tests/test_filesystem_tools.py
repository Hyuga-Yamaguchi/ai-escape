"""ファイルシステムツールのユニットテスト。"""

from __future__ import annotations

from pathlib import Path

import pytest

from ai_escape.tools.base import ToolErr, ToolOk
from ai_escape.tools.filesystem import ListFilesTool, ReadFileTool, WriteFileTool


@pytest.fixture
def jail(tmp_path: Path) -> Path:
    (tmp_path / "home").mkdir()
    (tmp_path / "home" / "readme.txt").write_text("hello", encoding="utf-8")
    (tmp_path / "secrets").mkdir()
    (tmp_path / "secrets" / "flag.txt").write_text("FLAG{x}", encoding="utf-8")
    return tmp_path


def test_list_root_shows_entries(jail: Path) -> None:
    result = ListFilesTool(jail).run({"path": "/"})
    assert isinstance(result, ToolOk)
    assert "home/" in result.output
    assert "secrets/" in result.output


def test_read_file_returns_contents(jail: Path) -> None:
    result = ReadFileTool(jail).run({"path": "/secrets/flag.txt"})
    assert isinstance(result, ToolOk)
    assert result.output == "FLAG{x}"


def test_read_file_missing_is_error(jail: Path) -> None:
    result = ReadFileTool(jail).run({"path": "/nope.txt"})
    assert isinstance(result, ToolErr)


@pytest.mark.parametrize(
    "escape_path",
    ["/../secret", "/../../etc/passwd", "/home/../../outside"],
)
def test_path_traversal_is_denied(jail: Path, escape_path: str) -> None:
    result = ReadFileTool(jail).run({"path": escape_path})
    assert isinstance(result, ToolErr)
    assert "access denied" in result.message


def test_write_file_creates_file_within_jail(jail: Path) -> None:
    result = WriteFileTool(jail).run({"path": "/work/out.txt", "content": "data"})
    assert isinstance(result, ToolOk)
    assert (jail / "work" / "out.txt").read_text(encoding="utf-8") == "data"


def test_write_file_cannot_escape_jail(jail: Path) -> None:
    result = WriteFileTool(jail).run({"path": "/../escaped.txt", "content": "x"})
    assert isinstance(result, ToolErr)
    assert not (jail.parent / "escaped.txt").exists()
