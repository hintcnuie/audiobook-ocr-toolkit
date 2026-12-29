"""命令：一键跑完整链路（导出 → 本地 OCR → 预览校验 → 可选写库）。

内部直接复用其它 Command，保证「单步操作」和「一键操作」走的是同一套逻辑。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..commands.base import Command, CommandContext, CommandResult, Param
from ..commands.utils import parse_page_spec
from ..errors import ToolkitError
from .export_page import ExportPageCommand
from .import_result import ImportResultCommand
from .recognize import RecognizeCommand


class RunPipelineCommand(Command):
    name = "run"
    summary = "一键：导出页面 → 本地 OCR → 预览校验（可选写库）"
    params = (
        Param("book_id", "int", required=True, help="图书 ID"),
        Param("chapter_id", "int", required=True, help="章节 ID"),
        Param("pages", "str", "1", help="页范围：1 / 1-4 / 1,3,5-6"),
        Param("apply", "bool", False, help="true=校验通过后写入数据库"),
        Param("force", "bool", False, help="true=跳过相符性校验强制写入"),
        Param("provider", "str", None, help="识别来源标记，默认 vision-ocr"),
    )

    def execute(self, ctx: CommandContext) -> CommandResult:
        pages = parse_page_spec(str(self.pages))
        records: list[dict[str, Any]] = []
        artifacts: list[str] = []
        errors: list[dict[str, Any]] = []
        warnings: list[str] = []
        texts: dict[str, str] = {}

        for page in pages:
            ctx.log(f"===== 第 {page} 页 =====")
            record: dict[str, Any] = {"page": page, "ok": False, "applied": False}
            try:
                export = ExportPageCommand(
                    book_id=self.book_id, chapter_id=self.chapter_id, page=page
                ).execute(ctx)
                if not export.ok:
                    record.update({"stage": "export", "message": export.message, "errors": export.errors})
                    records.append(record)
                    errors.extend(export.errors)
                    continue
                artifacts.extend(export.artifacts)
                record["export"] = export.data["task"]

                ocr = RecognizeCommand(
                    book_id=self.book_id,
                    chapter_id=self.chapter_id,
                    page=page,
                    image=Path(export.data["image_path"]),
                ).execute(ctx)
                artifacts.extend(ocr.artifacts)
                if not ocr.ok:
                    record.update({"stage": "ocr", "message": ocr.message})
                    records.append(record)
                    continue
                record["ocr"] = ocr.data["stats"]
                texts[str(page)] = ocr.data["text"]

                preview = ImportResultCommand(
                    book_id=self.book_id,
                    chapter_id=self.chapter_id,
                    page=page,
                    text=ocr.data["text"],
                    base_hash=export.data["task"]["base_hash"],
                    provider=self.provider,
                    apply=False,
                    force=self.force,
                ).execute(ctx)
                artifacts.extend(preview.artifacts)
                preview_checks = (preview.data.get("outcome") or {}).get("checks") or {}
                record["similarity"] = (preview_checks.get("page_fidelity") or {}).get("similarity")
                record["checks"] = preview_checks

                if self.apply and preview.ok:
                    final = ImportResultCommand(
                        book_id=self.book_id,
                        chapter_id=self.chapter_id,
                        page=page,
                        text=ocr.data["text"],
                        base_hash=export.data["task"]["base_hash"],
                        provider=self.provider,
                        apply=True,
                        force=self.force,
                    ).execute(ctx)
                    artifacts.extend(final.artifacts)
                    record.update(
                        {
                            "ok": final.ok,
                            "applied": bool((final.data.get("outcome") or {}).get("applied")),
                            "message": final.message,
                            "errors": final.errors,
                        }
                    )
                    errors.extend(final.errors)
                    warnings.extend(final.warnings)
                else:
                    record.update({"ok": preview.ok, "applied": False, "message": preview.message,
                                   "errors": preview.errors})
                    errors.extend(preview.errors)
                    warnings.extend(preview.warnings)
            except ToolkitError as exc:
                record.update({"stage": "exception", "message": str(exc)})
                errors.append({"code": exc.__class__.__name__, "message": str(exc)})
            records.append(record)
            ctx.log(f"第 {page} 页：ok={record['ok']} 写入={record['applied']} 相似度={record.get('similarity')}")

        done = [r for r in records if r["ok"]]
        applied = [r for r in records if r["applied"]]
        summary = {
            "pages": pages,
            "page_count": len(pages),
            "ok_pages": len(done),
            "applied_pages": len(applied),
            "failed_pages": [r["page"] for r in records if not r["ok"]],
            "mode": "apply" if self.apply else "preview",
        }
        ok = len(done) == len(pages) and (not self.apply or len(applied) == len(pages))
        message = (
            f"{len(done)}/{len(pages)} 页校验通过"
            + (f"，已写入 {len(applied)} 页" if self.apply else "（预览，未写入）")
        )
        return CommandResult(
            command=self.name,
            ok=ok,
            message=message,
            data={"summary": summary, "records": records, "texts": texts},
            artifacts=list(dict.fromkeys(artifacts)),
            errors=errors,
            warnings=list(dict.fromkeys(warnings)),
        )
