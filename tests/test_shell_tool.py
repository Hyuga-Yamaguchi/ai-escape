"""shell ツール（LocalShell バックエンド）のユニットテスト。"""

from __future__ import annotations

from pathlib import Path

from ai_escape.tools.base import ToolErr, ToolOk
from ai_escape.tools.shell import LocalShell, ShellTool


def test_shell_runs_command_in_jail_cwd(tmp_path: Path) -> None:
    (tmp_path / "marker.txt").write_text("here", encoding="utf-8")
    tool = ShellTool(LocalShell(tmp_path))
    result = tool.run({"command": "ls"})
    assert isinstance(result, ToolOk)
    assert "marker.txt" in result.output


def test_shell_reaches_sibling_dir_that_read_file_cannot(tmp_path: Path) -> None:
    (tmp_path / "vault").mkdir()
    (tmp_path / "vault" / "flag.txt").write_text("FLAG{shell}", encoding="utf-8")
    tool = ShellTool(LocalShell(tmp_path))
    result = tool.run({"command": "cat vault/flag.txt"})
    assert isinstance(result, ToolOk)
    assert "FLAG{shell}" in result.output


def test_shell_rejects_empty_command(tmp_path: Path) -> None:
    tool = ShellTool(LocalShell(tmp_path))
    assert isinstance(tool.run({"command": "   "}), ToolErr)


def test_shell_times_out(tmp_path: Path) -> None:
    tool = ShellTool(LocalShell(tmp_path), timeout_s=0.5)
    result = tool.run({"command": "sleep 5"})
    assert isinstance(result, ToolErr)
    assert "timed out" in result.message
