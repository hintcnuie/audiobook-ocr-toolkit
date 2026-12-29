"""命令行入口：给 AI（后台脚本）直接调用。

约定：
  - 结果一律以 JSON 打到 stdout，日志打到 stderr，方便上游解析；
  - 成功退出码 0，业务失败 1，参数/环境错误 2；
  - 可用 `ocr-toolkit specs` 获取机器可读的命令与参数清单。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .commands import COMMANDS, CommandContext, run
from .config import Settings
from .errors import ApiError, ApiUnavailable, OcrError, ToolkitError

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_USAGE = 2


def _log(message: str) -> None:
    print(f"[ocr-toolkit] {message}", file=sys.stderr, flush=True)


def _add_global_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--base-url", help="工作台地址，默认 http://127.0.0.1:8765")
    parser.add_argument("--timeout", type=float, help="单次请求超时（秒）")
    parser.add_argument("--out-dir", help="本地导出目录")
    parser.add_argument("--quiet", action="store_true", help="不输出日志到 stderr")


def _add_command_params(parser: argparse.ArgumentParser, command_cls) -> None:
    for p in command_cls.params:
        dest = p.name.replace("_", "-")
        if p.kind == "bool":
            if p.default:
                parser.add_argument(f"--no-{dest}", dest=p.name, action="store_false",
                                    default=True, help=p.help)
            else:
                parser.add_argument(f"--{dest}", dest=p.name, action="store_true",
                                    default=False, help=p.help)
            continue
        kwargs: dict[str, Any] = {"dest": p.name, "default": p.default, "help": p.help}
        if p.kind == "int":
            kwargs["type"] = int
        if p.required:
            kwargs["required"] = True
        parser.add_argument(f"--{dest}", **kwargs)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ocr-toolkit",
        description="有声书 OCR 半自动识别客户端：导出页面 → 本地 OCR → 校验 / 写库",
    )
    _add_global_flags(parser)
    sub = parser.add_subparsers(dest="command", required=True)

    for name, cls in COMMANDS.items():
        sp = sub.add_parser(name, help=cls.summary, description=cls.summary)
        _add_global_flags(sp)
        _add_command_params(sp, cls)

    sub.add_parser("specs", help="输出全部命令与参数的机器可读清单").add_argument(
        "--json", action="store_true", help="保持 JSON 输出（默认为 JSON）"
    )
    ui = sub.add_parser("ui", help="启动桌面界面（需要 PySide6）")
    _add_global_flags(ui)
    return parser


def _settings_from_args(args: argparse.Namespace) -> Settings:
    settings = Settings.from_env()
    return settings.with_overrides(
        base_url=getattr(args, "base_url", None),
        timeout=getattr(args, "timeout", None),
        out_dir=Path(args.out_dir) if getattr(args, "out_dir", None) else None,
    )


def _print(payload: dict[str, Any], pretty: bool = True) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2 if pretty else None))


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = _settings_from_args(args)

    if args.command == "specs":
        _print({"ok": True, "commands": [cls.spec() for cls in COMMANDS.values()],
                "settings": {"base_url": settings.base_url, "provider": settings.provider}})
        return EXIT_OK

    if args.command == "ui":
        try:
            from .ui.app import launch
        except ImportError as exc:
            _print({"ok": False, "message": f"无法启动界面：{exc}（请安装 PySide6）"})
            return EXIT_FAIL
        return launch(settings)

    log = (lambda _m: None) if args.quiet else _log
    ctx = CommandContext(settings=settings, log=log)
    params = {
        p.name: getattr(args, p.name)
        for p in COMMANDS[args.command].params
    }
    try:
        result = run(args.command, context=ctx, params=params)
    except (ApiUnavailable, ApiError, OcrError, ToolkitError) as exc:
        _print({"command": args.command, "ok": False, "message": str(exc)})
        return EXIT_FAIL
    finally:
        ctx.close()

    _print(result.as_dict())
    return EXIT_OK if result.ok else EXIT_FAIL


if __name__ == "__main__":
    sys.exit(main())
