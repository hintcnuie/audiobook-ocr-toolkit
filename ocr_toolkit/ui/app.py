"""桌面界面入口。"""

from __future__ import annotations

import sys

from ..config import Settings


def launch(settings: Settings | None = None) -> int:
    from PySide6.QtWidgets import QApplication

    from .main_window import MainWindow

    app = QApplication.instance() or QApplication(sys.argv)
    window = MainWindow(settings or Settings.from_env())
    window.show()
    return app.exec()


def main() -> int:
    """GUI 脚本入口：ocr-toolkit-ui。"""
    return launch()


if __name__ == "__main__":
    raise SystemExit(main())
