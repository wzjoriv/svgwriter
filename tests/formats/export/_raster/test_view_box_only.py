"""
Documents sized only by a ``viewBox`` render like a browser: the viewBox gives the size.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

import svgwriter as svg


@pytest.mark.parametrize(("view_box", "size"), [((-50, -50, 100, 100), (100, 100)), ((-200, -10, 400, 50), (400, 50)),
                                                ((10, 20, 30, 60), (30, 60)), ((-3, -7, 12, 4), (12, 4))])
def test_view_box_only_document_fills_its_size(tmp_path: Path, view_box: tuple[float, ...], size: tuple[int, int]) -> None:
    x, y, width, height = view_box
    source = tmp_path / "boxed.svg"
    source.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {width} {height}">'
                      f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="#00ff00"/></svg>', encoding="utf-8")
    target = tmp_path / "boxed.png"
    svg.Document.open(source).save(target)
    image = Image.open(target).convert("RGBA")
    assert image.size == size
    assert {image.getpixel((0, 0)), image.getpixel((size[0] - 1, size[1] - 1)),
            image.getpixel((size[0] // 2, size[1] // 2))} == {(0, 255, 0, 255)}
