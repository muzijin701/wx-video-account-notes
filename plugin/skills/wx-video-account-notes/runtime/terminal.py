"""Open a dedicated, user-visible terminal for the QR fallback."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def spawn_windows(command: list[str], flags: int, **options) -> subprocess.Popen:
    try:
        return subprocess.Popen(command, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, **options)
    except OSError:
        return subprocess.Popen(command, creationflags=flags, **options)


def _visible_windows_session() -> bool:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetProcessWindowStation.restype = wintypes.HANDLE
    user32.GetUserObjectInformationW.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                                  wintypes.DWORD, ctypes.POINTER(wintypes.DWORD))
    flags = (wintypes.DWORD * 3)()
    # UOI_FLAGS returns USEROBJECTFLAGS, whose dwFlags field contains WSF_VISIBLE.
    return bool(user32.GetUserObjectInformationW(user32.GetProcessWindowStation(), 1, flags,
                                                 ctypes.sizeof(flags), None) and flags[2] & 1)


def launch(command: list[str], skill_root: Path) -> subprocess.Popen | None:
    environment = {**os.environ, "PYTHONPATH": str(skill_root)}
    if os.name == "nt":
        if not _visible_windows_session():
            return None
        return spawn_windows(command, subprocess.CREATE_NEW_CONSOLE, cwd=skill_root, env=environment)

    display = os.environ.get("DISPLAY")
    if sys.platform != "darwin" and not (display or os.environ.get("WAYLAND_DISPLAY")):
        return None
    wezterm = shutil.which("wezterm")
    if wezterm is None and sys.platform == "darwin":
        app_executable = Path("/Applications/WezTerm.app/Contents/MacOS/wezterm")
        if app_executable.is_file():
            wezterm = str(app_executable)
    if wezterm:
        terminal = [wezterm, "start", "--always-new-process", "--"]
    elif display and (xterm := shutil.which("xterm")):
        terminal = [xterm, "-T", "WeChat QR", "-e"]
    else:
        return None
    return subprocess.Popen([*terminal, *command], start_new_session=True, cwd=skill_root, env=environment,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def enable_ansi() -> bool:
    if not sys.stdout.isatty():
        return False
    if os.name != "nt":
        return True

    import ctypes
    import msvcrt
    from ctypes import wintypes

    handle = wintypes.HANDLE(msvcrt.get_osfhandle(sys.stdout.fileno()))
    mode = wintypes.DWORD()
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    return bool(kernel32.GetConsoleMode(handle, ctypes.byref(mode))
                and kernel32.SetConsoleMode(handle, mode.value | 0x0004))  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
