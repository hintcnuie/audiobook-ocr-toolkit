"""把 Command 放到后台线程执行，避免 UI 卡死。"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QThread, Signal

from ..commands import CommandContext, run
from ..config import Settings


class CommandWorker(QThread):
    """执行一个命令并回传 CommandResult。"""

    finished_ok = Signal(object)  # CommandResult
    failed = Signal(str)
    log = Signal(str)

    def __init__(self, name: str, params: dict[str, Any], settings: Settings, parent=None):
        super().__init__(parent)
        self.command_name = name
        self.params = params
        self.settings = settings

    def run(self) -> None:  # noqa: D401 - Qt 接口
        ctx = CommandContext(settings=self.settings, log=self.log.emit)
        try:
            result = run(self.command_name, context=ctx, params=self.params)
        except Exception as exc:  # noqa: BLE001 - 线程内异常一律转成 UI 提示
            self.failed.emit(f"{exc.__class__.__name__}: {exc}")
        else:
            self.finished_ok.emit(result)
        finally:
            ctx.close()
