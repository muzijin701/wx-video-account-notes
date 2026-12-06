# 测试布局

[English](README.en.md)

- `test_plugin.py` 和 `test_skill.py` 检查宿主清单、标识、独立 Skill 和插件包边界。
- `test_docs_layout.py` 检查文档入口、双语互链与资源路径。
- `test_release_notes.py` 检查双语更新日志提取与版本一致性。
- `runtime/` 包含运行时用例（其中 `test_login_browser.py` 使用真实 Chromium 和本地模拟页面测试登录流程），`evals.json` 保存 Skill 评估用例。

从仓库根目录运行测试。`unittest discover` 从仓库顶层导入 `tests.runtime`，使这些测试继续使用 Skill 的 `runtime` 包。

```sh
uv run --locked --isolated --directory plugin/skills/wx-video-account-notes python -X utf8 -B -m unittest discover -s ../../../tests -t ../../..
```

Chromium 登录测试默认查找仓库内的 `.runtime/client/browsers`。按 [本地开发说明](../docs/README.md#本地开发) 设置 `PLAYWRIGHT_BROWSERS_PATH`，在同一终端安装 Chromium 并运行测试。设置 `WX_REQUIRE_BROWSER_TESTS=1` 后，缺少 Chromium 会使测试失败。跨平台 CI 入口见 [ci.yml](../.github/workflows/ci.yml)。真实媒体流程见 [手动验收清单](../docs/test-cases.md)。
