"""Run the real login worker in a real Chromium against local pages that imitate Yuanbao."""
from __future__ import annotations

import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from runtime import login
from runtime.yuanbao import USER_INFO, load_cookie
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
        self.registered = threading.Event()
        self.refreshed = threading.Event()
        self.qr = fake_qr_png(fake_qr_grid(seed=11))
        self.qr_second = fake_qr_png(fake_qr_grid(seed=22))

    def _frame_html(self) -> str:
        initial_src = "" if self.initial_empty_src else "/connect/qrcode/abc123"
        delay_ms = "400" if self.initial_empty_src else "0"
        return QR_FRAME_TEMPLATE.replace("__INITIAL_SRC__", initial_src).replace("__DELAY_MS__", delay_ms)

    def setup(self, context) -> None:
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
            if os.environ.get("WX_REQUIRE_BROWSER_TESTS"):
                raise AssertionError("Chromium is required but not installed")
            raise unittest.SkipTest("Chromium is not installed; run playwright install chromium")

    def setUp(self) -> None:
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.runtime = Path(self._directory.name)
        self.upstream = FakeYuanbao()
        patcher = patch.object(login, "use_private_browsers", lambda runtime: BROWSERS)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_worker(self, scan_seconds: float = 30, qr_wait_seconds: float = 30) -> threading.Thread:
        thread = threading.Thread(target=lambda: login.run_worker(
            self.runtime, self.upstream.setup, self.upstream.transport(), scan_seconds, qr_wait_seconds))
        thread.start()
        self.addCleanup(thread.join, 60)
        return thread

    def wait_for(self, state: str, qr_seq: int | None = None, timeout: float = 60) -> dict:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            status = login.read_status(self.runtime)
            if status.get("state") == state and (qr_seq is None or status.get("qr_seq") == qr_seq):
                return status
            time.sleep(0.1)
        self.fail(f"login never reached {state} (seq={qr_seq}): {login.read_status(self.runtime)}")

    def assert_qr_cleaned(self, status: dict) -> None:
        self.assertNotIn("qr_text", status)
        self.assertNotIn("qr_png", status)
        self.assertEqual(list((self.runtime / "login").glob("qr-*.png")), [])

    def test_scan_saves_a_usable_login_state(self) -> None:
        thread = self.run_worker()
        status = self.wait_for("qr_ready", qr_seq=1)
        self.assertTrue(Path(status["qr_png"]).is_file())
        self.assertGreater(len(status["qr_text"].splitlines()), 10)
        self.upstream.state = "scanned"
        thread.join(60)
        status = login.read_status(self.runtime)
        self.assertEqual(status["state"], "logged_in")
        self.assert_qr_cleaned(status)
        self.assertEqual(load_cookie(self.runtime), "session=abc")
        self.assertEqual(list((self.runtime / "login").glob(".*")), [])

    def test_registration_confirmation_is_clicked_automatically(self) -> None:
        thread = self.run_worker()
        self.wait_for("qr_ready", qr_seq=1)
        self.upstream.state = "register"
        thread.join(60)
        self.assertTrue(self.upstream.registered.is_set())
        status = login.read_status(self.runtime)
        self.assertEqual(status["state"], "logged_in")
        self.assert_qr_cleaned(status)

    def test_additional_verification_ends_the_login_without_saving(self) -> None:
        thread = self.run_worker()
        self.wait_for("qr_ready", qr_seq=1)
        self.upstream.state = "verify"
        thread.join(60)
        status = login.read_status(self.runtime)
        self.assertEqual((status["state"], status["code"]), ("failed", "LOGIN_VERIFICATION_REQUIRED"))
        self.assert_qr_cleaned(status)
        self.assertEqual(load_cookie(self.runtime), "")

    def test_unscanned_code_times_out_without_saving(self) -> None:
        thread = self.run_worker(scan_seconds=3)
        thread.join(60)
        status = login.read_status(self.runtime)
        self.assertEqual((status["state"], status["code"]), ("failed", "LOGIN_TIMEOUT"))
        self.assert_qr_cleaned(status)
        self.assertEqual(load_cookie(self.runtime), "")

    def test_expired_qr_refreshes_and_replaces_previous_png(self) -> None:
        thread = self.run_worker()
        first = self.wait_for("qr_ready", qr_seq=1)
        first_png = Path(first["qr_png"])
        self.assertTrue(first_png.is_file())
        self.upstream.state = "expired"
        second = self.wait_for("qr_ready", qr_seq=2)
        self.assertTrue(self.upstream.refreshed.is_set())
        second_png = Path(second["qr_png"])
        self.assertNotEqual(first_png, second_png)
        self.assertFalse(first_png.exists())
        self.assertTrue(second_png.is_file())
        self.upstream.state = "scanned"
        thread.join(60)
        status = login.read_status(self.runtime)
        self.assertEqual(status["state"], "logged_in")
        self.assert_qr_cleaned(status)

    def test_phone_cancellation_ends_login_without_saving(self) -> None:
        thread = self.run_worker()
        self.wait_for("qr_ready", qr_seq=1)
        self.upstream.state = "cancelled"
        thread.join(60)
        status = login.read_status(self.runtime)
        self.assertEqual((status["state"], status["code"]), ("failed", "LOGIN_CANCELLED"))
        self.assert_qr_cleaned(status)
        self.assertEqual(load_cookie(self.runtime), "")

    def test_empty_initial_qr_src_waits_until_populated(self) -> None:
        self.upstream = FakeYuanbao(initial_empty_src=True)
        thread = self.run_worker()
        status = self.wait_for("qr_ready", qr_seq=1)
        self.assertTrue(Path(status["qr_png"]).is_file())
        self.upstream.state = "scanned"
        thread.join(60)
        status = login.read_status(self.runtime)
        self.assertEqual(status["state"], "logged_in")
        self.assert_qr_cleaned(status)
        self.assertEqual(load_cookie(self.runtime), "session=abc")


if __name__ == "__main__":
    unittest.main()
