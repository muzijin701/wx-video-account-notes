# Changelog

[简体中文](CHANGELOG.md)

## v0.3.1 (2026-12-06)

- Fix the development link in the test guide, rename the README screenshots, and complete the bilingual core and historical documentation.
- Standardize the plugin author fields and add a default prompt for explicit Skill invocation.
- Standardize repository line endings, rename the CI workflow, add read-only permissions and concurrency controls, and generate bilingual release notes from the changelogs.

## v0.3.0 (2026-12-01)

- Resolve share links locally using the user's Yuanbao login instead of a remote resolver. Start a private headless Chromium on demand for WeChat QR login and reuse saved login state for later requests.
- Remove the server distribution and document the new login and cross-platform acceptance checks. The previous implementation remains on the `muzijin701/remote-resolver-legacy` branch.
- Report OCR status accurately when a video post includes attached images (`picInfo`), recording attached-image OCR errors under `status.ocr` instead of `status.download`.
- Clean up `GLOSSARY.md` and `docs/adr/` by removing retired terms and superseded ADRs (0003–0005, now summarized in ADR 0009).

## v0.2.6 (2026-11-30)

- Retire the repository marketplace after validating the public Agent Plugin Marketplace. Restore copyable installation commands for the supported CLI hosts.
- Update the plugin publisher metadata to muzijin701 and document the new Codex cache path for self-hosted resolver configuration.

## v0.2.5 (2026-11-30)

- Use Python UTF-8 mode for the Windows pipeline launcher and client CI so Chinese paths and diagnostics can be written to redirected output.

## v0.2.4 (2026-11-30)

### Distribution

- Add the public Agent Plugin Marketplace and retain the original market as a compatibility entry during migration.
- Bundle the maintainer's light and dark logo assets, organize client tests under `tests/runtime/`, and archive the final project poster under `docs/images/`.

### Installation and media outputs

- Add native CLI plugin installation for Claude Code, Antigravity, Grok Build and GitHub Copilot CLI alongside Codex, sharing `.claude-plugin/marketplace.json` and `plugin/plugin.json`. Keep the Codex marketplace and `cc-switch` installation options.
- Recommend the `skills` CLI for installing and updating the standalone Skill. ([#1](https://github.com/muzijin701/wx-video-account-notes/pull/1), @muzijin701)
- Use `plugin/` for the Codex package and keep client tests and acceptance materials in the repository's development tree.
- Require explicit Skill selection in Codex and Claude Code.
- Archive available videos, images, covers, and background music in separate directories with an offline page and partial-failure status. Document how to update the installed Skill.

### Resolver and runtime

- Changed the default resolver; older Skill installations should be updated to use the current address and access credential.
- Added operator-initiated Yuanbao Cookie maintenance through Playwright and temporary headless Chromium with WeChat QR login. Reuse valid Cookie without a browser; start scanning only for missing or explicitly expired login. Retain the no-echo manual Cookie update command, full parsing validation, and atomic replacement that preserves the old file on failure.
- Removed QQ password login, QQ Mail notifications, and scheduled Cookie maintenance. Installation prepares the locked browser runtime without logging in or starting services; upgrades remove legacy maintenance units and active QQ/schedule configuration while preserving the access key, Cookie, and unrelated private state.
- Added terminal QR rendering, explicit agreement/registration confirmation, a bounded scan deadline, native refresh, and cleanup on exit. Extra verification, cancellation, timeout, or failed validation stops the command. A standalone WeChat login/parse checker does not publish Cookie.
- Verified real WeChat login, full Go parsing, private Cookie publication, and browser-free reuse on an isolated Alibaba Cloud runtime on 2026-10-21. Ordinary SSH character-QR scanning, live expiry refresh, new-account registration, and production systemd lifecycle remain separate manual checks. See the [record](docs/research/yuanbao-manual-qr-login.en.md#wechat-manual-maintenance-rework-and-live-acceptance-2026-10-21).
- Retained [historical QQ password/mail findings](docs/research/yuanbao-qq-login.en.md) and the [pure HTTP QR comparison](docs/research/yuanbao-http-qr-login.en.md). Password/mail cloud login was not accepted; pure HTTP WeChat and QQ reached OAuth callbacks but required additional Yuanbao verification. These experiments are not current login entry points.
- Aligned both READMEs, deployment commands, ADR history, upstream research, and acceptance documentation with the confirmed WeChat/manual Cookie workflow and `main` installation path.
- Prefer compatible system uv and fall back to the existing pinned, checksum-verified project-private uv.
- Added a manually dispatchable GitHub Actions Linux Chromium smoke job without account credentials.
- Slimmed project documentation and replaced manual server startup with systemd units, installation support, and start/stop/recovery instructions; existing credentials and Cookie are preserved.
- Updated the README, Skill, plugin descriptions, and examples to state that the workflow downloads WeChat Channels videos and images before producing notes.
- Include the Linux x64 resolver binary in the repository and document direct server-side deployment from this repository.
- Made the maintainer-hosted default and optional user-hosted resolver visible in both READMEs; added paired client endpoint/key overrides and self-hosting instructions without changing the live server.
- Added the self-hosted single-route HTTP resolver, client response adaptation, shared-key/rate-limit gateway, and optional no-echo Cookie validation script. The Cookie file can also be edited directly without restarting the resolver. Completed a real public-HTTP link-to-note acceptance run on Windows x64. ([#5](https://github.com/muzijin701/wx-video-account-notes/pull/5), @muzijin701)
- Pinned FFmpeg to a retained monthly build after the previous daily release was pruned. ([#5](https://github.com/muzijin701/wx-video-account-notes/pull/5), @muzijin701)
- Consolidated resolver programs and private configuration under `/root/projects/wx-video-account-notes/`. ([#5](https://github.com/muzijin701/wx-video-account-notes/pull/5), @muzijin701)
- Service logs are managed by the system journal.
- Added Windows x64, Intel macOS x64, and Linux x64 support with a canonical Python runtime, isolated assets, SHA256 checks, and three-platform CI.
- Split the README into concise Chinese and English entry points.
- Updated documentation to use one primary language per file and corrected the global `skills` CLI command.

## v0.2.3 (2026-06-13)

### Runtime

- Improved OCR performance by bypassing temporary disk I/O, caching JPEG decoding, reducing crop candidates from five to three, and reducing the ANA06rMHMf benchmark from 204s to 142s.
- Reduced OCR preprocessing upscale from 2x to 1.5x, reducing ANA06rMHMf from 142s to 133s.
- Relaxed OCR crop early exit from five to four Chinese characters, reducing ANA06rMHMf from 132s to 111s and case2 from 17.4s to 16.3s without materially changing CPU usage.
- Made ASR concurrency adaptive: `cpu_threads=cpu_count//2`, with one worker on low-core machines and two workers on machines with at least four cores.
- Removed ineffective `OMP_NUM_THREADS`/`OMP_WAIT_POLICY` code and the permanently empty `low_signal_exact` filter branch.
- Removed the unused `resolved["raw"]` payload reference.
- Improved the missing-FFmpeg error to point users to bootstrap.

### Tests and repository

- Added unit coverage for `visual_frames`.
- Removed the duplicate `.runtime/python/` installation (about 75 MB).
- Added `.gitignore` and real test links in `evals.json`.

## v0.2.2

- Added up to five evenly sampled `visual_frames` to `note_materials.json` for videos without speech.
- Removed dead GPU parameters, the empty noise filter, and unused function parameters.
- Removed leftover `.runtime/models/sensevoice/` assets.
- Updated README, repository map, test cases, skill instructions, and note template.

## v0.2.1

- Switched ASR from SenseVoice to faster-whisper tiny for more reliable cross-video behavior.
- Removed `NEXT_STEP.md` generation because the instructions duplicated `SKILL.md`.
- Added `cpu_threads` and `num_workers` to improve CPU utilization.
- Synchronized all documentation with the new workflow.

## v0.2.0

- Tried and dropped SenseVoice CPU because only one of three videos succeeded.
- Kept faster-whisper and removed all GPU-related code, including CUDA detection, DLL injection, and NVIDIA runtime assets.
- Removed `-IncludeOptionalGpu`, `-PruneOptionalGpu`, `-AsrDevice`, and `-AsrProvider` options.
- Optimized OCR with frame skipping, crop early exit, and full-frame bypass.
- Added automatic CPU thread detection for ASR.
- Made bootstrap remove its cache after completion.
- Simplified `bootstrap.py`, `pipeline.py`, and `invoke_pipeline.ps1`.
- Reduced skill runtime size from about 1.3 GB to about 700 MB, excluding FFmpeg.
- Rewrote all tests (35 cases).

## v0.1.1

- Shortened the skill documentation and made `SKILL.md` the primary execution guide.
- Reduced overlap among README, repository map, and note template.
- Shortened generated next-step instructions.
- Updated test cases for the materials-plus-agent-note workflow.
- Documented runtime slimming, optional GPU assets, and rebuildable caches.

## v0.1.0

- Added a portable, Windows-first skill scaffold.
- Added a project-local `.runtime` environment using uv and venv.
- Added WeChat Channels link resolution, download, OCR, ASR, and Markdown note processing.
