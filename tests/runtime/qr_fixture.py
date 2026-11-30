from __future__ import annotations

import io
import random

from PIL import Image


def fake_qr_grid(seed: int = 1, modules: int = 29) -> list[list[bool]]:
    """A deterministic QR-like module grid: three finder patterns plus noise (not scannable)."""
    rng = random.Random(seed)
    grid = [[rng.random() < 0.5 for _ in range(modules)] for _ in range(modules)]

    def finder(top: int, left: int) -> None:
        for y in range(7):
            for x in range(7):
                grid[top + y][left + x] = y in (0, 6) or x in (0, 6) or (2 <= y <= 4 and 2 <= x <= 4)

    finder(0, 0)
    finder(0, modules - 7)
    finder(modules - 7, 0)
    return grid


def fake_qr_png(grid: list[list[bool]], scale: int = 8) -> bytes:
    size = len(grid)
    image = Image.new("L", (size, size), 255)
    image.putdata([0 if dark else 255 for row in grid for dark in row])
    output = io.BytesIO()
    image.resize((size * scale, size * scale), Image.NEAREST).save(output, format="PNG")
    return output.getvalue()