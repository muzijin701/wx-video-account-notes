# ADR 0001：跨平台运行时

[English](0001-cross-platform-runtime.en.md)

状态：已采纳

[ADR 0010](0010-share-python-across-skill-installations.md) 修订了 Skill 的解释器获取方式及受支持的 Python 版本。

## 决策

Python 是运行时业务逻辑的唯一规范入口。项目支持 Windows、macOS 和 Linux x64，运行时资产按平台隔离在 `.runtime/<os>-<arch>/` 下。

各平台启动脚本保持精简：负责在未安装 Python 或 uv 时完成首次运行自举、识别平台、获取 uv，并将命令转发给 Python。Windows 保留 PowerShell 兼容层；macOS 和 Linux 使用 POSIX `sh` 启动脚本。

首次运行会下载并校验私有 Python、FFmpeg 和模型。项目不复用系统 Python 或 FFmpeg。

### 2026-10-20 修订

对于三个受支持平台上的客户端以及自部署 Linux 服务，优先使用 PATH 上可用且兼容的 uv。若 uv 缺失、不兼容或损坏，则回退到既有的项目私有 uv 获取方案，保留其固定版本、分平台运行时目录布局和 SHA256 校验。下载前优先复用已有的有效私有副本。不改动系统安装和无关运行时资产。本修订取代上述强制使用私有 uv 的决定，同时保留既有回退路径，避免引入独立的用户级安装方案。Python、FFmpeg 和模型的隔离策略保持不变。

## 曾考虑的方案

- **在所有平台直接运行 Python**：否决，因为首次运行时机器上可能没有 Python 解释器。
- **保留 PowerShell 作为完整编排层**：否决，因为会限制 macOS/Linux 支持并导致平台逻辑重复。
- **精简平台启动脚本加规范 Python 入口**：采纳，在免预装运行时体验与跨平台支持之间取得平衡。

## 影响

- `.ps1` 文件不再包含业务逻辑，仅作为 Windows 兼容入口。
- 项目必须维护各平台的 uv 和运行时资产清单、SHA256 校验以及三平台 CI。
- 旧的单目录 Windows `.runtime/` 布局不做迁移；新自举流程会重新创建分平台目录布局。
- 支持范围为 Windows/macOS/Linux x64、[ADR 0010](0010-share-python-across-skill-installations.md) 规定的 CPython 3.13，以及纯 CPU 推理。CI 夹具使用 Python 3.13.14。
