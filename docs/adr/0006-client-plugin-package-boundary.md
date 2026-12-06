# ADR 0006：将客户端插件与源码仓库解耦

[English](0006-client-plugin-package-boundary.en.md)

状态：已采纳（2026-11-18）。[ADR 0008](0008-centralize-plugin-distribution.md) 更新了市场归属，但保留了客户端插件包边界。

仓库同时包含单个客户端 Skill 和独立部署的解析服务。若将仓库根目录作为插件根目录，会把解析服务和开发文件一并打包。本地 Codex 0.170.0 安装测试也发现，插件根目录中被 Git 忽略的夹具文件会被一并复制到缓存中。[Codex 打包文档](https://developers.openai.com/plugins/build/plugins#how-local-marketplaces-work)

采用 `plugin/` 作为 Codex 插件根目录，并将 `plugin/skills/wx-video-account-notes/` 作为可独立安装的客户端 Skill 包。Codex 市场与独立 Skill 安装器共用同一份 Skill。解析服务、开发文档和仓库测试工具均保留在插件包之外。保留既有的市场、插件和 Skill 名称，以及 Skill 相对于插件根目录的路径。

将客户端单元测试和验收材料迁至仓库的开发目录树；解析服务单元测试保留在 `server/` 中。

本次目录布局迁移仅涉及仓库文件。
