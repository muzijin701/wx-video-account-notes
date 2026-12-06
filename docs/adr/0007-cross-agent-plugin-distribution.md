# ADR 0007：跨 Agent 宿主分发单一客户端 Skill

[English](0007-cross-agent-plugin-distribution.en.md)

状态：已采纳（2026-11-18）。[ADR 0008](0008-centralize-plugin-distribution.md) 更新了市场归属与迁移路径。

[客户端插件包边界](0006-client-plugin-package-boundary.md)将独立部署的解析服务、仓库测试和开发文档排除在安装后的插件之外。所有分发渠道共用位于 `plugin/skills/wx-video-account-notes/` 下的同一份客户端 Skill 和运行时。

推荐通过 `skills` CLI 进行独立 Skill 安装。同时为 Codex、Claude Code、Antigravity、Grok Build 和 GitHub Copilot CLI 维护宿主原生 CLI 插件安装入口。Claude Code、Codex、Grok Build 和 Copilot CLI 共用位于 `.claude-plugin/marketplace.json`、指向 `./plugin` 的仓库级市场索引，Antigravity 则直接从仓库 URL 安装 `./plugin`。在 `plugin/` 内，Codex、Antigravity、Grok Build 和 Copilot CLI 共用 Agent Plugins 1.0 清单（`plugin/plugin.json`，其中 Codex 展示元数据位于 `extensions.com.openai`），Claude Code 使用 `plugin/.claude-plugin/plugin.json`。所有分发渠道交付同一份客户端插件包。保留仅显式调用 Skill 的策略及既有的 Codex 安装标识。

在仓库测试套件中检查市场索引和插件清单。本地客户端安装检查覆盖 Codex、Claude Code 和 Antigravity；维护者可在目标客户端版本上核验 Grok Build 和 Copilot CLI。
