# Yuanbao manual QR login requirements clarification

[简体中文](yuanbao-manual-qr-login.md)

Date: 2026-10-21. Branch: `codex/explore-qq-yuanbao-login` (merged into `main` and deleted; history is preserved on `muzijin701/remote-resolver-legacy` and in `main` commit history).

Status: this server-side manual QR maintenance design has been superseded by [ADR 0009](../adr/0009-local-resolution-with-yuanbao-login.en.md) (former ADRs 0005 and 0004 are preserved in Git history). The sections below document the Playwright/Chromium WeChat QR rework and the isolated-server live scan, full parsing, and Cookie reuse checks at that time; scheduled password login and mail alerts in the [QQ login experiment](yuanbao-qq-login.en.md) are likewise historical.

## Delivery scope confirmation (2026-10-21)

Via `grill-with-docs`, the user reconfirmed: keep launching temporary headless Chromium through Playwright and display the WeChat QR code in an interactive SSH terminal rather than running a persistent Chromium/CDP daemon; reuse valid Cookies and scan only when missing or explicitly expired, while retaining the manual paste entry point and removing scheduled login, QQ password login, and email alerts. This round audited the implementation, synchronized all affected documentation, ran local regressions, committed to the exploration branch, and merged locally into `main` without pushing, deploying, or repeating a live scan. Existing glossary terms and ADR 0005 already covered these decisions, so no new glossary terms or ADRs were needed.

## Confirmed requirements

- Drop automated login maintenance on the self-hosted resolver: no continuous login-state monitoring and no scheduled maintenance jobs; the operator decides when to run manually.
- Remove all QQ account/password login code (including Yuanbao entry points), QQ Mail login, and email-sending functionality; the new flow requires no QQ account, password, or mail configuration. Historical experiment records remain.
- Reuse an existing valid Yuanbao Cookie directly; when explicitly expired, obtain a new Cookie via Playwright/Chromium WeChat QR login. QQ QR and pure-HTTP probes remain as experiment records only.
- The operator runs the command manually over SSH on the self-hosted Linux server, scans the QR code in the same terminal, and waits for completion.
- During the manual command, launching existing Playwright headless Chromium to fetch the web QR code and wait for the scan callback is allowed; the browser exits when the command finishes.
- Accepting that the WeChat login may map to a different Yuanbao account than the old QQ login is fine as long as WeChat Channels resolution works; no account linking or chat-history migration is performed.
- Each run waits up to 3 minutes for scanning and may refresh expired QR codes within that window; on timeout, cancellation, or another human verification challenge, exit while preserving the old Cookie so the operator can rerun.
- The user dropped SMS phone login in favor of validating WeChat QR and QQ QR; no SMS login experiments will be run.
- Render the WeChat QR code as terminal characters over SSH, with an image file only as an auxiliary option; exit if an unsolvable graphical challenge appears and retain manual Cookie pasting as a recovery path.
- Display the agreement links in the terminal and require typing `yes`, explicitly stating that scanning may register a Yuanbao account; any recognized extra registration button requires a second terminal confirmation. Full new-account registration still requires separate live testing and must never silently check agreement boxes.

## Pre-rework baseline verified (historical)

- `server/maintain_cookie.py` already validated existing Cookies through the resolver first and returned `COOKIE_REUSED` without launching a browser when valid.
- `server/yuanbao_login.py` provided login-state checks; the existing workflow did not treat every resolution failure as login expiry.
- `server/update_cookie.py` already validated candidate Cookies and atomically replaced the file on success while preserving the old file on failure.
- The official server workflow had no QR entry point, QR extraction, or terminal renderer; its only direct server dependency was Playwright. Prior QQ password-login experiments could not prove QR login worked end to end.
- The Go resolver re-reads the Cookie file on every request, so atomic replacement required no resolver restart.
- Scheduled maintenance ran once per systemd timer trigger rather than polling persistently, and the installer also ran it immediately. Implementing the new design required updating both install and upgrade flows rather than merely deleting the timer file from the repo and assuming installed units stopped.

## Public web evidence (2026-10-21 investigation)

Read-only inspection on 2026-10-21 of the [Yuanbao homepage](https://yuanbao.tencent.com/) and the public scripts referenced by its runtime:

- The [login container](https://static.yuanbao.tencent.com/_next/static/chunks/yb_v2_34399.32cee63cd292fde0.js) provides separate WeChat and QQ configurations; the [WeChat component](https://static.yuanbao.tencent.com/_next/static/chunks/yb_v2_89912.4e5bfb3360cf7de7.js) uses `WxLogin`, `snsapi_login`, and `wechat_login`, persisting browser state tied to the callback.
- The [official WeChat SDK](https://res.wx.qq.com/connect/zh_CN/htmledition/js/wxLogin.js) creates an `open.weixin.qq.com/connect/qrconnect` iframe. When displaying the QR code in a terminal, the original browser context must remain alive to await the normal callback rather than closing immediately after extracting the image.
- WeChat QR login is an independent entry point, not an extra check on QQ password login. Public evidence cannot guarantee that WeChat and QQ map to the same Yuanbao account.
- Initial static inspection created no QR session; subsequent isolated experiments confirmed extracting real QR codes and rendering terminal characters for both entry points (see below). Expiry, refresh, and real phone scanning still required independent verification.

This evidence supported starting implementation verification but could not substitute for live scanning and parsing acceptance on the target server, nor guarantee that scanning will never encounter extra verification.

## Historical public evidence for the phone-number path (abandoned)

The user explicitly stated that SMS verification triggers CAPTCHAs, so the phone-number path was dropped for this round. The notes below preserve the prior static findings only and are not an implementation target.

Inspection on the same day of the [current login component](https://static.yuanbao.tencent.com/_next/static/chunks/yb_v2_97592.ae0cf12e1444a08c.js) showed a standalone SMS verification login form with phone number, country code, code input, and login button. However, "Get verification code" first validates the phone number and agreement acceptance and then invokes `TencentCaptcha`, submitting the SMS request only after the callback returns `ticket` and `randstr`. SMS login can therefore also be blocked by graphical CAPTCHAs and cannot be promised to work with text-only terminal input.

The [business code](https://static.yuanbao.tencent.com/_next/static/chunks/yb_v2_34399.32cee63cd292fde0.js) posts the verification ticket to `POST /api/login/getverificationcode`; this is an internal web implementation rather than a stable public API. Phone login has its own success path as well as registration, agreement confirmation, account selection, and security review branches. None of those endpoints were called, no SMS or phone number was submitted, and neither account linking nor target-server parsing was tested.

Page agreement links: [Yuanbao User Service Agreement](https://rule.tencent.com/rule/202403110001), [Privacy Policy](https://privacy.qq.com/document/preview/eb9be56572ab4886b6ca124e72abf413). Account registration or agreement acceptance must not be treated implicitly as routine Cookie maintenance.

## Operational boundaries

Manual Cookie maintenance does not guarantee continuous resolver availability. If a Cookie expires between manual runs, resolution fails until the operator runs the command again and updates it successfully; there is no reliable basis for promising a fixed Cookie lifetime. Human verification is also decided dynamically upstream: tests can confirm outcomes for a specific environment and attempt, but cannot promise that any login method will permanently avoid challenges.

## Early experiment plan (historical, superseded by the acceptance records below)

The user requested trying both WeChat QR and QQ QR and displaying their QR codes, initiating an isolated display experiment. Acceptance for the next stage required scanning by phone, confirming authorization, returning to Yuanbao, and passing full parsing; merely retrieving a QR code does not equal login success. Failures were to be reported clearly while keeping manual Cookie entry, without integrating automated CAPTCHA solvers or looping login attempts.

Terminal agreement and registration prompts were to display the page's agreement links and concrete actions and wait for explicit operator confirmation before proceeding. Registration did not require linking to the old QQ account; account binding, security review, and any other steps outside the terminal flow had to be reported explicitly.

## Isolated Alibaba Cloud QR display experiment (2026-10-21)

Reused the existing Python, Playwright, and Chromium from the test checkout on `aliyun_wlcb` without installing new dependencies or reading account/password configs. Fresh in-memory browser contexts opened each login entry point without reusing prior browser profiles or Cookies.

- WeChat: the page displayed WeChat login by default, with the QR code in the visible `img.qrcode.js_qrcode_img` inside the `open.weixin.qq.com` iframe; retrieved the original 470×470 image.
- QQ: clicking Yuanbao's `QQ` entry navigated to `graph.qq.com`, with the QR code in `#qrlogin_img` inside `ptlogin_iframe` on `xui.ptlogin2.qq.com`; retrieved the original 111×111 image without clicking password login.
- Read the original images from responses already received by the browser rather than re-requesting the QQ QR image, avoiding session invalidation. Read pixels via browser Canvas, sampled at integer module sizes, added a quiet zone, and printed Unicode half-block characters; WeChat used a 10-pixel module and QQ a 3-pixel module, and both rendered cleanly.
- QR extraction and character rendering used only existing Playwright and Python standard library modules, with no new dependencies. Synthetic self-checks for character rendering passed; real phone recognition in an actual terminal still required live scanning by the maintainer.
- Both original images were copied to a locally ignored directory and shown in chat. The isolated command kept the browser context alive for up to 3 minutes waiting for scans without logging Cookies or publishing to the existing Cookie file.
- The maintainer reported scanning and logging in with both QR codes with no extra verification. In round 1, the script independently obtained `WECHAT_LOGIN_OK`, whereas QQ failed to pass the Yuanbao login-state check before timeout and returned `QQ_SCAN_NOT_COMPLETED`; phone confirmation alone could not substitute for Yuanbao web login-state acceptance.
- To separate QQ authorization from the final Yuanbao callback, round 2 tested QQ only, adding handling for the optional "Skip and log in directly" ("跳过，直接登录") binding prompt and the explicit "Authorize and log in" ("授权并登录") button without entering passwords or reading credentials. The maintainer again confirmed phone scanning succeeded. The script confirmed the page returned from `graph.qq.com` to `yuanbao.tencent.com`, yet still failed the Yuanbao login-state check within 3 minutes and ended with `QQ_SCAN_NOT_COMPLETED`, without observing either exact text control. The root cause was still unknown at that point, so full QQ login could not be claimed accepted on the server.
- Both rounds printed `BROWSER_CLOSED_NO_COOKIE_PUBLISHED`; the browser exited with no background login monitor, no existing Cookie/config/service was updated, and no real share-link parsing check was run.

Preliminary conclusion: both WeChat and QQ QR codes could be retrieved in headless Chromium on Alibaba Cloud, copied as raw images, and rendered as plain terminal characters; the maintainer confirmed both raw images scanned cleanly with no extra verification on the phone. WeChat passed the programmatic login-state check; QQ had not yet passed at that point, though its root cause was later identified and verified through live scanning and full parsing (see next section). Phone scanning of character QR codes in a real SSH terminal and automatic refresh remained unverified.

Verification: diagnostic script character-rendering self-checks and Python syntax compilation passed with no added dependencies. Production code was unchanged, so the full server regression suite was not rerun in this round.

Experiment scripts and QR images lived in the locally ignored directory `.runtime/login-diagnostics/`, and on the remote host only inside the existing test checkout's `.runtime/server/`. They are not official login entry points, QR codes expire, and none are committed to Git.

New Cookies were published atomically only after full parsing verification succeeded; network or upstream failures could not independently mark a Cookie expired. Removing scheduled maintenance required updating install and upgrade entry points, preserving unrelated private data, and performing no server deployment or deletion of historical assets.

## Root cause of QQ callback failure and control verification (2026-10-21)

**Confirmed root cause: the nonce used by the QQ authorization session did not match the `hyc-login-nonce` stored locally by Yuanbao, causing Yuanbao to reject completing the web login. QQ QR scanning itself works.** The original experiment script did not check this session invariant and swallowed specifics under broad exception handling, printing only `QQ_SCAN_NOT_COMPLETED` without accurately reporting the failing stage.

### Failure evidence

After adding sanitized diagnostics and scanning QQ again, the callback included an authorization code, a nonce, and `state=qq_login`, while page initialization reported `nonce_matches_storage=false`. Both in-browser `fetch` inside Yuanbao and the original script's `context.request` check returned HTTP 401, ruling out the hypothesis that only the script's request method was at fault. No binding, registration, or other pending UI controls were observed.

A minimal probe requiring no phone scan reused the browser to enter the same QQ flow and compared the authorization URL's nonce against the nonce saved locally by Yuanbao, associating values only by temporary sequence IDs without printing actual contents. It captured the following failure sample and exited with code 1:

```text
NONCE_CHECK {"active_nonce_id": 2, "first_qr_nonce_id": 2,
 "saved_nonce_id": 5, "nonce_matches": false,
 "qr_changed_after_capture": false, "oauth_count": 1}
```

In this sample, five distinct values were written to local storage sequentially, while the QQ authorization page actually navigated to still used an earlier value. Other runs matched, confirming a timing race rather than QQ login being universally broken, and showing that a fixed sleep alone cannot guarantee correctness.

Tencent's public [QQ login component](https://static.yuanbao.tencent.com/_next/static/chunks/yb_v2_97592.ae0cf12e1444a08c.js) generates a random nonce and writes it to `localStorage` during component execution, then navigates to QQ via a callback delayed by 200 ms. That matches the trace of repeated writes with actual navigation landing on an earlier session, supporting a race between frontend re-renders and delayed navigation. [Yuanbao's callback validation code](https://static.yuanbao.tencent.com/_next/static/chunks/yb_v2_26411.8d1e006b42c4c4a0.js) rejects subsequent login whenever the nonce is missing or mismatched, explaining why QQ phone confirmation could succeed without yielding a Yuanbao login state.

### Experiment script mitigation and passing control

Adjusted only the isolated experiment: before displaying the QQ QR code, verify that the active authorization URL's nonce matches the value in Yuanbao's `localStorage`, waiting briefly for pending navigation and re-locating the current iframe's QR image. Sessions that still mismatch are discarded, creating up to three fresh anonymous sessions without altering nonces, bypassing validation, or reusing mismatched callbacks. Fresh sessions only generate QR codes without submitting passwords or logging in, and this check made no changes to production server code.

Mismatched sessions were observed being caught before display; once a verified QR code was obtained and the maintainer scanned and confirmed it, the run produced:

```text
QR_SESSION_CHECK {"nonce_matches": true}
CALLBACK_INITIAL_STATE {"nonce_matches_storage": true, "state_is_qq_login": true}
ORIGINAL_PROBE {"http": 200, "body": {"userId_present": true}}
QQ_LOGIN_OK
QQ_PARSE_OK
BROWSER_CLOSED_NO_COOKIE_PUBLISHED
```

`QQ_PARSE_OK` reused the repository's `check_cookie` helper with the existing Go resolver and default verification share link; the Cookie was piped over stdin only to an isolated temporary resolver instance and never logged or saved to the live Cookie file. The temporary resolver copy was removed on exit and the browser closed.

### Reproduction entry point and limitations

The script and sanitized logs remain in the ignored diagnostic directory and are not an official user entry point. Minimal session check command using existing server dependencies:

```sh
/root/wx-notes-branch-check/.runtime/server/.venv/bin/python \
  /root/wx-notes-branch-check/.runtime/server/qq-nonce-probe-20261021.py original
```

Scan controls used the same diagnostic script with `--qq-only --diagnose --nonce-guard`. QR character-rendering and sanitized-summary self-checks and Python syntax compilation passed. No production config, existing Cookie, or service was modified before or after diagnostics, no SMS/email/password was submitted, and no debug logging was added to production code.

These conclusions apply only to this Alibaba Cloud environment, current frontend build, and tested account for live scanning and full parsing. Neither QR method guarantees permanent freedom from extra verification; ordinary SSH character-QR scanning, expiry refresh, long-term Cookie reuse, and formal manual-maintenance rework still required separate acceptance.

## Pure-HTTP comparison (2026-10-21)

The user then asked to evaluate an approach without Playwright/Chromium. Pure-HTTP QR retrieval, phone confirmation, and OAuth callbacks succeeded for both QQ and WeChat, but both paths encountered the `57002 / waterProof` extra security verification at Yuanbao's login endpoint, yielding no accepted Yuanbao Cookie and running no full parse check. See the [pure-HTTP QR login comparison](yuanbao-http-qr-login.en.md) for details and boundaries; the earlier `QQ_LOGIN_OK` and `QQ_PARSE_OK` successes belonged to the browser flow and must not be counted as pure-HTTP successes.

At the maintainer's request, the concrete challenge was inspected: after WeChat pure-HTTP triggered security verification, the official CAPTCHA widget was launched solely to display the challenge, revealing a six-image text-description selection prompt; no answer was selected or submitted. This sample does not prove QQ presents the same challenge or that future challenges remain fixed; see [live CAPTCHA display](yuanbao-http-qr-login.en.md#live-captcha-display-2026-10-21).

## Pending clarification or verification

- Phone scanning of ordinary SSH character QR codes, real expiry refresh, new-account registration, and other extra account pages; character rendering, bounded refresh, and error exits had offline checks.
- Production installation/upgrade and systemd lifecycle; installer migration was checked in isolated fixtures without touching production services.

## WeChat manual maintenance rework and live acceptance (2026-10-21)

The user ultimately selected browser-based WeChat QR login, implemented as the manual `server/maintain_cookie.py` entry point: validate any existing Cookie with full parsing first and skip launching a browser if valid; enter WeChat QR login only when missing or explicitly expired. Atomically replace the Cookie file only after the candidate Cookie passes full parsing; preserve the existing file on network/upstream errors, scan failures, extra verification, or failed candidate checks.

The same branch removed QQ password and mail code, legacy diagnostic entry points, and Cookie timer/service units, leaving configuration requiring only the access credential and verification link. Installation no longer ran maintenance immediately; upgrades stopped and removed previously installed maintenance units and stripped QQ password and schedule fields from active config while preserving the old Cookie and access credential. The manual Cookie paste entry point remained.

An isolated Alibaba Cloud runtime directory ran this implementation with the existing locked browser dependencies. After the maintainer explicitly confirmed the agreements, the command rendered an ANSI/Unicode character QR with a white quiet zone on a real SSH PTY alongside an auxiliary image; the maintainer scanned the auxiliary image and confirmed. Output:

```text
FIRST_MANUAL_RUN COOKIE_UPDATED
SECOND_MANUAL_RUN COOKIE_REUSED
WECHAT_MANUAL_MAINTENANCE_ACCEPTANCE_OK
ACCEPTANCE_PRIVATE_STATE_REMOVED
```

The first run started with no Cookie, completed live login and full Go parsing, and saved the Cookie with `0600` permissions; the second run prohibited invoking browser acquisition, still passed full parsing with the saved Cookie, and returned reuse. Temporary Cookies, the resolver copy, and QR images were cleaned up with the isolated acceptance directory; no production config, Cookie, or service was overwritten. This acceptance did not simulate a genuinely expired valid Cookie, wait for real QR expiry, or register a new account; those branches were covered by offline regressions, and phone scanning of plain terminal character QR codes remained unconfirmed.

This section documents login experiments for the retired server-side architecture. For the current local resolution and QR login flow, see the [Skill instructions](../../plugin/skills/wx-video-account-notes/SKILL.md) and [ADR 0009](../adr/0009-local-resolution-with-yuanbao-login.en.md).

## Local delivery verification in this round (2026-10-21)

Checks after reconfirming requirements: the locked Windows client environment ran 76 tests (1 platform-specific skip) and 23 server tests (Linux installer skipped); local WSL Ubuntu passed all 23 server tests, including isolated install/upgrade fixtures. Reusing the existing locked browser runtime, both `BROWSER_SMOKE_OK` and the ephemeral-context isolation check `EPHEMERAL_CONTEXT_SMOKE_OK` passed—the latter confirming a new context does not inherit synthetic Cookies from a previous context. Installer shell syntax and local link/anchor checks for modified documentation passed.

This round did not visit Yuanbao's login page, use real accounts or Cookies, rescan QR codes, modify production services, or install new dependencies. The isolated-server live scan in the previous section was earlier acceptance and cannot be replaced by these local checks; ordinary SSH character-QR scanning, real expiry refresh, new-account registration, and production systemd lifecycle remained unverified.
