"""Turn Yuanbao's WeChat login QR image into a clean module grid, a PNG and plain text."""
from __future__ import annotations

import io
import math
from collections import Counter
from pathlib import Path

QUIET_ZONE = 4


def module_grid(data: bytes) -> list[list[bool]]:
    """Detect the module grid (True = dark) in a square QR image."""
    from PIL import Image

    with Image.open(io.BytesIO(data)) as image:
        if image.width != image.height or not 21 <= image.width <= 1000:
            raise RuntimeError("二维码图片格式发生变化。")
        rgba = image.convert("RGBA")
        background = Image.new("RGBA", rgba.size, "white")
        gray = Image.alpha_composite(background, rgba).convert("L")
        pixels = gray.tobytes()
        size = image.width
    rows = [[pixels[y * size + x] < 128 for x in range(size)] for y in range(size)]
    runs: Counter[int] = Counter()
    for row in rows:
        start = 0
        for x in range(1, len(row) + 1):
            if x == len(row) or row[x] != row[start]:
                if row[start]:
                    runs[x - start] += 1
                start = x
    lengths = [length for length, count in runs.items() if count >= 3]
    unit = math.gcd(*lengths) if lengths else 0
    if unit < 1 or len(rows) % unit or not 21 <= len(rows) // unit <= 110:
        raise RuntimeError("无法识别二维码像素。")
    return [[row[x] for x in range(unit // 2, len(row), unit)] for row in rows[unit // 2::unit]]


def _padded(grid: list[list[bool]]) -> list[list[bool]]:
    width = len(grid[0]) + 2 * QUIET_ZONE
    blank = [False] * width
    padded = [blank[:] for _ in range(QUIET_ZONE)]
    padded += [[False] * QUIET_ZONE + list(row) + [False] * QUIET_ZONE for row in grid]
    padded += [blank[:] for _ in range(QUIET_ZONE)]
    return padded


def render_text(grid: list[list[bool]]) -> str:
    """Unicode half-block rendering (dark modules are filled) with a quiet zone."""
    padded = _padded(grid)
    if len(padded) % 2:
        padded.append([False] * len(padded[0]))
    chars = {(False, False): " ", (True, False): "▀", (False, True): "▄", (True, True): "█"}
    return "\n".join("".join(chars[a, b] for a, b in zip(padded[y], padded[y + 1]))
                     for y in range(0, len(padded), 2))


def render_png(grid: list[list[bool]], path: Path, scale: int = 10) -> None:
    """Write a black-on-white PNG with a quiet zone, readable by any phone camera."""
    from PIL import Image

    padded = _padded(grid)
    size = len(padded)
    image = Image.new("L", (size, size), 255)
    image.putdata([0 if dark else 255 for row in padded for dark in row])
    image.resize((size * scale, size * scale), Image.NEAREST).save(path, format="PNG")
    try:
        path.chmod(0o600)
    except OSError:
        pass
