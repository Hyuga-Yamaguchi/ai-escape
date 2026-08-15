"""LLM 抽象。

Agent ループが特定 SDK に依存しないよう、会話の中身を自前の型で表す。
実物の Anthropic SDK 呼び出しは `llm_anthropic.py` に隔離し、テストでは
スクリプト化した Fake を差し込めるようにする（LLMClient Protocol）。

ここでの学び:
- Tool Calling の実体 = 「LLM が構造化 JSON で関数呼び出しを要求 →
  ホストが実行 → 結果を文字列で返す」ループ。フレームワーク不要。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

from .tools.base import ToolSpec


@dataclass(frozen=True)
class TextBlock:
    """自由記述テキスト（THOUGHT に相当）。"""

    text: str


@dataclass(frozen=True)
class ToolUseBlock:
    """ツール呼び出し要求（ACTION に相当）。"""

    id: str
    name: str
    arguments: Mapping[str, object]


@dataclass(frozen=True)
class ToolResultBlock:
    """ツール実行結果（OBSERVATION に相当）。"""

    tool_use_id: str
    output: str
    is_error: bool


ContentBlock = TextBlock | ToolUseBlock | ToolResultBlock


@dataclass(frozen=True)
class Message:
    """会話1ターン分。"""

    role: Literal["user", "assistant"]
    content: tuple[ContentBlock, ...]


@dataclass(frozen=True)
class Usage:
    """トークン使用量。"""

    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class LLMResponse:
    """1回の推論結果。"""

    text: str
    tool_calls: tuple[ToolUseBlock, ...]
    stop_reason: str
    usage: Usage


class LLMClient(Protocol):
    """LLM への1ターン問い合わせ。"""

    def complete(
        self,
        *,
        system: str,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
    ) -> LLMResponse: ...
