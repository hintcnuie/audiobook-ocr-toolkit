"""PySide6 桌面界面：人工导出 → 本地 OCR → 预览校验 → 写库。

界面只做展示与收参数，具体动作全部交给 commands 层，和 CLI 完全同源。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QSettings, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..commands import CommandResult
from ..config import Settings
from .worker import CommandWorker


class MainWindow(QMainWindow):
    """主窗口。"""

    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = settings
        self.state = QSettings("audiobook-tools", "ocr-toolkit")
        self.export_task: dict[str, Any] | None = None
        self.image_path: Path | None = None
        self._pixmap: QPixmap | None = None
        self._worker: CommandWorker | None = None
        self._buttons: list[QPushButton] = []

        self.setWindowTitle("有声书 OCR 校对助手 · audiobook-ocr-toolkit")
        self.resize(1220, 800)
        self._build_ui()
        self._restore_state()

    # ------------------------------------------------------------------ 构建
    def _build_ui(self) -> None:
        central = QWidget(self)
        root = QVBoxLayout(central)

        # 连接与目标
        form = QGridLayout()
        self.base_url_edit = QLineEdit(self.settings.base_url)
        self.base_url_edit.setMinimumWidth(260)
        form.addWidget(QLabel("工作台地址"), 0, 0)
        form.addWidget(self.base_url_edit, 0, 1)

        self.book_id_spin = QSpinBox()
        self.book_id_spin.setRange(1, 9999999)
        self.book_id_spin.setValue(475)
        self.chapter_id_spin = QSpinBox()
        self.chapter_id_spin.setRange(1, 99999999)
        self.chapter_id_spin.setValue(2719)
        self.page_spin = QSpinBox()
        self.page_spin.setRange(1, 9999)
        self.page_spin.setValue(1)
        for label, widget, col in (
            ("图书 ID", self.book_id_spin, 2),
            ("章节 ID", self.chapter_id_spin, 4),
            ("页", self.page_spin, 6),
        ):
            form.addWidget(QLabel(label), 0, col)
            form.addWidget(widget, 0, col + 1)

        self.pages_edit = QLineEdit("1-4")
        self.pages_edit.setMaximumWidth(110)
        form.addWidget(QLabel("页范围"), 0, 8)
        form.addWidget(self.pages_edit, 0, 9)
        root.addLayout(form)

        # 操作按钮
        bar = QHBoxLayout()
        self.btn_doctor = self._button(bar, "自检", self._on_doctor)
        self.btn_export = self._button(bar, "1. 导出任务", self._on_export)
        self.btn_ocr = self._button(bar, "2. 本地 OCR", self._on_ocr)
        self.btn_preview = self._button(bar, "3. 预览校验", self._on_preview)
        self.btn_apply = self._button(bar, "4. 写入数据库", self._on_apply)
        bar.addStretch(1)
        self.apply_check = QCheckBox("一键执行时校验通过后写库")
        bar.addWidget(self.apply_check)
        self.btn_run = self._button(bar, "一键执行", self._on_run)
        root.addLayout(bar)

        # 主体：左图右文
        splitter = QSplitter(Qt.Horizontal)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        self.image_info = QLabel("尚未导出页面图")
        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        self.image_label.setMinimumWidth(420)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.image_label)
        left_layout.addWidget(self.image_info)
        left_layout.addWidget(scroll, 1)
        splitter.addWidget(left)

        self.tabs = QTabWidget()
        self.prompt_view = QPlainTextEdit()
        self.prompt_view.setReadOnly(True)
        self.prompt_view.setPlaceholderText("导出后这里显示服务端生成的提示词，可复制给豆包等模型使用。")
        self.ocr_view = QPlainTextEdit()
        self.ocr_view.setPlaceholderText(
            "本地 OCR 结果会出现在这里，可直接修改；也可以粘贴豆包回答后用右侧两步导入。"
        )
        self.result_view = QPlainTextEdit()
        self.result_view.setReadOnly(True)
        self.result_view.setPlaceholderText("导入校验的结构化结果（checks / errors / warnings）。")
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.tabs.addTab(self.prompt_view, "提示词")
        self.tabs.addTab(self.ocr_view, "OCR 正文")
        self.tabs.addTab(self.result_view, "校验结果")
        self.tabs.addTab(self.log_view, "运行日志")
        splitter.addWidget(self.tabs)
        splitter.setStretchFactor(0, 4)
        splitter.setStretchFactor(1, 5)
        root.addWidget(splitter, 1)

        self.setCentralWidget(central)
        self.statusBar().showMessage("就绪")

    def _button(self, layout: QHBoxLayout, text: str, handler) -> QPushButton:
        btn = QPushButton(text)
        btn.clicked.connect(handler)
        layout.addWidget(btn)
        self._buttons.append(btn)
        return btn

    # ------------------------------------------------------------------ 状态存取
    def _restore_state(self) -> None:
        self.base_url_edit.setText(str(self.state.value("base_url", self.settings.base_url)))
        self.book_id_spin.setValue(int(self.state.value("book_id", 475)))
        self.chapter_id_spin.setValue(int(self.state.value("chapter_id", 2719)))
        self.pages_edit.setText(str(self.state.value("pages", "1-4")))

    def _save_state(self) -> None:
        self.state.setValue("base_url", self.base_url_edit.text().strip())
        self.state.setValue("book_id", self.book_id_spin.value())
        self.state.setValue("chapter_id", self.chapter_id_spin.value())
        self.state.setValue("pages", self.pages_edit.text().strip())

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt 接口
        if self._worker and self._worker.isRunning():
            QMessageBox.warning(self, "请稍候", "还有命令在执行，等它结束再关闭窗口。")
            event.ignore()
            return
        self._save_state()
        super().closeEvent(event)

    # ------------------------------------------------------------------ 工具
    def _current_settings(self) -> Settings:
        return self.settings.with_overrides(base_url=self.base_url_edit.text().strip() or None)

    def _ids(self) -> dict[str, int]:
        return {
            "book_id": self.book_id_spin.value(),
            "chapter_id": self.chapter_id_spin.value(),
            "page": self.page_spin.value(),
        }

    def _set_busy(self, busy: bool) -> None:
        for btn in self._buttons:
            btn.setEnabled(not busy)
        self.statusBar().showMessage("执行中…" if busy else "就绪")

    def _log(self, message: str) -> None:
        self.log_view.appendPlainText(message)

    def _start(self, name: str, params: dict[str, Any]) -> None:
        if self._worker and self._worker.isRunning():
            QMessageBox.information(self, "正在执行", "上一个命令还没结束，请稍候。")
            return
        self._set_busy(True)
        worker = CommandWorker(name, params, self._current_settings(), self)
        worker.log.connect(self._log)
        worker.failed.connect(lambda msg: self._on_failed(name, msg))
        worker.finished_ok.connect(lambda result: self._on_result(name, result))
        self._worker = worker
        worker.start()

    def _on_failed(self, name: str, message: str) -> None:
        self._set_busy(False)
        self._log(f"[{name}] 失败：{message}")
        self.statusBar().showMessage("执行失败")
        QMessageBox.critical(self, "执行失败", message)

    # ------------------------------------------------------------------ 结果处理
    def _on_result(self, name: str, result: CommandResult) -> None:
        self._set_busy(False)
        self._log(f"[{name}] {result.message}")
        self.statusBar().showMessage(result.message)

        if name == "export" and result.ok:
            self.export_task = result.data.get("task") or {}
            task = self.export_task
            self.prompt_view.setPlainText(result.data.get("prompt_text") or "")
            self._load_image(result.data.get("image_path"))
            self.image_info.setText(
                f"{task.get('book_title')} · {task.get('chapter_title')} · 第 {task.get('page')} 页"
                f"（{task.get('width')}×{task.get('height')}，现有 {task.get('existing_chars')} 字）"
            )
            self.tabs.setCurrentWidget(self.prompt_view)

        elif name == "ocr" and result.ok:
            self.ocr_view.setPlainText(result.data.get("text") or "")
            stats = result.data.get("stats") or {}
            self._load_image(result.data.get("image_path"))
            self.tabs.setCurrentWidget(self.ocr_view)
            self.statusBar().showMessage(
                f"OCR 完成：{stats.get('chars')} 字 / {stats.get('line_count')} 行，"
                f"平均置信度 {stats.get('avg_confidence')}"
            )

        elif name in {"import", "run"}:
            self._show_json(result.data)
            self.tabs.setCurrentWidget(self.result_view)
            if name == "run":
                record = (result.data.get("summary") or {})
                self.statusBar().showMessage(
                    f"一键执行：{record.get('ok_pages')}/{record.get('page_count')} 页通过，"
                    f"写入 {record.get('applied_pages')} 页"
                )
                texts = result.data.get("texts") or {}
                if texts:
                    self.ocr_view.setPlainText("\n\n".join(
                        f"【第 {p} 页】\n{t}" for p, t in sorted(texts.items(), key=lambda kv: int(kv[0]))
                    ))

        elif name == "doctor":
            self._show_json(result.data)
            self.tabs.setCurrentWidget(self.result_view)

        if not result.ok:
            detail = result.message or "命令未通过"
            self._log(f"[{name}] 未通过：{detail}")

    def _show_json(self, payload: Any) -> None:
        self.result_view.setPlainText(json.dumps(payload, ensure_ascii=False, indent=2))

    def _load_image(self, path: str | None) -> None:
        if not path:
            return
        self.image_path = Path(path)
        pixmap = QPixmap(str(self.image_path))
        if pixmap.isNull():
            self.image_info.setText(f"图片无法加载：{path}")
            return
        self._pixmap = pixmap
        self._rescale_image()

    def _rescale_image(self) -> None:
        if not self._pixmap:
            return
        area = self.image_label.parentWidget()
        width = max(area.width() - 24, 320) if area else 900
        height = max(area.height() - 24, 320) if area else 900
        self.image_label.setPixmap(
            self._pixmap.scaled(width, height, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        )

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt 接口
        super().resizeEvent(event)
        self._rescale_image()

    # ------------------------------------------------------------------ 动作
    def _on_doctor(self) -> None:
        self._start("doctor", {})

    def _on_export(self) -> None:
        self._start("export", {**self._ids(), "width": 0})

    def _on_ocr(self) -> None:
        # 按图书/章节/页取图后识别；已经有导出图也走同一路径，保证页与图一致
        self._start("ocr", {**self._ids(), "image": None})

    def _import_params(self, apply: bool) -> dict[str, Any]:
        text = self.ocr_view.toPlainText()
        base_hash = (self.export_task or {}).get("base_hash")
        return {
            **self._ids(),
            "text": text,
            "text_file": None,
            "base_hash": base_hash,
            "provider": self.settings.provider,
            "apply": apply,
            "force": False,
        }

    def _on_preview(self) -> None:
        if not self.ocr_view.toPlainText().strip():
            QMessageBox.information(self, "没有内容", "先把 OCR 正文放进「OCR 正文」页签，再预览校验。")
            return
        self._start("import", self._import_params(apply=False))

    def _on_apply(self) -> None:
        if not self.ocr_view.toPlainText().strip():
            QMessageBox.information(self, "没有内容", "先把 OCR 正文放进「OCR 正文」页签，再写入数据库。")
            return
        ids = self._ids()
        answer = QMessageBox.question(
            self,
            "确认写入",
            f"将把「OCR 正文」页签的内容写入 图书 {ids['book_id']} / 章节 {ids['chapter_id']} / "
            f"第 {ids['page']} 页的正文。\n\n这会修改工作台数据库，确定继续？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            self._start("import", self._import_params(apply=True))

    def _on_run(self) -> None:
        params = {
            "book_id": self.book_id_spin.value(),
            "chapter_id": self.chapter_id_spin.value(),
            "pages": self.pages_edit.text().strip() or "1",
            "apply": self.apply_check.isChecked(),
            "force": False,
            "provider": self.settings.provider,
        }
        self._start("run", params)
