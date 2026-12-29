#!/bin/bash
# 由 packaging/icon.png（1024×1024）生成 packaging/icon.icns。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$ROOT/packaging/icon.png"
ICONSET="$ROOT/build/icon.iconset"

[ -f "$SRC" ] || { echo "缺少 $SRC"; exit 1; }

rm -rf "$ICONSET"
mkdir -p "$ICONSET"
for size in 16 32 64 128 256 512; do
  sips -z $size $size "$SRC" --out "$ICONSET/icon_${size}x${size}.png" >/dev/null
  sips -z $((size * 2)) $((size * 2)) "$SRC" --out "$ICONSET/icon_${size}x${size}@2x.png" >/dev/null
done

iconutil -c icns "$ICONSET" -o "$ROOT/packaging/icon.icns"
echo "已生成 packaging/icon.icns（$(du -h "$ROOT/packaging/icon.icns" | cut -f1)）"
