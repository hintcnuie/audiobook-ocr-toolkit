"""OCR 半自动识别接口的 Python 客户端（薄封装，只负责 HTTP 与错误归一化）。

三个接口：
  POST /api/v1/ocr/doubao/export       导出任务：提示词 + 页面图
  GET  /api/v1/ocr/doubao/page-image   取页面 PNG
  POST /api/v1/ocr/doubao/import       导入识别结果（预览校验 / 写库）
"""

from __future__ import annotations

from typing import Any

import requests

from ..config import Settings
from ..errors import ApiError, ApiUnavailable
from .models import ExportTask, ImportOutcome

EXPORT_PATH = "/api/v1/ocr/doubao/export"
PAGE_IMAGE_PATH = "/api/v1/ocr/doubao/page-image"
IMPORT_PATH = "/api/v1/ocr/doubao/import"
HEALTH_PATH = "/api/health"


class OcrApiClient:
    """工作台 OCR 接口客户端。所有方法在失败时抛 ToolkitError 子类。"""

    def __init__(self, settings: Settings):
        self.settings = settings
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": "audiobook-ocr-toolkit/1.0"})

    # ---------------------------------------------------------------- 基础
    def _url(self, path: str) -> str:
        return f"{self.settings.base_url}{path}"

    def _request(self, method: str, path: str, **kwargs) -> requests.Response:
        try:
            resp = self._session.request(
                method, self._url(path), timeout=self.settings.timeout, **kwargs
            )
        except requests.exceptions.ConnectionError as exc:
            raise ApiUnavailable(
                f"连不上 {self.settings.base_url}，请确认工作台服务已启动（{exc.__class__.__name__}）"
            ) from exc
        except requests.exceptions.Timeout as exc:
            raise ApiUnavailable(
                f"请求 {path} 超时（{self.settings.timeout}s）"
            ) from exc
        except requests.exceptions.RequestException as exc:  # 兜底
            raise ApiUnavailable(f"请求 {path} 失败：{exc}") from exc
        return resp

    @staticmethod
    def _decode(resp: requests.Response, path: str) -> dict[str, Any]:
        try:
            payload = resp.json()
        except ValueError as exc:
            raise ApiUnavailable(
                f"{path} 返回了非 JSON 内容（HTTP {resp.status_code}）：{resp.text[:200]}"
            ) from exc
        if resp.status_code >= 400 and payload.get("ok") is not False:
            raise ApiError(
                resp.status_code,
                str(payload.get("code") or "HTTP_ERROR"),
                str(payload.get("message") or payload.get("detail") or resp.reason),
                payload if isinstance(payload, dict) else None,
            )
        return payload if isinstance(payload, dict) else {"raw": payload}

    # ---------------------------------------------------------------- 健康
    def health(self) -> dict[str, Any]:
        resp = self._request("GET", HEALTH_PATH)
        return self._decode(resp, HEALTH_PATH)

    # ---------------------------------------------------------------- 导出
    def export_page(
        self,
        book_id: int,
        chapter_id: int,
        page: int,
        *,
        include_image_base64: bool = False,
        width: int | None = None,
    ) -> ExportTask:
        body: dict[str, Any] = {
            "book_id": book_id,
            "chapter_id": chapter_id,
            "page": page,
            "options": {"include_image_base64": include_image_base64, "base_url": self.settings.base_url},
        }
        if width:
            body["options"]["width"] = int(width)
        resp = self._request("POST", EXPORT_PATH, json=body)
        payload = self._decode(resp, EXPORT_PATH)
        if not payload.get("ok", True):
            errs = payload.get("errors") or [{}]
            raise ApiError(resp.status_code, str(errs[0].get("code") or "EXPORT_FAILED"),
                           str(errs[0].get("message") or "导出失败"), payload)
        return ExportTask.from_payload(payload)

    # ---------------------------------------------------------------- 图片
    def page_image(self, book_id: int, chapter_id: int, page: int) -> bytes:
        resp = self._request(
            "GET",
            PAGE_IMAGE_PATH,
            params={"book_id": book_id, "chapter_id": chapter_id, "page": page},
            headers={"Accept": "image/png"},
        )
        if resp.status_code >= 400:
            payload: dict[str, Any] = {}
            try:
                payload = resp.json()
            except ValueError:
                pass
            raise ApiError(resp.status_code, str(payload.get("code") or "PAGE_IMAGE_FAILED"),
                           str(payload.get("message") or resp.reason), payload)
        if not resp.content:
            raise ApiUnavailable("page-image 返回空内容")
        return resp.content

    # ---------------------------------------------------------------- 导入
    def import_result(self, body: dict[str, Any]) -> ImportOutcome:
        resp = self._request("POST", IMPORT_PATH, json=body)
        payload = self._decode(resp, IMPORT_PATH)
        return ImportOutcome.from_payload(payload)

    def close(self) -> None:
        self._session.close()

    def __enter__(self) -> "OcrApiClient":
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()
