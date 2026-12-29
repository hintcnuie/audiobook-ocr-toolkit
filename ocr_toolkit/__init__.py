"""有声书 OCR 半自动识别客户端工具包（audiobook-ocr-toolkit）。

业务分层：
  api/       与工作台 HTTP 接口通信
  ocr/       本地 Vision OCR + 正文拼接
  commands/  业务动作（Command 模式），CLI 与 UI 共用
  cli.py     给 AI / 脚本调用的命令行入口
  ui/        PySide6 桌面界面，给人工操作用
"""

from .config import Settings

__version__ = "1.0.0"
__all__ = ["Settings", "__version__"]
