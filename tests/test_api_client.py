"""API 客户端测试：跑在本地假服务上，不碰真实工作台。"""

from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from ocr_toolkit.api import OcrApiClient
from ocr_toolkit.config import Settings
from ocr_toolkit.errors import ApiError, ApiUnavailable

from .stub_server import StubServer


class ApiClientTest(unittest.TestCase):
    def setUp(self):
        self.server = StubServer().__enter__()
        self.settings = Settings(base_url=self.server.base_url, timeout=10)
        self.client = OcrApiClient(self.settings)

    def tearDown(self):
        self.client.close()
        self.server.__exit__(None, None, None)

    def test_health(self):
        self.assertTrue(self.client.health()["ok"])

    def test_export_page(self):
        task = self.client.export_page(1, 2, 1)
        self.assertEqual((task.book_id, task.chapter_id, task.page), (1, 2, 1))
        self.assertEqual(task.base_hash, "sha256:stubbase")
        self.assertIn("stub 提示词", task.prompt_text)
        # 客户端默认不要 base64，避免几 MB 的回包
        sent = [c for c in self.server.calls if c[0] == "export"][0][1]
        self.assertFalse(sent["options"]["include_image_base64"])

    def test_export_missing_page_raises_api_error(self):
        with self.assertRaises(ApiError) as ctx:
            self.client.export_page(1, 2, 999)
        self.assertEqual(ctx.exception.code, "PAGE_NOT_FOUND")

    def test_page_image_returns_bytes(self):
        data = self.client.page_image(1, 2, 1)
        self.assertTrue(data.startswith(b"\x89PNG"))

    def test_import_preview_and_apply(self):
        preview = self.client.import_result({
            "book_id": 1, "chapter_id": 2, "page": 1, "base_hash": "sha256:stubbase",
            "provider": "vision-ocr", "raw_text": "文本", "apply": False, "force": False,
        })
        self.assertTrue(preview.ok)
        self.assertFalse(preview.applied)

        applied = self.client.import_result({
            "book_id": 1, "chapter_id": 2, "page": 1, "base_hash": "sha256:stubbase",
            "provider": "vision-ocr", "raw_text": "文本", "apply": True, "force": False,
        })
        self.assertTrue(applied.applied)

    def test_unreachable_server_raises_unavailable(self):
        client = OcrApiClient(Settings(base_url="http://127.0.0.1:9", timeout=1))
        try:
            with self.assertRaises(ApiUnavailable):
                client.health()
        finally:
            client.close()


if __name__ == "__main__":
    unittest.main()
