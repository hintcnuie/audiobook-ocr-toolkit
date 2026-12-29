"""命令层测试：假服务 + 假 OCR，验证业务编排与请求体。"""

from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from ocr_toolkit.commands import CommandContext, run
from ocr_toolkit.config import DOC_MARK_BEGIN, Settings
from ocr_toolkit.ocr.engine import OcrImageResult
from ocr_toolkit.ocr.text_layout import OcrLine

from .stub_server import StubServer

OCR_TEXT = "测试正文一二三四五六七八九十"


def fake_recognize(self, image_path):  # noqa: ANN001
    return OcrImageResult(
        image_path=Path(image_path),
        width_px=1600,
        height_px=2328,
        lines=[
            OcrLine("测试正文一二三四五六七八九十", 0.9, 0.03, 0.6, 0.7, 0.02),
        ],
    )


class CommandTest(unittest.TestCase):
    def setUp(self):
        self.server = StubServer().__enter__()
        self.tmp = TemporaryDirectory()
        self.settings = Settings(
            base_url=self.server.base_url,
            timeout=10,
            out_dir=Path(self.tmp.name) / "exports",
            bin_dir=Path(self.tmp.name) / "bin",
        )
        self.ctx = CommandContext(settings=self.settings)
        self._patch = patch.object(
            __import__("ocr_toolkit.ocr.engine", fromlist=["VisionImageOcr"]).VisionImageOcr,
            "recognize",
            fake_recognize,
        )
        self._patch.start()

    def tearDown(self):
        self._patch.stop()
        self.ctx.close()
        self.server.__exit__(None, None, None)
        self.tmp.cleanup()

    # ------------------------------------------------------------------ export
    def test_export_writes_prompt_image_and_meta(self):
        result = run("export", context=self.ctx, params={"book_id": 1, "chapter_id": 2, "page": 1})
        self.assertTrue(result.ok, result.message)
        task = result.data["task"]
        self.assertEqual(task["base_hash"], "sha256:stubbase")
        for path in (result.data["prompt_path"], result.data["image_path"], result.data["export_path"]):
            self.assertTrue(Path(path).exists(), path)
        self.assertEqual(len(result.artifacts), 3)

    def test_export_propagates_api_error(self):
        with self.assertRaises(Exception) as ctx:
            run("export", context=self.ctx, params={"book_id": 1, "chapter_id": 2, "page": 999})
        self.assertIn("PAGE_NOT_FOUND", str(ctx.exception))

    # ------------------------------------------------------------------ ocr
    def test_ocr_fetches_image_and_writes_text(self):
        result = run("ocr", context=self.ctx, params={"book_id": 1, "chapter_id": 2, "page": 1})
        self.assertTrue(result.ok, result.message)
        self.assertEqual(result.data["text"], OCR_TEXT)
        self.assertTrue(Path(result.data["text_path"]).exists())
        self.assertEqual(result.data["stats"]["chars"], len(OCR_TEXT))

    def test_ocr_requires_page_when_no_image(self):
        with self.assertRaises(Exception) as ctx:
            run("ocr", context=self.ctx, params={"image": None})
        self.assertIn("请给 image", str(ctx.exception))

    # ------------------------------------------------------------------ import
    def test_import_plain_text_is_wrapped_with_markers(self):
        result = run("import", context=self.ctx, params={
            "book_id": 1, "chapter_id": 2, "page": 1, "text": OCR_TEXT,
            "base_hash": "sha256:stubbase", "apply": False,
        })
        self.assertTrue(result.ok, result.message)
        sent = [c for c in self.server.calls if c[0] == "import"][-1][1]
        self.assertTrue(sent["raw_text"].startswith(DOC_MARK_BEGIN))
        self.assertIn('"version":1', sent["raw_text"])
        self.assertFalse(sent["apply"])

    def test_import_passthrough_markers(self):
        raw = f"{DOC_MARK_BEGIN}\n{{\"version\":1,\"book_id\":1,\"chapter_id\":2,\"page\":1,\"text\":\"abc\"}}\n<<<DOUBAO_OCR_RESULT_END>>>"
        run("import", context=self.ctx, params={
            "book_id": 1, "chapter_id": 2, "page": 1, "text": raw,
            "base_hash": "sha256:stubbase", "apply": False,
        })
        sent = [c for c in self.server.calls if c[0] == "import"][-1][1]
        self.assertEqual(sent["raw_text"], raw)

    def test_import_apply_sets_flags(self):
        result = run("import", context=self.ctx, params={
            "book_id": 1, "chapter_id": 2, "page": 1, "text": OCR_TEXT,
            "base_hash": "sha256:stubbase", "apply": True,
        })
        self.assertTrue(result.ok)
        self.assertTrue(result.data["outcome"]["applied"])

    def test_import_auto_fetches_base_hash(self):
        result = run("import", context=self.ctx, params={
            "book_id": 1, "chapter_id": 2, "page": 1, "text": OCR_TEXT,
        })
        sent = [c for c in self.server.calls if c[0] == "import"][-1][1]
        self.assertEqual(sent["base_hash"], "sha256:stubbase")
        self.assertTrue(result.warnings)

    def test_import_empty_text_fails(self):
        with self.assertRaises(Exception):
            run("import", context=self.ctx, params={"book_id": 1, "chapter_id": 2, "page": 1, "text": "  "})

    # ------------------------------------------------------------------ run
    def test_run_preview_two_pages(self):
        result = run("run", context=self.ctx, params={
            "book_id": 1, "chapter_id": 2, "pages": "1-2", "apply": False,
        })
        self.assertTrue(result.ok, result.message)
        self.assertEqual(result.data["summary"]["ok_pages"], 2)
        self.assertEqual(result.data["summary"]["applied_pages"], 0)
        imports = [c for c in self.server.calls if c[0] == "import"]
        self.assertTrue(all(not body["apply"] for _, body in imports))

    def test_run_apply_two_pages(self):
        result = run("run", context=self.ctx, params={
            "book_id": 1, "chapter_id": 2, "pages": "1-2", "apply": True,
        })
        self.assertTrue(result.ok, result.message)
        self.assertEqual(result.data["summary"]["applied_pages"], 2)
        imports = [c for c in self.server.calls if c[0] == "import"]
        # 每页 2 次：先预览再写入
        self.assertEqual(len(imports), 4)
        self.assertEqual([body["apply"] for _, body in imports], [False, True, False, True])

    def test_run_reports_failed_page(self):
        result = run("run", context=self.ctx, params={
            "book_id": 1, "chapter_id": 2, "pages": "999",
        })
        self.assertFalse(result.ok)
        self.assertEqual(result.data["summary"]["failed_pages"], [999])

    # ------------------------------------------------------------------ doctor
    def test_doctor_reports_server_ok(self):
        result = run("doctor", context=self.ctx, params={})
        self.assertTrue(result.data["checks"]["server"]["ok"])
        self.assertTrue(result.data["checks"]["out_dir"]["ok"])


if __name__ == "__main__":
    unittest.main()
