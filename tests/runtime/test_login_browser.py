"""Run the real login worker in a real Chromium against local pages that imitate Yuanbao."""
from __future__ import annotations

import contextlib
import io
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from runtime import login
from runtime.yuanbao import USER_INFO, load_cookie, state_file, write_state
from tests.runtime.qr_fixture import fake_qr_grid, fake_qr_png

REPO_ROOT = Path(__file__).resolve().parents[2]
BROWSERS = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or REPO_ROOT / ".runtime" / "client" / "browsers")

TOP_PAGE = """<!doctype html><meta charset="utf-8"><body>
<button id="login">登录</button>
<div id="choices" hidden><button id="wechat">微信</button></div>
<div id="panel" hidden><h2>微信登录</h2><iframe src="https://open.weixin.qq.com/connect/qrconnect?appid=fixture"></iframe></div>
<button id="register" hidden>同意并注册</button>
<script>
login.onclick = () => { choices.hidden = false; };
wechat.onclick = () => { panel.hidden = false; };
register.onclick = () => { document.cookie = 'session=abc; path=/; Secure'; fetch('/fixture/registered'); };
async function poll() {
  const state = (await (await fetch('/fixture/state')).json()).state;
  if (state === 'scanned') document.cookie = 'session=abc; path=/; Secure';
  if (state === 'register') register.hidden = false;
  if (state === 'verify') await fetch('/api/joint/login', {method: 'POST'});
  setTimeout(poll, 200);
}
poll();
</script>"""

QR_FRAME_TEMPLATE = """<!doctype html><meta charset="utf-8"><body>
<img id="qr" class="qrcode js_qrcode_img" src="__INITIAL_SRC__">
<div id="expired" hidden>二维码已过期<button id="refresh" class="js_refresh_qrcode">刷新</button></div>
<div id="cancelled" class="js_wx_after_cancel" hidden>已取消</div>
<script>
const delayMs = __DELAY_MS__;
if (delayMs > 0) {
  setTimeout(() => { qr.setAttribute('src', '/connect/qrcode/abc123'); }, delayMs);
}
let refreshed = false;
refresh.onclick = () => {
  refreshed = true;
  expired.hidden = true;
  qr.setAttribute('src', '/connect/qrcode/def456');
  fetch('/fixture/refreshed');
};
async function poll() {
  const state = (await (await fetch('/fixture/state')).json()).state;
  if (state === 'expired' && !refreshed) expired.hidden = false;
  if (state === 'cancelled') cancelled.hidden = false;
  setTimeout(poll, 200);
}
poll();
</script></body>"""


def chromium_available() -> bool:
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(BROWSERS)
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as playwright:
            return Path(playwright.chromium.executable_path).is_file()
    except Exception:
        return False


class FakeYuanbao:
    def __init__(self, *, initial_empty_src: bool = False) -> None:
        self.state = "idle"
        self.initial_empty_src = initial_empty_src
        self.context_count = 0
        self.registered = threading.Event()
        self.refreshed = threading.Event()
        self.qr = fake_qr_png(fake_qr_grid(seed=11))
        self.qr_second = fake_qr_png(fake_qr_grid(seed=22))

    def _frame_html(self) -> str:
        initial_src = "" if self.initial_empty_src else "/connect/qrcode/abc123"
        delay_ms = "400" if self.initial_empty_src else "0"
        return QR_FRAME_TEMPLATE.replace("__INITIAL_SRC__", initial_src).replace("__DELAY_MS__", delay_ms)

    def setup(self, context) -> None:
        self.context_count += 1
        context.route("**/*", lambda route: route.abort())
        context.route("https://yuanbao.tencent.com/", lambda route: route.fulfill(
            content_type="text/html; charset=utf-8", body=TOP_PAGE))
        context.route("https://yuanbao.tencent.com/fixture/state", lambda route: route.fulfill(json={"state": self.state}))
        context.route("https://yuanbao.tencent.com/fixture/registered", lambda route: (self.registered.set(), route.fulfill(body="ok")))
        context.route("https://yuanbao.tencent.com/api/joint/login", lambda route: route.fulfill(
            status=400, json={"safeVerifyTypes": [1]}))
        context.route("https://open.weixin.qq.com/connect/qrconnect*", lambda route: route.fulfill(
            content_type="text/html; charset=utf-8", body=self._frame_html()))
        context.route("https://open.weixin.qq.com/fixture/state", lambda route: route.fulfill(json={"state": self.state}))
        context.route("https://open.weixin.qq.com/fixture/refreshed", lambda route: (self.refreshed.set(), route.fulfill(body="ok")))
        context.route("https://open.weixin.qq.com/connect/qrcode/def456", lambda route: route.fulfill(
            content_type="image/png", body=self.qr_second))
        context.route("https://open.weixin.qq.com/connect/qrcode/*", lambda route: route.fulfill(
            content_type="image/png", body=self.qr))

    def transport(self) -> httpx.MockTransport:
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.host == "open.weixin.qq.com":
                body = self.qr_second if request.url.path.endswith("def456") else self.qr
                return httpx.Response(200, content=body, headers={"content-type": "image/png"})
            if str(request.url) == USER_INFO:
                if "session=abc" in request.headers.get("Cookie", ""):
                    return httpx.Response(200, json={"code": 0, "userId": "user-1", "anonUser": {"isAnon": False}})
                return httpx.Response(401, json={})
            raise AssertionError(request.url)

        return httpx.MockTransport(handler)


class LoginBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not chromium_available():
            message = "Chromium is missing from the test browser directory. Follow the README development setup."
            if os.environ.get("WX_REQUIRE_BROWSER_TESTS"):
                raise AssertionError(message)
            raise unittest.SkipTest(message)

    def setUp(self) -> None:
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.runtime = Path(self._directory.name)
        self.upstream = FakeYuanbao()
        patcher = patch.object(login, "use_private_browsers", lambda runtime: BROWSERS)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_worker(self, scan_seconds: float = 30, qr_wait_seconds: float = 30, browser_setup=None) -> threading.Thread:
        self.attempt, launching = login._reserve_attempt(self.runtime)
        self.assertIsNotNone(launching)
        self.addCleanup(launching.release)
        thread = threading.Thread(target=lambda: login.run_worker(
            self.runtime, self.attempt, browser_setup or self.upstream.setup, self.upstream.transport(),
            scan_seconds, qr_wait_seconds))
        thread.start()
        self.addCleanup(thread.join, 60)
        return thread

    def wait_for(self, state: str, qr_seq: int | None = None, timeout: float = 60) -> dict:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            status = login.read_status(self.attempt)
            if status.get("state") == state and (qr_seq is None or status.get("qr_seq") == qr_seq):
                return status
            time.sleep(0.1)
        self.fail(f"login never reached {state} (seq={qr_seq}): {login.read_status(self.attempt)}")

    def assert_qr_cleaned(self, status: dict) -> None:
        self.assertNotIn("qr_text", status)
        self.assertNotIn("qr_png", status)
        self.assertEqual(list(self.attempt.glob("qr-*")), [])

    def test_scan_saves_a_usable_login_state(self) -> None:
        peer_connection_types = []

        def check_login_context(context):
            self.upstream.setup(context)
            if os.name == "nt":
                page = context.new_page()
                page.goto("data:text/html,<title>Login context probe</title>")
                peer_connection_types.extend(page.evaluate(
                    "[typeof globalThis.RTCPeerConnection, typeof globalThis.webkitRTCPeerConnection]"))
                page.close()

        thread = self.run_worker(browser_setup=check_login_context)
        self.wait_for("qr_ready", qr_seq=1)
        if os.name == "nt":
            self.assertEqual(peer_connection_types, ["undefined", "undefined"])
        self.assertTrue((self.attempt / "qr-1.png").is_file())
        self.assertGreater(len((self.attempt / "qr-1.txt").read_text(encoding="utf-8").splitlines()), 10)
        self.upstream.state = "scanned"
        thread.join(60)
        status = login.read_status(self.attempt)
        self.assertEqual(status["state"], "logged_in")
        self.assert_qr_cleaned(status)
        self.assertEqual(load_cookie(self.runtime), "session=abc")
        self.assertEqual(list(self.attempt.glob(".*")), [])

    def test_foreground_displays_the_code_before_finishing_the_scan(self) -> None:
        upstream = self.upstream

        class Terminal(io.StringIO):
            def isatty(self) -> bool:
                return True

            def flush(self) -> None:
                if "qr_text:\n" in self.getvalue():
                    upstream.state = "scanned"

        real_worker = login.run_worker

        def worker(runtime, attempt, *, on_qr):
            self.attempt = attempt
            return real_worker(runtime, attempt, upstream.setup, upstream.transport(), scan_seconds=10, on_qr=on_qr)

        output = Terminal()
        with (contextlib.redirect_stdout(output), patch.object(login, "ensure_chromium"),
              patch.object(login, "run_worker", side_effect=worker)):
            code = login.start(self.runtime, foreground=True)
        self.assertEqual(code, login.EXIT_OK)
        self.assertLess(output.getvalue().index("LOGIN_QR_READY"), output.getvalue().index("LOGIN_OK"))
        self.assertIn(f"LOGIN_ID {self.attempt.name}", output.getvalue())
        self.assertEqual(load_cookie(self.runtime), "session=abc")
        self.assert_qr_cleaned(login.read_status(self.attempt))

    @unittest.skipUnless(os.name == "nt", "Windows replacement sharing rules")
    def test_scan_reports_success_while_a_reader_holds_progress(self) -> None:
        thread = self.run_worker()
        self.wait_for("qr_ready", qr_seq=1)
        with (self.attempt / "status.json").open(encoding="utf-8"):
            self.upstream.state = "scanned"
            thread.join(10)
            self.assertFalse(thread.is_alive())
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = login.wait(self.runtime, self.attempt.name, 1)
        self.assertEqual(code, login.EXIT_OK)
        self.assertEqual(output.getvalue().strip(), "LOGIN_OK")
        self.assertEqual(load_cookie(self.runtime), "session=abc")

    def test_save_failure_reports_failure_and_preserves_the_previous_state(self) -> None:
        write_state(self.runtime, {"cookies": [{"name": "session", "value": "old-fixture",
                                               "domain": "yuanbao.tencent.com", "path": "/", "expires": -1}]})
        previous_state = state_file(self.runtime).read_bytes()
        with patch.object(login, "write_state", side_effect=PermissionError("private path")):
            thread = self.run_worker()
            self.wait_for("qr_ready", qr_seq=1)
            self.upstream.state = "scanned"
            thread.join(10)
            self.assertFalse(thread.is_alive())
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = login.wait(self.runtime, self.attempt.name, 1)
        self.assertEqual(code, login.EXIT_FAILED)
        self.assertIn("LOGIN_FAILED LOGIN_STATE_SAVE_FAILED", output.getvalue())
        self.assertNotIn("private path", output.getvalue())
        self.assertEqual(state_file(self.runtime).read_bytes(), previous_state)
        self.assertEqual(self.upstream.context_count, 1)

    def test_registration_confirmation_is_clicked_automatically(self) -> None:
        thread = self.run_worker()
        self.wait_for("qr_ready", qr_seq=1)
        self.upstream.state = "register"
        thread.join(60)
        self.assertTrue(self.upstream.registered.is_set())
        status = login.read_status(self.attempt)
        self.assertEqual(status["state"], "logged_in")
        self.assert_qr_cleaned(status)

    def test_additional_verification_ends_the_login_without_saving(self) -> None:
        write_state(self.runtime, {"cookies": [{"name": "session", "value": "old-fixture",
                                               "domain": "yuanbao.tencent.com", "path": "/", "expires": -1}]})
        previous_state = state_file(self.runtime).read_bytes()
        thread = self.run_worker()
        self.wait_for("qr_ready", qr_seq=1)
        self.upstream.state = "verify"
        thread.join(60)
        status = login.read_status(self.attempt)
        self.assertEqual((status["state"], status["code"]), ("failed", "LOGIN_VERIFICATION_REQUIRED"))
        self.assertEqual(self.upstream.context_count, login.MAX_LOGIN_ATTEMPTS)
        self.assert_qr_cleaned(status)
        self.assertEqual(state_file(self.runtime).read_bytes(), previous_state)
        self.assertEqual(load_cookie(self.runtime), "session=old-fixture")

    def test_retries_failed_login_and_can_scan_new_qr(self) -> None:
        original_setup = self.upstream.setup

        def setup(context) -> None:
            if self.upstream.context_count:
                self.upstream.state = "idle"
            original_setup(context)

        self.upstream.setup = setup
        thread = self.run_worker()
        self.wait_for("qr_ready", qr_seq=1)
        self.upstream.state = "verify"
        self.wait_for("qr_ready", qr_seq=2)
        self.upstream.state = "scanned"
        thread.join(60)
        self.assertEqual(login.read_status(self.attempt)["state"], "logged_in")
        self.assertEqual(self.upstream.context_count, 2)
        self.assertEqual(load_cookie(self.runtime), "session=abc")

    def test_qr_unavailable_twice_then_wait_delivers_qr(self) -> None:
        original_wait = login._wait_for_login

        def wait_for_login(*args, **kwargs) -> None:
            if self.upstream.context_count < 3:
                raise login.LoginFailure("LOGIN_QR_UNAVAILABLE")
            original_wait(*args, **kwargs)

        with patch.object(login, "_wait_for_login", side_effect=wait_for_login):
            thread = self.run_worker()
            self.wait_for("qr_ready", qr_seq=1)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = login.wait(self.runtime, self.attempt.name, 1)
            self.assertEqual(code, login.EXIT_NEW_QR)
            self.assertIn("LOGIN_QR_READY", output.getvalue())
            self.upstream.state = "scanned"
            thread.join(60)
        self.assertEqual(login.read_status(self.attempt)["state"], "logged_in")
        self.assertEqual(self.upstream.context_count, 3)

    def test_unscanned_code_times_out_without_saving(self) -> None:
        thread = self.run_worker(scan_seconds=3)
        thread.join(60)
        status = login.read_status(self.attempt)
        self.assertEqual((status["state"], status["code"]), ("failed", "LOGIN_TIMEOUT"))
        self.assert_qr_cleaned(status)
        self.assertEqual(load_cookie(self.runtime), "")

    def test_expired_qr_refreshes_and_replaces_previous_png(self) -> None:
        thread = self.run_worker()
        self.wait_for("qr_ready", qr_seq=1)
        first_png = self.attempt / "qr-1.png"
        self.assertTrue(first_png.is_file())
        self.upstream.state = "expired"
        self.wait_for("qr_ready", qr_seq=2)
        self.assertTrue(self.upstream.refreshed.is_set())
        second_png = self.attempt / "qr-2.png"
        self.assertNotEqual(first_png, second_png)
        self.assertFalse(first_png.exists())
        self.assertTrue(second_png.is_file())
        self.upstream.state = "scanned"
        thread.join(60)
        status = login.read_status(self.attempt)
        self.assertEqual(status["state"], "logged_in")
        self.assert_qr_cleaned(status)

    def test_phone_cancellation_ends_login_without_saving(self) -> None:
        thread = self.run_worker()
        self.wait_for("qr_ready", qr_seq=1)
        self.upstream.state = "cancelled"
        thread.join(60)
        status = login.read_status(self.attempt)
        self.assertEqual((status["state"], status["code"]), ("failed", "LOGIN_CANCELLED"))
        self.assert_qr_cleaned(status)
        self.assertEqual(load_cookie(self.runtime), "")

    def test_empty_initial_qr_src_waits_until_populated(self) -> None:
        self.upstream = FakeYuanbao(initial_empty_src=True)
        thread = self.run_worker()
        self.wait_for("qr_ready", qr_seq=1)
        self.assertTrue((self.attempt / "qr-1.png").is_file())
        self.upstream.state = "scanned"
        thread.join(60)
        status = login.read_status(self.attempt)
        self.assertEqual(status["state"], "logged_in")
        self.assert_qr_cleaned(status)
        self.assertEqual(load_cookie(self.runtime), "session=abc")


if __name__ == "__main__":
    unittest.main()
