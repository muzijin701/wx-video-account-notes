# ADR 0008 · 通过公共插件市场分发客户端插件

Status: Accepted (2026-11-30). [公共插件市场](https://github.com/muzijin701/agent-plugin-marketplace)已上线。维护者已确认 Grok Build 的公共市场安装和 Codex 桌面端的显示验收。

[ADR 0006](0006-client-plugin-package-boundary.md) 以 `plugin/` 作为客户端安装包边界。[ADR 0007](0007-cross-agent-plugin-distribution.md) 使用源码仓库的市场索引分发。两个插件项目各自维护市场时，用户需要分别添加来源。将本仓库根目录作为插件包试装时，Codex CLI 会把独立部署的 `server/`、文档和测试一并带入缓存，约 14.86 MiB。

由独立的 `agent-plugin-marketplace` 公共插件市场登记客户端插件。市场接受外部 PR，由维护者审核。客户端插件条目使用 `git-subdir` 指向本仓库的 `plugin/`，并固定到经过验证的公开发布提交。延续 ADR 0006 的客户端包边界。本 ADR 更新 ADR 0007 中以源码仓库市场为主要入口的决定，独立 Skill 安装和 Antigravity 直装继续使用同一个客户端包。

个人狸花猫主标识的浅色和深色 PNG 随包交付，由宿主支持的清单字段和插件 README 引用。解析服务及其测试当时仍由源码仓库的 `server/` 维护；该服务后来按 [ADR 0009](0009-local-resolution-with-yuanbao-login.md) 移除，当前仓库不再包含 `server/`。

市场名进入安装 ID。兼容市场入口随本次迁移退役。已有用户先安装 `wx-video-account-notes@agent-plugin-marketplace` 并验证 Skill，再停用旧安装。跨仓库来源和固定提交由市场仓库检查，源码仓库检查客户端包、独立 Skill 和运行时。

[Codex 打包指南](https://developers.openai.com/plugins/build/plugins#marketplace-metadata) · [Claude Code 市场参考](https://code.claude.com/docs/en/plugins/marketplace-reference#git-subdir-plugin-source)
