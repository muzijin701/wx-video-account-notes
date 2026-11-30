"""Obtain the project-private Chromium the first time a Yuanbao login needs it."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

MISSING_LIBRARIES = (
    "缺少 Chromium 所需的系统运行库。请按 Playwright 的提示手动安装"
    "（例如 `playwright install-deps chromium`，通常需要管理员权限），然后重试。"
)


def browsers_path(runtime_path: Path) -> Path:
    return runtime_path / "browsers"


def use_private_browsers(runtime_path: Path) -> Path:
    path = browsers_path(runtime_path)
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(path)
    return path


def chromium_ready(runtime_path: Path) -> bool:
    use_private_browsers(runtime_path)
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        return Path(playwright.chromium.executable_path).is_file()


def ensure_chromium(runtime_path: Path) -> None:
    """Download Chromium into the private runtime unless it is already there."""
    path = use_private_browsers(runtime_path)
    if chromium_ready(runtime_path):
        return
    path.mkdir(parents=True, exist_ok=True)
    print("[wx-video-account-notes] 首次登录元宝，正在下载私有 Chromium（约 150–200 MB）。", file=sys.stderr, flush=True)
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    result = subprocess.run([sys.executable, "-m", "playwright", "install", "--no-shell", "chromium"],
                            stdout=sys.stderr, creationflags=flags,
                            env={**os.environ, "PLAYWRIGHT_BROWSERS_PATH": str(path)})
    if result.returncode != 0 or not chromium_ready(runtime_path):
        raise RuntimeError("Chromium 下载失败，请检查网络后重试。")
