# wx-video-account-notes

输入微信视频号分享链接，自动下载视频或图文图片，提取画面文字（OCR）和语音字幕（ASR），并由 Agent 整理成结构化 Markdown 笔记与离线归档。

[English README](README.en.md) · [![Tests](https://github.com/muzijin701/wx-video-account-notes/actions/workflows/tests.yml/badge.svg)](https://github.com/muzijin701/wx-video-account-notes/actions/workflows/tests.yml)

## 使用效果

![在 Codex 中发送视频号分享链接并生成 Markdown 笔记](docs/images/使用过程.png)

![本地保存的视频、Markdown 笔记、参考帧与 OCR/ASR 笔记材料](docs/images/产物.png)

示例中画面文字识别（OCR）成功，语音转写（ASR）未识别出文字；最终笔记会自动标出失败或不确定项。

## 开始使用

- **支持系统**：Windows x64、macOS Intel x64（macOS 14 及以上）、Linux x64。
- **本机解析与首次扫码**：首次使用或需要重新登录时，用微信扫描 Agent 展示的二维码并在手机上确认。可重试的失败最多自动尝试三次，之后会复用本机保存的登录态。链接解析和媒体处理在本机完成。
- **首次运行与按需下载**：启动器优先用机器上兼容的 uv，复用已有 CPython 3.13 或由 uv 补齐。找不到兼容的 uv 时，补齐 Skill 专用的 uv 和 Python。每份 Skill 安装独立维护依赖、FFmpeg 和识别模型。Chromium 在首次扫码时按需下载。

### 1. 安装与更新

同一宿主选择下面一种方式安装即可（首次安装推荐用 `skills` CLI）。

#### 方式一：使用 `skills` CLI（推荐）

运行后按提示选择你使用的 Agent（Codex、Claude Code、Antigravity、Grok Build 或 GitHub Copilot CLI）：

```sh
npm install -g skills
skills add https://github.com/muzijin701/wx-video-account-notes.git -g
```

后续更新：

```sh
skills update wx-video-account-notes -g
```

如果使用 `cc-switch`，直接在其中输入仓库地址 `https://github.com/muzijin701/wx-video-account-notes.git` 即可。

#### 方式二：使用各 Agent 原生插件命令

按下表添加[公共插件市场](https://github.com/muzijin701/agent-plugin-marketplace)并安装插件。Codex 桌面端也可在插件目录中添加该市场。

| 客户端 | 添加市场 | 安装插件 |
| --- | --- | --- |
| Codex CLI | `codex plugin marketplace add muzijin701/agent-plugin-marketplace` | `codex plugin add wx-video-account-notes@agent-plugin-marketplace` |
| Claude Code | `claude plugin marketplace add muzijin701/agent-plugin-marketplace` | `claude plugin install wx-video-account-notes@agent-plugin-marketplace` |
| Grok Build | `grok plugin marketplace add muzijin701/agent-plugin-marketplace` | `grok plugin install wx-video-account-notes` |
| GitHub Copilot CLI | `copilot plugin marketplace add muzijin701/agent-plugin-marketplace` | `copilot plugin install wx-video-account-notes@agent-plugin-marketplace` |

从旧市场迁移时，先验证新安装能调用 Skill，再停用原市场 `wx-video-account-notes-dev` 下的同名插件。安装或更新后，请开启新会话再调用。

Antigravity 可直接从 GitHub 安装。

```sh
agy plugin install https://github.com/muzijin701/wx-video-account-notes
```

### 2. 发送视频号分享链接生成笔记

为避免平时聊天误触发，该 Skill 设为**仅显式调用**。使用前请在客户端中主动选中它：

- **Codex**：输入 `$` 并选择 `wx-video-account-notes`
- **Claude Code**：输入 `/wx-video-account-notes`（独立安装）或 `/wx-video-account-notes:wx-video-account-notes`（插件安装）
- **Antigravity / Grok Build / Copilot CLI**：输入 `/wx-video-account-notes` 或从斜杠菜单中选择

选中后发送微信视频号分享链接即可：

```text
使用 $wx-video-account-notes 下载这个视频号分享链接的内容并生成笔记：
https://weixin.qq.com/sph/your_share_id_here
```

如果想保存到指定文件夹，在请求里直接写明即可，例如：“把这个链接整理到 `D:\notes\wx`”。

## 生成的文件

每次处理都会在输出目录下新建一个独立子目录，避免覆盖旧笔记：

```text
<output-dir>/<slug>[_N]/
  <slug>.mp4 / .mov        # 下载的视频（如有）
  images/                  # 图文动态的原始图片（如有）
  cover.*                  # 封面图（可用时）
  background_music.*       # 背景音乐（可用时）
  index.html               # 离线查看页面与失败提示
  note_materials.json      # 给 Agent 整理笔记用的结构化材料
  raw.json                 # 原始解析数据
  ocr.txt / asr.txt        # 提取的画面文字与语音转写文本
  ocr_frames/ frames/ audio/
  <slug>.md                # 最终生成的 Markdown 笔记
```

即使单项媒体下载失败，已成功的内容和离线归档页面仍会保留，并在状态中明确记录失败原因。

## 使用须知与限制

- **本机处理与联网要求。** Skill 在本机发起解析和下载，解析需要联网访问元宝和微信视频号接口，无需自建解析服务器。OCR、语音转写（CPU 版 `faster-whisper tiny`）和笔记整理在本机完成，无需显卡。
- **登录态与便携目录**：元宝登录态和私有 Chromium 保存在当前 Skill 的 `.runtime/<os>-<arch>/`（`login/`、`browsers/`）中，保持便携干净；更新或卸载插件时会一并清除，下次需要重新微信扫码。
- **平台限制**：暂不支持 ARM64（如 Apple Silicon Mac）、GPU 加速或首次无网初始化。Linux 若缺少 Chromium 系统运行库，命令会给出缺失提示，请按 Playwright 指引手动安装后重试（不会自动使用 `sudo`）。

## 本地开发

在仓库目录运行单元测试：

```sh
uv run --locked --isolated --directory plugin/skills/wx-video-account-notes python -X utf8 -B -m unittest discover -s ../../../tests -t ../../..
```

如需一并运行真实 Chromium 登录流程测试，在仓库根目录设置项目内的浏览器目录。Windows PowerShell 使用下面的命令。

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path (Get-Location).Path '.runtime/client/browsers'
$env:WX_REQUIRE_BROWSER_TESTS = '1'
```

macOS 和 Linux 使用下面的命令。

```sh
export PLAYWRIGHT_BROWSERS_PATH="$PWD/.runtime/client/browsers"
export WX_REQUIRE_BROWSER_TESTS=1
```

在同一终端安装 Chromium（Linux 安装时加 `--with-deps`），再重跑上面的测试命令。

```sh
uv run --locked --isolated --directory plugin/skills/wx-video-account-notes python -m playwright install --no-shell chromium
```

更多参考资料：

- [手动验收清单](docs/test-cases.md) · [Skill 执行说明](plugin/skills/wx-video-account-notes/SKILL.md)
- [仓库目录](docs/README.md) · [测试布局](tests/README.md) · [领域术语](GLOSSARY.md) · [架构决策](docs/adr/) · [解析原理](docs/research/wx-channels-architecture.md) · [变更日志](CHANGELOG.md)

贡献代码前请先阅读 [AGENTS.md](AGENTS.md)，问题与建议请提交 GitHub Issues。本项目基于 [MIT 许可证](LICENSE)开源。
