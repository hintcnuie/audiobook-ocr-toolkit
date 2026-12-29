"""命令：自检。检查服务连通性、本地 OCR 工具链、输出目录。"""

from __future__ import annotations

from typing import Any

from ..commands.base import Command, CommandContext, CommandResult
from ..commands.utils import out_dir


class DoctorCommand(Command):
    name = "doctor"
    summary = "自检：服务连通性、本地 OCR 工具链、输出目录"
    params = ()

    def execute(self, ctx: CommandContext) -> CommandResult:
        checks: dict[str, Any] = {}

        try:
            health = ctx.api().health()
            checks["server"] = {"ok": True, "base_url": ctx.settings.base_url, "health": health}
            ctx.log(f"服务正常：{ctx.settings.base_url}")
        except Exception as exc:  # noqa: BLE001
            checks["server"] = {"ok": False, "base_url": ctx.settings.base_url, "error": str(exc)}
            ctx.log(f"服务异常：{exc}")

        engine = ctx.ocr()
        tc = engine.toolchain()
        ocr_check: dict[str, Any] = {
            "ok": engine.available(),
            "engine": engine.name,
            "toolchain": {k: (str(v) if v else v) for k, v in tc.items()},
        }
        if ocr_check["ok"]:
            try:
                ocr_check["binary"] = str(engine.ensure_binary())
            except Exception as exc:  # noqa: BLE001
                ocr_check["ok"] = False
                ocr_check["error"] = str(exc)
        checks["ocr"] = ocr_check
        ctx.log(f"本地 OCR：{'可用' if ocr_check['ok'] else '不可用'}")

        try:
            directory = out_dir(ctx.settings)
            probe = directory / ".write_probe"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            checks["out_dir"] = {"ok": True, "path": str(directory)}
        except Exception as exc:  # noqa: BLE001
            checks["out_dir"] = {"ok": False, "path": str(ctx.settings.out_dir), "error": str(exc)}

        ok = bool(checks["server"]["ok"] and checks["ocr"]["ok"] and checks["out_dir"]["ok"])
        return CommandResult(
            command=self.name,
            ok=ok,
            message="自检全部通过" if ok else "自检存在问题，见 data.checks",
            data={"checks": checks, "settings": {
                "base_url": ctx.settings.base_url,
                "timeout": ctx.settings.timeout,
                "provider": ctx.settings.provider,
                "out_dir": str(ctx.settings.out_dir),
                "bin_dir": str(ctx.settings.bin_dir),
            }},
        )
