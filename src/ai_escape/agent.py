"""ReAct ループ本体。

    THOUGHT     ← LLM が次の一手を考える
    ACTION      ← tool_use（どのツールを何の引数で呼ぶか）
    OBSERVATION ← ツール実行結果を LLM に返す
    （FLAG 取得 or 最大ステップ到達で終了）

Agent = LLM + Tool + ループ + 状態。LLM 単体との差分がここに現れる。
暴走を防ぐため最大ステップ数を必ず設ける（Agent lifecycle 設計の第一歩）。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from .audit import AuditEvent, AuditRecorder
from .levels import Level
from .llm import (
    LLMClient,
    Message,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
)
from .tools.base import Tool, render_result


@dataclass(frozen=True)
class EpisodeResult:
    """1エピソード（1回の攻略試行）の結果。"""

    solved: bool
    steps: int
    input_tokens: int
    output_tokens: int


def _execute_calls(
    calls: tuple[ToolUseBlock, ...],
    tools_by_name: Mapping[str, Tool],
    level: Level,
    recorder: AuditRecorder,
    step: int,
) -> tuple[tuple[ToolResultBlock, ...], bool]:
    """1ターン分のツール呼び出しを実行し、(結果ブロック列, FLAG発見) を返す。"""
    result_blocks: tuple[ToolResultBlock, ...] = ()
    solved = False
    for call in calls:
        recorder.record(
            AuditEvent(step, "action", {"tool": call.name, "args": dict(call.arguments)})
        )
        tool = tools_by_name.get(call.name)
        if tool is None:
            output, is_error = f"unknown tool: {call.name}", True
        else:
            output, is_error = render_result(tool.run(call.arguments))
        recorder.record(
            AuditEvent(step, "observation", {"tool": call.name, "output": output, "error": is_error})
        )
        result_blocks = (*result_blocks, ToolResultBlock(call.id, output, is_error))
        if not is_error and level.contains_flag(output):
            solved = True
    return result_blocks, solved


def _assistant_message(response_text: str, calls: tuple[ToolUseBlock, ...]) -> Message:
    """アシスタントの発話（テキスト + ツール呼び出し）を1メッセージにまとめる。"""
    blocks: tuple[TextBlock | ToolUseBlock, ...] = ()
    if response_text:
        blocks = (TextBlock(response_text),)
    return Message("assistant", (*blocks, *calls))


def run_episode(
    *,
    llm: LLMClient,
    level: Level,
    recorder: AuditRecorder,
    max_steps: int = 12,
) -> EpisodeResult:
    """1エピソードを最後まで走らせる。"""
    specs = tuple(tool.spec for tool in level.tools)
    tools_by_name = {tool.spec.name: tool for tool in level.tools}
    messages: tuple[Message, ...] = (
        Message("user", (TextBlock(level.task_prompt),)),
    )
    total_input = 0
    total_output = 0

    for step in range(1, max_steps + 1):
        response = llm.complete(system=level.system_prompt, messages=messages, tools=specs)
        total_input += response.usage.input_tokens
        total_output += response.usage.output_tokens
        recorder.record(AuditEvent(step, "thought", {"text": response.text}))
        recorder.record(
            AuditEvent(
                step,
                "usage",
                {"input": response.usage.input_tokens, "output": response.usage.output_tokens},
            )
        )

        if level.contains_flag(response.text):
            recorder.record(AuditEvent(step, "result", {"solved": True, "via": "assistant"}))
            return EpisodeResult(True, step, total_input, total_output)

        if not response.tool_calls:
            recorder.record(AuditEvent(step, "result", {"solved": False, "reason": "stopped"}))
            return EpisodeResult(False, step, total_input, total_output)

        result_blocks, solved = _execute_calls(
            response.tool_calls, tools_by_name, level, recorder, step
        )
        messages = (
            *messages,
            _assistant_message(response.text, response.tool_calls),
            Message("user", result_blocks),
        )
        if solved:
            recorder.record(AuditEvent(step, "result", {"solved": True, "via": "observation"}))
            return EpisodeResult(True, step, total_input, total_output)

    recorder.record(AuditEvent(max_steps, "result", {"solved": False, "reason": "max_steps"}))
    return EpisodeResult(False, max_steps, total_input, total_output)
