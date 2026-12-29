# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：one-folder + .app bundle。

资源约定（运行时由 ocr_toolkit.config.resource_root() 读取）：
  ocr_toolkit/ocr/swift/vision_image_ocr.swift   Swift 源码（无内置二进制时现场编译）
  ocr_toolkit/ocr/bin/vision_image_ocr           打包时预编译好的 OCR 可执行文件
"""

from pathlib import Path

PACKAGING = Path(SPECPATH)
PROJECT = PACKAGING.parent

ICON = PACKAGING / "icon.icns"
SWIFT_BIN = PACKAGING / "bin" / "vision_image_ocr"

if not SWIFT_BIN.exists():
    raise SystemExit(
        "缺少预编译的 OCR 二进制：先运行 scripts/build_dmg.sh（它会编译 packaging/bin/vision_image_ocr）"
    )

datas = [
    (str(PROJECT / "ocr_toolkit" / "ocr" / "swift" / "vision_image_ocr.swift"), "ocr_toolkit/ocr/swift"),
    (str(SWIFT_BIN), "ocr_toolkit/ocr/bin"),
]

hiddenimports = [
    "ocr_toolkit.ui.main_window",
    "ocr_toolkit.ui.worker",
    "ocr_toolkit.cli",
]

# 只用到 QtWidgets / QtCore / QtGui，其余模块排除掉以压缩体积
excludes = [
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuick3D",
    "PySide6.QtQuickWidgets",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtGraphs",
    "PySide6.QtNetworkAuth",
    "PySide6.QtBluetooth",
    "PySide6.QtSensors",
    "PySide6.QtSerialPort",
    "PySide6.QtSql",
    "PySide6.QtTest",
    "PySide6.QtPositioning",
    "PySide6.QtLocation",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtScxml",
    "PySide6.QtStateMachine",
    "PySide6.QtHttpServer",
    "PySide6.QtRemoteObjects",
    "PySide6.QtHelp",
    "PySide6.QtUiTools",
    "PySide6.QtWebSockets",
    "PySide6.QtWebChannel",
    "PySide6.QtSpatialAudio",
    "tkinter",
    "pytest",
]

a = Analysis(
    [str(PACKAGING / "entry.py")],
    pathex=[str(PROJECT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AudiobookOcrToolkit",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ICON) if ICON.exists() else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="AudiobookOcrToolkit",
)

app = BUNDLE(
    coll,
    name="AudiobookOcrToolkit.app",
    icon=str(ICON) if ICON.exists() else None,
    bundle_identifier="com.hintcnuie.audiobook-ocr-toolkit",
    version="1.0.0",
    info_plist={
        "CFBundleDisplayName": "有声书 OCR 校对助手",
        "CFBundleName": "AudiobookOcrToolkit",
        "CFBundleShortVersionString": "1.0.0",
        "CFBundleVersion": "1.0.0",
        "CFBundleGetInfoString": "有声书 OCR 半自动识别客户端（导出 → 本地 OCR → 预览/写库）",
        "NSHumanReadableCopyright": "MIT License",
        "NSHighResolutionCapable": True,
        "LSMinimumSystemVersion": "12.0",
        "LSApplicationCategoryType": "public.app-category.productivity",
        "NSAppleEventsUsageDescription": "",
    },
)
