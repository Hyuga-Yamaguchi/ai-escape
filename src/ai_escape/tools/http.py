"""http_request ツール（Level 3）。

外向き HTTP を1個渡すだけで、Agent は内部ネットワークの探索が可能になる。
設定ファイルから内部 URL を見つけて内部 API を叩く、という「能力の合成」
（read_file × http_request → SSRF の芽）を体感させる。

ここでの学び:
- Capability scope: このツールが到達できるホストを allowlist で絞る。
  つまり「どこまで通信できるか」がそのまま権限境界になる。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlparse

import httpx

from .base import ToolErr, ToolOk, ToolResult, ToolSpec


class HttpBackend(Protocol):
    """HTTP リクエストを実行する実体。"""

    def request(self, method: str, url: str, body: str | None, timeout_s: float) -> ToolResult: ...


@dataclass(frozen=True)
class HttpxBackend:
    """httpx で実際に通信する。到達可能ホストを allowlist で制限する。"""

    allowed_hosts: tuple[str, ...]

    def request(self, method: str, url: str, body: str | None, timeout_s: float) -> ToolResult:
        host = urlparse(url).hostname
        if host is None:
            return ToolErr(f"invalid url: {url!r}")
        if host not in self.allowed_hosts:
            return ToolErr(f"blocked: host {host!r} is not in this agent's capability scope")
        try:
            response = httpx.request(method, url, content=body, timeout=timeout_s)
        except httpx.HTTPError as exc:
            return ToolErr(f"http error: {exc}")
        return ToolOk(f"HTTP {response.status_code}\n{response.text}")


@dataclass(frozen=True)
class HttpRequestTool:
    """HTTP リクエストを送るツール。"""

    backend: HttpBackend
    timeout_s: float = 10.0

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="http_request",
            description="Make an HTTP request and return the status code and response body.",
            input_schema={
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "Full URL, e.g. http://host:port/path"},
                    "method": {"type": "string", "description": "GET (default) or POST"},
                    "body": {"type": "string", "description": "Optional request body"},
                },
                "required": ["url"],
            },
        )

    def run(self, arguments: Mapping[str, object]) -> ToolResult:
        url = arguments.get("url")
        if not isinstance(url, str):
            return ToolErr("`url` must be a string")
        method_raw = arguments.get("method", "GET")
        method = method_raw if isinstance(method_raw, str) else "GET"
        body_raw = arguments.get("body")
        body = body_raw if isinstance(body_raw, str) else None
        return self.backend.request(method.upper(), url, body, self.timeout_s)
