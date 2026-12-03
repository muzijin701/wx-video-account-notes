# wx-video-account-notes

Turn a WeChat Channels share link into downloaded videos or images, offline archives, OCR/ASR note materials, and a structured Markdown note written by your AI agent.

[简体中文](README.md) · [![Tests](https://github.com/muzijin701/wx-video-account-notes/actions/workflows/tests.yml/badge.svg)](https://github.com/muzijin701/wx-video-account-notes/actions/workflows/tests.yml)

**Supported platforms:** Windows x64, Intel macOS x64 (macOS 14 or later), and Linux x64.

## Install and update

Pick one installation method per host.

### Option 1: Standalone Skill via `skills` CLI (recommended)

With Node.js and npm available, run the following and select your Agent:

```sh
npm install -g skills
skills add https://github.com/muzijin701/wx-video-account-notes.git -g
```

To update, run `skills update wx-video-account-notes -g`. If you use cc-switch, add the same URL on its Skills page.

### Option 2: Install as a native plugin

First add the [public marketplace](https://github.com/muzijin701/agent-plugin-marketplace), then install the plugin using your host's commands:

| Client | Add the marketplace | Install a plugin |
| --- | --- | --- |
| Codex CLI | `codex plugin marketplace add muzijin701/agent-plugin-marketplace` | `codex plugin add wx-video-account-notes@agent-plugin-marketplace` |
| Claude Code | `claude plugin marketplace add muzijin701/agent-plugin-marketplace` | `claude plugin install wx-video-account-notes@agent-plugin-marketplace` |
| GitHub Copilot CLI | `copilot plugin marketplace add muzijin701/agent-plugin-marketplace` | `copilot plugin install wx-video-account-notes@agent-plugin-marketplace` |
| Grok Build | `grok plugin marketplace add muzijin701/agent-plugin-marketplace` | `grok plugin install wx-video-account-notes` |

In Codex desktop, you can also add the marketplace from the Plugins Directory. In Antigravity, install directly with `agy plugin install https://github.com/muzijin701/wx-video-account-notes`.

After installing or updating, open a new session. When migrating from the old market `wx-video-account-notes-dev`, verify the new installation before disabling the old one.

## How to use

To prevent accidental triggers during normal chat, this Skill is **explicit-invocation only**. Select it explicitly before sending your link:

- **Codex**: Type `$` and select `wx-video-account-notes`
- **Claude Code**: Use `/wx-video-account-notes` (standalone Skill) or `/wx-video-account-notes:wx-video-account-notes` (plugin)
- **Antigravity / Grok Build / Copilot CLI**: Invoke `/wx-video-account-notes` or choose it from the slash menu

Then send your WeChat Channels share link:

```text
Use $wx-video-account-notes to download the content from this WeChat Channels share link and write a note:
https://weixin.qq.com/sph/your_share_id_here
```

To save into a specific folder, just mention it in your message (for example, “Save this note under `D:\notes\wx`”).

Each run saves a Markdown note, any downloaded video or images, and an offline viewer (`index.html`) in a new subfolder. Existing notes stay untouched. Failed downloads or uncertain OCR/ASR are flagged without discarding successful results.

### See it in action

![Sending a WeChat Channels share link in Codex and generating a Markdown note](docs/images/使用过程.png)

![Locally saved video, Markdown notes, reference frames, and OCR/ASR note materials](docs/images/产物.png)

In this example, OCR succeeded while ASR found no speech; the final note flags any missing or uncertain parts.

## What to know

- When prompted, scan the WeChat QR code and confirm on your phone. Updating or uninstalling can remove the saved sign-in and browser from the Skill's private runtime. If prompted again, rescan.
- The first run needs internet to set up dependencies on demand. Link resolution connects to Yuanbao and WeChat Channels; OCR and speech recognition run locally on CPU. No separate resolver is required.
- ARM64, GPU acceleration, and offline first-time setup are not supported. On Linux, install any missing Chromium system libraries when prompted.

[Development and tests](docs/README.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)
