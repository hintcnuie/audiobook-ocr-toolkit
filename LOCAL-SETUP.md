# LOCAL-SETUP

本机开发/运行约定，跟《环境铁律》一致：**不新建环境、不污染 base，复用现有 conda 环境**。

## 1. 环境

| 项 | 值 |
| --- | --- |
| conda 环境 | `audiobook-mediaserver`（Python 3.12，已含 requests、PySide6、Pillow） |
| 解释器 | `~/miniconda3/envs/audiobook-mediaserver/bin/python` |
| 项目目录 | `/Users/think/Documents-Local/dev/local-audiobook-mediaserver-Toolkit` |
| 工作台服务 | `http://127.0.0.1:8765`（主项目 `local-audiobook-mediaserver` 启动后才有） |
| 本地产物 | `var/exports/`（提示词、页面图、OCR 文本、校验 JSON）、`var/bin/`（编译出的 OCR 二进制） |

安装（可选，装上后有 `ocr-toolkit` 命令）：

```bash
~/miniconda3/envs/audiobook-mediaserver/bin/pip install -e .
```

## 2. 常用命令

```bash
PY=~/miniconda3/envs/audiobook-mediaserver/bin/python
cd /Users/think/Documents-Local/dev/local-audiobook-mediaserver-Toolkit

$PY -m ocr_toolkit doctor                                  # 自检
$PY -m ocr_toolkit ui                                      # 桌面界面
$PY -m ocr_toolkit run --book-id 475 --chapter-id 2719 --pages 1-4      # 预览
$PY -m ocr_toolkit run --book-id 475 --chapter-id 2719 --pages 1-4 --apply  # 写库
$PY -m unittest discover -s tests -t . -v                  # 单元测试
```

## 3. 依赖与编译

- Python 侧只有 `requests`；界面需要 `PySide6`（环境里已有）。
- 本地 OCR 的 Swift 辅助程序在**第一次识别时**自动用 `swiftc -O` 编译，产物按源码哈希缓存在 `var/bin/`；源码改了会自动重编译。
- 没有 `swiftc` 但有 `swift` 时会退化成解释执行脚本；两者都没有则 `doctor` 明确报「本地 OCR 不可用」。

## 4. 打包（.app / DMG）

```bash
cd /Users/think/Documents-Local/dev/local-audiobook-mediaserver-Toolkit
bash scripts/build_dmg.sh
```

产物与校验：

```bash
dist/AudiobookOcrToolkit.app                       # 120 MB
dist/AudiobookOcrToolkit-1.0.0.dmg                 # 53 MB
dist/AudiobookOcrToolkit.app/Contents/MacOS/AudiobookOcrToolkit doctor   # 内置 CLI 自检
open dist/AudiobookOcrToolkit-1.0.0.dmg            # 挂载后拖进 Applications
```

打包链路：`libvision_image_ocr.swift` → `packaging/bin/vision_image_ocr`（预编译，随包分发）→ PyInstaller（`packaging/AudiobookOcrToolkit.spec`，排除未用的 Qt 模块）→ PlistBuddy 写显示名/版本 → `codesign --deep --sign -` → `hdiutil` 生成 UDZO DMG。

打包运行时的路径约定（`ocr_toolkit/config.py`）：

| 用途 | 源码运行 | 打包运行 |
| --- | --- | --- |
| 只读资源 | 项目目录 | `Contents/Frameworks`（`sys._MEIPASS`） |
| 导出图 / 编译缓存 | `var/` | `~/Library/Application Support/audiobook-ocr-toolkit/` |

可用 `AB_OCR_DATA_DIR` 覆盖可写目录；`AB_OCR_OUT_DIR`、`AB_OCR_BIN_DIR` 仍生效。

## 5. 排障

| 现象 | 处理 |
| --- | --- |
| `连不上 http://127.0.0.1:8765` | 先启动主项目的 MediaServer；必要时用 `--base-url` 指向别的端口 |
| `本地 OCR 不可用：需要 macOS + Xcode 命令行工具` | `xcode-select --install` |
| 导入返回 `PAGE_CONTENT_MISMATCH` | 识别文本与本页现有正文差太多（换了页/换了书），检查 book_id/chapter_id/page 与图片是否同一页 |
| 导入返回 `STALE_BASE_HASH` 类错误 | 导出后该页被改过，重新 `export` 再导入（客户端在未给 `base_hash` 时会自动重新获取） |
| 界面卡在「执行中」 | 命令都在后台线程跑，等它结束；看「运行日志」页签的 stderr 日志 |

## 6. 与主项目的关系

本仓库只放**客户端**，可独立运行；它对主项目的唯一依赖是那三个 HTTP 接口契约（见 README 第二节）。主项目升级接口时，改 `ocr_toolkit/api/client.py` 即可，命令层和 UI 不用动。
