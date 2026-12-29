"""命令：本地 OCR 识别（对页面图做逐字识别并拼段）。

两种取图方式：
  - 给 image：直接识别本地图片；
  - 给 book_id/chapter_id/page：先向工作台取页面 PNG 再识别。
"""

from __future__ import annotations

from ..commands.base import Command, CommandContext, CommandResult, Param
from ..commands.utils import out_dir, page_stem, save_text
from ..errors import ToolkitError


class RecognizeCommand(Command):
    name = "ocr"
    summary = "对页面图做本地 Vision OCR，输出符合工作台契约的正文"
    params = (
        Param("book_id", "int", 0, help="图书 ID（给 image 时可省略）"),
        Param("chapter_id", "int", 0, help="章节 ID（给 image 时可省略）"),
        Param("page", "int", 0, help="页序号（给 image 时可省略）"),
        Param("image", "path", None, help="本地图片路径；不填则按图书/章节/页取图"),
    )

    def execute(self, ctx: CommandContext) -> CommandResult:
        image_path = self.image
        if image_path is None:
            if not (self.book_id and self.chapter_id and self.page):
                raise ToolkitError("请给 image，或同时给 book_id / chapter_id / page")
            directory = out_dir(ctx.settings)
            image_path = directory / f"{page_stem(self.book_id, self.chapter_id, self.page)}.png"
            image_path.write_bytes(
                ctx.api().page_image(int(self.book_id), int(self.chapter_id), int(self.page))
            )
            ctx.log(f"已取页面图：{image_path.name}")

        ctx.log(f"开始 OCR：{image_path.name}")
        result = ctx.ocr().recognize(image_path)
        text = result.text
        if not text.strip():
            return CommandResult.failure(self.name, "OCR 没有识别到正文")

        directory = out_dir(ctx.settings)
        if self.book_id and self.chapter_id and self.page:
            stem = page_stem(self.book_id, self.chapter_id, self.page)
        else:
            stem = f"local_{image_path.stem}"
        text_path = save_text(directory / f"{stem}.ocr.txt", text)

        ctx.log(f"OCR 完成：{result.chars} 字 / {len(result.lines)} 行，平均置信度 {result.avg_confidence}")
        return CommandResult(
            command=self.name,
            ok=True,
            message=f"识别完成：{result.chars} 字",
            data={
                "text": text,
                "text_path": str(text_path),
                "image_path": str(image_path),
                "stats": result.as_dict(),
            },
            artifacts=[str(text_path)],
        )
