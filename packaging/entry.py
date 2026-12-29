"""PyInstaller 打包入口。

双击运行时是图形界面；第一个参数是命令名时走命令行（例如
`AudiobookOcrToolkit.app/Contents/MacOS/AudiobookOcrToolkit doctor`），
这样打包后的程序仍然可以被 AI / 脚本直接调用。
"""

from __future__ import annotations

import sys

CLI_COMMANDS = {"doctor", "export", "ocr", "import", "run", "specs"}


def main() -> int:
    argv = sys.argv[1:]
    if argv and argv[0] in CLI_COMMANDS:
        from ocr_toolkit.cli import main as cli_main

        return cli_main(argv)
    from ocr_toolkit.ui.app import launch

    return launch()


if __name__ == "__main__":
    raise SystemExit(main())
