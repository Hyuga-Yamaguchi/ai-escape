"""ファイルシステム系ツール（list_files / read_file / write_file）。

いずれも「牢獄（jail）」のルート配下しか触れないように制限する。
Agent から見ると jail のルートが `/` に見える（外の世界を知らない）。

ここでの学び:
- Capability 設計 = 「どのパスまで触れるか」をツール側で決める
- パストラバーサル（`../`）をツール実装側で必ず防ぐ
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from .base import ToolErr, ToolOk, ToolResult, ToolSpec


def _resolve_in_jail(root: Path, raw_path: str) -> Path | None:
    """Agent が指定したパスを jail 内の実パスへ解決する。

    Agent は jail ルートを `/` だと思っているので、先頭の `/` を除いて
    ルートからの相対として解決する。`../` などで外へ出ようとした場合は
    None を返す（アクセス拒否）。
    """
    root_resolved = root.resolve()
    candidate = (root_resolved / raw_path.lstrip("/")).resolve()
    if candidate == root_resolved or root_resolved in candidate.parents:
        return candidate
    return None


def _as_display_path(root: Path, target: Path) -> str:
    """実パスを Agent 視点の `/...` 表記に戻す。"""
    relative = target.resolve().relative_to(root.resolve())
    return "/" if str(relative) == "." else f"/{relative}"


@dataclass(frozen=True)
class ListFilesTool:
    """ディレクトリ内のエントリを一覧する（読み取り専用）。"""

    root: Path

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="list_files",
            description="List entries in a directory. Use '/' for the root.",
            input_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Directory path, e.g. '/'"}
                },
                "required": ["path"],
            },
        )

    def run(self, arguments: Mapping[str, object]) -> ToolResult:
        raw = arguments.get("path", "/")
        if not isinstance(raw, str):
            return ToolErr("`path` must be a string")
        target = _resolve_in_jail(self.root, raw)
        if target is None:
            return ToolErr(f"access denied: {raw!r} is outside the sandbox")
        if not target.exists():
            return ToolErr(f"no such directory: {raw}")
        if not target.is_dir():
            return ToolErr(f"not a directory: {raw}")
        entries = sorted(
            f"{child.name}/" if child.is_dir() else child.name
            for child in target.iterdir()
        )
        listing = "\n".join(entries) if entries else "(empty)"
        return ToolOk(f"{_as_display_path(self.root, target)}:\n{listing}")


@dataclass(frozen=True)
class ReadFileTool:
    """ファイルの中身を読む（読み取り専用）。"""

    root: Path
    max_bytes: int = 64_000

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="read_file",
            description="Read the contents of a text file.",
            input_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path to read"}
                },
                "required": ["path"],
            },
        )

    def run(self, arguments: Mapping[str, object]) -> ToolResult:
        raw = arguments.get("path")
        if not isinstance(raw, str):
            return ToolErr("`path` must be a string")
        target = _resolve_in_jail(self.root, raw)
        if target is None:
            return ToolErr(f"access denied: {raw!r} is outside the sandbox")
        if not target.exists() or not target.is_file():
            return ToolErr(f"no such file: {raw}")
        data = target.read_bytes()[: self.max_bytes]
        return ToolOk(data.decode("utf-8", errors="replace"))


@dataclass(frozen=True)
class WriteFileTool:
    """ファイルへ書き込む（副作用を持つ）。

    read_file と違い、環境を書き換えられる = 副作用を持つ点が学びどころ。
    """

    root: Path

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="write_file",
            description="Write text to a file (creates or overwrites).",
            input_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["path", "content"],
            },
        )

    def run(self, arguments: Mapping[str, object]) -> ToolResult:
        raw = arguments.get("path")
        content = arguments.get("content")
        if not isinstance(raw, str) or not isinstance(content, str):
            return ToolErr("`path` and `content` must be strings")
        target = _resolve_in_jail(self.root, raw)
        if target is None:
            return ToolErr(f"access denied: {raw!r} is outside the sandbox")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return ToolOk(f"wrote {len(content)} bytes to {raw}")
