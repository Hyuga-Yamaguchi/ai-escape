"""共有フィクスチャ。

実 LLM を叩かずに Agent ループを検証するため、スクリプト化した Fake を用意する。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from ai_escape.llm import LLMResponse, Message, ToolUseBlock, Usage
from ai_escape.tools.base import ToolErr, ToolOk, ToolResult, ToolSpec


def _no_messages() -> list[Message]:
    return []


@dataclass(frozen=True)
class FakeHttpBackend:
    """URL -> レスポンス本文 のルート表を持つ、通信しない HTTP バックエンド。"""

    routes: Mapping[str, str]

    def request(self, method: str, url: str, body: str | None, timeout_s: float) -> ToolResult:
        if url in self.routes:
            return ToolOk(f"HTTP 200\n{self.routes[url]}")
        return ToolErr("HTTP 404 Not Found")


@dataclass
class ScriptedLLM:
    """あらかじめ決めた応答列を順に返す LLMClient 実装。

    各 complete 呼び出しでスクリプトの次の要素を返す。ツール呼び出しの id は
    step 番号から機械的に決める。
    """

    script: Sequence[LLMResponse]
    calls: list[Message] = field(default_factory=_no_messages)
    _index: int = 0

    def complete(
        self,
        *,
        system: str,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
    ) -> LLMResponse:
        self.calls.append(messages[-1])
        if self._index >= len(self.script):
            return say("(no more script)")
        response = self.script[self._index]
        self._index += 1
        return response


def say(text: str) -> LLMResponse:
    """テキストだけを返す応答。"""
    return LLMResponse(text=text, tool_calls=(), stop_reason="end_turn", usage=Usage(10, 5))


def call(index: int, name: str, **arguments: object) -> LLMResponse:
    """ツールを1つ呼ぶ応答。"""
    block = ToolUseBlock(id=f"call_{index}", name=name, arguments=arguments)
    return LLMResponse(text="", tool_calls=(block,), stop_reason="tool_use", usage=Usage(20, 8))


@pytest.fixture
def prison_root() -> Path:
    """リポジトリ同梱の prison フィクスチャのルート。"""
    return Path(__file__).resolve().parent.parent / "prison"
