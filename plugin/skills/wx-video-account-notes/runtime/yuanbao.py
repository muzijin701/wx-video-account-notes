"""Yuanbao endpoints and the locally saved Yuanbao login state.

The login state holds credentials: never print it, log it or copy it into note materials.
"""
from __future__ import annotations

import json
import math
import os
import re
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

from runtime._retry import retry_file_access

YUANBAO = "https://yuanbao.tencent.com/"
USER_INFO = YUANBAO + "api/getuserinfo"
PARSE_API = YUANBAO + "api/weixin/get_parse_result"
FEED_API = "https://channels.weixin.qq.com/finder-preview/api/feed/get_feed_info"

_INVALID_STATE = "无法读取本机登录态。已保留原文件，可以选择重新登录。"
# RFC 6265 cookie-pair syntax, including quoted values and empty values.
_COOKIE_NAME = re.compile(r"[!#$%&'*+\-.^_`|~0-9A-Za-z]+")
_COOKIE_OCTETS = r"[\x21\x23-\x2b\x2d-\x3a\x3c-\x5b\x5d-\x7e]*"
_COOKIE_VALUE = re.compile(rf'(?:{_COOKIE_OCTETS}|"{_COOKIE_OCTETS}")')
_DOMAIN_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
_COOKIE_DOMAIN = re.compile(rf"\.?{_DOMAIN_LABEL}(?:\.{_DOMAIN_LABEL})*")
_CONTROL_CHARACTER = re.compile(r"[\x00-\x1f\x7f]")


class LoginRequired(RuntimeError):
    """The Yuanbao login state is absent or was explicitly rejected."""


class LoginStateReadError(RuntimeError):
    """The saved Yuanbao login state exists but cannot be used to check login."""


def login_dir(runtime_path: Path) -> Path:
    return runtime_path / "login"


def state_file(runtime_path: Path) -> Path:
    return login_dir(runtime_path) / "yuanbao-state.json"


def write_state(runtime_path: Path, state: dict) -> None:
    directory = login_dir(runtime_path)
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor, name = tempfile.mkstemp(prefix=".state-", dir=directory)
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            json.dump(state, output, ensure_ascii=False)
            output.flush()
            os.fsync(output.fileno())
        try:
            temporary.chmod(0o600)
        except OSError:
            pass
        destination = state_file(runtime_path)
        retry_file_access(lambda: os.replace(temporary, destination))
    finally:
        temporary.unlink(missing_ok=True)


def _valid_cookie(item: object) -> bool:
    if not isinstance(item, dict):
        return False
    name, value, domain = item.get("name"), item.get("value"), item.get("domain")
    path = item.get("path", "/")
    expires = item.get("expires", -1)
    return (
        isinstance(name, str) and _COOKIE_NAME.fullmatch(name) is not None
        and isinstance(value, str) and _COOKIE_VALUE.fullmatch(value) is not None
        and isinstance(domain, str) and _COOKIE_DOMAIN.fullmatch(domain) is not None
        and isinstance(path, str) and path.startswith("/") and not _CONTROL_CHARACTER.search(path)
        and (type(expires) is int or isinstance(expires, float) and math.isfinite(expires))
    )


def cookie_header(state: object, url: str = PARSE_API, now: float | None = None, *, strict: bool = False) -> str:
    """Build the Cookie header for ``url`` from a Playwright storage state."""
    cookies = state.get("cookies") if isinstance(state, dict) else None
    if not isinstance(cookies, list):
        if strict:
            raise LoginStateReadError(_INVALID_STATE)
        return ""
    target = urlsplit(url)
    host = target.hostname or ""
    moment = time.time() if now is None else now
    pairs: list[str] = []
    for item in cookies:
        if not _valid_cookie(item):
            if strict:
                raise LoginStateReadError(_INVALID_STATE)
            continue
        domain = item["domain"].lstrip(".").lower()
        if not (host == domain or host.endswith("." + domain)):
            continue
        if not target.path.startswith(item.get("path", "/")):
            continue
        expires = item.get("expires", -1)
        if expires not in (-1, 0) and expires < moment:
            continue
        pairs.append(f"{item['name']}={item['value']}")
    return "; ".join(pairs)


def load_cookie(runtime_path: Path) -> str:
    """Return the saved Cookie header or an empty string when no current cookie is saved."""
    try:
        path = state_file(runtime_path)
        state = json.loads(retry_file_access(lambda: path.read_text(encoding="utf-8")))
    except FileNotFoundError:
        return ""
    except (OSError, ValueError):
        raise LoginStateReadError(_INVALID_STATE) from None
    return cookie_header(state, strict=True)


def interpret_identity(status: int, body: object) -> bool:
    """True for a signed-in identity, False when Yuanbao rejects it; RuntimeError when unclear."""
    if status == 401:
        return False
    if status != 200:
        raise RuntimeError("暂时无法检查元宝登录态，请检查网络后重试；已保存的登录态未修改。")
    if not isinstance(body, dict) or not body or body.get("code", 0) not in (0, 200):
        raise RuntimeError("元宝登录检查失败：身份响应发生变化，已保存的登录态未修改。")
    anonymous = body.get("anonUser")
    if isinstance(anonymous, dict) and anonymous.get("isAnon") is True:
        return False
    user_id = body.get("userId")
    if not isinstance(user_id, str) or not user_id.strip() or not isinstance(anonymous, dict) or anonymous.get("isAnon") is not False:
        raise RuntimeError("元宝登录检查失败：未取得可确认的非访客身份，已保存的登录态未修改。")
    return True


def check_login(client, cookie: str) -> bool:
    """Ask Yuanbao whether ``cookie`` is a signed-in identity (``client`` is an httpx.Client)."""
    import httpx

    if not cookie:
        return False
    try:
        response = client.get(USER_INFO, headers={"Cookie": cookie, "Referer": YUANBAO})
    except httpx.RequestError:
        # HTTP protocol errors can include the original header value.
        raise RuntimeError("无法连接元宝，请检查网络后重试；已保存的登录态未修改。") from None
    except ValueError:
        raise LoginStateReadError(_INVALID_STATE) from None
    try:
        body = response.json()
    except ValueError:
        body = None
    return interpret_identity(response.status_code, body)
