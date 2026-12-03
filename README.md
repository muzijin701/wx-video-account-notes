# wx-video-account-notes

输入微信视频号分享链接，自动下载视频或图文图片，提取画面文字（OCR）和语音字幕（ASR），并由 Agent 整理成结构化 Markdown 笔记与离线归档。

[English README](README.en.md) · [![Tests](https://github.com/muzijin701/wx-video-account-notes/actions/workflows/tests.yml/badge.svg)](https://github.com/muzijin701/wx-video-account-notes/actions/workflows/tests.yml)

**支持系统：** Windows x64、Intel macOS x64（macOS 14 及以上）、Linux x64。

## 安装与更新

同一宿主只选一种安装方式。

### 方式一：用 `skills` CLI 独立安装（推荐）

有 Node.js 和 npm 后，运行以下命令并按提示选择你的 Agent：

```sh
npm install -g skills
skills add https://github.com/muzijin701/wx-video-account-notes.git -g
```

更新运行 `skills update wx-video-account-notes -g`。使用 cc-switch 时，在 Skills 页面添加同一仓库地址即可。

### 方式二：安装原生插件

先添加[公共插件市场](https://github.com/muzijin701/agent-plugin-marketplace)，再用当前宿主的命令安装：

| 客户端 | 添加市场 | 安装插件 |
| --- | --- | --- |
| Codex CLI | `codex plugin marketplace add muzijin701/agent-plugin-marketplace` | `codex plugin add wx-video-account-notes@agent-plugin-marketplace` |
| Claude Code | `claude plugin marketplace add muzijin701/agent-plugin-marketplace` | `claude plugin install wx-video-account-notes@agent-plugin-marketplace` |
| GitHub Copilot CLI | `copilot plugin marketplace add muzijin701/agent-plugin-marketplace` | `copilot plugin install wx-video-account-notes@agent-plugin-marketplace` |
| Grok Build | `grok plugin marketplace add muzijin701/agent-plugin-marketplace` | `grok plugin install wx-video-account-notes` |

Codex 桌面端也可从插件目录添加市场。Antigravity 可运行 `agy plugin install https://github.com/muzijin701/wx-video-account-notes` 直接安装。

安装或更新后请开启新会话。从旧市场 `wx-video-account-notes-dev` 迁移时，先确认新安装可用，再停用旧安装。

## 使用方法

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

每次运行都新建输出子目录，保存 Markdown 笔记、下载成功的媒体和离线查看页（`index.html`），不覆盖旧笔记。下载失败或识别不确定的内容会标出，成功的产物仍会保留。

### 使用效果

![在 Codex 中发送视频号分享链接并生成 Markdown 笔记](docs/images/使用过程.png)

![本地保存的视频、Markdown 笔记、参考帧与 OCR/ASR 笔记材料](docs/images/产物.png)

示例中画面文字识别（OCR）成功，语音转写（ASR）未识别出文字；最终笔记会自动标出失败或不确定项。

## 使用须知

- 出现登录提示时，用微信扫码并在手机上确认。更新或卸载可能清除 Skill 私有目录中的登录态和浏览器；再次提示时重新扫码即可。
- 首次运行会联网按需准备依赖。解析需访问元宝和微信视频号，OCR 和语音识别在本机 CPU 上运行，无需自建解析服务。
- 暂不支持 ARM64、GPU 加速和离线初次安装。Linux 如提示缺少 Chromium 系统库，请先补齐。

[开发与测试](docs/README.md) · [变更日志](CHANGELOG.md) · [MIT 许可证](LICENSE)
