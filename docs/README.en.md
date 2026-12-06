# Repository map

[简体中文](README.md)

To install or use the Skill, start with the [README](../README.en.md). This page helps contributors find source files and maintenance documentation.

| Location | Contents |
| --- | --- |
| `plugin/skills/wx-video-account-notes/SKILL.md` | Agent execution workflow and note-writing rules. |
| `plugin/skills/wx-video-account-notes/scripts/` | Windows PowerShell and macOS/Linux shell entry points for bootstrap, Yuanbao login, running the pipeline, and verification. |
| `plugin/skills/wx-video-account-notes/runtime/` | Core Python pipeline: Yuanbao login, local share-link resolution, media download, OCR, ASR, and note material generation. |
| `plugin/skills/wx-video-account-notes/resources/` | Markdown note template. |
| `plugin/skills/wx-video-account-notes/examples/` | Common request examples. |
| `tests/` | [Plugin, Skill, and runtime tests](../tests/README.en.md), plus evaluation cases. |
| `docs/` | [Research](research/), [architecture decisions](adr/), [evaluations](evaluations/), [manual acceptance](test-cases.en.md), and the [project poster](images/poster.png). |
| [GLOSSARY.en.md](../GLOSSARY.en.md) | Project domain terminology. |
| `AGENTS.md`, `docs/agents/` | Project rules for contributors and coding agents. |
| [Public plugin marketplace](https://github.com/muzijin701/agent-plugin-marketplace) | Marketplace entry point for the plugin. See [ADR 0008](adr/0008-centralize-plugin-distribution.en.md) for the migration record. |
| `plugin/assets/` | Personal primary logo bundled with the plugin. |
| `plugin/plugin.json`, `plugin/.claude-plugin/plugin.json` | Agent Plugins 1.0 manifest shared by Codex, Antigravity, Grok Build, and Copilot CLI; Claude Code uses `.claude-plugin/plugin.json`. |

The Skill's `.runtime/<os>-<arch>/` directory holds the automatically generated private runtime; see [ADR 0001](adr/0001-cross-platform-runtime.en.md).

## Local development

Run the test suite from the repository root:

```sh
uv run --locked --isolated --directory plugin/skills/wx-video-account-notes python -X utf8 -B -m unittest discover -s ../../../tests -t ../../..
```

To require the Chromium tests to run, set `WX_REQUIRE_BROWSER_TESTS=1` and `PLAYWRIGHT_BROWSERS_PATH` (pointing to `.runtime/client/browsers` under the repository root), install Chromium with the same environment, and then run the tests:

```sh
uv run --locked --isolated --directory plugin/skills/wx-video-account-notes python -m playwright install --no-shell chromium
```

On Linux, add `--with-deps` to the browser installation command if system libraries are missing. For real WeChat QR login and WeChat Channels processing, follow the [manual acceptance](test-cases.en.md) checklist.
