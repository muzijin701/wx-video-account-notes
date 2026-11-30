from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from runtime.yuanbao import (
    FEED_API,
    PARSE_API,
    YUANBAO,
    LoginRequired,
    check_login,
    load_cookie,
)

SHARE_LINK = re.compile(r"https://weixin\.qq\.com/sph/[A-Za-z0-9_-]+/?")


def _video_urls(payload: dict) -> list[str]:
    feed_info = payload.get("data", {}).get("feedInfo", {})
    urls = []
    for key in ("h264VideoInfo", "h265VideoInfo"):
        info = feed_info.get(key)
        url = info.get("videoUrl") if isinstance(info, dict) else None
        if isinstance(url, str) and url and url not in urls:
            urls.append(url)
    url = feed_info.get("videoUrl")
    if isinstance(url, str) and url and url not in urls:
        urls.append(url)
    return urls


def _pick_image_urls(payload: dict) -> list[str]:
    feed_info = payload.get("data", {}).get("feedInfo", {})
    urls: list[str] = []
    for item in feed_info.get("picInfo") or []:
        if isinstance(item, dict) and item.get("url"):
            urls.append(item["url"])
    return urls


def parse_feed_payload(payload: dict) -> dict:
    author_info = payload.get("data", {}).get("authorInfo", {})
    feed_info = payload.get("data", {}).get("feedInfo", {})
    image_urls = _pick_image_urls(payload)
    bgm = feed_info.get("bgmInfo")
    bgm = bgm if isinstance(bgm, dict) else {}
    video_urls = _video_urls(payload)
    if not video_urls and not image_urls and not feed_info.get("coverUrl"):
        raise RuntimeError("No downloadable media URL found in the Channels response")
    video_url = video_urls[0] if video_urls else ""
    media_type = "video" if video_urls else "image"
    return {
        "video_url": video_url,
        "video_urls": video_urls,
        "image_urls": image_urls,
        "cover_url": feed_info.get("coverUrl") or "",
        "bgm_urls": [url for url in dict.fromkeys(bgm.get(key) for key in ("bgmUrl", "mediaStreamingUrl")) if url],
        "feed_info": feed_info,
        "media_type": media_type,
        "author": author_info.get("nickname") or feed_info.get("nickname") or feed_info.get("authorName") or "",
        "title": feed_info.get("description") or feed_info.get("desc") or feed_info.get("title") or "",
        "raw_text": json.dumps(payload, ensure_ascii=False, indent=2),
    }


def resolve_share_link(share_url: str, runtime_path: Path, transport=None) -> dict:
    """Resolve a share link with the saved Yuanbao login; raises LoginRequired when it is absent or rejected."""
    import httpx

    if not SHARE_LINK.fullmatch(share_url):
        raise RuntimeError("视频号分享链接格式不正确，应为 https://weixin.qq.com/sph/...。")
    cookie = load_cookie(runtime_path)
    if not cookie:
        raise LoginRequired("尚未保存元宝登录态，需要先用微信扫码登录元宝。")
    try:
        with httpx.Client(timeout=30, follow_redirects=False, transport=transport) as client:
            if not check_login(client, cookie):
                raise LoginRequired("元宝登录态已失效，需要重新用微信扫码登录。")
            response = client.post(
                PARSE_API, json={"type": "video_channel_url", "url": share_url, "scene": 1},
                headers={"Cookie": cookie, "Referer": YUANBAO, "Origin": YUANBAO.rstrip("/")})
            if response.status_code == 401:
                raise LoginRequired("元宝登录态已失效，需要重新用微信扫码登录。")
            response.raise_for_status()
            parsed = response.json()
            if not isinstance(parsed, dict) or parsed.get("code") != 0 or not isinstance(parsed.get("data"), dict):
                raise RuntimeError("元宝未能解析该链接：内容不可用，或元宝接口已变化。")
            playable = parsed["data"].get("playable_url")
            target = urlsplit(playable) if isinstance(playable, str) else None
            if (target is None or target.scheme != "https" or target.hostname != "channels.weixin.qq.com"
                    or target.username or target.password or target.port not in (None, 443)):
                raise RuntimeError("元宝返回的视频号地址发生变化，无法继续。")
            query = parse_qs(target.query)
            if not query.get("token") or not query.get("eid"):
                raise RuntimeError("元宝返回缺少视频号访问参数，无法继续。")
            feed_response = client.post(
                FEED_API, json={"baseReq": {"generalToken": query["token"][0]}, "exportId": query["eid"][0]},
                headers={"Referer": "https://channels.weixin.qq.com/finder-preview/pages/feed",
                         "Origin": "https://channels.weixin.qq.com"})
            feed_response.raise_for_status()
            feed = feed_response.json()
    except httpx.HTTPStatusError as exc:
        raise RuntimeError(f"解析请求失败（HTTP {exc.response.status_code}），请稍后重试。") from None
    except httpx.RequestError as exc:
        raise RuntimeError("无法连接元宝或视频号服务，请检查网络后重试。") from exc
    except ValueError as exc:
        raise RuntimeError("元宝或视频号返回了无法识别的内容，上游接口可能已变化。") from exc
    data = feed.get("data") if isinstance(feed, dict) else None
    error = data.get("errMsg") or {} if isinstance(data, dict) else {}
    if (not isinstance(data, dict) or feed.get("errCode", 0) != 0 or not isinstance(error, dict)
            or error.get("type", 0) != 0 or error.get("title") or error.get("content")):
        raise RuntimeError("媒体动态不可用或视频号接口已变化，请换可用链接后重试。")
    if not isinstance(data.get("feedInfo"), dict):
        raise RuntimeError("视频号返回的动态信息格式发生变化。")
    try:
        resolved = parse_feed_payload(feed)
    except (AttributeError, RuntimeError, TypeError) as exc:
        raise RuntimeError("媒体动态缺少可下载内容，请换可用链接后重试。") from exc
    resolved["raw_text"] = json.dumps({"parse": parsed, "feed": feed}, ensure_ascii=False, indent=2)
    return resolved
