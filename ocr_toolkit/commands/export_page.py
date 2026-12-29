"""命令：导出任务（提示词 + 页面图）。

对应 POST /api/v1/ocr/doubao/export，并额外把页面图落到本地，方便离线 OCR。
"""

from __future__ import annotations

from ..commands.base import Command, CommandContext, CommandResult, Param
from ..commands.utils import out_dir, page_stem, save_json, save_text
from ..errors import ToolkitError


class ExportPageCommand(Command):
    name = "export"
    summary = "导出某一页的 OCR 任务：提示词、页面图片、base_hash"
    params = (
        Param("book_id", "int", required=True, help="图书 ID"),
        Param("chapter_id", "int", required=True, help="章节 ID"),
        Param("page", "int", required=True, help="页序号（1 起）"),
        Param("width", "int", 0, help="渲染宽度（像素，0=用服务端默认）"),
    )

    def execute(self, ctx: CommandContext) -> CommandResult:
        task = ctx.api().export_page(
            int(self.book_id), int(self.chapter_id), int(self.page), width=int(self.width or 0) or None
        )
        ctx.log(f"导出成功：{task.book_title} / {task.chapter_title} / 第 {task.page} 页")

        directory = out_dir(ctx.settings)
        stem = page_stem(task.book_id, task.chapter_id, task.page)
        prompt_path = save_text(directory / f"{stem}.prompt.md", task.prompt_text)
        image_bytes = ctx.api().page_image(task.book_id, task.chapter_id, task.page)
        image_path = directory / f"{stem}.png"
        image_path.write_bytes(image_bytes)
        export_path = save_json(
            directory / f"{stem}.export.json",
            {k: v for k, v in task.raw.items() if k != "page"},
        )

        if len(image_bytes) < 1024:
            raise ToolkitError(f"页面图片异常偏小（{len(image_bytes)} 字节），请检查图片接口")

        ctx.log(f"提示词：{prompt_path}")
        ctx.log(f"页面图：{image_path}")
        return CommandResult(
            command=self.name,
            ok=True,
            message=f"已导出 {task.book_title} 第 {task.page} 页（{task.width}×{task.height}）",
            data={
                "task": task.as_dict(),
                "prompt_path": str(prompt_path),
                "image_path": str(image_path),
                "export_path": str(export_path),
                "prompt_text": task.prompt_text,
            },
            artifacts=[str(prompt_path), str(image_path), str(export_path)],
        )
