"""正文拼接规则的单元测试（不依赖网络、不依赖 macOS）。"""

from __future__ import annotations

import unittest

from ocr_toolkit.commands.utils import parse_page_spec
from ocr_toolkit.errors import ToolkitError
from ocr_toolkit.ocr.text_layout import (
    OcrLine,
    build_paragraphs,
    lines_to_text,
    text_similarity,
    wrap_raw_text,
    build_result_payload,
)


def line(text: str, y: float, x: float = 0.03, h: float = 0.02, w: float = 0.7) -> OcrLine:
    return OcrLine(text=text, conf=0.9, x=x, y=y, w=w, h=h)


class TextLayoutTest(unittest.TestCase):
    def test_hard_wrap_is_merged_in_one_paragraph(self):
        lines = [
            line("第一行被排版硬换行的句", 0.50),
            line("子继续。", 0.478, w=0.2),
        ]
        self.assertEqual(lines_to_text(lines), "第一行被排版硬换行的句子继续。")

    def test_large_gap_starts_new_paragraph(self):
        lines = [
            line("第一段结束。", 0.60, w=0.3),
            line("第二段开始。", 0.52, w=0.3),
        ]
        self.assertEqual(lines_to_text(lines), "第一段结束。\n第二段开始。")

    def test_indent_starts_new_paragraph(self):
        lines = [
            line("上一段占满整行的正文到此结束。", 0.60, x=0.03, w=0.74),
            line("这是新段落的首行（缩进两字）。", 0.563, x=0.078, w=0.70),
        ]
        self.assertEqual(
            lines_to_text(lines),
            "上一段占满整行的正文到此结束。\n这是新段落的首行（缩进两字）。",
        )

    def test_latin_words_get_space(self):
        lines = [
            line("PowerShell", 0.60, w=0.2),
            line("scripts are here.", 0.58, w=0.3),
        ]
        self.assertEqual(lines_to_text(lines), "PowerShell scripts are here.")

    def test_lines_are_ordered_by_reading_order(self):
        lines = [line("第二行", 0.582, w=0.2), line("第一行", 0.60, w=0.2)]
        self.assertEqual(lines_to_text(lines), "第一行第二行")

    def test_paragraphs_grouping(self):
        lines = [
            line("A", 0.80, h=0.02),
            line("B", 0.60, h=0.02),
        ]
        self.assertEqual(len(build_paragraphs(lines)), 2)

    def test_result_payload_and_markers(self):
        payload = build_result_payload(1, 2, 3, "文本")
        self.assertEqual(payload, {"version": 1, "book_id": 1, "chapter_id": 2, "page": 3, "text": "文本"})
        raw = wrap_raw_text(payload)
        self.assertTrue(raw.startswith("<<<DOUBAO_OCR_RESULT_BEGIN>>>"))
        self.assertTrue(raw.endswith("<<<DOUBAO_OCR_RESULT_END>>>"))
        self.assertIn('"page":3', raw)

    def test_similarity_ignores_punctuation(self):
        self.assertEqual(text_similarity("你好，世界。", "你好世界"), 1.0)
        self.assertLess(text_similarity("完全不同", "另一段文字"), 0.5)


class PageSpecTest(unittest.TestCase):
    def test_single(self):
        self.assertEqual(parse_page_spec("3"), [3])

    def test_range(self):
        self.assertEqual(parse_page_spec("1-3"), [1, 2, 3])

    def test_mixed_and_dedup(self):
        self.assertEqual(parse_page_spec("1,3-4,3"), [1, 3, 4])

    def test_invalid(self):
        with self.assertRaises(ToolkitError):
            parse_page_spec("4-2")
        with self.assertRaises(ToolkitError):
            parse_page_spec("abc")


if __name__ == "__main__":
    unittest.main()
