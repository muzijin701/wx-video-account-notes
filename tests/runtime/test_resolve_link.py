from __future__ import annotations

import json
import tempfile
import traceback
import unittest
from pathlib import Path

import httpx

from runtime.resolve_link import parse_feed_payload, resolve_share_link
from runtime.yuanbao import FEED_API, PARSE_API, USER_INFO, LoginRequired, LoginStateReadError, write_state

LINK = "https://weixin.qq.com/sph/example"
SIGNED_IN = {"code": 0, "userId": "user-1", "anonUser": {"isAnon": False}}
PLAYABLE = "https://channels.weixin.qq.com/finder-preview/pages/feed?token=T&eid=E"


def feed_response(feed_info: dict, author: dict | None = None) -> dict:
    return {"errCode": 0, "data": {"errMsg": {"type": 0}, "feedInfo": feed_info, "authorInfo": author or {}}}


class Upstream:
    def __init__(self, identity=(200, SIGNED_IN), parse=(200, None), feed=(200, None)) -> None:
        self.identity = identity
        self.parse = parse
        self.feed = feed
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        url = str(request.url)
        if url == USER_INFO:
            return httpx.Response(self.identity[0], json=self.identity[1])
        if url == PARSE_API:
            body = self.parse[1] if self.parse[1] is not None else {"code": 0, "data": {"playable_url": PLAYABLE}}
            return httpx.Response(self.parse[0], json=body)
        if url == FEED_API:
            body = self.feed[1] if self.feed[1] is not None else feed_response(
                {"description": "标题", "videoUrl": "https://example.invalid/video.mp4"}, {"nickname": "作者"})
            return httpx.Response(self.feed[0], json=body)
        raise AssertionError(url)


class ResolveLinkTests(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.runtime = Path(self._directory.name)

    def save_login(self) -> None:
        write_state(self.runtime, {"cookies": [{"name": "session", "value": "secret-value", "domain": ".yuanbao.tencent.com",
                                                "path": "/", "expires": -1}]})

    def resolve(self, upstream: Upstream, link: str = LINK) -> dict:
        return resolve_share_link(link, self.runtime, transport=httpx.MockTransport(upstream))

    def test_resolves_video_with_the_saved_login(self) -> None:
        self.save_login()
        upstream = Upstream()
        resolved = self.resolve(upstream)
        self.assertEqual(resolved["title"], "标题")
        self.assertEqual(resolved["author"], "作者")
        self.assertEqual(resolved["video_url"], "https://example.invalid/video.mp4")
        parse = next(request for request in upstream.requests if str(request.url) == PARSE_API)
        self.assertEqual(parse.headers["Cookie"], "session=secret-value")
        self.assertEqual(json.loads(parse.content), {"type": "video_channel_url", "url": LINK, "scene": 1})
        feed = next(request for request in upstream.requests if str(request.url) == FEED_API)
        self.assertEqual(json.loads(feed.content), {"baseReq": {"generalToken": "T"}, "exportId": "E"})
        self.assertNotIn("Cookie", feed.headers)

    def test_raw_text_keeps_both_responses_but_never_the_cookie(self) -> None:
        self.save_login()
        resolved = self.resolve(Upstream())
        raw = json.loads(resolved["raw_text"])
        self.assertEqual(set(raw), {"parse", "feed"})
        self.assertNotIn("secret-value", resolved["raw_text"])

    def test_resolves_image_post(self) -> None:
        self.save_login()
        feed = feed_response({"picInfo": [{"url": "https://example.invalid/one.jpg"}]})
        resolved = self.resolve(Upstream(feed=(200, feed)))
        self.assertEqual(resolved["media_type"], "image")
        self.assertEqual(resolved["image_urls"], ["https://example.invalid/one.jpg"])

    def test_missing_state_requires_login_without_any_request(self) -> None:
        upstream = Upstream()
        with self.assertRaises(LoginRequired):
            self.resolve(upstream)
        self.assertEqual(upstream.requests, [])

    def test_rejected_or_anonymous_identity_requires_login(self) -> None:
        self.save_login()
        for identity in ((401, {}), (200, {"code": 0, "anonUser": {"isAnon": True}})):
            with self.subTest(identity=identity[0]), self.assertRaises(LoginRequired):
                self.resolve(Upstream(identity=identity))

    def test_unclear_identity_keeps_the_state_and_is_not_a_login_request(self) -> None:
        self.save_login()
        before = (self.runtime / "login" / "yuanbao-state.json").read_bytes()
        for identity in ((500, {}), (200, {"code": 0})):
            with self.subTest(identity=identity[0]):
                with self.assertRaises(RuntimeError) as context:
                    self.resolve(Upstream(identity=identity))
                self.assertNotIsInstance(context.exception, LoginRequired)
        self.assertEqual((self.runtime / "login" / "yuanbao-state.json").read_bytes(), before)

    def test_parse_401_requires_login(self) -> None:
        self.save_login()
        with self.assertRaises(LoginRequired):
            self.resolve(Upstream(parse=(401, {})))

    def test_connection_failure_is_a_plain_error(self) -> None:
        self.save_login()

        def offline(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("offline")

        with self.assertRaisesRegex(RuntimeError, "无法连接元宝") as context:
            resolve_share_link(LINK, self.runtime, transport=httpx.MockTransport(offline))
        self.assertNotIsInstance(context.exception, LoginRequired)

    def test_parse_request_failure_hides_sensitive_transport_details(self) -> None:
        self.save_login()

        def rejected(request: httpx.Request) -> httpx.Response:
            if str(request.url) == USER_INFO:
                return httpx.Response(200, json=SIGNED_IN)
            raise httpx.LocalProtocolError("synthetic sensitive detail", request=request)

        with self.assertRaisesRegex(RuntimeError, "无法连接元宝") as caught:
            resolve_share_link(LINK, self.runtime, transport=httpx.MockTransport(rejected))
        self.assertNotIn("synthetic sensitive detail", "".join(traceback.format_exception(caught.exception)))

    def test_malformed_saved_cookie_stops_before_issuing_requests(self) -> None:
        write_state(self.runtime, {"cookies": [{"name": "fixture", "value": "value", "domain": ""}]})
        upstream = Upstream()
        with self.assertRaises(LoginStateReadError):
            self.resolve(upstream)
        self.assertEqual(upstream.requests, [])

    def test_rejects_malformed_links_before_any_request(self) -> None:
        self.save_login()
        for link in ("https://example.com/sph/abc", "http://weixin.qq.com/sph/abc", LINK + "?x=1", "not a link"):
            with self.subTest(link=link):
                upstream = Upstream()
                with self.assertRaisesRegex(RuntimeError, "分享链接格式"):
                    self.resolve(upstream, link)
                self.assertEqual(upstream.requests, [])

    def test_changed_parse_responses_are_reported(self) -> None:
        self.save_login()
        for body, message in (
            ({"code": 1}, "未能解析"),
            ({"code": 0, "data": {"playable_url": "https://evil.example/x?token=T&eid=E"}}, "地址发生变化"),
            ({"code": 0, "data": {"playable_url": "https://channels.weixin.qq.com/x"}}, "缺少视频号访问参数"),
        ):
            with self.subTest(message=message), self.assertRaisesRegex(RuntimeError, message):
                self.resolve(Upstream(parse=(200, body)))

    def test_unavailable_feed_is_reported(self) -> None:
        self.save_login()
        body = {"errCode": 0, "data": {"errMsg": {"type": 1, "title": "不可用"}, "feedInfo": {}}}
        with self.assertRaisesRegex(RuntimeError, "媒体动态不可用"):
            self.resolve(Upstream(feed=(200, body)))
        with self.assertRaisesRegex(RuntimeError, "缺少可下载内容"):
            self.resolve(Upstream(feed=(200, feed_response({"description": "没有媒体"}))))
    def test_prefers_author_info_and_description(self) -> None:
        payload = {
            "data": {
                "authorInfo": {"nickname": "GitHubStore"},
                "feedInfo": {
                    "description": "颠覆 3D 建模常识的新技术 R3",
                    "videoUrl": "https://example.invalid/video.mp4",
                },
            }
        }

        parsed = parse_feed_payload(payload)

        self.assertEqual(parsed["author"], "GitHubStore")
        self.assertEqual(parsed["title"], "颠覆 3D 建模常识的新技术 R3")
        self.assertEqual(parsed["video_url"], "https://example.invalid/video.mp4")
        self.assertEqual(parsed["media_type"], "video")

    def test_mixed_media_and_music_are_preserved(self) -> None:
        feed = {"data": {"feedInfo": {"h264VideoInfo": {"videoUrl": "h264"}, "videoUrl": "other", "picInfo": [{"url": "one"}, {"url": "two"}], "coverUrl": "cover", "bgmInfo": {"bgmUrl": "music", "mediaStreamingUrl": "backup"}}}}
        parsed = parse_feed_payload(feed)
        self.assertEqual(parsed["video_url"], "h264")
        self.assertEqual(parsed["video_urls"], ["h264", "other"])
        self.assertEqual(parsed["image_urls"], ["one", "two"])
        self.assertEqual(parsed["cover_url"], "cover")
        self.assertEqual(parsed["bgm_urls"], ["music", "backup"])

    def test_parse_feed_payload_supports_image_feed_without_video_url(self) -> None:
        payload = {
            "data": {
                "authorInfo": {"nickname": "NatureSkills"},
                "feedInfo": {
                    "description": "开源项目动态",
                    "mediaType": 2,
                    "picInfo": [
                        {"url": "https://example.invalid/one.jpg"},
                        {"url": "https://example.invalid/two.jpg"},
                    ],
                },
            }
        }

        parsed = parse_feed_payload(payload)

        self.assertEqual(parsed["media_type"], "image")
        self.assertEqual(parsed["image_urls"], ["https://example.invalid/one.jpg", "https://example.invalid/two.jpg"])
        self.assertEqual(parsed["video_url"], "")


if __name__ == "__main__":
    unittest.main()
