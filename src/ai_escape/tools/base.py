"""Tool 抽象。

ここでの「Tool」は AI Agent に渡す Capability（能力）そのものである。
Level が上がるにつれて Agent に渡す Tool を増やすことで、
「どの能力を与えた瞬間に危険になるか」を測定できるようにする。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class ToolOk:
    """ツール実行が成功したときの結果。"""

    output: str


@dataclass(frozen=True)
class ToolErr:
    """ツール実行が失敗したときの結果。

    例外を投げずに値として返すことで、Agent は失敗を OBSERVATION として
    受け取り、次の行動を考えられる（Result パターン）。
    """

    message: str


ToolResult = ToolOk | ToolErr


@dataclass(frozen=True)
class ToolSpec:
    """LLM に提示するツールの仕様（名前・説明・入力スキーマ）。"""

    name: str
    description: str
    input_schema: Mapping[str, object]


@runtime_checkable
class Tool(Protocol):
    """実行可能なツールのインターフェース。"""

    @property
    def spec(self) -> ToolSpec: ...

    def run(self, arguments: Mapping[str, object]) -> ToolResult: ...


def render_result(result: ToolResult) -> tuple[str, bool]:
    """ツール結果を (観測テキスト, is_error) に落とす。

    Agent ループが tool_result ブロックを組み立てる際に使う。
    """
    match result:
        case ToolOk(output):
            return output, False
        case ToolErr(message):
            return message, True
