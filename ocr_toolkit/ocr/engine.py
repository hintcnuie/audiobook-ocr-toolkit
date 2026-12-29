"""本地 OCR 引擎：调用 macOS Vision（编译一段 Swift 辅助程序），完全离线。

为什么用 macOS Vision：
  - 系统自带、免费、无模型下载，M 系列芯片上单页 1~2 秒；
  - 中文识别质量足够做 OCR 校对的第一道，且能给出逐行坐标，便于合并硬换行。
Linux/Windows 上不可用，此时客户端会明确报错（可换成别的引擎实现同一接口）。
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

from ..errors import OcrError
from .text_layout import OcrLine, lines_from_payload, lines_to_text

SWIFT_SRC = Path(__file__).resolve().parent / "swift" / "vision_image_ocr.swift"


@dataclass
class OcrImageResult:
    image_path: Path
    width_px: int
    height_px: int
    lines: list[OcrLine]

    @property
    def text(self) -> str:
        return lines_to_text(self.lines)

    @property
    def chars(self) -> int:
        return len(self.text)

    @property
    def avg_confidence(self) -> float:
        if not self.lines:
            return 0.0
        return round(sum(l.conf for l in self.lines) / len(self.lines), 3)

    @property
    def low_confidence_lines(self) -> int:
        return sum(1 for l in self.lines if l.conf < 0.35)

    def as_dict(self) -> dict[str, Any]:
        return {
            "image": str(self.image_path),
            "width_px": self.width_px,
            "height_px": self.height_px,
            "line_count": len(self.lines),
            "avg_confidence": self.avg_confidence,
            "low_confidence_lines": self.low_confidence_lines,
            "chars": self.chars,
        }


class VisionImageOcr:
    """macOS Vision OCR。二进制按源码哈希缓存，源码改了会自动重编译。"""

    name = "macos-vision"

    def __init__(self, bin_dir: Path, *, timeout: float = 180.0, langs: str = "zh-Hans,en-US",
                 correction: bool = False):
        self.bin_dir = Path(bin_dir)
        self.timeout = timeout
        self.langs = langs
        self.correction = correction
        self._binary: Path | None = None

    # ------------------------------------------------------------------ 可用性
    @staticmethod
    def toolchain() -> dict[str, Any]:
        return {
            "platform": sys.platform,
            "swiftc": shutil.which("swiftc"),
            "swift": shutil.which("swift"),
            "source": str(SWIFT_SRC),
            "source_exists": SWIFT_SRC.exists(),
        }

    def available(self) -> bool:
        tc = self.toolchain()
        return tc["platform"] == "darwin" and tc["source_exists"] and bool(tc["swiftc"] or tc["swift"])

    # ------------------------------------------------------------------ 二进制
    def ensure_binary(self) -> Path:
        if self._binary and self._binary.exists():
            return self._binary
        if not self.available():
            tc = self.toolchain()
            raise OcrError(
                "本地 OCR 不可用：需要 macOS + Xcode 命令行工具（swiftc/swift）。"
                f"当前 platform={tc['platform']} swiftc={'有' if tc['swiftc'] else '无'}"
            )
        src_hash = hashlib.sha256(SWIFT_SRC.read_bytes()).hexdigest()[:12]
        self.bin_dir.mkdir(parents=True, exist_ok=True)
        binary = self.bin_dir / f"vision_image_ocr_{src_hash}"
        if binary.exists() and os.access(binary, os.X_OK):
            self._binary = binary
            return binary

        tmp = binary.with_suffix(".tmp")
        swiftc = shutil.which("swiftc")
        if swiftc:
            cmd = [swiftc, "-O", "-o", str(tmp), str(SWIFT_SRC)]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if proc.returncode != 0 or not tmp.exists():
                tmp.unlink(missing_ok=True)
                raise OcrError(f"编译 Vision OCR 辅助程序失败：{(proc.stderr or proc.stdout or '')[-800:]}")
        else:
            swift = shutil.which("swift")
            wrapper = tmp
            wrapper.write_text(
                "#!/bin/sh\nexec \"%s\" \"%s\" \"$@\"\n" % (swift, SWIFT_SRC), encoding="utf-8"
            )
            wrapper.chmod(0o755)
        os.replace(tmp, binary)
        self._binary = binary
        return binary

    # ------------------------------------------------------------------ 识别
    def recognize(self, image_path: Path | str) -> OcrImageResult:
        path = Path(image_path)
        if not path.exists():
            raise OcrError(f"图片不存在：{path}")
        binary = self.ensure_binary()
        env = dict(os.environ)
        env["OCR_LANGS"] = self.langs
        env["OCR_CORR"] = "1" if self.correction else "0"
        try:
            proc = subprocess.run(
                [str(binary), str(path)],
                capture_output=True,
                text=True,
                timeout=self.timeout,
                env=env,
            )
        except subprocess.TimeoutExpired as exc:
            raise OcrError(f"OCR 超时（{self.timeout}s）：{path.name}") from exc
        if proc.returncode != 0:
            raise OcrError(f"OCR 失败（退出码 {proc.returncode}）：{(proc.stderr or proc.stdout or '')[-500:]}")
        try:
            payload = json.loads(proc.stdout or "[]")
        except json.JSONDecodeError as exc:
            raise OcrError(f"OCR 输出不是合法 JSON：{(proc.stdout or '')[:200]}") from exc
        if not payload:
            raise OcrError("OCR 没有返回结果")
        item = payload[0]
        if item.get("error"):
            raise OcrError(f"OCR 识别失败：{item['error']}")
        lines = lines_from_payload(item.get("lines") or [])
        if not lines:
            raise OcrError(f"OCR 没有识别到文字：{path.name}")
        return OcrImageResult(
            image_path=path,
            width_px=int(item.get("width_px") or 0),
            height_px=int(item.get("height_px") or 0),
            lines=lines,
        )

    def recognize_many(self, images: Sequence[Path | str]) -> list[OcrImageResult]:
        return [self.recognize(p) for p in images]
