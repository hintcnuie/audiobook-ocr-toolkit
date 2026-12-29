"""接口返回值的结构化模型：导出任务、页面图片、导入校验结果。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ExportTask:
    """POST /api/v1/ocr/doubao/export 的结果。"""

    book_id: int
    chapter_id: int
    page: int
    book_title: str
    chapter_title: str
    page_count: int
    prompt_text: str
    base_hash: str
    image_url: str
    image_sha256: str
    existing_text_excerpt: str
    existing_chars: int
    width: int
    height: int
    request_id: str
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> "ExportTask":
        book = payload.get("book") or {}
        chapter = payload.get("chapter") or {}
        page = payload.get("page") or {}
        prompt = payload.get("prompt") or {}
        return cls(
            book_id=int(book.get("id") or (payload.get("rules") or {}).get("identity", {}).get("book_id") or 0),
            chapter_id=int(chapter.get("id") or 0),
            page=int(page.get("page") or 0),
            book_title=str(book.get("title") or ""),
            chapter_title=str(chapter.get("title") or ""),
            page_count=int(page.get("page_count") or 0),
            prompt_text=str(prompt.get("text") or ""),
            base_hash=str(page.get("base_hash") or ""),
            image_url=str(page.get("image_url") or ""),
            image_sha256=str(page.get("image_sha256") or ""),
            existing_text_excerpt=str(page.get("existing_text_excerpt") or ""),
            existing_chars=int(page.get("existing_chars") or 0),
            width=int(page.get("width") or 0),
            height=int(page.get("height") or 0),
            request_id=str(payload.get("request_id") or ""),
            raw=payload,
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "book_id": self.book_id,
            "chapter_id": self.chapter_id,
            "page": self.page,
            "book_title": self.book_title,
            "chapter_title": self.chapter_title,
            "page_count": self.page_count,
            "base_hash": self.base_hash,
            "image_url": self.image_url,
            "image_sha256": self.image_sha256,
            "existing_chars": self.existing_chars,
            "existing_text_excerpt": self.existing_text_excerpt,
            "width": self.width,
            "height": self.height,
            "prompt_chars": len(self.prompt_text),
            "request_id": self.request_id,
        }


@dataclass
class ImportOutcome:
    """POST /api/v1/ocr/doubao/import 的结果。"""

    ok: bool
    applied: bool
    checks: dict[str, Any]
    errors: list[dict[str, Any]]
    warnings: list[dict[str, Any]]
    request_id: str
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> "ImportOutcome":
        return cls(
            ok=bool(payload.get("ok")),
            applied=bool(payload.get("applied")),
            checks=dict(payload.get("checks") or {}),
            errors=list(payload.get("errors") or []),
            warnings=list(payload.get("warnings") or []),
            request_id=str(payload.get("request_id") or ""),
            raw=payload,
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "applied": self.applied,
            "request_id": self.request_id,
            "checks": self.checks,
            "errors": self.errors,
            "warnings": self.warnings,
        }

    def summary_line(self) -> str:
        fid = (self.checks.get("page_fidelity") or {})
        parts = [
            f"ok={'是' if self.ok else '否'}",
            f"写入={'是' if self.applied else '否'}",
        ]
        if "similarity" in fid:
            parts.append(f"相似度={fid.get('similarity')}")
            parts.append(f"阈值={fid.get('threshold_similarity')}")
        if self.errors:
            parts.append("错误：" + "；".join(f"{e.get('code')}:{e.get('message')}" for e in self.errors))
        return "，".join(parts)
