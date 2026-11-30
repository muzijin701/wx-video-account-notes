# wx-video-account-notes

Turn a WeChat Channels share link into downloaded videos or images, offline archives, OCR/ASR note materials, and a structured Markdown note written by your AI agent.

[简体中文](README.md) · [![Tests](https://github.com/muzijin701/wx-video-account-notes/actions/workflows/tests.yml/badge.svg)](https://github.com/muzijin701/wx-video-account-notes/actions/workflows/tests.yml)

## See it in action

![Sending a WeChat Channels share link in Codex and generating a Markdown note](docs/images/使用过程.png)

![Locally saved video, Markdown notes, reference frames, and OCR/ASR note materials](docs/images/产物.png)

In this example, OCR succeeded while ASR found no speech; the final note flags any missing or uncertain parts.

## Get started

- **Supported platforms**: Windows x64, Intel macOS x64 (macOS 14 or later), and Linux x64.
- **Local resolution with WeChat QR login**: When prompted, scan the QR code shown by the agent and confirm on your phone. The agent retries recoverable failures up to three times and reuses saved login state. Link resolution and media processing run locally.
- **First run and on-demand browser**: The launcher prefers a compatible uv already on your machine. That uv reuses an installed CPython 3.13 or obtains a shared copy. The fallback uses a private uv and Python. Each Skill installation has its own dependencies, FFmpeg, and recognition models. The first QR login downloads Chromium on demand.

### 1. Install and update

Pick one installation method per host (`skills` CLI is recommended for most users).

#### Option 1: Using the `skills` CLI (recommended)

Run the command below and select your host (Codex, Claude Code, Antigravity, Grok Build, or GitHub Copilot CLI):

```sh
npm install -g skills
skills add https://github.com/muzijin701/wx-video-account-notes.git -g
```

Update later:

```sh
skills update wx-video-account-notes -g
```

If you use `cc-switch`, add `https://github.com/muzijin701/wx-video-account-notes.git` directly.

#### Option 2: Native plugin CLI commands

Use the commands below to add the [public marketplace](https://github.com/muzijin701/agent-plugin-marketplace) and install the plugin. Codex desktop can also add the marketplace in the Plugins Directory.

| Client | Add the marketplace | Install the plugin |
| --- | --- | --- |
| Codex CLI | `codex plugin marketplace add muzijin701/agent-plugin-marketplace` | `codex plugin add wx-video-account-notes@agent-plugin-marketplace` |
| Claude Code | `claude plugin marketplace add muzijin701/agent-plugin-marketplace` | `claude plugin install wx-video-account-notes@agent-plugin-marketplace` |
| Grok Build | `grok plugin marketplace add muzijin701/agent-plugin-marketplace` | `grok plugin install wx-video-account-notes` |
| GitHub Copilot CLI | `copilot plugin marketplace add muzijin701/agent-plugin-marketplace` | `copilot plugin install wx-video-account-notes@agent-plugin-marketplace` |

When migrating, verify the Skill in the new installation before disabling the copy from `wx-video-account-notes-dev`. Open a new session after installing or updating.

Antigravity can install directly from GitHub.

```sh
agy plugin install https://github.com/muzijin701/wx-video-account-notes
```

### 2. Send a share link to generate notes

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

## Output files

Each run creates a new subfolder under the output directory so existing notes are never overwritten:

```text
<output-dir>/<slug>[_N]/
  <slug>.mp4 / .mov        # downloaded video (when available)
  images/                  # original images for image posts (when available)
  cover.*                  # cover image (when available)
  background_music.*       # background music (when available)
  index.html               # offline archive viewer and error details
  note_materials.json      # structured materials for the agent
  raw.json                 # raw resolution data
  ocr.txt / asr.txt        # extracted on-screen text and speech transcript
  ocr_frames/ frames/ audio/
  <slug>.md                # final Markdown note
```

If an individual media file fails to download, everything else and the offline archive are still preserved and the failure is recorded.

## Notes and limitations

- **Local processing and network access.** The Skill resolves share links and downloads media from your computer. Resolution connects to Yuanbao and WeChat Channels over the internet and requires no self-hosted resolver. OCR, speech transcription (CPU `faster-whisper tiny`), and note writing run locally without a GPU.
- **Portable runtime state**: The Yuanbao login state and on-demand Chromium live inside the Skill's `.runtime/<os>-<arch>/` (`login/` and `browsers/`). Updating or uninstalling the plugin removes them, after which a new WeChat scan is required.
- **Unsupported setups**: ARM64 (such as Apple Silicon Macs), GPU acceleration, and offline first-time setup are not supported. On Linux, if Chromium system libraries are missing, the command reports what is missing instead of running `sudo` automatically.

## Development

Run the unit test suite from the repository root:

```sh
uv run --locked --isolated --directory plugin/skills/wx-video-account-notes python -X utf8 -B -m unittest discover -s ../../../tests -t ../../..
```

To require the real Chromium login tests, set the browser directory from the repository root. On Windows PowerShell, run the following commands.

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path (Get-Location).Path '.runtime/client/browsers'
$env:WX_REQUIRE_BROWSER_TESTS = '1'
```

On macOS and Linux, run the following commands.

```sh
export PLAYWRIGHT_BROWSERS_PATH="$PWD/.runtime/client/browsers"
export WX_REQUIRE_BROWSER_TESTS=1
```

Install Chromium in the same terminal (add `--with-deps` on Linux), then rerun the test command above.

```sh
uv run --locked --isolated --directory plugin/skills/wx-video-account-notes python -m playwright install --no-shell chromium
```

More documentation:

- [Manual smoke test checklist](docs/test-cases.md) · [Skill execution guide (Chinese)](plugin/skills/wx-video-account-notes/SKILL.md)
- [Repository map (Chinese)](docs/README.md) · [Test layout (Chinese)](tests/README.md) · [Domain glossary (Chinese)](GLOSSARY.md) · [Architecture decisions](docs/adr/) · [Resolution architecture (Chinese)](docs/research/wx-channels-architecture.md) · [Changelog](CHANGELOG.md)

Read [AGENTS.md](AGENTS.md) before contributing, and use GitHub Issues for bug reports or requests. Licensed under [MIT](LICENSE).
