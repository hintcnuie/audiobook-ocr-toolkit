"""命令：把识别结果导入工作台（预览校验 / 写库）。

raw_text 支持三种形态，与工作台一致：
  1. 已带 <<<DOUBAO_OCR_RESULT_BEGIN>>> 标记的回答（原样透传）；
  2. 纯 JSON 对象（version/book_id/chapter_id/page/text）；
  3. 纯正文（本命令自动按契约包成 JSON + 标记）。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from ..commands.base import Command, CommandContext, CommandResult, Param
from ..commands.utils import out_dir, page_stem, save_json
from ..config import DOC_MARK_BEGIN, DOC_MARK_END
from ..errors import ToolkitError
from ..ocr import build_result_payload, wrap_raw_text


def _read_text_param(text: str | None, text_file: Path | None) -> str:
    if text_file is not None:
        path = Path(text_file)
        if not path.exists():
            raise ToolkitError(f"文本文件不存在：{path}")
        return path.read_text(encoding="utf-8")
    if text == "-":
        return sys.stdin.read()
    return str(text or "")


def _as_raw_text(raw: str, book_id: int, chapter_id: int, page: int) -> str:
    stripped = raw.strip()
    if not stripped:
        raise ToolkitError("导入内容为空")
    if DOC_MARK_BEGIN in stripped or DOC_MARK_END in stripped:
        return stripped  # 原样透传，由服务端解析
    if stripped.startswith("{"):
        try:
            obj = json.loads(stripped)
        except json.JSONDecodeError:
            return wrap_raw_text(build_result_payload(book_id, chapter_id, page, stripped))
        if isinstance(obj, dict) and "text" in obj:
            return wrap_raw_text(
                {
                    "version": int(obj.get("version") or 1),
                    "book_id": int(obj.get("book_id") or book_id),
                    "chapter_id": int(obj.get("chapter_id") or chapter_id),
                    "page": int(obj.get("page") or page),
                    "text": str(obj.get("text") or ""),
                }
            )
        return stripped
    return wrap_raw_text(build_result_payload(book_id, chapter_id, page, stripped))


class ImportResultCommand(Command):
    name = "import"
    summary = "把 OCR 结果导入工作台：apply=false 预览校验，apply=true 写入数据库"
    params = (
        Param("book_id", "int", required=True, help="图书 ID"),
        Param("chapter_id", "int", required=True, help="章节 ID"),
        Param("page", "int", required=True, help="页序号"),
        Param("text", "str", None, help="OCR 正文 / JSON / 带标记的回答；- 表示从 stdin 读"),
        Param("text_file", "path", None, help="从文件读取 OCR 正文"),
        Param("base_hash", "str", None, help="导出的 base_hash；不填则自动调用 export 获取"),
        Param("provider", "str", None, help="识别来源标记，默认 vision-ocr"),
        Param("apply", "bool", False, help="true=写入数据库，false=只预览校验"),
        Param("force", "bool", False, help="true=跳过相符性校验强制写入"),
    )

    def execute(self, ctx: CommandContext) -> CommandResult:
        raw = _read_text_param(self.text, self.text_file)
        raw_text = _as_raw_text(raw, int(self.book_id), int(self.chapter_id), int(self.page))

        base_hash = str(self.base_hash or "").strip()
        warnings: list[str] = []
        if not base_hash:
            task = ctx.api().export_page(int(self.book_id), int(self.chapter_id), int(self.page))
            base_hash = task.base_hash
            warnings.append("未提供 base_hash，已调用 export 自动获取当前值")

        body: dict[str, Any] = {
            "book_id": int(self.book_id),
            "chapter_id": int(self.chapter_id),
            "page": int(self.page),
            "base_hash": base_hash,
            "provider": str(self.provider or ctx.settings.provider),
            "raw_text": raw_text,
            "apply": bool(self.apply),
            "force": bool(self.force),
        }
        ctx.log(f"导入{'（写库）' if self.apply else '（预览）'}：book={self.book_id} ch={self.chapter_id} p={self.page}")
        outcome = ctx.api().import_result(body)

        directory = out_dir(ctx.settings)
        stem = page_stem(int(self.book_id), int(self.chapter_id), int(self.page))
        suffix = "apply" if self.apply else "preview"
        result_path = save_json(directory / f"{stem}.{suffix}.json", outcome.as_dict())

        ok = outcome.ok and (not self.apply or outcome.applied)
        if outcome.ok and self.apply and not outcome.applied:
            warnings.append("服务端校验通过但没有写入（applied=false），请检查是否被其它保护条件拦下")

        ctx.log(outcome.summary_line())
        return CommandResult(
            command=self.name,
            ok=ok,
            message=outcome.summary_line(),
            data={
                "outcome": outcome.as_dict(),
                "payload": {k: v for k, v in body.items() if k != "raw_text"},
                "raw_text": raw_text,
            },
            artifacts=[str(result_path)],
            errors=list(outcome.errors),
            warnings=warnings + [str(w.get("message") or w) for w in outcome.warnings],
        )
