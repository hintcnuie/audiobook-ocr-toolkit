"""Command 模式的基础设施。

设计目标：同一套业务功能，既能被 UI 按钮触发，也能被 CLI（AI 后台）调用。
  - 每个业务动作是一个 Command 子类，参数用 Param 声明；
  - Command 自己不创建网络/OCR 资源，资源统一由 CommandContext 注入；
  - 返回 CommandResult（可 JSON 序列化），UI 和 CLI 各自决定怎么展示。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, ClassVar, Iterable

from ..api import OcrApiClient
from ..config import Settings
from ..errors import ToolkitError
from ..ocr import VisionImageOcr

LogFn = Callable[[str], None]


def _noop_log(_: str) -> None:
    return None


@dataclass(frozen=True)
class Param:
    """一个命令参数（同时用于 CLI 参数生成和 UI 表单生成）。"""

    name: str
    kind: str = "str"  # str | int | bool | path
    default: Any = None
    required: bool = False
    help: str = ""

    def coerce(self, value: Any) -> Any:
        if self.kind == "bool":
            if isinstance(value, bool):
                return value
            if value is None or value == "":
                return bool(self.default)
            return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}
        if value is None or (isinstance(value, str) and not value.strip()):
            return self.default
        if self.kind == "int":
            return int(str(value).strip())
        if self.kind == "path":
            return Path(str(value)).expanduser()
        return str(value)


@dataclass
class CommandContext:
    """命令执行上下文：配置 + 惰性创建的资源 + 日志出口。"""

    settings: Settings
    log: LogFn = _noop_log
    _client: OcrApiClient | None = None
    _ocr: VisionImageOcr | None = None

    def api(self) -> OcrApiClient:
        if self._client is None:
            self._client = OcrApiClient(self.settings)
        return self._client

    def ocr(self) -> VisionImageOcr:
        if self._ocr is None:
            self._ocr = VisionImageOcr(self.settings.bin_dir)
        return self._ocr

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None


@dataclass
class CommandResult:
    """统一结果对象。ok=False 表示业务失败（不是崩溃）。"""

    command: str
    ok: bool
    message: str = ""
    data: dict[str, Any] = field(default_factory=dict)
    artifacts: list[str] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "command": self.command,
            "ok": self.ok,
            "message": self.message,
            "data": self.data,
            "artifacts": self.artifacts,
            "errors": self.errors,
            "warnings": self.warnings,
        }

    @classmethod
    def failure(cls, command: str, message: str, *, errors: Iterable[dict[str, Any]] | None = None) -> "CommandResult":
        return cls(command=command, ok=False, message=message, errors=list(errors or []))


class Command(ABC):
    """所有业务命令的基类。"""

    name: ClassVar[str] = ""
    summary: ClassVar[str] = ""
    params: ClassVar[tuple[Param, ...]] = ()

    def __init__(self, **kwargs: Any):
        allowed = {p.name for p in self.params}
        unknown = set(kwargs) - allowed
        if unknown:
            raise ToolkitError(f"命令 {self.name} 不支持参数：{', '.join(sorted(unknown))}")
        for p in self.params:
            value = p.coerce(kwargs.get(p.name, p.default))
            if p.required and (value is None or (isinstance(value, str) and not value.strip())):
                raise ToolkitError(f"命令 {self.name} 缺少必填参数：{p.name}")
            setattr(self, p.name, value)

    @classmethod
    def spec(cls) -> dict[str, Any]:
        return {
            "name": cls.name,
            "summary": cls.summary,
            "params": [
                {
                    "name": p.name,
                    "kind": p.kind,
                    "default": None if p.default is None else str(p.default),
                    "required": p.required,
                    "help": p.help,
                }
                for p in cls.params
            ],
        }

    @abstractmethod
    def execute(self, ctx: CommandContext) -> CommandResult:
        """执行命令。异常由调用方捕获；业务失败请返回 ok=False 的结果。"""
        raise NotImplementedError
