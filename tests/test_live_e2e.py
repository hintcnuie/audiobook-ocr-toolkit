"""真实工作台的冒烟测试（默认跳过，避免无意写库）。

启用方式：
    AB_OCR_LIVE=1 python -m unittest tests.test_live_e2e -v

只做 preview（apply=false），不会修改数据库。
"""

from __future__ import annotations

import os
import unittest

from ocr_toolkit.commands import CommandContext, run
from ocr_toolkit.config import Settings

LIVE = os.environ.get("AB_OCR_LIVE") == "1"


@unittest.skipUnless(LIVE, "需要真实工作台：设置 AB_OCR_LIVE=1 后运行")
class LiveEndToEndTest(unittest.TestCase):
    def setUp(self):
        self.ctx = CommandContext(settings=Settings.from_env())

    def tearDown(self):
        self.ctx.close()

    def test_doctor(self):
        result = run("doctor", context=self.ctx, params={})
        self.assertTrue(result.ok, result.message)

    def test_preview_single_page(self):
        result = run("run", context=self.ctx, params={
            "book_id": 475, "chapter_id": 2719, "pages": "1", "apply": False,
        })
        self.assertTrue(result.ok, result.message)
        record = result.data["records"][0]
        self.assertTrue(record["ok"], record)
        self.assertGreater(record.get("similarity") or 0, 0.45)


if __name__ == "__main__":
    unittest.main()
