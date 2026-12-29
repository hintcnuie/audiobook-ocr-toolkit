"""测试用的假工作台服务：只实现客户端用到的 4 个接口。"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

# 一个尺寸足够、内容无所谓的假 PNG（客户端只检查体积，OCR 引擎在测试里被替换）
FAKE_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 4096


class _Handler(BaseHTTPRequestHandler):
    server_version = "stub-mediaserver/1.0"

    def log_message(self, *_args):  # 静音
        return

    # ------------------------------------------------------------------ 工具
    def _json(self, payload: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            return json.loads(raw or b"{}")
        except json.JSONDecodeError:
            return {}

    # ------------------------------------------------------------------ 路由
    def do_GET(self):  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/api/health":
            self._json({"ok": True, "app": "stub-mediaserver"})
            return
        if parsed.path == "/api/v1/ocr/doubao/page-image":
            q = parse_qs(parsed.query)
            self.server.calls.append(("page-image", {k: v[0] for k, v in q.items()}))  # type: ignore[attr-defined]
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(FAKE_PNG)))
            self.end_headers()
            self.wfile.write(FAKE_PNG)
            return
        self._json({"ok": False, "code": "NOT_FOUND", "message": parsed.path}, 404)

    def do_POST(self):  # noqa: N802
        parsed = urlparse(self.path)
        body = self._body()
        if parsed.path == "/api/v1/ocr/doubao/export":
            self.server.calls.append(("export", body))  # type: ignore[attr-defined]
            if body.get("page") == 999:
                self._json({"ok": False, "errors": [{"code": "PAGE_NOT_FOUND",
                                                     "message": "页不存在"}]}, 404)
                return
            book_id, chapter_id, page = body.get("book_id"), body.get("chapter_id"), body.get("page")
            self._json({
                "ok": True,
                "api_version": "1.0",
                "request_id": "req_stub_export",
                "book": {"id": book_id, "title": "测试书", "format": "pdf"},
                "chapter": {"id": chapter_id, "idx": 1, "title": "第一章", "char_count": 100,
                            "page_count": 2},
                "page": {
                    "page": page, "page_no": page, "pdf_page": 9, "page_count": 2,
                    "image_width": 1600, "image_height": 2328,
                    "image_sha256": "deadbeef",
                    "image_url": f"http://127.0.0.1:{self.server.server_port}"
                                 f"/api/v1/ocr/doubao/page-image?book_id={book_id}"
                                 f"&chapter_id={chapter_id}&page={page}",
                    "width": 1600, "height": 2328,
                    "existing_chars": 11,
                    "existing_text_excerpt": "测试正文一二三四五六七八九十",
                    "base_hash": "sha256:stubbase",
                },
                "prompt": {"format": "markdown", "text": "这是 stub 提示词", "chars": 7},
            })
            return
        if parsed.path == "/api/v1/ocr/doubao/import":
            self.server.calls.append(("import", body))  # type: ignore[attr-defined]
            self._json({
                "ok": True,
                "api_version": "1.0",
                "request_id": "req_stub_import",
                "applied": bool(body.get("apply")),
                "errors": [],
                "warnings": [],
                "checks": {
                    "identity": {"ok": True, "book_id": body.get("book_id")},
                    "schema": {"ok": True, "chars": 10},
                    "freshness": {"ok": True, "base_match": True},
                    "page_fidelity": {"ok": True, "similarity": 0.99, "threshold_similarity": 0.45},
                    "overall": {"ok": True},
                },
            })
            return
        self._json({"ok": False, "code": "NOT_FOUND", "message": parsed.path}, 404)


class StubServer:
    """上下文管理器：with StubServer() as srv: srv.base_url ..."""

    def __init__(self):
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._httpd.calls = []  # type: ignore[attr-defined]
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self._httpd.server_port}"

    @property
    def calls(self) -> list[tuple[str, dict[str, Any]]]:
        return self._httpd.calls  # type: ignore[attr-defined]

    def __enter__(self) -> "StubServer":
        self._thread.start()
        return self

    def __exit__(self, *_exc) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
