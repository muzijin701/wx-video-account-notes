from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from runtime import login
from runtime._lock import FileLock
from runtime.yuanbao import login_dir


def write_status(runtime: Path, **status: object) -> None:
    login_dir(runtime).mkdir(parents=True, exist_ok=True)
    (login_dir(runtime) / "status.json").write_text(json.dumps(status), encoding="utf-8")


class LoginCommandTests(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.runtime = Path(self._directory.name)

    def run_command(self, function, *args, **kwargs) -> tuple[int, str]:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = function(self.runtime, *args, **kwargs)
        return code, output.getvalue()

    def hold_worker_lock(self) -> FileLock:
        lock = FileLock(login_dir(self.runtime) / "login.lock")
        self.assertTrue(lock.acquire())
        self.addCleanup(lock.release)
        return lock

    def test_start_reports_the_qr_code_and_clears_stale_files(self) -> None:
        stale = login_dir(self.runtime) / "qr-1.png"
        write_status(self.runtime, state="failed", code="LOGIN_TIMEOUT")
        stale.write_bytes(b"old")

        def spawn(runtime: Path, skill_root: Path) -> None:
            self.assertFalse(stale.exists())
            self.assertEqual(login.read_status(runtime), {"state": "starting"})
            write_status(runtime, state="qr_ready", qr_seq=1, qr_png="C:/x/qr-1.png", qr_text="█▀\n▄ ")

        with patch.object(login, "ensure_chromium") as ensure:
            code, output = self.run_command(login.start, Path("skill"), wait_seconds=5, spawn=spawn)
        ensure.assert_called_once_with(self.runtime)
        self.assertEqual(code, login.EXIT_LOGIN_REQUIRED)
        self.assertIn("LOGIN_QR_READY", output)
        self.assertIn("qr_png: C:/x/qr-1.png", output)
        self.assertIn("█▀\n▄ ", output)
        self.assertEqual(login._delivered(self.runtime), 1)

    def test_start_reports_a_failed_browser_download(self) -> None:
        with patch.object(login, "ensure_chromium", side_effect=RuntimeError("Chromium 下载失败")):
            code, output = self.run_command(login.start, Path("skill"), spawn=self.fail)
        self.assertEqual(code, login.EXIT_FAILED)
        self.assertIn("LOGIN_BROWSER_UNAVAILABLE", output)
        self.assertEqual(login.read_status(self.runtime)["state"], "failed")

    def test_start_reports_worker_spawn_failure_to_waiters(self) -> None:
        with patch.object(login, "ensure_chromium"), patch.object(login, "_spawn_worker"):
            def fail_spawn(*_args: object) -> None:
                raise OSError("private process detail")

            code, output = self.run_command(login.start, Path("skill"), spawn=fail_spawn)
        self.assertEqual(code, login.EXIT_FAILED)
        self.assertNotIn("private process detail", output)
        self.assertEqual(self.run_command(login.wait, 1)[0], login.EXIT_FAILED)

    def test_start_reports_a_worker_that_failed_or_died(self) -> None:
        def failing(runtime: Path, skill_root: Path) -> None:
            write_status(runtime, state="failed", code="LOGIN_VERIFICATION_REQUIRED")

        def dying(runtime: Path, skill_root: Path) -> None:
            write_status(runtime, state="starting", pid=123)

        with patch.object(login, "ensure_chromium"):
            code, output = self.run_command(login.start, Path("skill"), wait_seconds=5, spawn=failing)
            self.assertEqual(code, login.EXIT_FAILED)
            self.assertIn("LOGIN_VERIFICATION_REQUIRED", output)
            code, output = self.run_command(login.start, Path("skill"), wait_seconds=5, spawn=dying)
            self.assertEqual(code, login.EXIT_FAILED)
            self.assertIn("LOGIN_WORKER_EXITED", output)

    def test_start_does_not_launch_a_second_login(self) -> None:
        self.hold_worker_lock()
        write_status(self.runtime, state="starting")
        code, output = self.run_command(login.start, Path("skill"), spawn=self.fail)
        self.assertEqual(code, login.EXIT_STILL_WAITING)
        self.assertIn("LOGIN_IN_PROGRESS", output)
        write_status(self.runtime, state="qr_ready", qr_seq=2, qr_png="p", qr_text="t")
        code, output = self.run_command(login.start, Path("skill"), spawn=self.fail)
        self.assertEqual(code, login.EXIT_LOGIN_REQUIRED)
        self.assertIn("LOGIN_QR_READY", output)

    def test_concurrent_start_does_not_touch_login_files(self) -> None:
        lock = login._launch_lock(self.runtime)
        self.assertTrue(lock.acquire())
        self.addCleanup(lock.release)
        write_status(self.runtime, state="starting")
        with patch.object(login, "ensure_chromium") as ensure:
            code, output = self.run_command(login.start, Path("skill"), spawn=self.fail)
        self.assertEqual(code, login.EXIT_STILL_WAITING)
        self.assertIn("LOGIN_IN_PROGRESS", output)
        self.assertEqual(login.read_status(self.runtime), {"state": "starting"})
        ensure.assert_not_called()

    def test_wait_during_browser_preparation_does_not_report_worker_exit(self) -> None:
        lock = login._launch_lock(self.runtime)
        self.assertTrue(lock.acquire())
        self.addCleanup(lock.release)
        write_status(self.runtime, state="starting")
        with patch.object(login, "POLL_SECONDS", 0.01):
            code, output = self.run_command(login.wait, 0.05)
        self.assertEqual(code, login.EXIT_STILL_WAITING)
        self.assertIn("LOGIN_WAITING", output)

    def test_wait_outcomes(self) -> None:
        code, output = self.run_command(login.wait, 1)
        self.assertEqual((code, output.split()[0]), (login.EXIT_NO_LOGIN, "LOGIN_NOT_STARTED"))
        write_status(self.runtime, state="logged_in")
        self.assertEqual(self.run_command(login.wait, 1)[0], login.EXIT_OK)
        write_status(self.runtime, state="failed", code="LOGIN_TIMEOUT")
        code, output = self.run_command(login.wait, 1)
        self.assertEqual(code, login.EXIT_FAILED)
        self.assertIn("等待扫码超时", output)

    def test_wait_notices_a_dead_worker(self) -> None:
        write_status(self.runtime, state="qr_ready", qr_seq=1)
        code, output = self.run_command(login.wait, 1)
        self.assertEqual(code, login.EXIT_FAILED)
        self.assertIn("LOGIN_WORKER_EXITED", output)

    def test_wait_shows_each_new_qr_once_then_keeps_waiting(self) -> None:
        self.hold_worker_lock()
        write_status(self.runtime, state="qr_ready", qr_seq=2, qr_png="second.png", qr_text="QR2")
        login._delivered_path(self.runtime).write_text("1", encoding="utf-8")
        code, output = self.run_command(login.wait, 1)
        self.assertEqual(code, login.EXIT_NEW_QR)
        self.assertIn("second.png", output)
        with patch.object(login, "POLL_SECONDS", 0.01):
            code, output = self.run_command(login.wait, 0.05)
        self.assertEqual(code, login.EXIT_STILL_WAITING)
        self.assertIn("LOGIN_WAITING", output)

    def test_second_worker_refuses_to_run(self) -> None:
        self.hold_worker_lock()
        self.assertEqual(login.run_worker(self.runtime), login.EXIT_FAILED)

    def test_output_never_contains_credentials(self) -> None:
        write_status(self.runtime, state="failed", code="LOGIN_FLOW_FAILED", message="x")
        _, output = self.run_command(login.wait, 1)
        self.assertNotIn("cookie", output.lower())

    def test_wait_reads_final_status_when_worker_exits_between_reads(self) -> None:
        states = iter([
            {"state": "qr_ready", "qr_seq": 1},
            {"state": "logged_in"},
        ])
        with (patch.object(login, "_worker_running", return_value=False),
              patch.object(login, "read_status", side_effect=lambda _: next(states))):
            code, output = self.run_command(login.wait, 1)
        self.assertEqual(code, login.EXIT_OK)
        self.assertIn("LOGIN_OK", output)

    def test_start_reads_final_failure_when_worker_exits_between_reads(self) -> None:
        states = iter([
            {"state": "starting", "pid": 123},
            {"state": "failed", "code": "LOGIN_CANCELLED"},
        ])
        with (patch.object(login, "ensure_chromium"),
              patch.object(login, "_worker_running", return_value=False),
              patch.object(login, "read_status", side_effect=lambda _: next(states))):
            code, output = self.run_command(login.start, Path("skill"), wait_seconds=5, spawn=lambda *_: None)
        self.assertEqual(code, login.EXIT_FAILED)
        self.assertIn("LOGIN_CANCELLED", output)



if __name__ == "__main__":
    unittest.main()
