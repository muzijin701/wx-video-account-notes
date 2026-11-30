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
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator
from urllib.parse import urljoin, urlsplit

from runtime import qr, terminal
from runtime._lock import FileLock
from runtime._retry import retry_file_access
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
RESULT_RETENTION_SECONDS = 600
TERMINAL_START_SECONDS = 5
LOGIN_ID = re.compile(r"[0-9a-f]{32}")
MAX_LOGIN_ATTEMPTS = 3
RETRYABLE_LOGIN_FAILURES = frozenset({
    "LOGIN_REJECTED", "LOGIN_VERIFICATION_REQUIRED", "LOGIN_PAGE_UNAVAILABLE",
    "LOGIN_QR_UNAVAILABLE", "LOGIN_STATUS_UNKNOWN", "LOGIN_STATE_UNUSABLE",
})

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
    "LOGIN_PROGRESS_WRITE_FAILED": "无法更新本机的登录进度，请检查运行目录后重试。",
    "LOGIN_STATE_SAVE_FAILED": "扫码已确认，但无法保存新的登录态。此前保存的登录态已保留。",
    "LOGIN_RESULT_UNKNOWN": "无法确认本次登录是否已保存。你可以选择重新登录。",
    "LOGIN_BROWSER_MISSING_LIBRARIES": MISSING_LIBRARIES,
    "LOGIN_BROWSER_UNAVAILABLE": "无法准备 Chromium 或启动登录进程，请检查网络和运行环境后重试。",
    "LOGIN_FLOW_FAILED": "元宝登录流程失败，请稍后重试。",
}


class LoginFailure(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


# ---- status file -----------------------------------------------------------------------------

def _attempt_path(runtime_path: Path, login_id: str) -> Path:
    return login_dir(runtime_path) / "attempts" / login_id


def _active_attempt(runtime_path: Path) -> Path | None:
    path = login_dir(runtime_path) / "active.json"
    try:
        active = json.loads(retry_file_access(lambda: path.read_text(encoding="utf-8")))
    except FileNotFoundError:
        return None
    login_id = active.get("login_id") if isinstance(active, dict) else None
    if isinstance(login_id, str) and LOGIN_ID.fullmatch(login_id):
        return _attempt_path(runtime_path, login_id)
    return None


@contextmanager
def _registry_lock(runtime_path: Path) -> Iterator[None]:
    lock = FileLock(login_dir(runtime_path) / "registry.lock")
    deadline = time.monotonic() + 5
    while not lock.acquire():
        if time.monotonic() >= deadline:
            raise OSError("login registry is busy")
        time.sleep(0.05)
    try:
        yield
    finally:
        lock.release()


def _is_locked(lock: FileLock) -> bool:
    # Probe only under the registry lock, which also guards worker lock acquisition.
    if not lock.acquire():
        return True
    lock.release()
    return False


def _attempt_exists(attempt: Path) -> bool:
    return not attempt.is_symlink() and not attempt.is_junction() and attempt.is_dir()


def _attempt_running(attempt: Path) -> bool:
    return _attempt_exists(attempt) and (
        _is_locked(FileLock(attempt / "launch.lock")) or _is_locked(FileLock(attempt / "worker.lock"))
    )


def read_status(attempt: Path) -> dict[str, Any]:
    unreadable = False
    for path in (attempt / "result.json", attempt / "status.json"):
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            unreadable = True
            continue
        if isinstance(value, dict) and isinstance(value.get("state"), str):
            if value["state"] != "qr_ready" or isinstance(value.get("qr_seq"), int):
                return value
        unreadable = True
    return {"state": "unknown"} if unreadable else {}


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(prefix=".tmp-", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            json.dump(value, output, ensure_ascii=False)
        retry_file_access(lambda: os.replace(temporary, path))
    finally:
        temporary.unlink(missing_ok=True)


def _write_result(attempt: Path, state: str, code: str | None = None) -> None:
    result = {"state": state, "finished": time.time()}
    if code is not None:
        result["code"] = code
    try:
        _write_json(attempt / "status.json", result)
    except OSError:
        # A reader of the last progress update must not prevent reporting the final result.
        _write_json(attempt / "result.json", result)


def _cleanup_qr_files(attempt: Path, keep: set[Path] | None = None) -> None:
    for path in attempt.glob("qr-*"):
        if path.suffix in {".png", ".txt"} and (keep is None or path not in keep):
            try:
                retry_file_access(lambda: path.unlink(missing_ok=True))
            except OSError:
                # The next login command can clear a QR file still held by a viewer.
                pass


def _discard_attempt(attempt: Path) -> None:
    if not _attempt_exists(attempt):
        return
    _cleanup_qr_files(attempt)
    try:
        for name in ("status.json", "result.json", "delivered", "launch.lock", "worker.lock",
                     "display-launch.lock", "display.lock"):
            (attempt / name).unlink(missing_ok=True)
        for temporary in attempt.glob(".tmp-*"):
            temporary.unlink(missing_ok=True)
        attempt.rmdir()
    except OSError:
        pass


def _delivered(attempt: Path) -> int:
    try:
        return int((attempt / "delivered").read_text(encoding="utf-8").strip())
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
    try:
        cookie = cookie_header(state, strict=True)
        usable = bool(cookie) and check_login(client, cookie)
    except RuntimeError:
        usable = False
    if not usable:
        raise LoginFailure("LOGIN_STATE_UNUSABLE")
    try:
        write_state(runtime_path, state)
    except OSError:
        raise LoginFailure("LOGIN_STATE_SAVE_FAILED") from None


def _wait_for_login(context, page, client, runtime_path: Path, attempt: Path, status: dict[str, Any],
                    publish: Callable[[], None], scan_seconds: float, qr_wait_seconds: float) -> None:
    started = time.monotonic()
    scan_deadline: float | None = None
    displayed = ""
    next_check = 0.0
    unclear = 0
    failed_responses = []

    def received(response) -> None:
        target = urlsplit(response.url)
        if target.hostname == "yuanbao.tencent.com" and target.path == "/api/joint/login" and response.status >= 400:
            failed_responses.append(response)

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
            if failed_responses:
                response = failed_responses.pop(0)
                try:
                    data = response.json()
                    failure = "LOGIN_VERIFICATION_REQUIRED" if isinstance(data, dict) and data.get("safeVerifyTypes") else "LOGIN_REJECTED"
                except Exception:
                    failure = "LOGIN_REJECTED"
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
                        png = attempt / f"qr-{sequence}.png"
                        qr_text = png.with_suffix(".txt")
                        qr.render_png(grid, png)
                        qr_text.write_text(qr.render_text(grid), encoding="utf-8")
                        status.update(state="qr_ready", qr_seq=sequence)
                        if scan_deadline is None:
                            scan_deadline = time.monotonic() + scan_seconds
                        _cleanup_qr_files(attempt, keep={png, qr_text})
                        publish()
                        displayed = source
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


def run_worker(runtime_path: Path, attempt: Path, browser_setup: Callable[[Any], None] | None = None,
               transport=None, scan_seconds: float = SCAN_SECONDS, qr_wait_seconds: float = QR_WAIT_SECONDS,
               on_qr: Callable[[int], object] | None = None) -> int:
    lock = FileLock(attempt / "worker.lock")
    try:
        with _registry_lock(runtime_path):
            if _active_attempt(runtime_path) != attempt or not _attempt_exists(attempt):
                return EXIT_FAILED
            if read_status(attempt).get("state") in {"logged_in", "failed"}:
                return EXIT_FAILED
            if not _is_locked(FileLock(attempt / "launch.lock")):
                return EXIT_FAILED
            if not lock.acquire():
                return EXIT_FAILED
    except (OSError, ValueError):
        return EXIT_FAILED
    status: dict[str, Any] = {"state": "starting", "qr_seq": 0, "pid": os.getpid()}

    def publish() -> None:
        status["updated"] = time.time()
        try:
            _write_json(attempt / "status.json", status)
        except OSError:
            raise LoginFailure("LOGIN_PROGRESS_WRITE_FAILED") from None
        if status["state"] == "qr_ready" and on_qr is not None:
            on_qr(status["qr_seq"])

    try:
        try:
            publish()
            use_private_browsers(runtime_path)
            import httpx
            from playwright.sync_api import Error, sync_playwright

            with httpx.Client(timeout=30, follow_redirects=False, transport=transport) as client, \
                    sync_playwright() as playwright:
                browser = playwright.chromium.launch(channel="chromium", headless=True,
                                                     ignore_default_args=["--enable-logging"])
                try:
                    for attempt_number in range(1, MAX_LOGIN_ATTEMPTS + 1):
                        context = browser.new_context(locale="zh-CN")
                        try:
                            if sys.platform == "win32":
                                # The login uses HTTPS. WebRTC opens mDNS sockets that prompt for inbound access.
                                context.add_init_script('''
                                    Object.defineProperty(globalThis, "RTCPeerConnection", {value: undefined});
                                    Object.defineProperty(globalThis, "webkitRTCPeerConnection", {value: undefined});
                                ''')
                            if browser_setup:
                                browser_setup(context)
                            page = context.new_page()
                            page.set_default_timeout(5000)
                            page.goto(YUANBAO, wait_until="domcontentloaded", timeout=45_000)
                            _open_wechat_login(page, (Error,))
                            _wait_for_login(context, page, client, runtime_path, attempt, status, publish,
                                            scan_seconds, qr_wait_seconds)
                            status.update(state="logged_in")
                            break
                        except LoginFailure as failure:
                            if failure.code not in RETRYABLE_LOGIN_FAILURES or attempt_number == MAX_LOGIN_ATTEMPTS:
                                raise
                            status.update(state="starting")
                            publish()
                            _cleanup_qr_files(attempt)
                            time.sleep(1)
                        finally:
                            context.close()
                finally:
                    browser.close()
        except LoginFailure as failure:
            status.update(state="failed", code=failure.code)
        except KeyboardInterrupt:
            if status["state"] != "logged_in":
                status.update(state="failed", code="LOGIN_CANCELLED")
        except Exception as error:
            if status["state"] != "logged_in":
                text = str(error)
                missing = "shared libraries" in text or "missing dependencies" in text
                status.update(state="failed", code="LOGIN_BROWSER_MISSING_LIBRARIES" if missing else "LOGIN_FLOW_FAILED")
        _cleanup_qr_files(attempt)
        try:
            _write_result(attempt, status["state"], status.get("code"))
        except OSError:
            return EXIT_FAILED
        return EXIT_OK if status["state"] == "logged_in" else EXIT_FAILED
    finally:
        try:
            _cleanup_qr_files(attempt)
        finally:
            lock.release()


# ---- commands --------------------------------------------------------------------------------

def _reserve_attempt(runtime_path: Path) -> tuple[Path, FileLock | None]:
    with _registry_lock(runtime_path):
        active = _active_attempt(runtime_path)
        if active is not None and _attempt_exists(active):
            if read_status(active).get("state") not in {"logged_in", "failed"} and _attempt_running(active):
                return active, None

        attempt = _attempt_path(runtime_path, uuid.uuid4().hex)
        attempt.mkdir(mode=0o700, parents=True)
        launch_lock = FileLock(attempt / "launch.lock")
        if not launch_lock.acquire():
            raise OSError("unable to reserve the login")
        try:
            _write_json(attempt / "status.json", {"state": "starting", "updated": time.time()})
            _write_json(login_dir(runtime_path) / "active.json", {"login_id": attempt.name})
        except OSError:
            launch_lock.release()
            raise
        return attempt, launch_lock


def _prune_attempts(runtime_path: Path, current: Path) -> None:
    cutoff = time.time() - RESULT_RETENTION_SECONDS
    for attempt in current.parent.iterdir():
        if attempt == current or not LOGIN_ID.fullmatch(attempt.name) or not _attempt_exists(attempt):
            continue
        try:
            with _registry_lock(runtime_path):
                status = read_status(attempt)
                last_update = status.get("finished", status.get("updated", attempt.stat().st_mtime))
                if not _attempt_running(attempt):
                    if last_update <= cutoff:
                        _discard_attempt(attempt)
                    else:
                        _cleanup_qr_files(attempt)
        except (OSError, TypeError):
            continue


def _login_command(command: str, attempt: Path, skill_root: Path) -> list[str]:
    return [sys.executable, "-X", "utf8", "-m", "runtime.login", command,
            "--skill-root", str(skill_root), "--login-id", attempt.name]


def _spawn_worker(attempt: Path, skill_root: Path) -> None:
    command = _login_command("worker", attempt, skill_root)
    options: dict[str, Any] = dict(
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        cwd=skill_root,
        env={**os.environ, "PYTHONPATH": str(skill_root)},
    )
    if os.name == "nt":
        flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
        terminal.spawn_windows(command, flags, **options)
    else:
        subprocess.Popen(command, start_new_session=True, **options)


def _show_qr(attempt: Path, sequence: int, *, foreground: bool = False) -> bool:
    png = attempt / f"qr-{sequence}.png"
    try:
        text = retry_file_access(lambda: png.with_suffix(".txt").read_text(encoding="utf-8"))
        if not png.is_file():
            return False
        (attempt / "delivered").write_text(str(sequence), encoding="utf-8")
    except OSError:
        return False
    print("LOGIN_QR_READY")
    print("请用微信扫码并在手机上确认。二维码约 3 分钟内有效。")
    print(f"qr_png: {png}")
    print("qr_text:")
    print(text, flush=True)
    if not foreground:
        print("使用本次登录标识运行登录等待命令（login wait）。")
    return True


def _print_failure(status: dict[str, Any]) -> None:
    code = str(status.get("code", "LOGIN_FLOW_FAILED"))
    print(f"LOGIN_FAILED {code}")
    print(MESSAGES.get(code, MESSAGES["LOGIN_FLOW_FAILED"]))


def _report_result(attempt: Path, status: dict[str, Any]) -> int | None:
    state = status.get("state")
    finished = status.get("finished")
    if state not in {"logged_in", "failed"} or not isinstance(finished, (int, float)):
        return None
    if time.time() - finished >= RESULT_RETENTION_SECONDS:
        _discard_attempt(attempt)
        return _unavailable()
    _cleanup_qr_files(attempt)
    if state == "logged_in":
        print("LOGIN_OK")
        return EXIT_OK
    _print_failure(status)
    return EXIT_FAILED


def _unavailable() -> int:
    print("LOGIN_RESULT_UNAVAILABLE")
    print("该登录标识的结果已过期或不可用。")
    return EXIT_NO_LOGIN


def _handle_worker_exit(attempt: Path) -> int:
    if not _attempt_exists(attempt):
        return _unavailable()
    result = _report_result(attempt, read_status(attempt))
    if result is not None:
        return result
    _cleanup_qr_files(attempt)
    code = "LOGIN_RESULT_UNKNOWN"
    try:
        _write_result(attempt, "failed", code)
    except OSError:
        pass
    _print_failure({"code": code})
    return EXIT_FAILED


def _poll_attempt(runtime_path: Path, attempt: Path, timeout: float, *, starting: bool = False) -> int:
    deadline = time.monotonic() + timeout
    while True:
        try:
            with _registry_lock(runtime_path):
                status = read_status(attempt)
                result = _report_result(attempt, status)
                if result is not None:
                    return result
                expired = time.monotonic() >= deadline
                if starting:
                    running = _is_locked(FileLock(attempt / "worker.lock")) or (not expired and not status.get("pid"))
                else:
                    running = _attempt_running(attempt)
                if not running:
                    return _handle_worker_exit(attempt)
        except OSError:
            _print_failure({"code": "LOGIN_PROGRESS_WRITE_FAILED"})
            return EXIT_FAILED
        if status.get("state") == "qr_ready":
            sequence = status["qr_seq"]
            if (starting or sequence > _delivered(attempt)) and _show_qr(attempt, sequence):
                return EXIT_LOGIN_REQUIRED if starting else EXIT_NEW_QR
        if expired:
            print("LOGIN_IN_PROGRESS" if starting else "LOGIN_WAITING")
            print("请使用本次登录标识运行登录等待命令（login wait）。")
            return EXIT_STILL_WAITING
        time.sleep(POLL_SECONDS)


def start(runtime_path: Path, skill_root: Path | None = None, wait_seconds: float = QR_WAIT_SECONDS + 30,
          spawn: Callable[[Path, Path], None] = _spawn_worker, *, foreground: bool = False) -> int:
    """Reserve one login and start its Chromium worker."""
    if foreground and not sys.stdout.isatty():
        print("LOGIN_TERMINAL_REQUIRED")
        print("请在可以实时显示输出的终端中运行前台登录。")
        return EXIT_FAILED
    try:
        attempt, launch_lock = _reserve_attempt(runtime_path)
    except (OSError, ValueError):
        _print_failure({"code": "LOGIN_PROGRESS_WRITE_FAILED"})
        return EXIT_FAILED
    print(f"LOGIN_ID {attempt.name}", flush=True)
    if launch_lock is None:
        try:
            with _registry_lock(runtime_path):
                status = read_status(attempt)
                result = _report_result(attempt, status)
                if result is not None:
                    return result
        except OSError:
            _print_failure({"code": "LOGIN_PROGRESS_WRITE_FAILED"})
            return EXIT_FAILED
        if not foreground and status.get("state") == "qr_ready" and _show_qr(attempt, status["qr_seq"]):
            return EXIT_LOGIN_REQUIRED
        print("LOGIN_IN_PROGRESS")
        print("已有登录正在进行，请使用该标识等待结果。")
        return EXIT_STILL_WAITING
    try:
        try:
            _prune_attempts(runtime_path, attempt)
            ensure_chromium(runtime_path)
            if not foreground:
                spawn(attempt, skill_root or runtime_path.parents[1])
        except (RuntimeError, OSError):
            code = "LOGIN_BROWSER_UNAVAILABLE"
            try:
                _write_result(attempt, "failed", code)
            except OSError:
                pass
            _print_failure({"code": code})
            return EXIT_FAILED
        if foreground:
            run_worker(runtime_path, attempt, on_qr=lambda sequence: _show_qr(attempt, sequence, foreground=True))
            with _registry_lock(runtime_path):
                return _handle_worker_exit(attempt)
        return _poll_attempt(runtime_path, attempt, wait_seconds, starting=True)
    except OSError:
        _print_failure({"code": "LOGIN_PROGRESS_WRITE_FAILED"})
        return EXIT_FAILED
    finally:
        launch_lock.release()


def wait(runtime_path: Path, login_id: str | None = None, timeout: float = SCAN_SECONDS + 30) -> int:
    """Wait for an update from the requested login only."""
    if not login_id:
        print("LOGIN_ID_REQUIRED")
        print("请提供启动命令输出的登录标识。")
        return EXIT_NO_LOGIN
    if not LOGIN_ID.fullmatch(login_id):
        print("LOGIN_ID_INVALID")
        print("请检查登录标识。")
        return EXIT_NO_LOGIN
    attempt = _attempt_path(runtime_path, login_id)
    if not _attempt_exists(attempt):
        return _unavailable()
    return _poll_attempt(runtime_path, attempt, timeout)


def display_in_terminal(runtime_path: Path, attempt: Path, skill_root: Path) -> int:
    """Open or reuse a display for the existing login, without starting another worker."""
    try:
        with _registry_lock(runtime_path):
            if not _attempt_running(attempt):
                return _unavailable()
        with FileLock(attempt / "display-launch.lock"):
            display_lock = FileLock(attempt / "display.lock")
            if _is_locked(display_lock):
                print("LOGIN_QR_TERMINAL_READY")
                return EXIT_OK
            process = terminal.launch(_login_command("display-worker", attempt, skill_root), skill_root)
            if process is not None:
                deadline = time.monotonic() + TERMINAL_START_SECONDS
                while process.poll() is None and time.monotonic() < deadline:
                    if _is_locked(display_lock):
                        print("LOGIN_QR_TERMINAL_READY")
                        return EXIT_OK
                    time.sleep(0.05)
                if process.poll() is None:
                    process.terminate()
    except BlockingIOError:
        print("LOGIN_QR_TERMINAL_STARTING")
        return EXIT_STILL_WAITING
    except (OSError, ValueError):
        pass
    print("LOGIN_QR_TERMINAL_UNAVAILABLE")
    return EXIT_FAILED


def run_display(runtime_path: Path, attempt: Path) -> int:
    """Draw the latest code until the same login ends."""
    if not terminal.enable_ansi():
        return EXIT_OK
    display_lock = FileLock(attempt / "display.lock")
    drawn = 0
    showing = False
    deadline = time.monotonic() + TERMINAL_START_SECONDS
    try:
        while drawn or time.monotonic() < deadline:
            with _registry_lock(runtime_path):
                status = read_status(attempt)
                state = status.get("state")
                if state in {"logged_in", "failed"} or not _attempt_running(attempt):
                    return EXIT_OK
            if state == "qr_ready" and status["qr_seq"] > drawn:
                sequence = status["qr_seq"]
                try:
                    text = retry_file_access(lambda: (attempt / f"qr-{sequence}.txt").read_text(encoding="utf-8"))
                except FileNotFoundError:
                    time.sleep(POLL_SECONDS)
                    continue
                rows = "\n".join(f"\x1b[30;107m{line}\x1b[0m" for line in text.splitlines())
                print(f"\x1b[2J\x1b[H请用微信扫码并在手机上确认。\n{rows}", flush=True)
                if not drawn and not display_lock.acquire():
                    return EXIT_OK
                drawn = sequence
                showing = True
            elif state == "starting" and showing:
                print("\x1b[2J\x1b[H正在刷新二维码…", flush=True)
                showing = False
            time.sleep(POLL_SECONDS)
    except (OSError, KeyboardInterrupt):
        pass
    finally:
        display_lock.release()
    return EXIT_OK


def show_status(runtime_path: Path) -> int:
    try:
        with _registry_lock(runtime_path):
            attempt = _active_attempt(runtime_path)
            if attempt is None or not _attempt_exists(attempt):
                print("login: none")
                return EXIT_OK
            print(f"LOGIN_ID {attempt.name}")
            status = read_status(attempt)
            finished = status.get("finished")
            if isinstance(finished, (int, float)) and time.time() - finished >= RESULT_RETENTION_SECONDS:
                _discard_attempt(attempt)
                print("login: expired")
                return EXIT_OK
            print(f"login: {status.get('state', 'unknown')}" + (" (active)" if _attempt_running(attempt) else ""))
    except (OSError, ValueError):
        _print_failure({"code": "LOGIN_RESULT_UNKNOWN"})
        return EXIT_FAILED
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Yuanbao WeChat QR login")
    parser.add_argument("command", choices=("start", "wait", "status", "foreground", "display", "worker", "display-worker"))
    parser.add_argument("--skill-root", required=True)
    parser.add_argument("--login-id")
    args = parser.parse_args(argv)
    skill_root = Path(args.skill_root).resolve()
    runtime_path = runtime_root(skill_root)
    if args.command in {"start", "foreground"}:
        return start(runtime_path, skill_root, foreground=args.command == "foreground")
    if args.command == "wait":
        return wait(runtime_path, args.login_id)
    if args.command == "status":
        return show_status(runtime_path)
    if not args.login_id or not LOGIN_ID.fullmatch(args.login_id):
        parser.error(f"{args.command} requires a valid --login-id")
    attempt = _attempt_path(runtime_path, args.login_id)
    if args.command == "display":
        return display_in_terminal(runtime_path, attempt, skill_root)
    if args.command == "display-worker":
        return run_display(runtime_path, attempt)
    return run_worker(runtime_path, attempt)


if __name__ == "__main__":
    raise SystemExit(main())
