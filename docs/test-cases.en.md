# Manual smoke test checklist

[简体中文](test-cases.md)

These checks use real accounts, downloads and models. Offline tests are documented in [tests/README.en.md](../tests/README.en.md). Use a separate Skill installation and a test account; do not publish login state, QR codes or token-bearing responses.

## Prerequisites

- Windows x64, Intel macOS 14 or later, or Linux x64; network access to Yuanbao, WeChat Channels, GitHub Releases and Hugging Face.
- Use a fresh Skill installation for first-run checks. Preserve existing runtimes and login state.

## Cases

1. Run bootstrap and verification with a compatible uv already on PATH and with the Skill's private uv. Check the virtual environment's base interpreter and run bootstrap again to verify reuse. With a legacy private environment and an available shared interpreter, check that bootstrap updates the virtual environment to use the shared interpreter.
2. Process a valid share link without a login state. Confirm Chromium is obtained on demand, the QR is visible, and scanning with WeChat leads to a successful login and resolution.
3. Process another valid link with the saved state. Confirm it is reused without starting Chromium or showing a QR.
4. In an isolated installation, test expired login, QR refresh, timeout, cancellation and additional verification. Confirm failure preserves the previous state and the agent displays a refreshed QR when needed.
5. Check that network or upstream errors do not erase the saved state or trigger an unnecessary login. Confirm credentials are absent from output, logs, `raw.json` and note materials.
6. Process video and image posts and check the media, OCR/ASR status, offline archive and final Markdown. Repeat with a custom output directory and a download failure.
7. Repeat the login and processing flow on each supported platform and agent host; verify the background login survives between tool calls and the displayed QR is scannable. On Linux without browser libraries, verify that the error explains the required system dependencies.
8. Check PNG in desktop chat and characters in a terminal. For a host with an unknown interface, verify that the local QR window follows a refresh and closes after login. Verify PNG fallback where the remote host cannot open a local window. In every case the agent runs the login commands.
9. On a clean Windows desktop with default firewall settings, verify the first login produces neither a blank Python window nor a firewall permission prompt. Confirm that the login survives between tool calls and the agent resumes the original link after scanning.

## Cross-platform acceptance (2026-11-30 – 2026-12-01)

Windows x64, macOS Intel x64, and Linux x64 have all passed real manual acceptance. On Windows x64, a fresh isolated Skill copy completed bootstrap and downloaded its private Chromium on first login; Codex displayed the real WeChat QR, a phone scan produced `LOGIN_OK` in a separate wait command, and a subsequent real video share-link run reused the saved login without a running private Chromium, downloaded the video, and produced an offline archive and note materials reporting successful download, OCR and ASR. macOS Intel x64 and Linux x64 subsequently completed real manual acceptance as well. The generated final Markdown note quality, additional Agent hosts not explicitly listed here, and live login expiry / QR refresh remain unrecorded as separate cases. No login state or response contents were recorded here.

Codex's PowerShell tool reported a generic exit code 1 for a process that exited 20; the Skill therefore follows the printed login markers.

## Historical records

The following records describe the retired remote-resolver design and are not instructions for the current version.

## Record

Record the date, platform, architecture, Python version, bootstrap result, HTTP/business status, pipeline result, artifact existence and a short error category. Do not commit downloaded runtime assets, user media, Yuanbao Cookies, full media URLs or sensitive logs. The shared access key in the public Skill is intentionally distributed and must not be treated as secret.

2026-10-21 local delivery checks after scope confirmation: the locked Windows client suite passed 76 tests with one platform-specific skip; Windows server tests passed 23 with the Linux installer skipped. Local WSL Ubuntu passed all 23 server tests, including the isolated installer migration fixture. The existing locked browser runtime passed `BROWSER_SMOKE_OK` and an ephemeral-context isolation check with synthetic Cookie only; installer shell syntax and changed-document local links/anchors also passed. No new real login, scan, parsing with real Cookie, production operation, dependency installation or push was performed. The isolated real-scan record below is earlier evidence; ordinary SSH character-QR scanning, live expiry refresh, registration and production lifecycle remain unverified.

2026-10-21 manual WeChat maintenance: the isolated Aliyun Linux x64 runtime passed all 23 current server tests, shell syntax validation and `BROWSER_SMOKE_OK`. A real SSH PTY run displayed agreement links and the terminal QR; the maintainer explicitly agreed and scanned the auxiliary image. Full Go parsing and private atomic Cookie publication returned `COOKIE_UPDATED`, then a second run with browser acquisition prohibited returned `COOKIE_REUSED`. Temporary Cookie and runtime were removed. A subsequent anonymous live-page check passed the current WeChat entry and protocol-link checks without login. Ordinary SSH character-QR phone scanning, live expiry refresh, new-account registration and production systemd lifecycle remain unverified. Historical password/mail records below describe removed functionality.

2026-09-29 acceptance: Windows x64, Python 3.13.14. The maintainer's machine received HTTP 200 / `OK` from the public resolver and completed the video pipeline: media, `note_materials.json`, OCR, ASR, and final Markdown present. Runtime verification passed with previously installed local FFmpeg and a model whose SHA-256 matched the manifest. A clean download of the newly pinned FFmpeg archive was not completed on this network. ASR produced low-quality text for this sample; the final note marks it as unreliable.

2026-10-20 QQ login experiment: Windows x64, headed Chromium/Playwright, existing Linux resolver via WSL. Password login and session reuse after browser restart both passed real parsing (`PARSE_OK`, exit 0); Yuanbao's parse API returned HTTP 200 / code 0. This covers resolver feasibility only, not another full Skill acceptance run. Details and unverified cases are in the [experiment record](research/yuanbao-qq-login.en.md).

2026-10-20 integrated headless checks: Windows x64 and WSL Ubuntu 26.04 x64, private Python 3.13.14, locked Playwright 1.64.0/Chromium. Fresh QQ password login and real Go parsing passed on both platforms; Windows profile reuse passed without another password attempt. One authorized self-addressed QQ Mail test was confirmed in Sent and received by the user. Offline regressions cover pause/resume, failure preservation, notification deduplication, and send confirmation fallback. Linux credential-free browser smoke passed locally and subsequently in GitHub Actions (see the later records below). No production deployment, remote systemd lifecycle, or new media/OCR/ASR acceptance was performed.

2026-10-20 Alibaba Cloud follow-up: after the user requested stopping local WSL tests, isolated SSH checks on Ubuntu 24.04 x64 passed 20 server regressions, two applicable uv checks, Chromium smoke, and remote parsing using an existing Cookie through stdin. Fresh Yuanbao and QQ Mail web login did not complete; a bounded Yuanbao diagnostic ended with `QQ_LOGIN_FAILED_OR_VERIFICATION_REQUIRED` without a confirmed visible challenge or password-error message. No further password retries or mail sends were performed, and temporary remote login state was removed. Cloud automatic-login acceptance is not passed; production configuration and services were not changed.

2026-10-20 manual reproduction preparation: three-platform unit tests and credential-free Chromium smoke passed in [Actions](https://github.com/muzijin701/wx-video-account-notes/actions/runs/39425331428). The user's isolated server checkout at `b0e8eac` passed 20 server tests and `BROWSER_SMOKE_OK`; these commands did not attempt either QQ login. Added `server/check_login.py` for the next manual real-login checks, with offline regressions for profile cleanup, no mail sending, Cookie checking without publication, and sanitized failures. No additional real login or mail delivery was performed while adding this entry point.

2026-10-20 user manual reproduction: the independent checker introduced at `effab68` passed [three-platform unit tests, 23 Linux server tests and Chromium smoke in Actions](https://github.com/muzijin701/wx-video-account-notes/actions/runs/39428490824). On the user's server, Yuanbao printed `YUANBAO_CHECK_STARTED`, `YUANBAO_PASSWORD_ATTEMPT`, then `QQ_LOGIN_FAILED_OR_VERIFICATION_REQUIRED`; QQ Mail printed `MAIL_CHECK_STARTED`, then `MAIL_LOGIN_FAILED`. Both real-login checks failed, without deployment or mail sending. The password-attempt marker runs before filling credentials, and neither final error identifies a confirmed root cause. Detailed sanitized stage/page diagnostics are not implemented yet; the next thread should investigate the [handoff](research/yuanbao-qq-login.en.md#user-manual-reproduction-and-investigation-handoff-2026-10-20) before another bounded login attempt. Do not use WSL, repeatedly submit passwords, deploy services, or send another test email as part of this handoff.
