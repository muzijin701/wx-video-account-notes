# ADR 0009: Resolve share links locally with a per-user Yuanbao login

Status: Accepted (2026-11-30), implementation pending. Supersedes [ADR 0003](0003-resolver-ownership.md), [ADR 0004](0004-self-deployed-browser-login.md) and [ADR 0005](0005-manual-wechat-cookie-maintenance.md) once implemented.

## Decision

Remove the resolver server and the client/server split. The plugin performs video resolution itself with the user's own Yuanbao login, as the [reference downloader](https://github.com/muzijin701/wechat-channels-downloader) already does: one Yuanbao request returns the playable URL, and one Channels request returns the media addresses and metadata. The maintainer-run default resolver, the self-deployed resolver, its access key and the `WX_VIDEO_ACCOUNT_RESOLVE_*` overrides are deleted, with no fallback. Existing installations of the old versions continue to use `muzijin701/remote-resolver-legacy` and whatever server the maintainer keeps running. The "client" qualifier on the Skill and plugin package is dropped, since nothing else exists to contrast it with.

### Login state and validity

Before each resolution, check the saved Yuanbao login state with Yuanbao's user-info endpoint. A missing state, a 401 response or an anonymous identity starts a Yuanbao login; network and upstream errors never count as expiry and never discard the saved state. A valid state is reused with plain HTTP requests, so ordinary resolution launches no browser. Whether the state survives indefinitely without a page-driven refresh is unverified; if it expires early in practice, resolution may first refresh it with the saved browser session before asking for a scan.

Keep the state inside the Skill's private runtime directory so the package stays portable and clean: updating or removing the plugin discards it, and each Agent host with its own installation logs in separately. It is never written into note materials, `raw.json`, logs or Git. A non-blocking file lock allows one login at a time; a second session is told that a login is already in progress.

### Login flow

Drive a Playwright-managed headless Chromium to Yuanbao's native WeChat login. The flow clicks Yuanbao's agreement and registration confirmations automatically and skips optional phone-binding steps. It shows no extra agreement notice and asks no question: the user's only action is scanning the QR code and confirming on the phone. Additional verification, an unknown page change, cancellation or the three-minute scan timeout end the login and leave any previous state untouched.

An agent host usually returns a command's output only when the command ends, so a single blocking command cannot show a QR code while waiting for the scan. Login therefore has three steps. Resolution that finds the state invalid starts a background login process, which exits the command with a distinct "login required" status as soon as the QR code exists. The agent presents the QR code in the conversation as an image file path plus a Unicode block rendering that also works in terminal-only hosts; it does not open a desktop image viewer. The agent then runs a wait command that blocks until login succeeds or times out, and reruns resolution on success. Whether the background process survives each host's tool-call cleanup must be tested; if it does not, fall back to one blocking command.

### Browser

Download Chromium only the first time a login is needed, on every platform, into the private runtime. It is not part of the first-run bootstrap, and users who never need to log in never download it. When Linux system libraries are missing, report what is missing rather than escalating privileges.

### Verification and release

Test the login flow with a real Chromium against local fixture pages that imitate Yuanbao's login, and resolution with a mocked HTTP transport; see [ADR 0002](0002-test-strategy.md). A real WeChat scan stays a manual acceptance check. This is a breaking change released as `0.3.0`.

## Trade-offs

This removes the shared 30 requests per minute quota, the public plaintext HTTP hop, the redistributed access key, and the maintainer's role in cookie upkeep, at the cost of a one-time WeChat scan per installation and per expiry. A change in Yuanbao's private interface now needs a plugin release rather than a server fix. Chromium adds roughly 150–200 MB on first login, and CI must download it. Playwright documents macOS 14 or later for its Chromium; the supported platforms otherwise stay as they are.
