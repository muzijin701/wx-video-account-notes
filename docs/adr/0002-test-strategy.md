# ADR 0002：测试策略

[English](0002-test-strategy.en.md)

状态：已采纳

## 决策

采用三层测试结构：

1. 快速单元测试验证 Python 业务规则和平台路径契约。
2. CI 准备锁定的 uv/Python 3.13.14 环境并安装 Chromium，再运行完整 `unittest` 套件。测试使用本地夹具和模拟服务响应。
3. 受控的手动冒烟测试验证真实自举、FFmpeg、模型下载和端到端处理。

这样可以保持跨平台代码可重复验证，而不把网络访问或大型模型资产变成每次提交的隐式依赖。

### 2026-10-20 浏览器验证

单元套件保持离线。独立的 Linux CI 冒烟任务安装锁定版本的 Playwright 及其匹配的 Chromium/系统依赖，随后在不涉及账号凭据或外部网站访问的情况下，检查新无头模式启动、JavaScript 执行和持久化浏览器状态。用户要求为自部署浏览器运行时增加 GitHub Actions 覆盖；真实账号认证仍保留为受控手动验收，不向 CI 上传个人凭据。大型媒体和模型下载仍不纳入 CI。

QQ 密码登录探索已于 2026-10-20 暂停，并于 2026-10-21 按用户要求改为手动微信扫码维护（原 ADR 0005）。旧解析服务曾通过 `server/check_login.py --config ...` 在临时运行时中验证新的微信扫码与完整解析，且不发布 Cookie。[ADR 0009](0009-local-resolution-with-yuanbao-login.md) 已将该流程退役。[研究记录](../research/yuanbao-qq-login.md#探索暂停与分支隔离2026-10-20)保留了历史证据。真实账号登录仍需手动验收。

### 2026-11-30 登录测试

[ADR 0009](0009-local-resolution-with-yuanbao-login.md) 落地后，元宝登录流程使用真实 Chromium 针对模拟元宝登录的本地夹具页面测试，视频号解析使用模拟 HTTP 传输测试。CI 为此下载 Chromium，不使用真实账号。真实微信扫码仍保留为受控手动验收。

本地开发和 CI 均将 `PLAYWRIGHT_BROWSERS_PATH` 指向仓库根目录下的同一绝对路径 `.runtime/client/browsers` 来安装并运行 Chromium 夹具测试。这样既把测试浏览器保留在仓库内，也确保 `uv --directory` 从 Skill 目录运行时 Playwright 能找到已安装的副本。手动运行时冒烟工作流则指向 Skill 内的分平台浏览器目录，以验证按需获取 Chromium 的流程。

### 仓库与平台检查

Markdown 链接测试会检查已跟踪的 Markdown 文件以及未被 Git 忽略的新增 Markdown 文件。这样能在暂存前覆盖新文档，同时排除被忽略的临时草稿。Windows 冒烟步骤仅在确认平台检测将 FreeBSD 判定为不支持后才算通过；检查过程中的其他错误均会导致步骤失败。

## 规范术语

- **单元测试**：针对单个模块或纯 Python 行为的离线测试；不下载资产，也不调用真实 FFmpeg 或模型。
- **集成测试**：在锁定环境中对多个运行时模块的联动测试；在不依赖外部服务的前提下验证参数、文件布局和模块协作。
- **冒烟测试**：针对自举和端到端处理的受控真实运行检查；不作为默认 push/PR 门禁。
- **平台契约**：涵盖操作系统、架构、运行时目录、可执行文件名以及不支持平台失败行为的稳定约定。

## 规则

- 继续使用标准库 `unittest`，不引入第三方测试框架。
- 从仓库根目录运行客户端测试：`uv run --locked --isolated --directory plugin/skills/wx-video-account-notes python -X utf8 -B -m unittest discover -s ../../../tests -t ../../..`。
- 不提交真实视频、音频、模型或 FFmpeg 二进制文件。使用合成输入、临时目录、模拟对象和小型内存图像。
- 使用本地夹具或模拟对象测试自举下载、SHA256 校验、断点续传和解压；不访问 GitHub、Hugging Face 或 evermeet。
- CI 覆盖 Windows x64、Intel macOS x64 和 Linux x64。不承诺 ARM 和真实模型推理覆盖。
- 真实自举与端到端处理由独立的手动冒烟测试清单覆盖。
- 自举失败必须返回非零退出码、指明失败资产、清理 `.tmp` 文件、保留已完成资产，且不得报告成功。

## 影响

- 断言纯 PowerShell 路径或旧单目录 `.runtime/` 布局的测试均已过时，必须改用平台无关契约。
- [手动冒烟检查](../test-cases.md)覆盖真实自举与端到端处理。
- 若系统 Python 缺少项目依赖，直接运行 `python -m unittest` 不能作为有效验收；必须使用锁定的 uv 环境。
