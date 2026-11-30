# 测试布局

- `test_plugin.py` 和 `test_skill.py` 检查宿主清单、标识、独立 Skill 和插件包边界。
- `test_docs_layout.py` 检查文档入口。
- `runtime/` 包含运行时用例（其中 `test_login_browser.py` 使用真实 Chromium 和本地模拟页面测试登录流程），`evals.json` 保存 Skill 评估用例。

从仓库根目录运行测试。`unittest discover` 从仓库顶层导入 `tests.runtime`，使这些测试继续使用 Skill 的 `runtime` 包。

```sh
uv run --locked --isolated --directory plugin/skills/wx-video-account-notes python -X utf8 -B -m unittest discover -s ../../../tests -t ../../..
```

设置 `WX_REQUIRE_BROWSER_TESTS=1` 时，`test_login_browser.py` 会要求本机已安装 Playwright Chromium（否则跳过）。跨平台 CI 入口见 [tests.yml](../.github/workflows/tests.yml)。真实媒体流程见 [手动验收清单](../docs/test-cases.md)。
