"""Yuanbao WeChat QR login for agent sessions.

``start`` launches a detached worker that holds a headless Chromium and returns as soon as the
QR code exists; ``wait`` blocks until the user has scanned it. Nothing here prints cookies,
page text or raw browser errors.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urljoin, urlsplit

from runtime import qr
from runtime._lock import FileLock
from runtime.browser import MISSING_LIBRARIES, ensure_chromium, use_private_browsers
from runtime.platform import runtime_root
from runtime.yuanbao import (
    YUANBAO,
    check_login,
    cookie_header,
    login_dir,
    write_state,
)

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_LOGIN_REQUIRED = 20  # a QR code is waiting to be scanned
EXIT_NEW_QR = 21  # the QR code was refreshed; show the new one and wait again
EXIT_NO_LOGIN = 22
EXIT_STILL_WAITING = 23

SCAN_SECONDS = 180
QR_WAIT_SECONDS = 60
POLL_SECONDS = 1.0

MESSAGES = {
    "LOGIN_TIMEOUT": "等待扫码超时，请重新登录。",
    "LOGIN_QR_UNAVAILABLE": "未能取得微信登录二维码，请检查网络后重试。",
    "LOGIN_PAGE_UNAVAILABLE": "未等到元宝的微信登录界面，请检查网络或稍后重试。",
    "LOGIN_CANCELLED": "手机端已取消登录，请重新登录。",
    "LOGIN_REJECTED": "本次登录被元宝拒绝，请重新登录。",
    "LOGIN_VERIFICATION_REQUIRED": "元宝要求额外安全验证，当前无法继续，请稍后重试。",
    "LOGIN_PAGE_CHANGED": "元宝登录页面发生变化，无法继续。",
    "LOGIN_STATUS_UNKNOWN": "无法确认元宝登录结果，请稍后重试。",
    "LOGIN_STATE_UNUSABLE": "登录已完成，但保存的登录态未通过校验，请重新登录。",
    "LOGIN_BROWSER_MISSING_LIBRARIES": MISSING_LIBRARIES,
    "LOGIN_BROWSER_UNAVAILABLE": "无法准备 Chromium 或启动登录进程，请检查网络和运行环境后重试。",
    "LOGIN_FLOW_FAILED": "元宝登录流程失败，请稍后重试。",
    "LOGIN_WORKER_EXITED": "登录进程意外退出，请重新登录。",
}


class LoginFailure(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


# ---- status file -----------------------------------------------------------------------------

def _status_path(runtime_path: Path) -> Path:
    return login_dir(runtime_path) / "status.json"


def _delivered_path(runtime_path: Path) -> Path:
    return login_dir(runtime_path) / "delivered"


def _lock(runtime_path: Path) -> FileLock:
    return FileLock(login_dir(runtime_path) / "login.lock")


def _launch_lock(runtime_path: Path) -> FileLock:
    return FileLock(login_dir(runtime_path) / "launch.lock")


def read_status(runtime_path: Path) -> dict[str, Any]:
    try:
        value = json.loads(_status_path(runtime_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(prefix=".tmp-", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            json.dump(value, output, ensure_ascii=False)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _cleanup_qr_files(runtime_path: Path) -> None:
    for old in login_dir(runtime_path).glob("qr-*.png"):
        old.unlink(missing_ok=True)


def _clear_login_files(runtime_path: Path) -> None:
    directory = login_dir(runtime_path)
    for name in ("status.json", "delivered"):
        (directory / name).unlink(missing_ok=True)
    _cleanup_qr_files(runtime_path)


def _delivered(runtime_path: Path) -> int:
    try:
        return int(_delivered_path(runtime_path).read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return 0


# ---- worker ----------------------------------------------------------------------------------

def _qr_source(frame_image) -> str:
    source = urljoin("https://open.weixin.qq.com/", frame_image.get_attribute("src") or "")
    target = urlsplit(source)
    if (target.scheme != "https" or target.hostname != "open.weixin.qq.com" or target.username
            or target.password or target.port not in (None, 443)
            or not target.path.startswith("/connect/qrcode/")):
        raise LoginFailure("LOGIN_PAGE_CHANGED")
    return source


def _open_wechat_login(page, error_types: tuple[type[BaseException], ...]) -> None:
    deadline = time.monotonic() + 15
    while not page.get_by_text("微信登录", exact=True).is_visible():
        if time.monotonic() >= deadline:
            raise LoginFailure("LOGIN_PAGE_UNAVAILABLE")
        try:
            if page.get_by_text("微信", exact=True).is_visible():
                page.get_by_text("微信", exact=True).click(timeout=500)
            else:
                page.get_by_role("button", name="登录", exact=True).click(timeout=500)
        except error_types:
            # An automatically opened dialog can cover the button while the click is retried.
            pass
        page.wait_for_timeout(100)


def _signed_in(context, client) -> bool | None:
    """True when the browser session is signed in, False when not, None when unclear."""
    cookie = cookie_header({"cookies": context.cookies()})
    if not cookie:
        return False
    try:
        return check_login(client, cookie)
    except RuntimeError:
        return None


def _finish(context, runtime_path: Path, client) -> None:
    state = context.storage_state(indexed_db=True)
    cookie = cookie_header(state)
    try:
        usable = bool(cookie) and check_login(client, cookie)
    except RuntimeError:
        usable = False
    if not usable:
        raise LoginFailure("LOGIN_STATE_UNUSABLE")
    write_state(runtime_path, state)


def _wait_for_login(context, page, client, runtime_path: Path, status: dict[str, Any],
                    publish: Callable[[], None], scan_seconds: float, qr_wait_seconds: float) -> None:
    started = time.monotonic()
    scan_deadline: float | None = None
    displayed = ""
    next_check = 0.0
    unclear = 0
    failure = ""

    def received(response) -> None:
        nonlocal failure
        target = urlsplit(response.url)
        if target.hostname == "yuanbao.tencent.com" and target.path == "/api/joint/login" and response.status >= 400:
            failure = "LOGIN_REJECTED"
            try:
                if response.json().get("safeVerifyTypes"):
                    failure = "LOGIN_VERIFICATION_REQUIRED"
            except Exception:
                pass

    page.on("response", received)
    try:
        while True:
            now = time.monotonic()
            if scan_deadline is None and now - started > qr_wait_seconds:
                raise LoginFailure("LOGIN_QR_UNAVAILABLE")
            if scan_deadline is not None and now >= scan_deadline:
                raise LoginFailure("LOGIN_TIMEOUT")
            if page.is_closed():
                raise LoginFailure("LOGIN_CANCELLED")
            if failure:
                raise LoginFailure(failure)
            if now >= next_check:
                signed_in = _signed_in(context, client)
                if signed_in:
                    _finish(context, runtime_path, client)
                    return
                unclear = unclear + 1 if signed_in is None else 0
                if unclear >= 8:
                    raise LoginFailure("LOGIN_STATUS_UNKNOWN")
                next_check = now + 2
            for frame in page.frames:
                host = urlsplit(frame.url).hostname or ""
                if any(host == suffix or host.endswith("." + suffix) for suffix in ("captcha.qq.com", "captcha.qcloud.com")):
                    raise LoginFailure("LOGIN_VERIFICATION_REQUIRED")
                if host != "open.weixin.qq.com":
                    continue
                if frame.locator(".js_wx_after_cancel:visible").count():
                    raise LoginFailure("LOGIN_CANCELLED")
                image = frame.locator("img.qrcode.js_qrcode_img:visible").first
                if image.count():
                    raw_src = (image.get_attribute("src") or "").strip()
                    if not raw_src:
                        continue
                    source = _qr_source(image)
                    if source != displayed:
                        try:
                            response = client.get(source)
                        except Exception:
                            raise LoginFailure("LOGIN_QR_UNAVAILABLE") from None
                        body = response.content
                        if response.status_code != 200 or len(body) > 1_000_000:
                            raise LoginFailure("LOGIN_QR_UNAVAILABLE")
                        try:
                            grid = qr.module_grid(body)
                        except RuntimeError:
                            raise LoginFailure("LOGIN_PAGE_CHANGED") from None
                        sequence = int(status.get("qr_seq", 0)) + 1
                        png = login_dir(runtime_path) / f"qr-{sequence}.png"
                        qr.render_png(grid, png)
                        for old in login_dir(runtime_path).glob("qr-*.png"):
                            if old != png:
                                old.unlink(missing_ok=True)
                        status.update(state="qr_ready", qr_seq=sequence, qr_png=str(png), qr_text=qr.render_text(grid))
                        publish()
                        displayed = source
                        if scan_deadline is None:
                            scan_deadline = time.monotonic() + scan_seconds
                expired = frame.get_by_text(re.compile(r"二维码已(?:过期|失效)|二维码过期"))
                if any(item.is_visible() for item in expired.all()):
                    refresh = frame.locator(".js_refresh_qrcode:visible, .js_web_qrcode_reload:visible").first
                    if not refresh.count():
                        raise LoginFailure("LOGIN_TIMEOUT")
                    refresh.click(timeout=3000)
                    displayed = ""
            registration = page.get_by_role("button", name=re.compile(r"^(同意并注册|注册并登录|同意并登录)$"))
            if registration.count() and registration.first.is_visible():
                registration.first.click(timeout=5000)
            binding = page.get_by_text(re.compile(r"^跳过[，,、\s]*直接登录$"))
            if binding.count() and binding.first.is_visible():
                binding.first.click(timeout=3000)
            page.wait_for_timeout(250)
    finally:
        page.remove_listener("response", received)


def run_worker(runtime_path: Path, browser_setup: Callable[[Any], None] | None = None, transport=None,
               scan_seconds: float = SCAN_SECONDS, qr_wait_seconds: float = QR_WAIT_SECONDS) -> int:
    lock = _lock(runtime_path)
    if not lock.acquire():
        return EXIT_FAILED
    status: dict[str, Any] = {"state": "starting", "qr_seq": 0, "pid": os.getpid()}

    def publish() -> None:
        status["updated"] = time.time()
        _write_json(_status_path(runtime_path), status)

    try:
        publish()
        try:
            use_private_browsers(runtime_path)
            import httpx
            from playwright.sync_api import Error, sync_playwright

            with httpx.Client(timeout=30, follow_redirects=False, transport=transport) as client, \
                    sync_playwright() as playwright:
                browser = playwright.chromium.launch(channel="chromium", headless=True,
                                                     ignore_default_args=["--enable-logging"])
                try:
                    context = browser.new_context(locale="zh-CN")
                    if browser_setup:
                        browser_setup(context)
                    page = context.new_page()
                    page.set_default_timeout(5000)
                    page.goto(YUANBAO, wait_until="domcontentloaded", timeout=45_000)
                    _open_wechat_login(page, (Error,))
                    _wait_for_login(context, page, client, runtime_path, status, publish,
                                    scan_seconds, qr_wait_seconds)
                finally:
                    browser.close()
                    _cleanup_qr_files(runtime_path)
            status.update(state="logged_in")
        except LoginFailure as failure:
            status.update(state="failed", code=failure.code)
        except Exception as error:
            text = str(error)
            missing = "shared libraries" in text or "missing dependencies" in text
            status.update(state="failed", code="LOGIN_BROWSER_MISSING_LIBRARIES" if missing else "LOGIN_FLOW_FAILED")
        if status["state"] == "failed":
            status["message"] = MESSAGES.get(status["code"], MESSAGES["LOGIN_FLOW_FAILED"])
        if status["state"] != "qr_ready":
            status.pop("qr_text", None)
            status.pop("qr_png", None)
        publish()
        return EXIT_OK if status["state"] == "logged_in" else EXIT_FAILED
    finally:
        _cleanup_qr_files(runtime_path)
        lock.release()


# ---- commands --------------------------------------------------------------------------------

def _worker_running(runtime_path: Path) -> bool:
    lock = _lock(runtime_path)
    if lock.acquire():
        lock.release()
        return False
    return True


def _launch_running(runtime_path: Path) -> bool:
    lock = _launch_lock(runtime_path)
    if lock.acquire():
        lock.release()
        return False
    return True


def _spawn_worker(runtime_path: Path, skill_root: Path) -> None:
    directory = login_dir(runtime_path)
    directory.mkdir(parents=True, exist_ok=True)
    environment = {**os.environ, "PYTHONPATH": str(skill_root)}
    command = [sys.executable, "-X", "utf8", "-m", "runtime.login", "worker", "--skill-root", str(skill_root)]
    options: dict[str, Any] = dict(
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        cwd=skill_root,
        env=environment,
    )
    if os.name == "nt":
        flags = (subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
                 | getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            subprocess.Popen(command, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, **options)
        except OSError:
            subprocess.Popen(command, creationflags=flags, **options)
    else:
        subprocess.Popen(command, start_new_session=True, **options)


def _show_qr(runtime_path: Path, status: dict[str, Any]) -> None:
    sequence = int(status.get("qr_seq", 0))
    _delivered_path(runtime_path).write_text(str(sequence), encoding="utf-8")
    print("LOGIN_QR_READY")
    print("请把下面的二维码展示给用户，让用户用微信扫码并在手机上确认；二维码约 3 分钟内有效。")
    print(f"qr_png: {status.get('qr_png', '')}")
    print("qr_text:")
    print(status.get("qr_text", ""))
    print("用户扫码后运行登录等待命令（login wait）。")


def _print_failure(status: dict[str, Any]) -> None:
    code = str(status.get("code", "LOGIN_FLOW_FAILED"))
    print(f"LOGIN_FAILED {code}")
    print(MESSAGES.get(code, MESSAGES["LOGIN_FLOW_FAILED"]))


def _handle_worker_exit(runtime_path: Path) -> int:
    status = read_status(runtime_path)
    state = status.get("state")
    if state == "logged_in":
        print("LOGIN_OK")
        return EXIT_OK
    if state == "failed":
        _print_failure(status)
        return EXIT_FAILED
    _print_failure({"code": "LOGIN_WORKER_EXITED"})
    return EXIT_FAILED


def start(runtime_path: Path, skill_root: Path | None = None, wait_seconds: float = QR_WAIT_SECONDS + 30,
          spawn: Callable[[Path, Path], None] = _spawn_worker) -> int:
    """Begin a login and return once a QR code is ready (or the login ended)."""
    skill_root = skill_root or runtime_path.parents[1]
    launch_lock = _launch_lock(runtime_path)
    if not launch_lock.acquire():
        print("LOGIN_IN_PROGRESS")
        print("已有登录正在准备，请稍候再运行登录等待命令（login wait）。")
        return EXIT_STILL_WAITING
    try:
        return _start_locked(runtime_path, skill_root, wait_seconds, spawn)
    finally:
        launch_lock.release()


def _start_locked(runtime_path: Path, skill_root: Path, wait_seconds: float,
                  spawn: Callable[[Path, Path], None]) -> int:
    if _worker_running(runtime_path):
        status = read_status(runtime_path)
        if status.get("state") == "qr_ready":
            _show_qr(runtime_path, status)
            return EXIT_LOGIN_REQUIRED
        print("LOGIN_IN_PROGRESS")
        print("已有登录正在进行，请稍候再运行登录等待命令（login wait）。")
        return EXIT_STILL_WAITING
    _clear_login_files(runtime_path)
    _write_json(_status_path(runtime_path), {"state": "starting"})
    try:
        ensure_chromium(runtime_path)
        spawn(runtime_path, skill_root)
    except (RuntimeError, OSError):
        _write_json(_status_path(runtime_path), {"state": "failed", "code": "LOGIN_BROWSER_UNAVAILABLE"})
        _print_failure({"code": "LOGIN_BROWSER_UNAVAILABLE"})
        return EXIT_FAILED
    deadline = time.monotonic() + wait_seconds
    while time.monotonic() < deadline:
        status = read_status(runtime_path)
        state = status.get("state")
        if state == "qr_ready":
            _show_qr(runtime_path, status)
            return EXIT_LOGIN_REQUIRED
        if state == "logged_in":
            print("LOGIN_OK")
            return EXIT_OK
        if state == "failed":
            _print_failure(status)
            return EXIT_FAILED
        if state and not _worker_running(runtime_path) and (state != "starting" or status.get("pid")):
            return _handle_worker_exit(runtime_path)
        time.sleep(POLL_SECONDS)
    _print_failure({"code": "LOGIN_QR_UNAVAILABLE"})
    return EXIT_FAILED


def wait(runtime_path: Path, timeout: float = SCAN_SECONDS + 30) -> int:
    """Block until the user has scanned the QR code, the QR code changes, or the login ends."""
    deadline = time.monotonic() + timeout
    while True:
        status = read_status(runtime_path)
        state = status.get("state")
        if _launch_running(runtime_path) and not _worker_running(runtime_path):
            if time.monotonic() >= deadline:
                print("LOGIN_WAITING")
                print("仍在准备登录，请再次运行登录等待命令（login wait）。")
                return EXIT_STILL_WAITING
            time.sleep(POLL_SECONDS)
            continue
        if not state:
            print("LOGIN_NOT_STARTED")
            print("没有正在进行的登录，请先运行登录启动命令（login start）。")
            return EXIT_NO_LOGIN
        if state == "logged_in":
            print("LOGIN_OK")
            return EXIT_OK
        if state == "failed":
            _print_failure(status)
            return EXIT_FAILED
        if not _worker_running(runtime_path):
            return _handle_worker_exit(runtime_path)
        if state == "qr_ready" and int(status.get("qr_seq", 0)) > _delivered(runtime_path):
            _show_qr(runtime_path, status)
            return EXIT_NEW_QR
        if time.monotonic() >= deadline:
            print("LOGIN_WAITING")
            print("仍在等待扫码，请再次运行登录等待命令（login wait）。")
            return EXIT_STILL_WAITING
        time.sleep(POLL_SECONDS)


def show_status(runtime_path: Path) -> int:
    status = read_status(runtime_path)
    state = status.get("state", "none")
    running = _worker_running(runtime_path)
    print(f"login: {state}" + (" (worker running)" if running else ""))
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Yuanbao WeChat QR login")
    parser.add_argument("command", choices=("start", "wait", "status", "worker"))
    parser.add_argument("--skill-root", required=True)
    args = parser.parse_args(argv)
    skill_root = Path(args.skill_root).resolve()
    runtime_path = runtime_root(skill_root)
    if args.command == "start":
        return start(runtime_path, skill_root)
    if args.command == "wait":
        return wait(runtime_path)
    if args.command == "status":
        return show_status(runtime_path)
    return run_worker(runtime_path)


if __name__ == "__main__":
    raise SystemExit(main())
