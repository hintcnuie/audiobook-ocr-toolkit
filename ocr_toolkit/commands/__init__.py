"""命令注册表：CLI 与 UI 都从这里取命令，保证两边能力完全一致。

新增业务动作只要写一个 Command 子类并在本文件登记即可，无需改 UI/CLI。
"""

from __future__ import annotations

from typing import Any, Iterable, Type

from ..config import Settings
from .base import Command, CommandContext, CommandResult, LogFn, Param

COMMANDS: dict[str, Type[Command]] = {}


def register(cls: Type[Command]) -> Type[Command]:
    if not cls.name:
        raise ValueError("Command 必须有 name")
    if cls.name in COMMANDS:
        raise ValueError(f"命令名重复：{cls.name}")
    COMMANDS[cls.name] = cls
    return cls


def get_command(name: str) -> Type[Command]:
    try:
        return COMMANDS[name]
    except KeyError as exc:
        raise KeyError(f"未知命令 {name}；可用命令：{', '.join(sorted(COMMANDS))}") from exc


def command_specs() -> list[dict[str, Any]]:
    return [cls.spec() for cls in COMMANDS.values()]


def run(
    name: str,
    *,
    settings: Settings | None = None,
    log: LogFn | None = None,
    context: CommandContext | None = None,
    params: dict[str, Any] | None = None,
) -> CommandResult:
    """构造并执行命令：AI 后台调用与 UI 按钮共用的唯一入口。"""
    ctx = context or CommandContext(settings=settings or Settings.from_env(), log=log or (lambda _m: None))
    command = get_command(name)(**(params or {}))
    return command.execute(ctx)


def build(name: str, params: dict[str, Any]) -> Command:
    return get_command(name)(**params)


def names() -> Iterable[str]:
    return COMMANDS.keys()


# 登记所有内置命令（顺序即 CLI 帮助里的顺序）
from .doctor import DoctorCommand  # noqa: E402
from .export_page import ExportPageCommand  # noqa: E402
from .import_result import ImportResultCommand  # noqa: E402
from .recognize import RecognizeCommand  # noqa: E402
from .run_pipeline import RunPipelineCommand  # noqa: E402

for _cls in (DoctorCommand, ExportPageCommand, RecognizeCommand, ImportResultCommand, RunPipelineCommand):
    register(_cls)

__all__ = [
    "COMMANDS",
    "Command",
    "CommandContext",
    "CommandResult",
    "Param",
    "build",
    "command_specs",
    "get_command",
    "names",
    "register",
    "run",
]
