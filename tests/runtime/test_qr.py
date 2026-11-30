from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PIL import Image

from runtime import qr
from tests.runtime.qr_fixture import fake_qr_grid, fake_qr_png


class QrTests(unittest.TestCase):
    def test_module_grid_recovers_the_original_modules_at_any_scale(self) -> None:
        grid = fake_qr_grid(seed=3)
        for scale in (4, 8, 10):
            with self.subTest(scale=scale):
                self.assertEqual(qr.module_grid(fake_qr_png(grid, scale)), grid)

    def test_module_grid_rejects_non_square_or_tiny_images(self) -> None:
        import io

        for size in ((40, 30), (10, 10)):
            with self.subTest(size=size):
                output = io.BytesIO()
                Image.new("L", size, 255).save(output, format="PNG")
                with self.assertRaises(RuntimeError):
                    qr.module_grid(output.getvalue())

    def test_text_rendering_has_a_quiet_zone_and_matches_the_grid(self) -> None:
        grid = fake_qr_grid(seed=5)
        lines = qr.render_text(grid).split("\n")
        width = len(grid) + 2 * qr.QUIET_ZONE
        self.assertTrue(all(len(line) == width for line in lines))
        self.assertEqual(len(lines), (len(grid) + 2 * qr.QUIET_ZONE + 1) // 2)
        self.assertEqual(set(lines[0]), {" "})
        decoded = []
        for line in lines:
            top = [char in "▀█" for char in line]
            bottom = [char in "▄█" for char in line]
            decoded += [top, bottom]
        inner = [row[qr.QUIET_ZONE:-qr.QUIET_ZONE] for row in decoded[qr.QUIET_ZONE:qr.QUIET_ZONE + len(grid)]]
        self.assertEqual(inner, grid)

    def test_png_rendering_round_trips_through_module_detection(self) -> None:
        grid = fake_qr_grid(seed=7)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "qr.png"
            qr.render_png(grid, path)
            with Image.open(path) as image:
                self.assertEqual(image.width, image.height)
                self.assertEqual(image.getpixel((0, 0)), 255)
            padded = qr.module_grid(path.read_bytes())
            inner = [row[qr.QUIET_ZONE:-qr.QUIET_ZONE] for row in padded[qr.QUIET_ZONE:-qr.QUIET_ZONE]]
            self.assertEqual(inner, grid)


if __name__ == "__main__":
    unittest.main()