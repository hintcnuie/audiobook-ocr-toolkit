"""集中管理运行配置：默认连接本机有声书工作台的 OCR 半自动识别接口。

所有配置都可以用环境变量覆盖，方便 AI 后台调用时临时指定。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_BASE_URL = "http://127.0.0.1:8765"
DEFAULT_PROVIDER = "vision-ocr"

# 项目根目录（包含 ocr_toolkit 包的目录）
PROJECT_ROOT = Path(__file__).resolve().parent.parent

DOC_MARK_BEGIN = "<<<DOUBAO_OCR_RESULT_BEGIN>>>"
DOC_MARK_END = "<<<DOUBAO_OCR_RESULT_END>>>"


@dataclass(frozen=True)
class Settings:
    """一次运行使用的配置快照。"""

    base_url: str = DEFAULT_BASE_URL
    timeout: float = 60.0
    provider: str = DEFAULT_PROVIDER
    out_dir: Path = PROJECT_ROOT / "var" / "exports"
    bin_dir: Path = PROJECT_ROOT / "var" / "bin"

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.environ
        return cls(
            base_url=(env.get("AB_OCR_BASE_URL") or DEFAULT_BASE_URL).rstrip("/"),
            timeout=float(env.get("AB_OCR_TIMEOUT") or 60.0),
            provider=env.get("AB_OCR_PROVIDER") or DEFAULT_PROVIDER,
            out_dir=Path(env.get("AB_OCR_OUT_DIR") or (PROJECT_ROOT / "var" / "exports")),
            bin_dir=Path(env.get("AB_OCR_BIN_DIR") or (PROJECT_ROOT / "var" / "bin")),
        )

    def with_overrides(
        self,
        *,
        base_url: str | None = None,
        timeout: float | None = None,
        provider: str | None = None,
        out_dir: Path | str | None = None,
    ) -> "Settings":
        return Settings(
            base_url=(base_url or self.base_url).rstrip("/"),
            timeout=self.timeout if timeout is None else float(timeout),
            provider=provider or self.provider,
            out_dir=Path(out_dir) if out_dir else self.out_dir,
            bin_dir=self.bin_dir,
        )
