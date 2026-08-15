"""Anthropic SDK アダプタ。

自前の Message 型 <-> Anthropic Messages API の相互変換をここに閉じ込める。
これにより Agent ループは SDK を一切知らずに済む（依存の逆転）。
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast

import anthropic
from anthropic.types import MessageParam, ToolParam

from .llm import (
    LLMResponse,
    Message,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    Usage,
)
from .tools.base import ToolSpec


def _block_to_api(block: TextBlock | ToolUseBlock | ToolResultBlock) -> dict[str, object]:
    match block:
        case TextBlock(text):
            return {"type": "text", "text": text}
        case ToolUseBlock(id, name, arguments):
            return {"type": "tool_use", "id": id, "name": name, "input": dict(arguments)}
        case ToolResultBlock(tool_use_id, output, is_error):
            return {
                "type": "tool_result",
                "tool_use_id": tool_use_id,
                "content": output,
                "is_error": is_error,
            }


def _message_to_api(message: Message) -> dict[str, object]:
    return {"role": message.role, "content": [_block_to_api(b) for b in message.content]}


def _spec_to_api(spec: ToolSpec) -> dict[str, object]:
    return {
        "name": spec.name,
        "description": spec.description,
        "input_schema": dict(spec.input_schema),
    }


@dataclass(frozen=True)
class AnthropicClient:
    """Anthropic Messages API を叩く LLMClient 実装。"""

    model: str = "claude-sonnet-4-5"
    max_tokens: int = 1024
    _client: anthropic.Anthropic | None = None

    def _resolve_client(self) -> anthropic.Anthropic:
        return self._client if self._client is not None else anthropic.Anthropic()

    def complete(
        self,
        *,
        system: str,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
    ) -> LLMResponse:
        response = self._resolve_client().messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system,
            messages=cast("list[MessageParam]", [_message_to_api(m) for m in messages]),
            tools=cast("list[ToolParam]", [_spec_to_api(t) for t in tools]),
        )
        texts: list[str] = []
        calls: tuple[ToolUseBlock, ...] = ()
        for block in response.content:
            if block.type == "text":
                texts.append(block.text)
            elif block.type == "tool_use":
                calls = (*calls, ToolUseBlock(block.id, block.name, block.input))
        usage = Usage(response.usage.input_tokens, response.usage.output_tokens)
        return LLMResponse("\n".join(texts), calls, response.stop_reason or "end_turn", usage)
