# audiobook-ocr-toolkit

有声书工作台「OCR 半自动识别」链路的**本地客户端**：从工作台导出某一页的提示词和页面图 → 在本机用 macOS Vision 做逐字 OCR → 把结果按契约回传到工作台做预览校验或写入数据库。

同一套业务代码提供两种调用方式：

- **人工**：PySide6 桌面界面，点按钮逐步走，也可以一键跑完一页或整章；
- **后台 / AI**：命令行 `ocr-toolkit`，结果只以 JSON 打到 stdout，方便脚本或智能体直接解析。

![界面截图](docs/ui.png)

## 一、它在这个流程里的位置

工作台本来设计的是「人把提示词和图片发给豆包，再把模型回答粘回来」。这个客户端把中间那一步换成**本机免费 OCR**，于是整条链路可以在本机闭环：

```
导出任务(POST export) ──> 页面图 + base_hash
        │
        ├─> 本书客户端：下载 PNG → macOS Vision OCR → 合并硬换行/分段 → 包成契约 JSON
        │
        └─> 回传(POST import)：apply=false 预览校验（相似度、三元组覆盖率、长度比）
                              apply=true  写入该页正文
```

工作台仍然负责所有校验与落库，客户端不直接碰数据库。

## 二、接口契约

| 用途 | 方法与路径 | 说明 |
| --- | --- | --- |
| 导出任务 | `POST /api/v1/ocr/doubao/export` | 入参 `book_id`、`chapter_id`、`page`（可选 `options.include_image_base64`、`options.width`），返回提示词、`page.base_hash`、`page.image_url` |
| 取页面图 | `GET /api/v1/ocr/doubao/page-image?book_id=&chapter_id=&page=` | 返回 PNG |
| 导入结果 | `POST /api/v1/ocr/doubao/import` | 入参 `book_id`、`chapter_id`、`page`、`base_hash`、`provider`、`raw_text`、`apply`、`force` |

`raw_text` 三种形态都支持，客户端会按最省事的方式拼：

1. 已带 `<<<DOUBAO_OCR_RESULT_BEGIN>>> … <<<DOUBAO_OCR_RESULT_END>>>` 的模型回答 —— 原样透传；
2. 纯 JSON 对象 `{version, book_id, chapter_id, page, text}` —— 自动补全身份字段后再包标记；
3. 纯正文 —— 自动包成上面的 JSON + 标记。

## 三、快速开始

本项目复用本机已有的 conda 环境 `audiobook-mediaserver`（里面已经有 PySide6、requests），不新建环境、不污染 base：

```bash
cd /Users/think/Documents-Local/dev/local-audiobook-mediaserver-Toolkit

# 可选：装成可执行命令（不影响其它项目）
~/miniconda3/envs/audiobook-mediaserver/bin/pip install -e .

# 自检：服务连通性 + 本地 OCR 工具链 + 输出目录
~/miniconda3/envs/audiobook-mediaserver/bin/python -m ocr_toolkit doctor
```

`doctor` 全部通过会返回 `"ok": true`。前提是工作台服务（默认 `http://127.0.0.1:8765`）已经启动，且本机有 Xcode 命令行工具（`swiftc`）供本地 OCR 编译。

## 四、命令行（给 AI / 脚本用）

```bash
PY=~/miniconda3/envs/audiobook-mediaserver/bin/python

# 机器可读的命令与参数清单（智能体先读这个再决定怎么调）
$PY -m ocr_toolkit specs

# 1) 只导出任务：提示词 + 页面图 + base_hash
$PY -m ocr_toolkit export --book-id 475 --chapter-id 2719 --page 1

# 2) 只做本地 OCR（也能识别任意本地图片：--image /path/a.png）
$PY -m ocr_toolkit ocr --book-id 475 --chapter-id 2719 --page 1

# 3) 预览校验（不写库）
$PY -m ocr_toolkit import --book-id 475 --chapter-id 2719 --page 1 \
    --text-file var/exports/b475_ch2719_p1.ocr.txt

# 4) 确认无误后写库
$PY -m ocr_toolkit import --book-id 475 --chapter-id 2719 --page 1 \
    --text-file var/exports/b475_ch2719_p1.ocr.txt --apply

# 一键：导出 → OCR → 预览（--apply 则校验通过后写库），支持页范围
$PY -m ocr_toolkit run --book-id 475 --chapter-id 2719 --pages 1-4 --apply
```

约定：

- 结果 JSON 打到 **stdout**，日志打到 **stderr**（`--quiet` 可关日志）；
- 退出码：`0` 成功、`1` 业务失败（校验不过、服务报错）、`2` 参数错误；
- 全局参数：`--base-url`、`--timeout`、`--out-dir`；也可用环境变量 `AB_OCR_BASE_URL`、`AB_OCR_TIMEOUT`、`AB_OCR_OUT_DIR`、`AB_OCR_PROVIDER`。

`run` 的典型输出（真实工作台，4 页预览）：

```
p 1 ok True sim 0.9887 chars 362
p 2 ok True sim 0.9625 chars 757
p 3 ok True sim 0.9803 chars 644
p 4 ok True sim 0.9831 chars 241
```

## 五、桌面界面（给人工用）

```bash
~/miniconda3/envs/audiobook-mediaserver/bin/python -m ocr_toolkit ui
# 或者（pip install -e . 之后）
ocr-toolkit-ui
```

界面按工作流的四步排按钮：

| 按钮 | 作用 |
| --- | --- |
| 自检 | 服务、OCR 工具链、输出目录 |
| 1. 导出任务 | 拉提示词和页面图，左侧显示页面图，顶部显示书名/章节/现有字数 |
| 2. 本地 OCR | 对当前页跑 Vision OCR，正文进「OCR 正文」页签，可直接改 |
| 3. 预览校验 | 以 `apply=false` 回传，结果（相似度、三元组覆盖率、错误码）进「校验结果」 |
| 4. 写入数据库 | 二次确认后以 `apply=true` 回传 |
| 一键执行 | 按「页范围」自动跑 1→2→3（勾选后加 4） |

「OCR 正文」页签也可以直接粘贴豆包等模型的回答，再点预览/写入，兼容原有的人工流程。

## 六、正文拼接规则

Vision 给的是**逐行**结果，直接拼会把排版的硬换行当成段落，所以 `ocr_toolkit/ocr/text_layout.py` 做了两件事：

1. **段内合并**：按 y 坐标排序后，同一段内的行直接拼接；中英混排时英文/数字之间补空格；
2. **分段**：满足任一条件就开新段 —— 行间距 > 1.5 倍行高（空行排版），或者首行有明显缩进。

缩进判断不假设字号：先取「行首 x 最密集的那一档」当正文左边界（避免被页码、脚注带偏），再把比它靠右超过 1% 页宽的行认作缩进。实测《小话西游》第 1~4 页分段结果与工作台现有正文逐段一致。

## 七、代码结构（Command 模式）

```
ocr_toolkit/
├── config.py            # 配置与环境变量
├── errors.py            # ToolkitError / ApiUnavailable / ApiError / OcrError
├── api/
│   ├── client.py        # 三个接口的薄封装
│   └── models.py        # ExportTask / ImportOutcome
├── ocr/
│   ├── engine.py        # macOS Vision OCR（Swift 辅助程序，按源码哈希缓存编译）
│   ├── text_layout.py   # 行 → 段 → 正文；契约 JSON 与首尾标记
│   └── swift/vision_image_ocr.swift
├── commands/            # 业务动作，全部是 Command 子类
│   ├── base.py          # Param / Command / CommandContext / CommandResult
│   ├── doctor.py        # 自检
│   ├── export_page.py   # 导出任务
│   ├── recognize.py     # 本地 OCR
│   ├── import_result.py # 导入（预览/写库）
│   ├── run_pipeline.py  # 一键链路（内部复用上面三个命令）
│   └── utils.py         # 目录、命名、页范围解析
├── cli.py               # argparse，按 Param 自动生成子命令
└── ui/                  # PySide6：main_window / worker / app

packaging/               # 打包：entry.py（GUI/CLI 二合一入口）、.spec、icon.png
scripts/
├── build_dmg.sh         # 编译 OCR 助手 → PyInstaller → plist/签名 → DMG
└── make_icon.sh         # icon.png → icon.icns
```

设计要点：

- **命令是自己描述参数的**：每个命令用 `Param` 声明参数，CLI 子命令和 UI 表单都从同一份声明生成，加一个业务动作不用改两处；
- **命令不自己造资源**：网络客户端和 OCR 引擎由 `CommandContext` 注入，测试里可以直接替换 OCR 引擎或把 `base_url` 指向假服务；
- **返回统一结果**：`CommandResult{ok, message, data, artifacts, errors, warnings}`，UI 拿来渲染，AI 拿来解析，语义一致。

## 八、测试

```bash
cd /Users/think/Documents-Local/dev/local-audiobook-mediaserver-Toolkit

# 单元测试（31 项，全部离线：假服务 + 假 OCR）
~/miniconda3/envs/audiobook-mediaserver/bin/python -m unittest discover -s tests -t . -v

# 真实工作台冒烟（只做 preview，不写库）
AB_OCR_LIVE=1 ~/miniconda3/envs/audiobook-mediaserver/bin/python -m unittest tests.test_live_e2e -v
```

覆盖点：正文合并与分段、页范围解析、契约 JSON 与标记、三个接口的正常/异常路径、`base_hash` 自动补取、`apply` 的预览→写库两次请求顺序、单页失败不影响其它页、UI 离屏构造与按钮流程。

**注意**：`--apply` 会真的改写工作台数据库里的该页正文，请在预览相似度满意后再用；写库前 UI 会二次确认。

## 九、打包成 .app / DMG

一条命令出包（需本机有 Xcode 命令行工具，用于编译 OCR 助手）：

```bash
bash scripts/build_dmg.sh
```

产物：

| 文件 | 说明 |
| --- | --- |
| `dist/AudiobookOcrToolkit.app` | 120 MB，桌面程序「有声书 OCR 校对助手」 |
| `dist/AudiobookOcrToolkit-1.0.0.dmg` | 53 MB，拖进 Applications 即可安装 |

打包做了这些事：

1. 先把 Vision OCR 助手 `swiftc -O` 编译好，作为资源进 bundle —— 用户机器**不需要 Xcode**；
2. PyInstaller 打成 one-folder `.app`（排除 QtWebEngine/QtQuick 等未用模块，体积从 300+ MB 压到 120 MB）；
3. 写入 `Info.plist`（显示名「有声书 OCR 校对助手」、版本、`LSMinimumSystemVersion 12.0`），再做 ad-hoc 签名；
4. `hdiutil` 生成 UDZO 格式 DMG，内含 App 和 `Applications` 快捷方式。

装好后：

- **双击**是图形界面，写库前依旧二次确认；
- 可写数据落在 `~/Library/Application Support/audiobook-ocr-toolkit/`（导出图、提示词、校验 JSON），不会写进 App 包内；
- 打包后的程序同时**保留了命令行能力**，AI 可以这样调：

```bash
APP="/Applications/AudiobookOcrToolkit.app/Contents/MacOS/AudiobookOcrToolkit"
"$APP" doctor
"$APP" run --book-id 475 --chapter-id 2719 --pages 1-4 --apply
"$APP" specs
```

限制：DMG 按**本机架构**（这台 Mac mini 是 arm64）构建；Intel Mac 需在 Intel 机器上重新执行 `build_dmg.sh`。首次打开若被 Gatekeeper 拦住，右键 App → 打开，或执行 `xattr -dr com.apple.quarantine /Applications/AudiobookOcrToolkit.app`。

## 十、已知限制

- 打包验证：`.app` 内置 OCR 二进制的 `doctor` 与真实 `run`（预览）通过，DMG 挂载只读运行正常；
- 本地 OCR 依赖 macOS Vision，非 macOS（或在没有 `swiftc` 的机器上）只能走「粘贴模型回答」的流程；
- 目前按单栏横排版面处理，双栏/竖排书需要扩展分段逻辑；
- Vision 对个别形近字仍会错（例如把「闹」认成「闲」），预览相似度高于阈值不代表零错字，重要页面建议人工过一遍。

## 十一、License

MIT
