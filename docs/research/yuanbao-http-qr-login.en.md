# Yuanbao pure-HTTP QR login comparison

[简体中文](yuanbao-http-qr-login.md)

Date: 2026-10-21. Branch: `codex/explore-qq-yuanbao-login` (merged into `main` and deleted; history is preserved on `muzijin701/remote-resolver-legacy` and in `main` commit history).

**Conclusion: QR code retrieval, phone confirmation, and OAuth callbacks for both QQ and WeChat can be completed over pure HTTP; however, in this round both paths received an additional security verification challenge (`57002 / waterProof`) when exchanging the authorization code for a Yuanbao login state, so no accepted Yuanbao Cookie was obtained.** This is not a complete login success, nor does it prove that pure HTTP is permanently unusable in all environments.

The user subsequently chose Playwright/Chromium WeChat QR login for official manual maintenance, which passed login, full parsing, and Cookie reuse on an isolated server; see [implementation acceptance](yuanbao-manual-qr-login.en.md#wechat-manual-maintenance-rework-and-live-acceptance-2026-10-21). This note preserves the pure-HTTP comparison and is not the current login implementation.

## Scope and environment

- The pure-HTTP login comparison reused the existing `aliyun_wlcb` test checkout and Python runtime, calling only standard-library modules (`urllib.request`, `http.cookiejar`, etc.) without launching Chromium, importing Playwright, or executing page JavaScript. Later, to inspect the specific CAPTCHA challenge, existing Chromium was launched separately to render the official CAPTCHA widget (see below); that display does not count as pure-HTTP login success.
- Each initial trial used a fresh in-memory `CookieJar` without reading QQ credentials or prior browser Cookies; the maintainer scanned the QR code and confirmed on their phone.
- Requests to Yuanbao endpoints used the web client headers `X-Instance-ID: 5` and `X-Source: web`, along with the User-Agent used in the earlier HTTP pre-check. No CAPTCHA success tickets were forged, no security checks were bypassed, and no passwords were submitted.
- Scripts, QR images, and sanitized stage logs were kept only in an isolated diagnostic directory; no existing Cookie, configuration, or service was overwritten, no new dependencies were installed, and no emails or SMS messages were sent.

## QQ path

1. Constructed the Yuanbao QQ OAuth entry point with a client-generated and locally stored nonce, fetching login iframe parameters from the public authorization page. Parameters in this round were QQ login `appid=716027609`, `daid=383`, and third-party app `102115537`.
2. Requested `ptqrshow` to obtain the QR image and paired `qrsig`, computing the polling parameter with the hash33 algorithm from the [official QQ login script](https://qq-web.cdn-go.cn/monorepo/3ea7b82c/ptlogin/js/c_login_2.js); no password check or submission occurred.
3. After the maintainer scanned the code, polling returned `66`, `67`, and `0` in sequence, followed by the native `check_sig` redirect.
4. QQ's `login_jump` returns JavaScript that instructs the parent page to continue authorization rather than completing everything via HTTP 302 redirects. Following the [official QQ authorization page script](https://imgcache.qq.com/c/=/open/connect/widget/pc/login/pt_adapt.js,qlogin_v2.js?v=20181229), the same session submitted the authorization form—including the anti-CSRF parameter derived from `p_skey` and original authorization fields—and validated the nonce, state, and authorization code in Yuanbao's callback.
5. Referencing [Yuanbao's public login business code](https://static.yuanbao.tencent.com/_next/static/chunks/yb_v2_26411.8d1e006b42c4c4a0.js), submitted the QQ authorization code to `/api/joint/login`; requests carrying web client headers returned HTTP 400, error code `57002`, and `safeVerifyTypes=["waterProof"]`, stopping the trial.

During implementation, progress initially stalled on `login_jump`'s script notification and on direct redirect handling from the authorization endpoint; completing both steps enabled reaching Yuanbao's callback. Earlier requests omitting web client headers returned HTTP 200 without a usable login state, leaving subsequent `/api/getuserinfo` calls at 401; those intermediate results were not counted as login success.

Key output:

```text
HTTP_QQ_QR_READY browser_started=false cookie_jar=fresh
HTTP_QQ_POLL 66
HTTP_QQ_POLL 67
HTTP_QQ_POLL 0
HTTP_QQ_AUTHORIZE_REDIRECT_OK
HTTP_QQ_OAUTH_CALLBACK_OK
HTTP_YUANBAO_LOGIN_RESPONSE {"http":400,"error_code":"57002"}
SAFE_VERIFY_TYPES ["waterProof"]
```

## WeChat path

1. Used Yuanbao's WeChat app ID `wx12b75947931a04ec` and `snsapi_login` to open a new authorization session at `open.weixin.qq.com/connect/qrconnect`.
2. Extracted the QR code and polling parameters from the live public page and fetched the original image for the maintainer to scan. The WeChat image in this round was JPEG, so it must not be assumed to be PNG only.
3. Polled `lp.open.weixin.qq.com/connect/l/qrconnect` per the page's implementation, receiving waiting, scanned, and confirmed states; parsed the returned authorization code, visited Yuanbao's callback, and verified the generated nonce and `wechat_login` state.
4. Submitted the WeChat authorization code to Yuanbao's `/api/joint/login`, which likewise returned HTTP 400, error code `57002`, and `waterProof`, stopping the trial.

Key output:

```text
HTTP_WECHAT_QR_READY browser_started=false cookie_jar=fresh
HTTP_WECHAT_POLL 408
HTTP_WECHAT_POLL 404
HTTP_WECHAT_POLL 405
HTTP_WECHAT_OAUTH_CALLBACK_OK
HTTP_YUANBAO_LOGIN_RESPONSE {"http":400,"error_code":"57002"}
HTTP_YUANBAO_SAFE_VERIFICATION ["waterProof"]
HTTP_QR_FAILED YUANBAO_SAFE_VERIFICATION_REQUIRED
```

## Security verification and scope limits

Yuanbao's public frontend hands the `waterProof` path to `SafeWaterwall` / `TencentCaptcha` and waits for the normal verification callback to supply a ticket before continuing. The initial comparison recorded only the verification type without opening the challenge; at the maintainer's request, the actual challenge type was subsequently inspected as documented below. No answers were forged and no CAPTCHA-solving services were used.

### Live CAPTCHA display (2026-10-21)

After the maintainer scanned and confirmed with WeChat again, the pure-HTTP flow completed the OAuth callback and received `57002 / waterProof` from `/api/joint/login`. Using the same HTTP session and the server-returned `safeVerifyCode`, a request to `/api/v5/accountLogic/safeVerify/detail` retrieved the challenge's `waterProofAppid`.

Solely to inspect the challenge UI, existing Playwright/headless Chromium loaded the [official CAPTCHA SDK](https://static.yuanbao.tencent.com/m/lib/TCaptcha.js) inside an isolated page under Yuanbao's origin, instantiating and displaying `TencentCaptcha` in the same way as the public frontend. The isolated page loaded no account profile and reused no existing login Cookies; neither security verification identifiers nor login responses were written to logs.

**The actual challenge displayed was a text-prompted image-selection CAPTCHA**: the prompt read "Select the image that best matches the description" ("选择最符合描述的图片") with the keyword "grapes" ("葡萄"), showing a 2-row × 3-column grid of 6 candidate images with "Refresh" ("换一组") and "Confirm" ("确定") buttons. The UI carried the label "Generated by Hunyuan AI" ("混元 AI 生成"). The screenshot was kept in a locally ignored diagnostic directory and not committed to Git.

```text
HTTP_WECHAT_OAUTH_CALLBACK_OK
HTTP_YUANBAO_SAFE_VERIFICATION ["waterProof"]
CAPTCHA_DETAIL_OK waterProofAppid_present=true
CAPTCHA_SDK_STATE {"ready":true,"result":null,"frameCount":1}
CAPTCHA_IMAGE_CAPTURED
CAPTCHA_INSPECTION_ONLY_NO_ANSWER_NO_LOGIN_SUBMISSION
CAPTCHA_BROWSER_CLOSED
HTTP_QR_FAILED YUANBAO_SAFE_VERIFICATION_REQUIRED
```

No image was selected, "Confirm" was not clicked, no verification ticket was submitted, and no login state was exchanged; the browser was closed right after inspection. This confirmation covers only the WeChat-triggered sample at that time; although QQ returned the same `waterProof` type, its challenge was not opened separately and cannot be assumed identical. CAPTCHA challenges can vary dynamically and this sample must not be treated as permanently fixed.

Comparison notes: QR retrieval and scan authorization worked for both entry points without launching a browser, but this pure-HTTP client could not directly obtain a Yuanbao login state usable by the resolver. Earlier Playwright-based live QQ scanning and full parsing had succeeded—see the [browser QR experiment](yuanbao-manual-qr-login.en.md#root-cause-of-qq-callback-failure-and-control-verification-2026-10-21). These were not strict same-time single-variable controlled tests, so they do not pinpoint whether the trigger was IP, HTTP/TLS fingerprint, unexecuted device scripts, request fields, or another specific factor, nor do they prove that every possible HTTP implementation would fail.

Because no verified login state was obtained, full Go parsing verification with a new Cookie was not run in this round. Ordinary SSH character-QR rendering and expiry refresh also remained unverified; this round displayed raw images fetched over HTTP.

## Artifacts, checks, and cleanup

- `http_qr_probe.py` in the locally ignored directory preserves the pure-HTTP experiment entry point, while `http_probe.py` provides existing page-parameter parsing; QQ JSONP uses restricted literal parsing without executing returned scripts and validates HTTPS and redirect domains.
- `inspect_http_captcha.py` is a helper script in the ignored directory that fetches verification details and launches the official widget only when `--inspect-captcha` is explicitly passed; self-checks for missing or invalid CAPTCHA config and Python syntax compilation passed. It does not answer challenges, call verification submission endpoints, or update Cookies.
- Self-checks covering hash33, initial CSRF values, normal polling callbacks, rejection of malicious callbacks, and rejection of invalid redirect URLs—as well as Python syntax compilation—passed. The failure of the live scan check is a research finding and must not be reported as full login acceptance.
- To avoid repeated scanning, the second half of the QQ flow briefly resumed from a temporary `CookieJar` and state file with `0600` permissions inside the server's isolated diagnostic directory. Private responses inspected during debugging were parsed locally only and never copied into chat or Git.
- After completing the comparison, all temporary `CookieJar`, nonce/OAuth state, and private response files generated in this round were verified deleted. Only diagnostic scripts, expired QR images, and sanitized logs remain; no existing Cookie, configuration, or service was modified, and nothing was committed, pushed, or deployed.
