"""把 Vision OCR 的行级结果拼成符合工作台契约的正文。

工作台提示词要求：
  - 版面硬换行（排版导致的折行）要合并，不留换行；
  - 自然段之间只保留一个换行符；
  - 不加 Markdown、不补写、看不清用「□」。

这里用「行间距 + 首行缩进」两个信号判断自然段，中文按 CJK 直接拼接，
英文/数字之间补一个空格。
"""

from __future__ import annotations

import re
import statistics
from dataclasses import dataclass
from typing import Any, Iterable, Sequence

from ..config import DOC_MARK_BEGIN, DOC_MARK_END

# 用于「相符性」比较的归一化：只保留中文/字母/数字并转小写（与工作台算法一致）
_NON_CONTENT_RE = re.compile(r"[^\u4e00-\u9fff\u3400-\u4dbfa-zA-Z0-9]")

_ASCII_ALNUM = re.compile(r"[A-Za-z0-9]")

# 超过页宽 1% 的左缩进才认为可能是「首行缩进」，用来过滤 OCR 坐标抖动
INDENT_MIN_OFFSET = 0.012
# 估计正文左边界时按页宽 2% 分档
MARGIN_BIN = 0.02


@dataclass
class OcrLine:
    text: str
    conf: float
    x: float
    y: float
    w: float
    h: float


def lines_from_payload(lines: Iterable[dict[str, Any]]) -> list[OcrLine]:
    out: list[OcrLine] = []
    for item in lines:
        text = str(item.get("text") or "").strip()
        if not text:
            continue
        out.append(
            OcrLine(
                text=text,
                conf=float(item.get("conf") or 0.0),
                x=float(item.get("x") or 0.0),
                y=float(item.get("y") or 0.0),
                w=float(item.get("w") or 0.0),
                h=float(item.get("h") or 0.0),
            )
        )
    return out


def _body_margin(ordered: Sequence[OcrLine]) -> float:
    """正文左边界：取行首 x 最密集的那一档（避免被页码、脚注等孤立行带偏）。"""
    bins: dict[int, list[float]] = {}
    for line in ordered:
        bins.setdefault(int(line.x / MARGIN_BIN), []).append(line.x)
    dominant = max(bins.values(), key=len)
    return statistics.median(dominant)


def _indent_offset(ordered: Sequence[OcrLine], margin: float) -> float | None:
    """估计「首行缩进」偏移量：比正文左边界明显靠右的行，取其中位数。

    不假设字号和版心宽度，自适应不同页面；偏移不足页宽 1% 的噪声不算缩进。
    """
    offsets = sorted(l.x - margin for l in ordered)
    candidates = [o for o in offsets if o > INDENT_MIN_OFFSET]
    if not candidates:
        return None
    if len(candidates) == 1:
        return candidates[0] if candidates[0] > 0.02 else None
    return statistics.median(candidates)


def _join(parts: Sequence[str]) -> str:
    """拼接同一自然段内的多行文字（处理中英混排的空格）。"""
    out = ""
    for part in parts:
        if not out:
            out = part
            continue
        if _ASCII_ALNUM.match(out[-1]) and _ASCII_ALNUM.match(part[0]):
            out += " " + part
        else:
            out += part
    return out


def build_paragraphs(
    lines: Sequence[OcrLine],
    *,
    gap_ratio: float = 1.5,
    min_gap: float = 0.008,
) -> list[list[OcrLine]]:
    """按阅读顺序分行分段：竖排转横向这里不处理，PDF 页面默认单栏横排。"""
    ordered = sorted(lines, key=lambda l: (-l.y, l.x))
    if not ordered:
        return []
    margin = _body_margin(ordered)
    indent = _indent_offset(ordered, margin)
    paragraphs: list[list[OcrLine]] = []
    current: list[OcrLine] = []
    prev: OcrLine | None = None
    for line in ordered:
        if prev is not None:
            gap = prev.y - line.y
            big_gap = gap > max(gap_ratio * max(prev.h, line.h), min_gap)
            indented = indent is not None and (line.x - margin) >= indent * 0.5
            if big_gap or indented:
                paragraphs.append(current)
                current = []
        current.append(line)
        prev = line
    if current:
        paragraphs.append(current)
    return paragraphs


def paragraphs_to_text(paragraphs: Sequence[Sequence[OcrLine]]) -> str:
    """自然段之间单个换行；段内硬换行合并。"""
    blocks = [_join([l.text for l in para]).strip() for para in paragraphs]
    return "\n".join(b for b in blocks if b)


def lines_to_text(lines: Sequence[OcrLine]) -> str:
    return paragraphs_to_text(build_paragraphs(lines))


def normalize_for_fidelity(text: str) -> str:
    """与工作台一致的内容归一化，用于本地粗算相似度。"""
    return _NON_CONTENT_RE.sub("", str(text or "")).lower()


def text_similarity(a: str, b: str) -> float:
    """本地粗算相似度，仅供参考；最终以服务端 preview 的判定为准。"""
    import difflib

    na, nb = normalize_for_fidelity(a), normalize_for_fidelity(b)
    if not na and not nb:
        return 1.0
    if not na or not nb:
        return 0.0
    return round(difflib.SequenceMatcher(None, na, nb, autojunk=False).ratio(), 4)


def build_result_payload(book_id: int, chapter_id: int, page: int, text: str) -> dict[str, Any]:
    """工作台规定的 OCR 结果对象（只允许 5 个字段，version 固定 1）。"""
    return {"version": 1, "book_id": int(book_id), "chapter_id": int(chapter_id), "page": int(page), "text": text}


def wrap_raw_text(payload: dict[str, Any]) -> str:
    """按提示词要求，把结果包在首尾标记之间。"""
    import json

    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return f"{DOC_MARK_BEGIN}\n{body}\n{DOC_MARK_END}"
