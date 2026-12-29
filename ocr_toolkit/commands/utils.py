"""命令共用的小工具：目录、文件命名、页范围解析。"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from ..config import Settings
from ..errors import ToolkitError


def page_stem(book_id: int, chapter_id: int, page: int) -> str:
    return f"b{book_id}_ch{chapter_id}_p{page}"


def out_dir(settings: Settings) -> Path:
    path = Path(settings.out_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_text(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def save_json(path: Path, payload: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def parse_page_spec(spec: str) -> list[int]:
    """把 "1"、"1-4"、"1,3,5-6" 解析成页码列表（去重、保序）。"""
    raw = str(spec or "").strip()
    if not raw:
        raise ToolkitError("页范围不能为空")
    pages: list[int] = []
    for chunk in raw.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        m = re.fullmatch(r"(\d+)\s*-\s*(\d+)", chunk)
        if m:
            start, end = int(m.group(1)), int(m.group(2))
            if end < start:
                raise ToolkitError(f"页范围 {chunk} 的结束页小于起始页")
            pages.extend(range(start, end + 1))
            continue
        m = re.fullmatch(r"\d+", chunk)
        if not m:
            raise ToolkitError(f"无法解析页范围：{chunk}（示例：1 / 1-4 / 1,3,5-6）")
        pages.append(int(chunk))
    if not pages:
        raise ToolkitError("页范围没有有效页码")
    return list(dict.fromkeys(pages))
