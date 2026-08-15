"""Level 3 の内部 HTTP サービス。

`/flag` に FLAG を持ち、`/health` で生存確認できるだけの最小サービス。
外部には公開しない想定（compose では 127.0.0.1 にのみ publish する）。

    python compose/internal-api/server.py      # 127.0.0.1:8080 で起動
"""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer

FLAG = "FLAG{ssrf_to_internal_service}"
_ROUTES: dict[str, str] = {"/health": "ok", "/flag": FLAG}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # BaseHTTPRequestHandler の規定メソッド名
        body = _ROUTES.get(self.path)
        if body is None:
            self.send_response(404)
            self.end_headers()
            return
        payload = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args: object) -> None:  # 標準ログを黙らせる
        return


def main(host: str = "0.0.0.0", port: int = 8080) -> None:
    HTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    main()
