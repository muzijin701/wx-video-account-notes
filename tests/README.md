# 测试布局

- `test_plugin.py` 和 `test_skill.py` 检查宿主清单、标识、独立 Skill 和客户端包边界。
- `test_legacy_marketplace.py` 检查迁移期间的兼容市场入口。
- `test_docs_layout.py` 检查文档入口。
- `runtime/` 包含客户端运行时用例，`evals.json` 保存 Skill 评估用例。
- 服务端单元测试、浏览器冒烟入口和上游 Go 测试在 [server/](../server/)。

从仓库根目录运行客户端测试。`unittest discover` 从仓库顶层导入 `tests.runtime`，使客户端测试继续使用 Skill 的 `runtime` 包。

```sh
uv run --locked --isolated --directory plugin/skills/wx-video-account-notes python -X utf8 -B -m unittest discover -s ../../../tests -t ../../..
```

跨平台 CI 入口见 [tests.yml](../.github/workflows/tests.yml)。真实媒体流程见 [手动验收清单](../docs/test-cases.md)。
