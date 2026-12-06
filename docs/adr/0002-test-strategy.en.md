# ADR 0002: Test strategy

[简体中文](0002-test-strategy.md)

Status: Accepted

## Decision

Use three test layers:

1. Fast unit tests verify Python business rules and platform path contracts.
2. CI prepares the locked uv/Python 3.13.14 environment and installs Chromium before running the full `unittest` suite. Tests use local fixtures and mocked service responses.
3. Controlled manual smoke tests verify real bootstrap, FFmpeg, model download, and end-to-end processing.

This keeps cross-platform code repeatable without making network access or large model assets an implicit dependency of every commit.

### 2026-10-20 browser validation

The unit suite stays offline. A separate Linux CI smoke job installs locked Playwright and its matching Chromium/system dependencies, then checks new headless launch, JavaScript, and persistent browser state without account credentials or external website navigation. The user requested GitHub Actions coverage for the self-deployment browser runtime; real account authentication remains controlled manual acceptance, with no personal credentials uploaded to CI. Large media/model downloads remain outside CI.

QQ password-login exploration was paused on 2026-10-20, then replaced at the user's request by manual WeChat QR maintenance (formerly ADR 0005) on 2026-10-21. The former resolver server used `server/check_login.py --config ...` to verify a fresh WeChat scan and full parsing in a temporary runtime without publishing a Cookie. [ADR 0009](0009-local-resolution-with-yuanbao-login.en.md) retired that workflow. The [research record](../research/yuanbao-qq-login.en.md#exploration-pause-and-branch-isolation-2026-10-20) preserves the historical evidence. Real account login still requires manual acceptance.

### 2026-11-30 login tests

Once [ADR 0009](0009-local-resolution-with-yuanbao-login.en.md) is implemented, the Yuanbao login flow is tested with a real Chromium against local fixture pages that imitate Yuanbao's login, and resolution with a mocked HTTP transport. CI downloads Chromium for this; no real account is used. A real WeChat scan remains controlled manual acceptance.

Local development and CI install and run the Chromium fixture tests with `PLAYWRIGHT_BROWSERS_PATH` set to the same absolute path to `.runtime/client/browsers` under the repository root. This keeps the test browser inside the repository and lets Playwright find the installed copy when `uv --directory` runs from the Skill directory. The manual runtime smoke workflow points to the platform-specific browser directory inside the Skill and exercises its on-demand Chromium installation.

### Repository and platform checks

The Markdown link test checks tracked Markdown and new Markdown that Git does not ignore. This covers new documentation before staging and excludes ignored temporary drafts. The Windows smoke step succeeds only after confirming that platform detection rejected FreeBSD as unsupported. Other errors from the check fail the step.

## Canonical vocabulary

- **Unit test**: offline test of one module or pure Python behavior; it does not download assets or call real FFmpeg or models.
- **Integration test**: test of multiple runtime modules in the locked environment; it verifies parameters, file layout, and collaboration without external services.
- **Smoke test**: controlled real-run check of bootstrap and end-to-end processing; it is not a default push/PR gate.
- **Platform contract**: the stable agreement covering OS, architecture, runtime directory, executable names, and unsupported-platform failures.

## Rules

- Keep the standard-library `unittest`; do not add a test framework.
- Run client tests from the repository root with `uv run --locked --isolated --directory plugin/skills/wx-video-account-notes python -X utf8 -B -m unittest discover -s ../../../tests -t ../../..`.
- Do not commit real video, audio, model, or FFmpeg binaries. Use synthetic inputs, temporary directories, mocks, and small in-memory images.
- Test bootstrap downloads, SHA256 checks, resume behavior, and extraction with local fixtures or mocks; do not contact GitHub, Hugging Face, or evermeet.
- CI covers Windows x64, Intel macOS x64, and Linux x64. ARM and real model inference are not promised.
- Real bootstrap and end-to-end processing are covered by the separate manual smoke checklist.
- A bootstrap failure must return non-zero, identify the failed asset, clean `.tmp` files, preserve completed assets, and avoid reporting success.

## Consequences

- Tests that assert PowerShell-only paths or the old single-directory `.runtime/` layout are obsolete and must use platform-neutral contracts.
- [Manual smoke checks](../test-cases.en.md) cover real bootstrap and end-to-end processing.
- If system Python lacks project dependencies, a direct `python -m unittest` run is not valid acceptance; use the locked uv environment.
