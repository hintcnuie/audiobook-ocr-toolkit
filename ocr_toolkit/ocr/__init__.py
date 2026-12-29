"""OCR 层：本地识别引擎 + 正文拼接规则。"""

from .engine import OcrImageResult, VisionImageOcr
from .text_layout import (
    OcrLine,
    build_paragraphs,
    build_result_payload,
    lines_to_text,
    paragraphs_to_text,
    text_similarity,
    wrap_raw_text,
)

__all__ = [
    "VisionImageOcr",
    "OcrImageResult",
    "OcrLine",
    "build_paragraphs",
    "paragraphs_to_text",
    "lines_to_text",
    "build_result_payload",
    "wrap_raw_text",
    "text_similarity",
]
