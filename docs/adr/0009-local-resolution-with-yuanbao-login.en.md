# ADR 0009: Resolve share links locally with a per-user Yuanbao login

[简体中文](0009-local-resolution-with-yuanbao-login.md)

Status: Accepted and implemented (2026-11-30). Replaces the retired remote-resolver and server-side Yuanbao login decisions (previously ADRs 0003–0005, preserved in Git history).

## Decision

Remove the resolver server and the client/server split. The plugin performs video resolution itself with the user's own Yuanbao login, as the [reference downloader](https://github.com/muzijin701/wechat-channels-downloader) already does: one Yuanbao request returns the playable URL, and one Channels request returns the media addresses and metadata. The maintainer-run default resolver, the self-deployed resolver, its access key and the `WX_VIDEO_ACCOUNT_RESOLVE_*` overrides are deleted, with no fallback. Existing installations of the old versions continue to use `muzijin701/remote-resolver-legacy` and whatever server the maintainer keeps running. The "client" qualifier on the Skill and plugin package is dropped, since nothing else exists to contrast it with.

### Login state and validity

Before each resolution, check the saved Yuanbao login state with Yuanbao's user-info endpoint. A missing state, a 401 response or an anonymous identity starts a Yuanbao login; network and upstream errors never count as expiry and never discard the saved state. A valid state is reused with plain HTTP requests, so ordinary resolution launches no browser. Whether the state survives indefinitely without a page-driven refresh is unverified; if it expires early in practice, resolution may first refresh it with the saved browser session before asking for a scan.

Keep the state inside the Skill's private runtime directory so the package stays portable and clean: updating or removing the plugin discards it, and each Agent host with its own installation logs in separately. It is never written into note materials, `raw.json`, logs or Git. A non-blocking file lock allows one login at a time; a second session is told that a login is already in progress.

### Login flow

Drive a Playwright-managed headless Chromium to Yuanbao's native WeChat login. The flow clicks Yuanbao's agreement and registration confirmations automatically and skips optional phone-binding steps. It shows no extra agreement notice and asks no question: the user's only action is scanning the QR code and confirming on the phone. As revised on 2026-11-30, retry up to three attempts on a recognized retryable login failure, including additional verification, with a fresh context and a new QR when needed; after exhaustion report a concise failure without exposing internal login details. Cancellation, an unknown page change and the three-minute scan timeout end the login; all failures leave any previous state untouched. Retrying cannot guarantee that an upstream security challenge will clear.

An agent host usually returns a command's output only when the command ends. Resolution starts a background login worker and returns a distinct status as soon as the QR code exists. The agent presents the QR using the [host's display path](#first-run-experience-revision), waits for the result, and reruns resolution after success. Verify that the worker survives each host's tool-call cleanup.

### Login progress and completion

On Windows, briefly retry writes to login progress and to newly verified Yuanbao login state when a concurrent reader temporarily prevents the write. Keep the current login attempt, its QR code if available, and its original scan deadline.

If the process cannot replace the progress file at completion, it writes the result to a separate fallback file. The Agent resumes the original link after confirmed success. If the save is known to have failed, preserve the previously saved state and report the save failure. If the save outcome cannot be established, report that the login result could not be confirmed and let the user decide whether to retry.

### Login identifiers and recovery

Starting a login returns its identifier. If a login is already in progress for the Skill, the start command returns the active login's identifier. The wait command requires an identifier and prompts for it when omitted. It follows the identified login through QR refreshes, automatic retries and completion. A later login has its own progress and result.

Remove the QR code when the login ends. Keep the result locally for 10 minutes after completion so the Agent can query that login by its identifier. The result records success or failure and the error category when applicable. If a worker exits without reporting a result, the first command that detects its exit records an unknown result and starts the same retention window. Later queries return the stored result until it expires.

If login state is temporarily inaccessible because of Windows file sharing, briefly retry reading it. A persistent read error or malformed saved state stops resolution, preserves the file and lets the user decide whether to sign in again. Validate cookie fields before sending a request. Report request failures without including library errors that can contain credentials.

If the background process disappears and the result is unknown, the agent reports that the login result could not be confirmed. If the user chooses to retry, the agent starts a new login and presents its QR code.

### Browser

Obtain Playwright's Chromium on demand in the private runtime. Login uses outbound HTTPS and Playwright's pipe transport. On Windows, disable WebRTC peer connections inside the login context. The Yuanbao page otherwise opened an mDNS listener and triggered a firewall prompt even in Headless Shell. This lets existing installations keep their browser build. Verify first login on a clean desktop with default firewall settings. When Linux system libraries are missing, report what is missing.

### Verification and release

Test the login flow with a real Chromium against local fixture pages that imitate Yuanbao's login, and resolution with a mocked HTTP transport; see [ADR 0002](0002-test-strategy.en.md). A real WeChat scan stays a manual acceptance check. This is a breaking change released as `0.3.0`.

### First-run experience revision

The agent uses the host's interface information to show the PNG in desktop chat or the character QR in a terminal. When the host does not identify the interface, the agent opens a user-visible local terminal if available. This terminal displays the current QR for the same login identifier, updates when the code refreshes, and closes when the login ends. If a visible local terminal is unavailable, the agent tries the PNG in the current conversation and reports if the code cannot be shown.

The agent starts the login, waits for the result, and resumes the original link after success. The user scans the code and confirms on the phone. On Windows, the background worker continues after the start command returns and runs without a console window. Only the QR display fallback opens a visible terminal. Verify first login on a clean Windows installation with default firewall settings, where scanning and phone confirmation are the only user actions.

## Considered Options

- **Maintainer-hosted default and self-deployed HTTP resolver (formerly ADR 0003)**: dropped because it introduced a shared quota, a plaintext public HTTP hop, a redistributed access key, and maintainer Cookie upkeep.
- **Automated server-side QQ password login with QQ Mail notifications (formerly ADR 0004)**: dropped because cloud QQ logins triggered verification challenges and failed cloud acceptance.
- **Manual SSH WeChat QR Cookie maintenance on a self-deployed Linux server (formerly ADR 0005)**: dropped once link resolution moved onto the user's machine with per-user Yuanbao login.

## Trade-offs

Local resolution removes the shared quota, the public plaintext HTTP hop, the redistributed access key, and the maintainer's role in cookie upkeep. Users scan once per installation and again when login expires. Yuanbao interface changes require a plugin release. The first login and CI need a download of Chromium. Playwright documents support for Chromium on macOS 14 or later.
