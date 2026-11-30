from __future__ import annotations

import json
import os
import tempfile
import traceback
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from runtime._lock import FileLock
from runtime.yuanbao import (
    PARSE_API,
    USER_INFO,
    LoginStateReadError,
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

    def test_strict_cookie_header_preserves_valid_legacy_fields(self) -> None:
        state = {"cookies": [
            {"name": "empty", "value": "", "domain": "YUANBAO.TENCENT.COM"},
            cookie("quoted", ".tencent.com", value='"value%20encoded"'),
        ]}
        self.assertEqual(cookie_header(state, strict=True), 'empty=; quoted="value%20encoded"')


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

    def test_only_missing_state_means_no_login(self) -> None:
        self.assertEqual(load_cookie(self.runtime), "")
        path = state_file(self.runtime)
        path.parent.mkdir(parents=True)
        for contents in ("{not json", "{}", '{"cookies": [null]}'):
            with self.subTest(contents=contents):
                path.write_text(contents, encoding="utf-8")
                with self.assertRaises(LoginStateReadError):
                    load_cookie(self.runtime)
                self.assertEqual(path.read_text(encoding="utf-8"), contents)

    def test_corrupt_cookie_fields_raise_a_safe_read_error(self) -> None:
        for field, value in (("name", "invalid name"), ("value", "fixture" + chr(0)),
                             ("domain", ""), ("path", "relative"), ("expires", "later")):
            with self.subTest(field=field):
                saved = {**cookie("fixture", "yuanbao.tencent.com"), field: value}
                write_state(self.runtime, {"cookies": [saved]})
                with self.assertRaises(LoginStateReadError) as caught:
                    load_cookie(self.runtime)
                self.assertNotIn("fixture", str(caught.exception))

    def test_read_retries_temporary_windows_sharing_errors(self) -> None:
        error = PermissionError("sharing violation")
        error.winerror = 32
        write_state(self.runtime, {"cookies": [cookie("a", "yuanbao.tencent.com")]})
        contents = state_file(self.runtime).read_text(encoding="utf-8")
        with (patch.object(Path, "read_text", side_effect=[error, contents]) as read,
              patch("runtime._retry.time.sleep")):
            self.assertEqual(load_cookie(self.runtime), "a=a-value")
        self.assertEqual(read.call_count, 2)

    @unittest.skipUnless(os.name == "nt", "Windows replacement sharing rules")
    def test_state_is_saved_after_a_reader_releases_it(self) -> None:
        write_state(self.runtime, {"cookies": [cookie("old", "yuanbao.tencent.com")]})
        with state_file(self.runtime).open(encoding="utf-8") as reader, patch("time.sleep", side_effect=lambda _: reader.close()):
            write_state(self.runtime, {"cookies": [cookie("new", "yuanbao.tencent.com")]})
        self.assertEqual(load_cookie(self.runtime), "new=new-value")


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

    def test_login_check_hides_request_error_details_from_tracebacks(self) -> None:
        def rejected(request: httpx.Request) -> httpx.Response:
            raise httpx.LocalProtocolError("synthetic sensitive detail", request=request)

        with httpx.Client(transport=httpx.MockTransport(rejected)) as client:
            try:
                check_login(client, "a=b")
            except RuntimeError as error:
                self.assertNotIn("synthetic sensitive detail", "".join(traceback.format_exception(error)))
            else:
                self.fail("expected a sanitized login check error")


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
