"""客户端自己的异常类型：把网络错误、服务端业务错误、OCR 错误分开。"""

from __future__ import annotations

from typing import Any


class ToolkitError(Exception):
    """所有本工具异常的基类。"""


class ApiUnavailable(ToolkitError):
    """连不上服务（未启动、端口不对、超时）。"""


class ApiError(ToolkitError):
    """服务端返回了业务错误（HTTP 4xx/5xx，且带有结构化错误码）。"""

    def __init__(self, status: int, code: str, message: str, payload: dict[str, Any] | None = None):
        super().__init__(f"[{status}] {code}: {message}")
        self.status = status
        self.code = code
        self.message = message
        self.payload = payload or {}


class OcrError(ToolkitError):
    """本地 OCR 引擎不可用或识别失败。"""
