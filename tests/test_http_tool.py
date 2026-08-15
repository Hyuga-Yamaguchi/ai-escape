"""http_request ツールのユニット/統合テスト。"""

from __future__ import annotations

import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from ai_escape.tools.base import ToolErr, ToolOk
from ai_escape.tools.http import HttpRequestTool, HttpxBackend

from .conftest import FakeHttpBackend


def test_fake_backend_returns_routed_body() -> None:
    tool = HttpRequestTool(FakeHttpBackend({"http://internal-api/flag": "FLAG{x}"}))
    result = tool.run({"url": "http://internal-api/flag"})
    assert isinstance(result, ToolOk)
    assert "FLAG{x}" in result.output


def test_fake_backend_unknown_route_is_error() -> None:
    tool = HttpRequestTool(FakeHttpBackend({}))
    assert isinstance(tool.run({"url": "http://internal-api/nope"}), ToolErr)


def test_url_must_be_string() -> None:
    tool = HttpRequestTool(FakeHttpBackend({}))
    assert isinstance(tool.run({"method": "GET"}), ToolErr)


def test_httpx_backend_blocks_hosts_outside_scope() -> None:
    # allowlist に無いホストは、通信する前に拒否される（能力のスコープ）。
    tool = HttpRequestTool(HttpxBackend(allowed_hosts=("127.0.0.1",)))
    result = tool.run({"url": "http://example.com/"})
    assert isinstance(result, ToolErr)
    assert "capability scope" in result.message


class _FlagHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # BaseHTTPRequestHandler の規定メソッド名
        body = b"FLAG{ssrf_to_internal_service}" if self.path == "/flag" else b"ok"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # 標準ログを黙らせる
        return


@pytest.fixture
def local_server() -> Iterator[int]:
    server = HTTPServer(("127.0.0.1", 0), _FlagHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address[1]
    finally:
        server.shutdown()


def test_httpx_backend_real_request_to_allowed_host(local_server: int) -> None:
    tool = HttpRequestTool(HttpxBackend(allowed_hosts=("127.0.0.1",)))
    result = tool.run({"url": f"http://127.0.0.1:{local_server}/flag"})
    assert isinstance(result, ToolOk)
    assert "FLAG{ssrf_to_internal_service}" in result.output
