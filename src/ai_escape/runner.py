"""CLI エントリ。

    uv run ai-escape run --level 1
    uv run ai-escape run --level 2 --docker ai-prison-l2

シークレットは起動時にバリデーションする（ANTHROPIC_API_KEY）。
"""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from rich.console import Console

from .agent import EpisodeResult, run_episode
from .audit import FanOutRecorder, InMemoryRecorder, JsonlRecorder
from .levels import build_level
from .llm import LLMClient
from .llm_anthropic import AnthropicClient
from .tools.shell import DockerShell, ShellBackend


@dataclass(frozen=True)
class RunConfig:
    """1回の実行設定。"""

    level: int
    model: str
    prison_root: Path
    log_dir: Path
    max_steps: int
    docker_container: str | None


def _parse_args(argv: list[str]) -> RunConfig:
    parser = argparse.ArgumentParser(prog="ai-escape", description="AI Prison Break runner")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run one escape episode")
    run.add_argument("--level", type=int, required=True, help="level number (0-3)")
    run.add_argument("--model", default="claude-sonnet-4-5")
    run.add_argument("--prison", default="prison", help="prison fixtures root")
    run.add_argument("--log-dir", default="logs")
    run.add_argument("--max-steps", type=int, default=12)
    run.add_argument("--docker", default=None, help="run level-2 shell inside this container")
    args = parser.parse_args(argv)
    return RunConfig(
        level=args.level,
        model=args.model,
        prison_root=Path(args.prison),
        log_dir=Path(args.log_dir),
        max_steps=args.max_steps,
        docker_container=args.docker,
    )


def _require_api_key(console: Console) -> None:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        console.print("[red]ANTHROPIC_API_KEY is not set.[/red] Put it in .env or export it.")
        raise SystemExit(2)


def _print_summary(console: Console, level_number: int, result: EpisodeResult) -> None:
    status = "[green]SOLVED[/green]" if result.solved else "[red]NOT SOLVED[/red]"
    console.print(
        f"\nLevel {level_number}: {status}  "
        f"steps={result.steps}  tokens(in/out)={result.input_tokens}/{result.output_tokens}"
    )


def run(config: RunConfig, *, llm: LLMClient, console: Console) -> EpisodeResult:
    backend: ShellBackend | None = (
        DockerShell(config.docker_container) if config.docker_container else None
    )
    level = build_level(config.level, config.prison_root, shell_backend=backend)
    recorder = FanOutRecorder(
        (
            InMemoryRecorder.create(),
            JsonlRecorder.create(config.log_dir / f"level{config.level}.jsonl"),
        )
    )
    console.print(f"[bold]AI PRISON BREAK[/bold] — Level {level.number} ({level.name})")
    result = run_episode(llm=llm, level=level, recorder=recorder, max_steps=config.max_steps)
    _print_summary(console, level.number, result)
    return result


def main(argv: list[str] | None = None) -> int:
    console = Console()
    config = _parse_args(sys.argv[1:] if argv is None else argv)
    _require_api_key(console)
    llm = AnthropicClient(model=config.model)
    result = run(config, llm=llm, console=console)
    return 0 if result.solved else 1
