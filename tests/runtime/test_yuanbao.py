from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import httpx

from runtime._lock import FileLock
from runtime.yuanbao import (
    PARSE_API,
    USER_INFO,
    check_login,
    cookie_header,
    interpret_identity,
    load_cookie,
    state_file,
    write_state,
)


def cookie(name: str, domain: str, **extra: object) -> dict:
    return {"name": name, "value": name + "-value", "domain": domain, "path": "/", "expires": -1, **extra}


class CookieHeaderTests(unittest.TestCase):
    def test_includes_only_cookies_that_apply_to_the_parse_api(self) -> None:
        state = {"cookies": [
            cookie("host", "yuanbao.tencent.com"),
            cookie("parent", ".tencent.com"),
            cookie("other", "example.com"),
            cookie("sibling", "weixin.qq.com"),
            cookie("subdomain", "app.yuanbao.tencent.com"),
            cookie("scoped", "yuanbao.tencent.com", path="/admin"),
        ]}
        self.assertEqual(cookie_header(state, PARSE_API), "host=host-value; parent=parent-value")

    def test_skips_expired_cookies_but_keeps_session_and_future_ones(self) -> None:
        state = {"cookies": [
            cookie("old", "yuanbao.tencent.com", expires=100.0),
            cookie("fresh", "yuanbao.tencent.com", expires=5000.0),
            cookie("session", "yuanbao.tencent.com", expires=-1),
        ]}
        self.assertEqual(cookie_header(state, PARSE_API, now=1000.0), "fresh=fresh-value; session=session-value")

    def test_tolerates_malformed_state(self) -> None:
        for state in ({}, {"cookies": "x"}, {"cookies": [None, {"name": 1}, {"name": "a", "value": "b"}]}):
            with self.subTest(state=state):
                self.assertEqual(cookie_header(state), "")


class StateFileTests(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.runtime = Path(self._directory.name)

    def test_round_trip_and_atomic_replacement(self) -> None:
        write_state(self.runtime, {"cookies": [cookie("a", "yuanbao.tencent.com")]})
        self.assertEqual(load_cookie(self.runtime), "a=a-value")
        write_state(self.runtime, {"cookies": [cookie("b", "yuanbao.tencent.com")]})
        self.assertEqual(load_cookie(self.runtime), "b=b-value")
        self.assertEqual([path.name for path in state_file(self.runtime).parent.iterdir()], ["yuanbao-state.json"])

    def test_missing_or_corrupt_state_means_no_login(self) -> None:
        self.assertEqual(load_cookie(self.runtime), "")
        state_file(self.runtime).parent.mkdir(parents=True)
        state_file(self.runtime).write_text("{not json", encoding="utf-8")
        self.assertEqual(load_cookie(self.runtime), "")


class IdentityTests(unittest.TestCase):
    def test_interpret_identity(self) -> None:
        signed_in = {"code": 0, "userId": "u", "anonUser": {"isAnon": False}}
        self.assertTrue(interpret_identity(200, signed_in))
        self.assertFalse(interpret_identity(401, None))
        self.assertFalse(interpret_identity(200, {"code": 0, "anonUser": {"isAnon": True}}))
        for status, body in ((500, {}), (200, None), (200, {}), (200, {"code": 7}), (200, {"code": 0, "userId": "u"}),
                             (200, {"code": 0, "userId": " ", "anonUser": {"isAnon": False}})):
            with self.subTest(status=status, body=body), self.assertRaises(RuntimeError):
                interpret_identity(status, body)

    def test_check_login_sends_the_cookie_and_handles_connection_errors(self) -> None:
        seen: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            return httpx.Response(200, json={"code": 0, "userId": "u", "anonUser": {"isAnon": False}})

        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            self.assertTrue(check_login(client, "a=b"))
            self.assertFalse(check_login(client, ""))
        self.assertEqual(str(seen[0].url), USER_INFO)
        self.assertEqual(seen[0].headers["Cookie"], "a=b")
        self.assertEqual(len(seen), 1)

        def offline(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("offline")

        with httpx.Client(transport=httpx.MockTransport(offline)) as client:
            with self.assertRaisesRegex(RuntimeError, "无法连接元宝"):
                check_login(client, "a=b")


class FileLockTests(unittest.TestCase):
    def test_second_holder_is_refused_until_release(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "x" / "lock"
            first, second = FileLock(path), FileLock(path)
            self.assertTrue(first.acquire())
            self.assertFalse(second.acquire())
            first.release()
            self.assertTrue(second.acquire())
            second.release()


if __name__ == "__main__":
    unittest.main()