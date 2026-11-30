# 仓库目录

想安装或使用 Skill，请从 [README](../README.md) 开始；想自己运行解析服务器，请看[自部署指南](resolver-deployment.md)。本页帮助贡献者找到代码和维护文档。

| 位置 | 内容 |
| --- | --- |
| `plugin/skills/wx-video-account-notes/SKILL.md` | Agent 执行流程和成稿规则。 |
| `plugin/skills/wx-video-account-notes/scripts/` | Windows PowerShell 与 macOS/Linux shell 的初始化、运行和检查入口。 |
| `plugin/skills/wx-video-account-notes/runtime/` | Python 主流程：解析链接、下载媒体、OCR、ASR 和材料生成。 |
| `plugin/skills/wx-video-account-notes/resources/` | Markdown 成稿模板。 |
| `plugin/skills/wx-video-account-notes/examples/` | 常见请求示例。 |
| `server/` | 解析二进制、Go 入口、Python 网关、统一配置模板、Playwright 微信扫码与手动 Cookie 维护、无需部署的 `check_login.py` 检查、锁定依赖、systemd 解析/网关服务及测试。 |
| `tests/` | [客户端包、Skill 和运行时测试](../tests/README.md)，以及评估用例。 |
| `docs/` | [部署](resolver-deployment.md)、[技术调查](research/)、[架构决策](adr/)、[评估](evaluations/)、[手动验收](test-cases.md)和[项目海报](images/poster.png)。 |
| `GLOSSARY.md` | 项目领域术语。 |
| `AGENTS.md`、`docs/agents/` | 贡献者与编码 agent 的项目规则。 |
| [公共插件市场](https://github.com/muzijin701/agent-plugin-marketplace) | 客户端插件的市场入口。迁移记录见 [ADR 0008](adr/0008-centralize-plugin-distribution.md)。 |
| `plugin/assets/` | 随客户端插件交付的个人主标识。 |
| `plugin/plugin.json`、`plugin/.claude-plugin/plugin.json` | Codex、Antigravity、Grok Build 与 Copilot CLI 共用 Agent Plugins 1.0 清单；Claude Code 使用 `.claude-plugin/plugin.json`。 |

Skill 的 `.runtime/<os>-<arch>/` 为自动生成的私有运行时，见 [ADR 0001](adr/0001-cross-platform-runtime.md)。
