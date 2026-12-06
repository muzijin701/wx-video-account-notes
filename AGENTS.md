# 仓库协作规则

## 按任务阅读

- 安装与使用见[项目说明](README.md)，开发入口见[仓库目录](docs/README.md)。
- 阅读代码前，先读[领域术语](GLOSSARY.md)、[领域文档规则](docs/agents/domain.md)和相关[架构决策](docs/adr/)。
- 修改视频号解析前，先读[解析架构](docs/research/wx-channels-architecture.md)和[上游调查](docs/research/wx-channels-upstream.md)。
- 操作议题前，先读[议题跟踪](docs/agents/issue-tracker.md)。分诊前核对[标签映射](docs/agents/triage-labels.md)。

## 插件分发

- 保持技能可独立安装。`plugin/` 只交付宿主需要的文件，测试和开发文档留在包外。
- 双语项目说明先写独立技能安装，再写各宿主的原生插件安装。命令与公共市场说明同步。
- 仅插件包变更才需升版。发布时同步两份插件清单和运行时版本，先验证源码仓库，再更新市场。详见[分发决策](docs/adr/0008-centralize-plugin-distribution.md)。

## 修改与验证

- 保留无关改动，沿用现有代码和约定。保护凭据、个人数据和敏感日志。
- 推送、对外通信、权限修改、删除重要数据或影响生产均需用户明确授权。
- 从仓库根目录运行锁定测试。

  `uv run --locked --isolated --directory plugin/skills/wx-video-account-notes python -X utf8 -B -m unittest discover -s ../../../tests -t ../../..`

- 浏览器环境见[测试指南](tests/README.md)，真实流程见[手动验收](docs/test-cases.md)。
- 随改动同步代码、测试和文档。核对双语项目说明、仓库目录、术语与验收文档的入口和链接，面向用户的变化同步写入双语[更新日志](CHANGELOG.md)。
