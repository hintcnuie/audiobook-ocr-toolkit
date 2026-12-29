#!/bin/bash
# 构建 macOS .app 并打包成 DMG。
#
# 用法：
#   bash scripts/build_dmg.sh              # 完整构建
#   PY=/path/to/python bash scripts/build_dmg.sh
#
# 产物：
#   dist/AudiobookOcrToolkit.app
#   dist/AudiobookOcrToolkit-1.0.0.dmg
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PY="${PY:-$HOME/miniconda3/envs/audiobook-mediaserver/bin/python}"
APP_NAME="AudiobookOcrToolkit"
DISPLAY_NAME="有声书 OCR 校对助手"
VERSION="1.0.0"
VOLUME_NAME="$DISPLAY_NAME"
DMG="dist/${APP_NAME}-${VERSION}.dmg"

echo "== 1/6 编译 Vision OCR 助手（打包进 App，用户机器无需 Xcode）"
mkdir -p packaging/bin
xcrun swiftc -O -o packaging/bin/vision_image_ocr ocr_toolkit/ocr/swift/vision_image_ocr.swift
chmod +x packaging/bin/vision_image_ocr

echo "== 2/6 准备图标"
[ -f packaging/icon.icns ] || bash scripts/make_icon.sh

echo "== 3/6 PyInstaller 构建 .app"
rm -rf build/pyinstaller "dist/${APP_NAME}.app" "$DMG"
"$PY" -m PyInstaller --clean --noconfirm \
  --distpath dist --workpath build/pyinstaller \
  packaging/AudiobookOcrToolkit.spec

echo "== 4/6 写入 Info.plist"
PLIST="dist/${APP_NAME}.app/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Set :CFBundleDisplayName $DISPLAY_NAME" "$PLIST"
/usr/libexec/PlistBuddy -c "Set :CFBundleName $APP_NAME" "$PLIST"
/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString $VERSION" "$PLIST"
/usr/libexec/PlistBuddy -c "Set :CFBundleVersion $VERSION" "$PLIST"

echo "== 5/6 ad-hoc 签名"
codesign --force --deep --sign - "dist/${APP_NAME}.app" >/dev/null
codesign --verify --deep --strict "dist/${APP_NAME}.app"

echo "== 6/6 打包 DMG"
STAGE="build/dmg-stage"
rm -rf "$STAGE"
mkdir -p "$STAGE"
cp -R "dist/${APP_NAME}.app" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
hdiutil create -volname "$VOLUME_NAME" -srcfolder "$STAGE" -ov -format UDZO -quiet "$DMG"

echo
echo "构建完成："
du -sh "dist/${APP_NAME}.app" "$DMG"
