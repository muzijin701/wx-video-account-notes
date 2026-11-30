from __future__ import annotations

import contextlib
import io
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from runtime import login
from runtime._lock import FileLock


class LoginCommandTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.runtime = Path(directory.name)

    def run_command(self, function, *args, **kwargs) -> tuple[int, str]:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = function(self.runtime, *args, **kwargs)
        return code, output.getvalue()

    def reserve(self) -> tuple[Path, FileLock]:
        attempt, lock = login._reserve_attempt(self.runtime)
        self.assertIsNotNone(lock)
        self.addCleanup(lock.release)
        return attempt, lock

    def hold_worker(self, attempt: Path) -> FileLock:
        lock = FileLock(attempt / "worker.lock")
        self.assertTrue(lock.acquire())
        self.addCleanup(lock.release)
        return lock

    def publish_qr(self, attempt: Path, sequence: int) -> None:
        (attempt / f"qr-{sequence}.png").write_bytes(b"fixture")
        (attempt / f"qr-{sequence}.txt").write_text("█▀\n▄ ", encoding="utf-8")
        login._write_json(attempt / "status.json", {"state": "qr_ready", "qr_seq": sequence, "pid": 123})

    @unittest.skipUnless(os.name == "nt", "Windows replacement sharing rules")
    def test_progress_is_published_after_a_reader_releases_it(self) -> None:
        attempt, _ = self.reserve()
        path = attempt / "status.json"
        with path.open(encoding="utf-8") as reader, patch("time.sleep", side_effect=lambda _: reader.close()):
            login._write_json(path, {"state": "qr_ready", "qr_seq": 1})
        self.assertEqual(login.read_status(attempt), {"state": "qr_ready", "qr_seq": 1})

    def test_start_reports_the_qr_code_with_its_login_id(self) -> None:
        def spawn(attempt: Path, _skill_root: Path) -> None:
            self.assertEqual(login.read_status(attempt)["state"], "starting")
            self.hold_worker(attempt)
            self.publish_qr(attempt, 1)

        with patch.object(login, "ensure_chromium") as ensure:
            code, output = self.run_command(login.start, Path("skill"), wait_seconds=0, spawn=spawn)
        ensure.assert_called_once_with(self.runtime)
        attempt = login._active_attempt(self.runtime)
        self.assertEqual(code, login.EXIT_LOGIN_REQUIRED)
        self.assertIn(f"LOGIN_ID {attempt.name}", output)
        self.assertIn("LOGIN_QR_READY", output)
        self.assertIn(f"qr_png: {attempt / 'qr-1.png'}", output)
        self.assertIn("█▀\n▄ ", output)
        self.assertEqual(login._delivered(attempt), 1)

    def test_start_reports_browser_download_or_spawn_failure_to_waiters(self) -> None:
        def fail_spawn(*_args: object) -> None:
            raise OSError("private process detail")

        for error in (RuntimeError("private browser detail"), None):
            with self.subTest(error=error), patch.object(login, "ensure_chromium", side_effect=error):
                code, output = self.run_command(login.start, Path("skill"), spawn=fail_spawn)
                self.assertEqual(code, login.EXIT_FAILED)
                self.assertIn("LOGIN_BROWSER_UNAVAILABLE", output)
                self.assertNotIn("private", output)
                self.assertEqual(self.run_command(login.wait, login._active_attempt(self.runtime).name)[0],
                                 login.EXIT_FAILED)

    def test_start_reports_a_worker_that_failed_or_died(self) -> None:
        def failing(attempt: Path, _skill_root: Path) -> None:
            login._write_result(attempt, "failed", "LOGIN_VERIFICATION_REQUIRED")

        def dying(attempt: Path, _skill_root: Path) -> None:
            login._write_json(attempt / "status.json", {"state": "starting", "pid": 123})

        with patch.object(login, "ensure_chromium"):
            code, output = self.run_command(login.start, Path("skill"), wait_seconds=0, spawn=failing)
            self.assertEqual(code, login.EXIT_FAILED)
            self.assertIn("LOGIN_VERIFICATION_REQUIRED", output)
            code, output = self.run_command(login.start, Path("skill"), wait_seconds=0, spawn=dying)
            self.assertEqual(code, login.EXIT_FAILED)
            self.assertIn("LOGIN_RESULT_UNKNOWN", output)

    def test_start_probe_does_not_displace_the_worker(self) -> None:
        first_registry_attempt = threading.Event()
        registry_claimed = []
        worker = None
        real_acquire, real_release = FileLock.acquire, FileLock.release

        def spawn(attempt: Path, _skill_root: Path) -> None:
            nonlocal worker
            worker = threading.Thread(target=login.run_worker, args=(self.runtime, attempt))

        def acquire(lock: FileLock) -> bool:
            acquired = real_acquire(lock)
            if threading.current_thread() is worker and lock.path.name == "registry.lock":
                if not first_registry_attempt.is_set():
                    registry_claimed.append(acquired)
                    first_registry_attempt.set()
            return acquired

        def release(lock: FileLock) -> None:
            if lock.path.name == "worker.lock" and worker is not None and worker.ident is None:
                worker.start()
                self.addCleanup(worker.join, 6)
                self.assertTrue(first_registry_attempt.wait(3))
                if registry_claimed[0]:
                    # With the old polling path, let the worker encounter the held probe lock.
                    worker.join(3)
            real_release(lock)

        with (patch.object(login, "ensure_chromium"), patch.object(login, "POLL_SECONDS", 0.01),
              patch.object(login, "use_private_browsers", side_effect=login.LoginFailure("LOGIN_CANCELLED")) as setup,
              patch.object(FileLock, "acquire", acquire), patch.object(FileLock, "release", release)):
            code, output = self.run_command(login.start, Path("skill"), wait_seconds=5, spawn=spawn)
        self.assertEqual(code, login.EXIT_FAILED)
        self.assertIn("LOGIN_CANCELLED", output)
        setup.assert_called_once_with(self.runtime)

    def test_start_timeout_reports_running_worker_and_wait_shows_later_qr(self) -> None:
        def spawn(attempt: Path, _skill_root: Path) -> None:
            self.hold_worker(attempt)

        with patch.object(login, "ensure_chromium"):
            code, output = self.run_command(login.start, Path("skill"), wait_seconds=0, spawn=spawn)
        attempt = login._active_attempt(self.runtime)
        self.assertEqual(code, login.EXIT_STILL_WAITING)
        self.assertIn("LOGIN_IN_PROGRESS", output)
        self.publish_qr(attempt, 1)
        code, output = self.run_command(login.wait, attempt.name, 1)
        self.assertEqual(code, login.EXIT_NEW_QR)
        self.assertIn("qr-1.png", output)

    def test_concurrent_start_returns_the_reserved_id_without_restarting(self) -> None:
        attempt, launching = self.reserve()
        with patch.object(login, "ensure_chromium") as ensure:
            code, output = self.run_command(login.start, Path("skill"), spawn=self.fail)
        self.assertEqual(code, login.EXIT_STILL_WAITING)
        self.assertIn(f"LOGIN_ID {attempt.name}", output)
        self.assertIn("LOGIN_IN_PROGRESS", output)
        ensure.assert_not_called()
        self.assertEqual(login.read_status(attempt)["state"], "starting")
        with patch.object(login, "POLL_SECONDS", 0.01):
            code, output = self.run_command(login.wait, attempt.name, 0.05)
        self.assertEqual(code, login.EXIT_STILL_WAITING)
        self.assertIn("LOGIN_WAITING", output)
        self.hold_worker(attempt)
        launching.release()
        self.publish_qr(attempt, 2)
        code, output = self.run_command(login.start, Path("skill"), spawn=self.fail)
        self.assertEqual(code, login.EXIT_LOGIN_REQUIRED)
        self.assertIn(f"LOGIN_ID {attempt.name}", output)

    def test_wait_requires_a_valid_login_id(self) -> None:
        self.reserve()
        for login_id, marker in ((None, "LOGIN_ID_REQUIRED"), ("../secret", "LOGIN_ID_INVALID"),
                                 ("0" * 32, "LOGIN_RESULT_UNAVAILABLE")):
            with self.subTest(login_id=login_id):
                code, output = self.run_command(login.wait, login_id, 0)
                self.assertEqual(code, login.EXIT_NO_LOGIN)
                self.assertEqual(output.split()[0], marker)

    def test_wait_notices_a_dead_worker_and_cleans_its_qr(self) -> None:
        attempt, launching = self.reserve()
        self.publish_qr(attempt, 1)
        launching.release()
        code, output = self.run_command(login.wait, attempt.name, 0)
        self.assertEqual(code, login.EXIT_FAILED)
        self.assertIn("LOGIN_RESULT_UNKNOWN", output)
        self.assertEqual(list(attempt.glob("qr-*")), [])

    def test_wait_keeps_waiting_if_the_worker_has_not_published_progress(self) -> None:
        attempt, launching = self.reserve()
        self.hold_worker(attempt)
        launching.release()
        (attempt / "status.json").unlink()
        code, output = self.run_command(login.wait, attempt.name, 0)
        self.assertEqual(code, login.EXIT_STILL_WAITING)
        self.assertIn("LOGIN_WAITING", output)

    def test_wait_shows_each_new_qr_once_then_keeps_waiting(self) -> None:
        attempt, launching = self.reserve()
        self.hold_worker(attempt)
        launching.release()
        self.publish_qr(attempt, 2)
        (attempt / "delivered").write_text("1", encoding="utf-8")
        code, output = self.run_command(login.wait, attempt.name, 0)
        self.assertEqual(code, login.EXIT_NEW_QR)
        self.assertIn("qr-2.png", output)
        code, output = self.run_command(login.wait, attempt.name, 0)
        self.assertEqual(code, login.EXIT_STILL_WAITING)
        self.assertIn("LOGIN_WAITING", output)

    def test_terminal_display_reuses_the_window_for_the_same_attempt(self) -> None:
        attempt, _ = self.reserve()
        self.publish_qr(attempt, 1)
        lock = FileLock(attempt / "display.lock")
        self.addCleanup(lock.release)

        def launch(command, _root):
            self.assertIn("display-worker", command)
            self.assertEqual(command[-1], attempt.name)
            self.assertTrue(lock.acquire())
            return SimpleNamespace(poll=lambda: None)

        with patch.object(login.terminal, "launch", side_effect=launch) as launch_window:
            for _ in range(2):
                code, output = self.run_command(login.display_in_terminal, attempt, Path("skill"))
                self.assertEqual((code, output), (login.EXIT_OK, "LOGIN_QR_TERMINAL_READY\n"))
        launch_window.assert_called_once()
        self.assertEqual(login._active_attempt(self.runtime), attempt)

    def test_terminal_display_reports_that_png_fallback_is_needed(self) -> None:
        attempt, _ = self.reserve()
        with patch.object(login.terminal, "launch", return_value=None):
            code, output = self.run_command(login.display_in_terminal, attempt, Path("skill"))
        self.assertEqual((code, output), (login.EXIT_FAILED, "LOGIN_QR_TERMINAL_UNAVAILABLE\n"))

    def test_terminal_display_refreshes_and_closes_without_consuming_agent_updates(self) -> None:
        attempt, _ = self.reserve()
        self.publish_qr(attempt, 1)

        def refresh():
            self.publish_qr(attempt, 2)
            (attempt / "qr-2.txt").write_text("█▄\n▀ ", encoding="utf-8")

        updates = iter([refresh, lambda: login._write_result(attempt, "logged_in")])
        with (patch.object(login.terminal, "enable_ansi", return_value=True),
              patch.object(login.time, "sleep", side_effect=lambda _: next(updates)())):
            code, output = self.run_command(login.run_display, attempt)
        self.assertEqual(code, login.EXIT_OK)
        self.assertLess(output.index("█▀"), output.index("█▄"))
        self.assertEqual(login._delivered(attempt), 0)
        self.assertFalse(login._is_locked(FileLock(attempt / "display.lock")))

    @unittest.skipUnless(os.name == "nt", "Windows process creation flags")
    def test_background_worker_uses_effective_windowless_flags(self) -> None:
        attempt, _ = self.reserve()
        with patch.object(login.terminal, "spawn_windows") as spawn:
            login._spawn_worker(attempt, Path("skill"))
        _, flags = spawn.call_args.args
        self.assertTrue(flags & login.subprocess.CREATE_NO_WINDOW)
        self.assertFalse(flags & login.subprocess.DETACHED_PROCESS)

    def test_second_and_stale_workers_refuse_to_run(self) -> None:
        attempt, launching = self.reserve()
        worker = self.hold_worker(attempt)
        self.assertEqual(login.run_worker(self.runtime, attempt), login.EXIT_FAILED)
        worker.release()
        launching.release()
        self.reserve()
        self.assertEqual(login.run_worker(self.runtime, attempt), login.EXIT_FAILED)

    def test_wait_keeps_its_result_when_a_new_login_completes_between_polls(self) -> None:
        first, launching = self.reserve()
        worker = self.hold_worker(first)
        launching.release()

        def finish_first_then_start_second(_delay: float) -> None:
            login._write_json(first / "result.json", {
                "state": "failed", "code": "LOGIN_STATE_SAVE_FAILED", "finished": time.time(),
            })
            worker.release()
            with patch.object(login, "ensure_chromium"):
                code, _ = self.run_command(
                    login.start, Path("skill"), wait_seconds=0,
                    spawn=lambda attempt, _root: login._write_result(attempt, "logged_in"),
                )
            self.assertEqual(code, login.EXIT_OK)

        with patch.object(login.time, "sleep", side_effect=finish_first_then_start_second):
            code, output = self.run_command(login.wait, first.name, 1)
        self.assertEqual(code, login.EXIT_FAILED)
        self.assertIn("LOGIN_STATE_SAVE_FAILED", output)
        second = login._active_attempt(self.runtime)
        self.assertNotEqual(first, second)
        self.assertEqual(self.run_command(login.wait, second.name, 0), (login.EXIT_OK, "LOGIN_OK\n"))

    def test_wait_reads_terminal_result_when_worker_exits_between_reads(self) -> None:
        attempt, launching = self.reserve()
        launching.release()

        def finish_before_lock_check(path: Path) -> bool:
            self.assertEqual(path, attempt)
            login._write_result(attempt, "failed", "LOGIN_CANCELLED")
            return False

        with patch.object(login, "_attempt_running", side_effect=finish_before_lock_check):
            code, output = self.run_command(login.wait, attempt.name, 0)
        self.assertEqual(code, login.EXIT_FAILED)
        self.assertIn("LOGIN_CANCELLED", output)

    def test_result_expires_after_ten_minutes(self) -> None:
        attempt, launching = self.reserve()
        launching.release()
        with patch.object(login.time, "time", return_value=1000):
            login._write_result(attempt, "logged_in")
        with patch.object(login.time, "time", return_value=1599):
            self.assertEqual(self.run_command(login.wait, attempt.name, 0)[0], login.EXIT_OK)
        with patch.object(login.time, "time", return_value=1600):
            code, output = self.run_command(login.wait, attempt.name, 0)
        self.assertEqual(code, login.EXIT_NO_LOGIN)
        self.assertIn("LOGIN_RESULT_UNAVAILABLE", output)
        self.assertFalse(attempt.exists())

    def test_unknown_result_expires_without_restarting_the_retention_clock(self) -> None:
        attempt, launching = self.reserve()
        launching.release()
        for now in (1000, 1599):
            with patch.object(login.time, "time", return_value=now):
                code, output = self.run_command(login.wait, attempt.name, 0)
            self.assertEqual(code, login.EXIT_FAILED)
            self.assertIn("LOGIN_RESULT_UNKNOWN", output)
            self.assertEqual(login.read_status(attempt).get("finished"), 1000)
        with patch.object(login.time, "time", return_value=1600):
            code, output = self.run_command(login.wait, attempt.name, 0)
        self.assertEqual(code, login.EXIT_NO_LOGIN)
        self.assertIn("LOGIN_RESULT_UNAVAILABLE", output)
        self.assertFalse(attempt.exists())

    def test_starting_another_login_prunes_expired_attempt_records(self) -> None:
        attempt, launching = self.reserve()
        launching.release()
        with patch.object(login.time, "time", return_value=1000):
            login._write_result(attempt, "logged_in")
        (attempt / ".tmp-interrupted").write_bytes(b"fixture")
        with (patch.object(login.time, "time", return_value=1600), patch.object(login, "ensure_chromium")):
            code, _ = self.run_command(login.start, Path("skill"), wait_seconds=0,
                                       spawn=lambda new, _root: login._write_result(new, "logged_in"))
        self.assertEqual(code, login.EXIT_OK)
        self.assertFalse(attempt.exists())

    def test_foreground_requires_a_terminal(self) -> None:
        code, output = self.run_command(login.start, Path("skill"), foreground=True)
        self.assertEqual(code, login.EXIT_FAILED)
        self.assertIn("LOGIN_TERMINAL_REQUIRED", output)
        self.assertIsNone(login._active_attempt(self.runtime))


if __name__ == "__main__":
    unittest.main()
