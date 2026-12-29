"""集中管理运行配置：默认连接本机有声书工作台的 OCR 半自动识别接口。

所有配置都可以用环境变量覆盖，方便 AI 后台调用时临时指定。

源码运行与打包运行的差别：
  - 源码运行：资源在项目目录，可写数据落在 `var/`；
  - 打包成 .app 后：资源在 PyInstaller 的 bundle 里（只读），
    可写数据（导出图、编译缓存）落到 `~/Library/Application Support/audiobook-ocr-toolkit`。
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_BASE_URL = "http://127.0.0.1:8765"
DEFAULT_PROVIDER = "vision-ocr"
APP_DATA_DIRNAME = "audiobook-ocr-toolkit"

DOC_MARK_BEGIN = "<<<DOUBAO_OCR_RESULT_BEGIN>>>"
DOC_MARK_END = "<<<DOUBAO_OCR_RESULT_END>>>"

# 项目根目录（包含 ocr_toolkit 包的目录）
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def is_frozen() -> bool:
    """是否运行在 PyInstaller 打包出来的可执行文件里。"""
    return bool(getattr(sys, "frozen", False))


def resource_root() -> Path:
    """只读资源根目录（源码目录，或 bundle 内的 _MEIPASS）。"""
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS", str(Path(sys.executable).parent)))
    return PROJECT_ROOT


def data_root() -> Path:
    """可写数据根目录。"""
    env = os.environ.get("AB_OCR_DATA_DIR")
    if env:
        return Path(env)
    if is_frozen():
        return Path.home() / "Library" / "Application Support" / APP_DATA_DIRNAME
    return PROJECT_ROOT / "var"


@dataclass(frozen=True)
class Settings:
    """一次运行使用的配置快照。"""

    base_url: str = DEFAULT_BASE_URL
    timeout: float = 60.0
    provider: str = DEFAULT_PROVIDER
    out_dir: Path = field(default_factory=lambda: data_root() / "exports")
    bin_dir: Path = field(default_factory=lambda: data_root() / "bin")

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.environ
        return cls(
            base_url=(env.get("AB_OCR_BASE_URL") or DEFAULT_BASE_URL).rstrip("/"),
            timeout=float(env.get("AB_OCR_TIMEOUT") or 60.0),
            provider=env.get("AB_OCR_PROVIDER") or DEFAULT_PROVIDER,
            out_dir=Path(env.get("AB_OCR_OUT_DIR") or (data_root() / "exports")),
            bin_dir=Path(env.get("AB_OCR_BIN_DIR") or (data_root() / "bin")),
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
