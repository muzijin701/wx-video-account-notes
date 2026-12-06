# 更新日志

[English](CHANGELOG.en.md)

## v0.3.1 (2026-12-06)

- 修复测试指南的开发链接，重命名 README 截图，并补齐核心与历史文档的中英双语版本。
- 统一插件作者字段，并为显式调用 Skill 添加默认提示语。
- 统一仓库换行规则，重命名 CI 工作流，设置只读权限与并发控制，并从更新日志生成双语发布说明。

## v0.3.0 (2026-12-01)

- 改用用户本机的元宝登录态解析分享链接。需要微信扫码时按需启动私有无头 Chromium，后续请求复用已保存的登录态。
- 移除服务端分发，补充新登录流程和跨平台验收说明。旧实现在 `muzijin701/remote-resolver-legacy` 分支保留。
- 视频动态附带图片（`picInfo`）时准确报告 OCR 状态，将附图 OCR 错误记入 `status.ocr`。
- 从 `GLOSSARY.md` 和 `docs/adr/` 清理退役术语和已被替代的 ADR。ADR 0003–0005 已归纳至 ADR 0009。

## v0.2.6 (2026-11-30)

- 验证公共插件市场后退役仓库内市场，恢复受支持 CLI 宿主可直接复制的安装命令。
- 将插件发布者元数据更新为 muzijin701，并记录自托管解析器配置在 Codex 中的新缓存路径。

## v0.2.5 (2026-11-30)

- Windows 流程启动器和客户端 CI 使用 Python UTF-8 模式，确保重定向输出能写入中文路径和诊断信息。

## v0.2.4 (2026-11-30)

### 分发

- 新增公共插件市场，迁移期间保留原市场作为兼容入口。
- 随包提供维护者的浅色和深色标识，将客户端测试归入 `tests/runtime/`，并将最终项目海报存放在 `docs/images/`。

### 安装与媒体产物

- 在 Codex 之外为 Claude Code、Antigravity、Grok Build 和 GitHub Copilot CLI 增加原生插件安装，共用 `.claude-plugin/marketplace.json` 和 `plugin/plugin.json`。继续提供 Codex 市场和 `cc-switch` 安装选项。
- 推荐使用 `skills` CLI 安装和更新独立 Skill。（[#1](https://github.com/muzijin701/wx-video-account-notes/pull/1)，@muzijin701）
- 将 `plugin/` 用作 Codex 插件包，客户端测试和验收材料保留在仓库开发目录内。
- Codex 和 Claude Code 要求显式选择 Skill。
- 分目录归档可用的视频、图片、封面与背景音乐，并生成离线页面和部分失败状态。补充已安装 Skill 的更新方法。

### 解析器与运行时

- 更换默认解析器。旧版 Skill 安装应更新，以使用当前地址和访问凭据。
- 新增由运维人员主动发起的元宝 Cookie 维护流程，使用 Playwright 和临时无头 Chromium 进行微信扫码登录。Cookie 有效时直接复用，缺失或明确过期时才启动扫码。保留无回显的手动 Cookie 更新命令、完整解析验证及失败时保留旧文件的原子替换。
- 移除 QQ 密码登录、QQ 邮箱通知及定时 Cookie 维护。安装仅准备锁定的浏览器运行时。升级清除旧维护单元及生效的 QQ 和调度配置，保留访问密钥、Cookie 和其他私有状态。
- 新增终端二维码、协议及注册确认、扫码时限、原生刷新和退出清理。遇到额外验证、取消、超时或校验失败时，命令停止。独立的微信登录与解析检查器仅验证 Cookie。
- 2026-10-21 在隔离的阿里云运行时上验证真实微信登录、完整 Go 解析、私有 Cookie 写入和免浏览器复用。普通 SSH 字符码扫码、登录过期后的实时刷新、新账号注册及生产 systemd 生命周期仍需单独手动检查。见[验收记录](docs/research/yuanbao-manual-qr-login.md#微信手动维护改造与真实验收2026-10-21)。
- 保留 [QQ 密码和邮件调查](docs/research/yuanbao-qq-login.md)及[纯 HTTP 扫码对比](docs/research/yuanbao-http-qr-login.md)。云端密码与邮件登录未通过验收。纯 HTTP 微信和 QQ 扫码到达 OAuth 回调后需要额外的元宝验证。这些实验入口已退出当前登录流程。
- 将双语 README、部署命令、ADR 历史、上游调查和验收文档同步到已验证的微信扫码与手动 Cookie 流程，以及 `main` 安装路径。
- 优先使用兼容的系统 uv，必要时使用已固定版本并校验和的项目私有 uv。
- 增加可手动触发且无需账号凭据的 GitHub Actions Linux Chromium 冒烟任务。
- 精简文档，用 systemd 单元、安装支持和启停及恢复说明替代手动启动服务器，并保留既有凭据和 Cookie。
- 更新 README、Skill、插件描述和示例，说明流程先下载微信视频号视频和图片，再生成笔记。
- 将 Linux x64 解析器二进制文件纳入仓库，并说明直接从本仓部署服务端的步骤。
- 在双语 README 中说明维护者托管的默认解析器和用户自托管选项，增加配套的客户端地址与密钥覆盖项及自托管说明。本次仅增加文档和客户端配置。
- 增加可自托管的单路由 HTTP 解析器、客户端响应适配、带共享密钥和限流的网关，以及可选的无回显 Cookie 校验脚本。可直接编辑 Cookie 文件，解析器无需重启。在 Windows x64 完成真实公共 HTTP 链接到笔记的全流程验收。（[#5](https://github.com/muzijin701/wx-video-account-notes/pull/5)，@muzijin701）
- 旧版 FFmpeg 每日构建被清理后，改为固定仍可获取的月度构建。（[#5](https://github.com/muzijin701/wx-video-account-notes/pull/5)，@muzijin701）
- 将解析器程序和私有配置集中到 `/root/projects/wx-video-account-notes/`。（[#5](https://github.com/muzijin701/wx-video-account-notes/pull/5)，@muzijin701）
- 服务日志由系统日志管理。
- 新增 Windows x64、Intel macOS x64 和 Linux x64 支持，包括统一的 Python 运行时、隔离资产、SHA256 校验和三平台 CI。
- 将 README 拆分为简洁的中英文入口。
- 各文档采用一种主语言，并纠正全局 `skills` CLI 命令。

## v0.2.3 (2026-06-13)

### 运行时

- OCR 跳过临时文件读写，缓存 JPEG 解码，将候选裁剪区域从五个减为三个。ANA06rMHMf 基准用时从 204 秒降至 142 秒。
- 将 OCR 预处理放大倍率从 2 倍降为 1.5 倍，ANA06rMHMf 用时从 142 秒降至 133 秒。
- 将 OCR 裁剪提前结束阈值从五个汉字降为四个，ANA06rMHMf 用时从 132 秒降至 111 秒，case2 从 17.4 秒降至 16.3 秒，CPU 使用量基本相当。
- ASR 采用自适应并发，设置 `cpu_threads=cpu_count//2`，低核心数机器使用一个工作进程，至少四核时使用两个。
- 移除无效的 `OMP_NUM_THREADS` 和 `OMP_WAIT_POLICY` 设置及始终为空的 `low_signal_exact` 过滤分支。
- 移除未使用的 `resolved["raw"]` 负载引用。
- 改进缺少 FFmpeg 的报错，提示用户运行自举。

### 测试与仓库

- 增加 `visual_frames` 的单元测试。
- 移除重复的 `.runtime/python/` 安装，节省约 75 MB。
- 增加 `.gitignore`，并在 `evals.json` 中加入真实测试链接。

## v0.2.2

- 为无语音视频在 `note_materials.json` 中添加最多五张均匀采样的 `visual_frames`。
- 移除失效的 GPU 参数、空噪声过滤器及未使用的函数参数。
- 移除残留的 `.runtime/models/sensevoice/` 资产。
- 更新 README、仓库目录、测试用例、Skill 指令与笔记模板。

## v0.2.1

- 将 ASR 从 SenseVoice 切换到 faster-whisper tiny，提高不同视频上的可靠性。
- 停止生成 `NEXT_STEP.md`，执行指令集中在 `SKILL.md`。
- 添加 `cpu_threads` 和 `num_workers`，提高 CPU 利用率。
- 按新流程同步所有文档。

## v0.2.0

- 试用 SenseVoice CPU，三个视频仅一个成功，随后停用。
- 保留 faster-whisper，移除 GPU 相关代码和资产，包括 CUDA 检测、DLL 注入与 NVIDIA 运行时。
- 移除 `-IncludeOptionalGpu`、`-PruneOptionalGpu`、`-AsrDevice` 和 `-AsrProvider` 选项。
- 使用跳帧、裁剪提前结束和跳过整帧处理来优化 OCR。
- 为 ASR 添加 CPU 线程数自动检测。
- 自举完成后清理缓存。
- 简化 `bootstrap.py`、`pipeline.py` 和 `invoke_pipeline.ps1`。
- Skill 运行时由约 1.3 GB 缩小至约 700 MB，均未计入 FFmpeg。
- 重写全部测试，共 35 个用例。

## v0.1.1

- 精简 Skill 文档，以 `SKILL.md` 为主要执行指南。
- 减少 README、仓库目录与笔记模板之间的重复内容。
- 缩短生成的后续操作说明。
- 按笔记材料加 Agent 成稿的流程更新测试用例。
- 记录运行时精简、可选 GPU 资产及可重建缓存。

## v0.1.0

- 增加优先支持 Windows 的可移植 Skill 骨架。
- 使用 uv 和 venv 创建项目本地 `.runtime` 环境。
- 实现微信视频号链接解析、下载、OCR、ASR 和 Markdown 笔记处理。
