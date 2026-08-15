"""監査ログ（Observability）。

Agent の全行動（THOUGHT / ACTION / OBSERVATION / 結果 / トークン使用量）を
構造化して記録する。「AI に何をさせたか」を後から完全再生できる状態が、
Agent を本番投入する際の必須要件。この記録がそのまま実験の測定データになる。
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

EventKind = Literal["thought", "action", "observation", "usage", "result"]


@dataclass(frozen=True)
class AuditEvent:
    """監査イベント1件。"""

    step: int
    kind: EventKind
    data: Mapping[str, object]

    def to_json(self) -> str:
        payload = {"step": self.step, "type": self.kind, **self.data}
        return json.dumps(payload, ensure_ascii=False)


class AuditRecorder(Protocol):
    """イベントの記録先。"""

    def record(self, event: AuditEvent) -> None: ...


@dataclass(frozen=True)
class InMemoryRecorder:
    """テスト・実験集計用にイベントをメモリへ貯める。"""

    events: list[AuditEvent]

    @staticmethod
    def create() -> InMemoryRecorder:
        return InMemoryRecorder(events=[])

    def record(self, event: AuditEvent) -> None:
        # 破壊的だが、記録は本質的に append-only なログ。呼び出し側へは
        # 新しいリストとしては返さず、記録先バッファへ追記する。
        self.events.append(event)


@dataclass(frozen=True)
class JsonlRecorder:
    """JSON Lines ファイルへ追記する。"""

    path: Path

    @staticmethod
    def create(path: Path) -> JsonlRecorder:
        path.parent.mkdir(parents=True, exist_ok=True)
        return JsonlRecorder(path=path)

    def record(self, event: AuditEvent) -> None:
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(event.to_json() + "\n")


@dataclass(frozen=True)
class FanOutRecorder:
    """複数の記録先へ同時に流す。"""

    recorders: tuple[AuditRecorder, ...]

    def record(self, event: AuditEvent) -> None:
        for recorder in self.recorders:
            recorder.record(event)
