# 仓库目录

[English](README.en.md)

想安装或使用 Skill，请从 [README](../README.md) 开始。本页帮助贡献者找到代码和维护文档。

| 位置 | 内容 |
| --- | --- |
| `plugin/skills/wx-video-account-notes/SKILL.md` | Agent 执行流程和成稿规则。 |
| `plugin/skills/wx-video-account-notes/scripts/` | Windows PowerShell 与 macOS/Linux shell 的初始化、元宝登录、运行和检查入口。 |
| `plugin/skills/wx-video-account-notes/runtime/` | Python 主流程：元宝登录、本机解析链接、下载媒体、OCR、ASR 和材料生成。 |
| `plugin/skills/wx-video-account-notes/resources/` | Markdown 成稿模板。 |
| `plugin/skills/wx-video-account-notes/examples/` | 常见请求示例。 |
| `tests/` | [插件包、Skill 和运行时测试](../tests/README.md)，以及评估用例。 |
| `docs/` | [技术调查](research/)、[架构决策](adr/)、[评估](evaluations/)、[手动验收](test-cases.md)和[项目海报](images/poster.png)。 |
| [GLOSSARY.md](../GLOSSARY.md) | 项目领域术语。 |
| `AGENTS.md`、`docs/agents/` | 贡献者与编码 agent 的项目规则。 |
| [公共插件市场](https://github.com/muzijin701/agent-plugin-marketplace) | 插件的市场入口。迁移记录见 [ADR 0008](adr/0008-centralize-plugin-distribution.md)。 |
| `plugin/assets/` | 随插件交付的个人主标识。 |
| `plugin/plugin.json`、`plugin/.claude-plugin/plugin.json` | Codex、Antigravity、Grok Build 与 Copilot CLI 共用 Agent Plugins 1.0 清单；Claude Code 使用 `.claude-plugin/plugin.json`。 |

Skill 的 `.runtime/<os>-<arch>/` 为自动生成的私有运行时，见 [ADR 0001](adr/0001-cross-platform-runtime.md)。

## 本地开发

从仓库根目录运行测试：

```sh
uv run --locked --isolated --directory plugin/skills/wx-video-account-notes python -X utf8 -B -m unittest discover -s ../../../tests -t ../../..
```

Chromium 测试如需强制运行，先设置 `WX_REQUIRE_BROWSER_TESTS=1` 和 `PLAYWRIGHT_BROWSERS_PATH`（指向仓库根目录下的 `.runtime/client/browsers`），用同一环境安装 Chromium 后再运行测试：

```sh
uv run --locked --isolated --directory plugin/skills/wx-video-account-notes python -m playwright install --no-shell chromium
```

Linux 若缺少系统依赖，浏览器安装命令可用 `--with-deps`。真实微信扫码和视频号处理另按[手动验收](test-cases.md)操作。
