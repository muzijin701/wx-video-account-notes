"""Yuanbao endpoints and the locally saved Yuanbao login state.

The login state holds credentials: never print it, log it or copy it into note materials.
"""
from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

YUANBAO = "https://yuanbao.tencent.com/"
USER_INFO = YUANBAO + "api/getuserinfo"
PARSE_API = YUANBAO + "api/weixin/get_parse_result"
FEED_API = "https://channels.weixin.qq.com/finder-preview/api/feed/get_feed_info"


class LoginRequired(RuntimeError):
    """The Yuanbao login state is absent or was explicitly rejected."""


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
        os.replace(temporary, state_file(runtime_path))
    finally:
        temporary.unlink(missing_ok=True)


def cookie_header(state: dict, url: str = PARSE_API, now: float | None = None) -> str:
    """Build the Cookie header for ``url`` from a Playwright storage state."""
    target = urlsplit(url)
    host = target.hostname or ""
    moment = time.time() if now is None else now
    pairs: list[str] = []
    for item in state.get("cookies", []) if isinstance(state, dict) else []:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str) or not isinstance(item.get("value"), str):
            continue
        domain = str(item.get("domain", "")).lstrip(".")
        if not domain or not (host == domain or host.endswith("." + domain)):
            continue
        if not target.path.startswith(str(item.get("path") or "/")):
            continue
        expires = item.get("expires", -1)
        if isinstance(expires, (int, float)) and expires not in (-1, 0) and expires < moment:
            continue
        pairs.append(f"{item['name']}={item['value']}")
    return "; ".join(pairs)


def load_cookie(runtime_path: Path) -> str:
    """Return the saved Cookie header, or an empty string when nothing usable is saved."""
    try:
        state = json.loads(state_file(runtime_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    return cookie_header(state)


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
    except httpx.RequestError as exc:
        raise RuntimeError("无法连接元宝，请检查网络后重试；已保存的登录态未修改。") from exc
    try:
        body = response.json()
    except ValueError:
        body = None
    return interpret_identity(response.status_code, body)
