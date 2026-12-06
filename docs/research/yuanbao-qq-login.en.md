# QQ password login and Yuanbao Cookie experiments

[简体中文](yuanbao-qq-login.md)

Date: 2026-10-20. The initial headed experiment was based on `d5ebf23`, and the exploration branch was `codex/explore-qq-yuanbao-login` (merged into `main` and deleted; history is preserved on `muzijin701/remote-resolver-legacy` and in `main` commit history); the standalone live login check entry point was introduced at `effab68`.

> Historical record: on 2026-10-21 the user switched to [Playwright/Chromium WeChat QR manual maintenance](yuanbao-manual-qr-login.en.md#wechat-manual-maintenance-rework-and-live-acceptance-2026-10-21). The current implementation has removed password login, QQ Mail, and automated maintenance code; the legacy commands, functions, branch isolation notes, and acceptance descriptions below are preserved as recorded at the time and are not current entry points or delivery constraints. Former code remains visible in Git history; for the current local resolution and login workflow, see the [Skill instructions](../../plugin/skills/wx-video-account-notes/SKILL.md).

## Pure-HTTP account pre-check (2026-10-21)

The user explicitly asked to explore an HTTP-request approach without Playwright/Chromium. This round resumed only that comparison; the browser approach remained paused, with no deployment, mail sending, Cookie replacement, or merge into `main`. The goal was to check whether the server still required a CAPTCHA, without treating a passing account pre-check as full login success.

Using Python's standard-library `urllib.request` and an in-memory `CookieJar`, application parameters and a fresh `pt_login_sig` were fetched from the live public login pages, and `GET /ssl/check` was constructed per the page scripts. Local Windows and `ssh aliyun_wlcb` ran the same probe with the same QQ account and headers, each starting a fresh session with no HTTP proxy configured on either side. No browser was launched and no device-fingerprinting JavaScript was executed; only the account identifier was read from existing private config without accessing or submitting the password field. The account was used only in memory, over SSH stdin, and in the check request to QQ; output retained only the site label, HTTP status, numeric check code, and experiment flags without saving raw callbacks, accounts, signatures, or Cookies.

| Entry point | Local Windows | Alibaba Cloud server | Conclusion in this round |
| --- | --- | --- | --- |
| QQ Mail QQ password login (`appid=522005705`, `daid=4`) | HTTP 200, `CHECK 0` | HTTP 200, `CHECK 1` | Pure HTTP also receives a server response requiring a CAPTCHA; the requirement does not depend on launching Playwright or Chromium. |
| Yuanbao QQ OAuth login (`appid=716027609`, `daid=383`, `pt_3rd_aid=102115537`) | HTTP 200, `CHECK 0` | HTTP 200, `CHECK 1` | Same as QQ Mail; switching to HTTP requests did not eliminate the verification requirement on the server in this round. |

Interpretation was verified directly against the live [QQ web login script](https://qq-web.cdn-go.cn/monorepo/3ea7b82c/ptlogin/js/c_login_2.js): `getCheckUrl` constructs the account pre-check, and `ptui_checkVC` sets `needVc=true` and `needShowNewVc=true` when the result is `1`. The QQ Mail parameters came from the [public script](https://res.wx.qq.com/t/webmail/webmail/res/js/loginpage-web.32fd92d262215121.js) loaded by the live QQ Mail login page rather than substituting an arbitrary QQ app.

The Yuanbao entry point was likewise verified from its own live scripts: the [login container](https://static.yuanbao.tencent.com/_next/static/chunks/yb_v2_34399.32cee63cd292fde0.js) supplies the QQ app ID and callback URL; the [callback helper](https://static.yuanbao.tencent.com/_next/static/chunks/yb_v2_89912.4e5bfb3360cf7de7.js) returns `https://yuanbao.tencent.com/scan`; and the [QQLogin component](https://static.yuanbao.tencent.com/_next/static/chunks/yb_v2_97592.ae0cf12e1444a08c.js) appends `nonce`, `state=qq_login`, and `isMobile=0` to build `graph.qq.com/oauth2.0/authorize`. The login iframe served by that public authorization page uses the app parameters listed in the table. The final comparison used a 16-character random nonce from the same character set as the web page; an earlier 32-character nonce pre-check gave identical local/server results. The account check did not proceed to OAuth callbacks.

`CHECK 0` only means that this account pre-check did not require an image CAPTCHA; password submission and later login steps may still require other verification. This round did not implement password encryption, password submission, OAuth callbacks, or final login-state verification. Having no verification window in pure HTTP does not mean no CAPTCHA is required; continuing authentication still has to satisfy the server's verification flow and cannot ignore that result.

Because this HTTP client differs from a browser in TLS/HTTP fingerprints, device fields, and script telemetry, it cannot prove that network IP is the sole cause or guarantee identical results on future runs. The evidence supports that "bypassing the browser did not remove the verification requirement on Alibaba Cloud." [Tencent's official documentation](https://cloud.tencent.com/document/product/1110/36827) also states that challenge exemption is decided dynamically from environment, history, and device risk factors and is never permanently guaranteed; general product docs do not replace QQ's specific decision details for this request.

The probe is stored in the ignored directory `.runtime/login-diagnostics/http_probe.py`; the remote host ran the exact same script over SSH stdin without writing probe files or altering server config. Minimal self-checks covering page-parameter unescaping, callback code extraction, and invalid-callback rejection passed; no production login code was modified.

## Exploration pause and branch isolation (2026-10-20)

**Status: the user explicitly paused exploration of logging in to Yuanbao and QQ Mail via Playwright-controlled browsers using only a QQ account and password.** All content below is historical experiment and research documentation, not an instruction to continue testing; live login, CAPTCHA, mail-sending, or deployment experiments may resume only after the user explicitly asks and reconfirms scope.

- Verified at pause: local `main`, `origin/main`, and GitHub `refs/heads/main` were all at `d5ebf23035ea408dc4fedcb8aa797f4faff25166`. Exploration commits starting from `fa80a19` stayed off `main`; the wrap-up committed and pushed only `codex/explore-qq-yuanbao-login` without merging or pushing `main`.
- Kept diagnostic code, offline regressions, and research evidence for potential future reference. Real cloud login acceptance did not pass; solving one Yuanbao CAPTCHA does not equal full login success or general server-side image recognition. The QQ Mail CAPTCHA remained unconfirmed, and Tencent's exact risk-control trigger remained unknown.
- No project service was deployed to the server. All temporary SSH tunnels, test browsers, and the Xvfb instance created in that session were terminated, and remote CAPTCHA screenshots and temporary browser profiles were deleted without touching existing services, Cookies, or private configs. `volcengine` was borrowed only as an SSH egress control with no software installed or configs written, and its listening port set matched pre-test state afterward.
- Local `.runtime/login-diagnostics/` and the isolated Alibaba Cloud directory `.runtime/server/login-diagnostic-20261020/` were retained as private research assets outside Git; existing remote test configs and runtime dependencies were left intact rather than deleted on pause. Neither launches experiments automatically.
- At that time, usage and deployment remained anchored to `main`'s manual Cookie-paste workflow. Wrap-up ran only offline regressions, credential-free CI, and Git verification, with no further account-login or CAPTCHA attempts; for the current workflow, see the [Skill instructions](../../plugin/skills/wx-video-account-notes/SKILL.md).

Wrap-up offline verification: 76 Windows client tests (1 skipped), 29 Windows server tests (Linux-only skipped), and 29 Linux server tests in the isolated Alibaba Cloud diagnostic checkout all passed. Failure-path logs in tests came from synthetic fixtures rather than new login attempts; real cloud login acceptance remained unpassed.

## Conclusion

In the local experiment, a **Yuanbao Cookie** obtained via QQ password login worked with the WeChat Channels resolution pipeline at that time, and the login state remained reusable after closing and reopening the browser. That initial headed experiment validated feasibility only; the browser auto-login, daily Cookie maintenance, and QQ Mail alerting integrated afterward have since been removed. The former design (previously ADR 0004) is preserved in Git history; see [ADR 0009](../adr/0009-local-resolution-with-yuanbao-login.en.md) for the current design.

Target-server login acceptance did not pass: direct connections from Alibaba Cloud hit image-selection CAPTCHAs on both entry points in both headed and headless modes, whereas the same cloud browser routed temporarily through Windows egress triggered no verification. One Yuanbao CAPTCHA was shown to be solvable via agent vision and programmatic clicks, so the CAPTCHA flag can no longer be equated directly with mandatory human action; however, general vision solving was not integrated, and QQ Mail CAPTCHA and full cloud login did not pass. See the [CAPTCHA type and mode comparison](#captcha-type-programmatic-clicks-and-headed-vs-headless-comparison-2026-10-20) for the latest evidence; earlier experiment and handoff history follows below.

## Method and results

Environment: Windows x64, headed Chromium and Playwright, running the existing Linux resolver binary via WSL. Tested with one account and one real share link (`https://weixin.qq.com/sph/AHhuzPE3Pi`).

| Check | Result |
| --- | --- |
| Read QQ credentials from a private JSON file outside the repo and autofill | Passed; no credentials printed to chat or logs. |
| Optional phone-binding prompts after QQ login | Clicked "Skip and log in directly" ("跳过，直接登录") twice to reach the Yuanbao main UI; no human CAPTCHA appeared in this successful run. |
| Extract Cookie | Extracted the Cookie applicable to Yuanbao's parse endpoint from the browser context rather than substituting QQ site Cookies. |
| Call Yuanbao parse endpoint | HTTP 200, `code=0`, returning `wx_export_id` and `playable_url`. |
| Verify via existing `resolver --check-cookie` | Piped Cookie over stdin; returned `PARSE_OK` with exit code 0. |
| Close and reopen the same dedicated browser profile | No password re-entry needed; full parse check returned `PARSE_OK` again. |

This check covered the two-step Yuanbao parse and WeChat Channels feed-detail requests and did not re-run media download, OCR/ASR, or final note generation. Live Cookies and services were untouched; credentials, browser profiles, and login state remained outside the repository and Git, and neither raw responses nor media tokens were saved.

## Integrated maintenance workflow

1. [`maintain_cookie.py`](https://github.com/MuZiJin701/wx-video-account-notes/blob/3c2b2d6bc130120fe1645c4e0499c51a7b75c943/server/maintain_cookie.py) validated the existing Cookie immediately after deployment and daily thereafter, reusing it directly without launching a browser when valid.
2. After a parse failure, Yuanbao's `GET /api/getuserinfo` distinguished explicit unauthenticated state (HTTP 401) from indeterminate failures. Only when explicitly expired or missing did new headless Chromium open the dedicated profile to reuse login state or log in with QQ credentials from private `config.json`, skipping optional phone binding.
3. Once a new Cookie passed full parse verification, [`update_cookie`](https://github.com/MuZiJin701/wx-video-account-notes/blob/3c2b2d6bc130120fe1645c4e0499c51a7b75c943/server/update_cookie.py) atomically replaced the file while preserving the old file on failure, requiring no resolver restart.
4. Unexpected login failures persisted a pause on password retries requiring `--resume` to clear; the first maintenance error attempted a self-addressed alert via a separate QQ Mail profile, sending only fixed error codes and timestamps without recursive notifications on send failure.

`LOGIN_EXPIRED_OR_UPSTREAM_CHANGED` could also indicate an upstream endpoint change, so the workflow avoided blindly re-logging in on every parse failure. The server unified configuration in `config.json`, while the client's `runtime/resolver_config.json` kept only the service endpoint and access credential. Configs, browser profiles, and Cookies never entered Git or public logs.

## Follow-up headless verification (2026-10-20)

Windows x64, Playwright 1.64.0 paired Chromium, new headless mode, separate profile directory, and user-provided private credentials file:

| Check | Result |
| --- | --- |
| QQ password login to Yuanbao | Passed; `getuserinfo` returned HTTP 200. |
| Full parse check with new Cookie | Ran the repo's Go resolver via WSL with Cookie on stdin; returned `PARSE_OK`. |
| Close and reopen headless browser | Login state reused without resubmitting the password. |
| QQ Mail web login | Passed with the same credentials in a separate profile directory. |
| One authorized "deployment verification" email | Sent only to the account's own QQ Mail address; confirmed in Sent and received by the user. |

The initial exact-match check missed QQ Mail's sent banner, though Sent and user receipt confirmed delivery. The implementation added a fallback checking the Sent folder by unique subject when the banner is missed, covered by offline regressions without sending a second test email.

Additional Linux x64 check: WSL Ubuntu 26.04, project-private Python 3.13.14, and the same locked Playwright and Chromium passed QQ password login and `PARSE_OK` in new headless mode. Reopening the browser reused login state, atomic Cookie update succeeded, and full maintenance returned `COOKIE_REUSED` without relaunching Chromium or emailing. Missing NSS and audio shared libraries were unpacked from system packages into a project-private directory and supplied via process-scoped `LD_LIBRARY_PATH` without installing system packages. Live login uncovered an initial `about:blank` iframe load race, which was fixed with an offline regression. Credential-free browser launch, JavaScript, and profile-persistence smoke checks passed and were wired into GitHub Actions; see the [Actions runs](https://github.com/MuZiJin701/wx-video-account-notes/actions/workflows/tests.yml) for per-commit results.

## Isolated Alibaba Cloud verification (2026-10-20)

At the user's request, tested via `ssh aliyun_wlcb` in an isolated temporary directory on Ubuntu 24.04 x64 without altering existing configs, Cookies, systemd services, public ports, or system packages. QQ credentials were piped only over SSH stdin and never written to remote configs or logs; temporary browser profiles and Cookies were deleted afterward, and no emails were sent.

| Check | Result |
| --- | --- |
| Server offline regressions | 20 passed. |
| uv selection checks | 2 passed, Windows-only skipped; private uv archive SHA256 passed. |
| Real Chromium, new headless mode, JavaScript, and profile persistence | Passed using the same smoke script as the Actions job. |
| Local Cookie fed to remote Go resolver | Passed; Cookie passed over stdin only and not written to disk. |
| Server QQ password login to Yuanbao | Failed; stalled on `graph.qq.com` and ended with `QQ_LOGIN_FAILED_OR_VERIFICATION_REQUIRED`. Limited diagnostics confirmed neither a visible CAPTCHA nor a wrong-password notice; root cause unconfirmed. Password attempts stopped. |
| Server QQ Mail login | Failed; no email sent. Windows receipt does not prove server mail login works. |

Therefore, cloud auto-login acceptance could not be marked passed, and credential-free CI could not substitute for live account verification. The server could continue using manual Cookie updates for recovery while QQ web auto-login required further investigation in the target environment.

Remaining unverified items at that time: cause of server web login failure, re-login after real expiry or server-side logout, unskippable verification challenges, corrupted browser profiles, and long-term stability. No production service was installed or started remotely, no live systemd restart acceptance was run, and local success could not guarantee unattended operation across all accounts or that QQ Mail would remain accessible during login failures.

## User manual reproduction and investigation handoff (2026-10-20)

Active branch: `codex/explore-qq-yuanbao-login`, login code baseline `effab68`. The user ran checks in an isolated server checkout `/root/wx-notes-branch-check` using its private `.runtime/server/login-check.json` and `.runtime/server/browsers`. Credentials are omitted here and full configs must not be printed in follow-ups.

| Check | Latest facts |
| --- | --- |
| User's initial isolated environment check (`b0e8eac`) | Python 3.13.14, Playwright 1.64.0; 20 server unit tests passed and browser returned `BROWSER_SMOKE_OK`. No account login attempted. |
| User's browser dependency install | `--with-deps` upgraded system `xserver-common` and `xvfb`. Apt source notices and pending kernel reboot messages did not block smoke and are not confirmed causes of login failure. |
| CI for standalone checker (`effab68`) | [Three-platform unit tests, 23 Linux server tests, and credential-free Chromium smoke passed](https://github.com/MuZiJin701/wx-video-account-notes/actions/runs/39428490824). CI performs no real login or email sending. |
| User manual Yuanbao check | Printed `YUANBAO_CHECK_STARTED`, `YUANBAO_PASSWORD_ATTEMPT`, then `QQ_LOGIN_FAILED_OR_VERIFICATION_REQUIRED`; neither `YUANBAO_LOGIN_OK` nor `YUANBAO_PARSE_OK` occurred. |
| User manual QQ Mail check | Printed `MAIL_CHECK_STARTED`, then `MAIL_LOGIN_FAILED`; no `MAIL_LOGIN_OK` and no email sent. |
| Current operational scope | Continue diagnosing live login in the isolated checkout without running `server/install.sh`, maintenance scripts, or starting services. The user planned to continue in a new thread. |

The two reproduction commands are recorded for reference only—**not as an instruction to retry passwords immediately**:

```sh
cd /root/wx-notes-branch-check
export PLAYWRIGHT_BROWSERS_PATH="$PWD/.runtime/server/browsers"
.runtime/server/.venv/bin/python server/check_login.py yuanbao --config .runtime/server/login-check.json
.runtime/server/.venv/bin/python server/check_login.py mail --config .runtime/server/login-check.json
```

`YUANBAO_PASSWORD_ATTEMPT` came from a callback passed by [`check_login.py`](https://github.com/MuZiJin701/wx-video-account-notes/blob/3c2b2d6bc130120fe1645c4e0499c51a7b75c943/server/check_login.py) into the login function; [`submit_qq_password`](https://github.com/MuZiJin701/wx-video-account-notes/blob/3c2b2d6bc130120fe1645c4e0499c51a7b75c943/server/yuanbao_login.py) invoked it before filling credentials. Subsequent element actions could time out, and after submission the code waited roughly 90 seconds to confirm Yuanbao login. With no intermediate progress output, that silence could look like a hang, and the final failure code only meant confirmation never arrived before timeout—it did not distinguish CAPTCHA, wrong password, or server IP risk control.

QQ Mail's [`open_mail`](https://github.com/MuZiJin701/wx-video-account-notes/blob/3c2b2d6bc130120fe1645c4e0499c51a7b75c943/server/mail_notification.py) collapsed multiple login and page errors into `MAIL_LOGIN_FAILED`. The checker did not record the failing stage, button state, or verification prompt, so the generic error alone could not pinpoint the failure; earlier limited checks had not confirmed a visible CAPTCHA or password error, nor ruled them out.

The follow-up plan recorded at handoff (with execution results in the next section):

1. Read this section and the [standalone login steps](https://github.com/MuZiJin701/wx-video-account-notes/blob/3c2b2d6bc130120fe1645c4e0499c51a7b75c943/docs/resolver-deployment.md#真实登录检查无需部署), verify the server checkout commit, keep private configs and runtime assets, avoid local WSL, and do not deploy services.
2. Inspect the shared `submit_qq_password`, Yuanbao redirect wait, and QQ Mail exception collapsing. Both failing together pointed to inspecting the shared path without assuming an identical root cause.
3. **Sanitized diagnostics were not yet implemented**. Add stage codes for filling, submitting, and waiting for redirects, plus allowlisted site categories and presence of auth controls or verification prompts—never printing passwords, Cookies, full query strings, page bodies, or raw responses—and verify sanitization and cleanup via offline regressions.
4. Once stage-level evidence exists, run one bounded reproduction without looping password attempts. Check login only without sending mail (the single authorized test email was already sent and confirmed on Windows).
5. Discuss deployment only after evidence-backed fixes and verification. Password login, daily renewal, mail delivery, and systemd lifecycle must each be accepted independently.

That handoff updated documentation only, without implementing diagnostics, fixing root causes, or running additional login, email, or deployment attempts.

## Egress comparison and password-login boundary (2026-10-20)

The user confirmed the constraint: complete Yuanbao and QQ Mail login using only QQ account and password, skip optional steps, and fail immediately on unskippable verification; QR scanning or manual CAPTCHA solving did not count as acceptance. The target remained autonomous server operation.

Read-only verification: the isolated Alibaba Cloud checkout was at `effab68` with the three login files matching local copies; Python 3.13.14, Playwright 1.64.0, and Chromium 1248 had no process-level HTTP/SOCKS proxy set. All four entry domains resolved via DNS and were reachable over HTTPS, though that alone did not guarantee all auth resources behaved normally.

Two bounded login attempts per entry (at most one login click each) in an isolated diagnostic copy failed to log in. After adding diagnostics, the test switched to **filling only the account to trigger the account check, without entering or submitting the password**, producing the following evidence:

| Browser runtime and egress | QQ check result | Page state |
| --- | --- | --- |
| Alibaba Cloud Chromium, direct Alibaba Cloud egress, Yuanbao entry | `CHECK 1` | `needVc=true`, `needShowNewVc=true`. |
| Alibaba Cloud Chromium, direct Alibaba Cloud egress, QQ Mail entry | `CHECK 1` | Same; `isCheckTimeout=false`, `cntCheckTimeout=0`. |
| Same Alibaba Cloud Chromium & account, temporarily via Windows egress, QQ Mail entry | `CHECK 0` | `needVc=false`, `needShowNewVc=false`; likewise no check timeout. |
| Same Alibaba Cloud Chromium & account, temporarily via `volcengine` egress, QQ Mail entry | `CHECK 1` | `needVc=true`, `needShowNewVc=true`; likewise no check timeout. |

Each control run used a fresh temporary browser profile with the same browser, account, headless mode, and locale, changing only the network path. The loopback-only SSH tunnel was stopped afterward; it was purely diagnostic, not a production design depending on a local machine. Because no password was submitted, the control did not verify full proxied login, remote password validity, or long-term renewal.

With additional user authorization, `volcengine` served as a second cloud egress control: no software was installed, no test files were written, and no configs were changed; the account check still ran in Alibaba Cloud's browser using only Volcengine's SSH egress. Both temporary tunnels were closed afterward, local and Alibaba Cloud test ports disappeared, and Volcengine's listening port set matched pre-test state. No browser ran on Volcengine, so this was not full Volcengine login acceptance.

Inspecting Tencent's public `c_login_2.js` confirmed that the account check determines whether a CAPTCHA is needed and validates it before submission, rendering the verification widget when required. Combined with the return codes and flags above, the direct blocker on direct cloud connections was confirmed to be **QQ requiring extra verification**. The egress comparison showed the difference correlates with the egress path, though available evidence could not isolate IP reputation, geography, DNS/routing, or other internal Tencent policies, nor claim the Alibaba Cloud IP is permanently blocked.

Added diagnostics also eliminated one red herring: connection-refused errors to `localhost.ptlogin2.qq.com:4301–4309` come from local QQ desktop client probing and occur even before entering credentials, so they do not indicate unreachable auth services and are now ignored by diagnostics.

The shared password-login code was updated to wait for the QQ account check first and return `QQ_VERIFICATION_REQUIRED` without entering or submitting the password when verification is explicitly demanded. Check timeouts and failures return `QQ_ACCOUNT_CHECK_TIMEOUT` and `QQ_ACCOUNT_CHECK_FAILED`, and QQ Mail preserves these specific codes instead of masking them as `MAIL_LOGIN_FAILED`. The standalone checker prints fixed stage codes, allowlisted site classes, boolean flags, and numeric callback codes without emitting credentials, Cookies, query parameters, page bodies, or raw responses.

Post-update direct Alibaba Cloud verification: both entry points exited right after the account check with `QQ_VERIFICATION_REQUIRED` without entering the password or clicking submit. This verified "fail when unskippable" and **does not represent successful server login**. No services were installed, no existing Cookies or private configs were modified, and no emails were sent; production rollout, long-term renewal, and mail delivery remained unverified.

## CAPTCHA type, programmatic clicks, and headed vs headless comparison (2026-10-20)

The user then asked to open the CAPTCHA to verify its challenge type and whether it could be completed programmatically. Inferring "cannot be automated" directly from `CHECK 1` alone lacked evidence—it only meant entering the CAPTCHA flow. Keeping the isolated temporary setup, only the QQ account was filled with the password left blank, clicking the native login button to open Tencent's verification widget without altering CAPTCHA checks, callbacks, or tickets, and without calling third-party solving services.

| Entry point | Challenge type and programmatic action | Result |
| --- | --- | --- |
| Yuanbao QQ login | 6-tile semantic image selection (e.g., selecting "golden vase" / "金色花瓶" and clicking "Confirm" / "确定"). The agent read a cropped CAPTCHA screenshot and Playwright performed two mouse clicks. | `hasVCSuccess=true` and the widget closed, demonstrating that this specific CAPTCHA could be completed programmatically. |
| QQ Mail QQ login | Also 6-tile semantic image selection (prompts such as "duck" / "鸭子" and "a cat" / "一只猫"). Clicked the matching tile and "Confirm". | Neither attempt returned the success flag and the widget issued follow-up prompts, including one asking to select all tiles containing specified text. Could not distinguish rejection from multi-round challenges; cannot claim success or prove automation is impossible. |

No human selected tiles or clicked in the browser, but tile selection relied on the agent's vision during the interactive session; the server's Python login script had no general vision module. Thus "one CAPTCHA passed," "the server can independently solve arbitrary challenges," and "full login succeeded" are three distinct claims—only the first was shown on the Yuanbao sample. None of these CAPTCHA probes entered or submitted passwords, sent mail, overwrote Cookies, or installed services. Only the CAPTCHA widget was screenshotted, excluding account inputs and other private page elements; remote screenshots and temporary profiles were cleaned up on exit.

To check browser mode on the same Alibaba Cloud host, QQ Mail entry, and account using fresh temporary profiles:

| Mode | QQ check | Extra flags |
| --- | --- | --- |
| `headless=False` with virtual display via existing Xvfb | `CHECK 1` | `needVc=true`, `needShowNewVc=true`, no check timeout. |
| `headless=True` | `CHECK 1` | Identical result. |

Switching from headless to headed alone therefore did not eliminate the CAPTCHA requirement on direct Alibaba Cloud connections. A headed browser on Xvfb is not equivalent to a human desktop session, and this round included no unautomated browser control, so combined effects of Playwright signals and network environment could not be ruled out. Mode comparison ran only the account check without submitting passwords, and Xvfb exited with the test command.

`QQ_VERIFICATION_REQUIRED` was a conservative exit while no CAPTCHA-vision handler was integrated, not proof that CAPTCHAs strictly require humans. Adding automated vision and verification handling would require separate design and acceptance; the earlier password-only full-login goal remained unmet.

## Web-verified trigger factors (2026-10-20)

The user asked for public primary-source verification of CAPTCHA triggers. Only official Tencent and browser documentation was used, with no new real login attempts. Conclusion: **network-egress factors have the strongest evidence across the controlled comparisons; automation or device signals may also contribute, and no public explanation or lookup API exists for which rule triggered QQ's `CHECK 1`.** This cannot be overstated as "all datacenter IPs trigger CAPTCHA," "Alibaba Cloud IPs are banned," or "Playwright is the sole cause."

| Primary source | Supported fact | Scope boundary |
| --- | --- | --- |
| [Tencent Captcha product overview](https://cloud.tencent.com/document/product/1110/36827) | Challenge exemption depends dynamically on environment, history, and device risk factors; exemption is never permanently guaranteed. | General Captcha product documentation, not QQ's specific decision breakdown for this request. |
| [Tencent Captcha integration: risk fields](https://intl.cloud.tencent.com/zh/document/product/1159/49692) | Public risk categories include short-term IP clustering, TCP/traffic signatures, browser parameters, behavioral clustering, and device automation signals. | Shows these signals can be detected, not which specific one matched here. |
| [QQ Privacy Protection Guidelines, 2024-10-16 ed., §1.2](https://private-70457.njc.vod.tencent-cloud.com/3f1b9192-8b71-11ef-a0fe-eeb9d133b947) | QQ states publicly that device, login IP, access network, and log information may be used to protect account security. | 2024 edition retrieved rather than confirmed latest; publishes no CAPTCHA thresholds or decision rules. |
| [MDN: `navigator.webdriver`](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/webdriver) | Browsers expose a standard property indicating automation control; headed mode does not remove automation markers. | Page ability to read the property does not prove QQ reads it or triggered on it. |
| [Tencent Captcha ticket verification API](https://cloud.tencent.com/document/api/1110/36926) | Risk classification and scores are server-side API outputs requiring the CAPTCHA app's private secret key. | We lack QQ's server secret key and cannot query QQ's actual decision through this generic API, nor is there confirmation that QQ exposes such fields to users. |

To check automation signals locally, locked Chromium on Alibaba Cloud loaded only a local test HTML file without visiting QQ or reading credentials:

| Launch mode | `navigator.webdriver` | User-Agent contains `HeadlessChrome` |
| --- | --- | --- |
| Headless | `true` | `true` |
| Headed (temporary Xvfb) | `true` | `false` |

Switching to headed mode removed the `HeadlessChrome` User-Agent token in this test but left `navigator.webdriver=true` intact. That explains why going headed does not guarantee a different risk score, without proving which attribute QQ inspects. Neither attribute nor browser flags were altered, and temporary profiles and Xvfb were cleaned up on exit.

Synthesizing the controlled checks yields the following causal assessment:

- **Strongest evidence: network-egress factors.** With the same cloud browser, account, and fresh profile, Windows egress returned `CHECK 0` while two cloud egresses returned `CHECK 1`. Because SSH/SOCKS changes source IP, DNS/routing, and egress TCP characteristics together, the effect cannot yet be pinned solely to IP reputation or any single sub-factor.
- **Possible contributor: automation and device signals.** Both modes exposed automation markers, yet the same Playwright environment passed without CAPTCHA via Windows egress, so automation markers alone do not explain the full difference, though they may act alongside other risk factors.
- **Ruled out as sole causes: headless mode, wrong password, stale Cookies.** Headed mode still triggered verification; `CHECK 1` occurred before any password was typed; both sides of the egress comparison used fresh browser profiles. Account history and request frequency may still participate in combined scoring and were not isolated.

Finer technical attribution would require comparing an unautomated browser against an automated browser on the same egress, or obtaining official risk explanations from QQ for those timestamped requests; the former was not run and no public interface guarantees the latter. Third-party anecdotes about specific IP ranges or browser flags cannot substitute for this controlled evidence, and Tencent Cloud console login-anomaly rules do not map directly onto QQ account pre-checks.
