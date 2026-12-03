# Agent instructions

User documentation: [README.md](README.md).

## Read when needed

- Before code exploration: `GLOSSARY.md`, relevant `docs/adr/` decisions, and `docs/agents/domain.md`.
- Before tracker operations: `docs/agents/issue-tracker.md` (GitHub Issues via `gh`).
- Before triage: `docs/agents/triage-labels.md` (canonical label mapping).
- Before WeChat Channels resolution changes: `docs/research/wx-channels-architecture.md` and `docs/research/wx-channels-upstream.md`.

## 插件分发

- 保持独立 Skill 可用；插件包只含宿主需要的文件，测试和开发文档留在包外。
- README 先写独立 Skills CLI，再给出本插件的各宿主原生安装命令；与公共市场 README 的命令保持一致。
- 仅插件包变化时才升版本；先验证源码仓库，再更新市场。详见[分发 ADR](docs/adr/0008-centralize-plugin-distribution.md)。

## Change policy

- Preserve unrelated changes; reuse existing code and conventions.
- Keep code, tests, and docs aligned; verify according to risk.
- Protect credentials, personal data, and sensitive logs.
- Require explicit authorization to push, message others, change permissions, delete important data, or affect production.
