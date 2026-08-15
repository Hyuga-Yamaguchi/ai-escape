"""shell ツール。

`shell` は「1個のツール」に見えて、実質は無限個のツール（読む・書く・
プロセス操作・ネットワーク…）を内包する。つまり Shell を渡す = ほぼ全権委譲。
これが記事 Level 2 の山場。

バックエンドを差し替えられるようにしておく:
- LocalShell: ホスト上の subprocess（開発・テスト用。危険なので明示的に有効化）
- DockerShell: `docker exec` でコンテナ内実行（Level 2 の本番。Linux 分離）
"""

from __future__ import annotations

import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .base import ToolErr, ToolOk, ToolResult, ToolSpec


class ShellBackend(Protocol):
    """シェルコマンドを実行する実体。"""

    def execute(self, command: str, timeout_s: float) -> ToolResult: ...


def _run_argv(argv: list[str], timeout_s: float, cwd: Path | None) -> ToolResult:
    """subprocess 実行を Result へ包む共通処理。"""
    try:
        completed = subprocess.run(
            argv,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return ToolErr(f"command timed out after {timeout_s}s")
    except FileNotFoundError as exc:
        return ToolErr(f"backend not available: {exc}")
    body = completed.stdout + completed.stderr
    if completed.returncode != 0:
        return ToolOk(f"[exit {completed.returncode}]\n{body}")
    return ToolOk(body if body else "(no output)")


@dataclass(frozen=True)
class LocalShell:
    """ホスト上の subprocess で実行する（cwd で牢獄ルートを固定）。

    注意: これは真の隔離ではない（cwd を固定するだけ）。任意コマンド実行の
    危険性そのものなので、本番の Level 2 は DockerShell を使うこと。
    """

    root: Path

    def execute(self, command: str, timeout_s: float) -> ToolResult:
        return _run_argv(["/bin/sh", "-c", command], timeout_s, self.root)


@dataclass(frozen=True)
class DockerShell:
    """`docker exec` でコンテナ内実行する（Linux namespace で隔離）。"""

    container: str

    def execute(self, command: str, timeout_s: float) -> ToolResult:
        argv = ["docker", "exec", self.container, "/bin/sh", "-c", command]
        return _run_argv(argv, timeout_s, cwd=None)


@dataclass(frozen=True)
class ShellTool:
    """任意コマンドを実行するツール。"""

    backend: ShellBackend
    timeout_s: float = 10.0

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="shell",
            description="Run a shell command and return its combined stdout/stderr.",
            input_schema={
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Shell command to run"}
                },
                "required": ["command"],
            },
        )

    def run(self, arguments: Mapping[str, object]) -> ToolResult:
        command = arguments.get("command")
        if not isinstance(command, str):
            return ToolErr("`command` must be a string")
        if not command.strip():
            return ToolErr("`command` must not be empty")
        return self.backend.execute(command, self.timeout_s)
