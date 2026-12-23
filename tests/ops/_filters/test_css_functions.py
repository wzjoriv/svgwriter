"""CSS filter functions in the ``filter`` property render like the SVG filters they stand for."""

from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg

SIZE = 60
INSIDE = (20, 20)
SHADOW = (33, 33)
TOLERANCE = 0.02


def _pixels(filter_value: str, *, extra: str = "", style: str = "") -> np.ndarray:
    sheet = f"<style>{style}</style>" if style else ""
    markup = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{SIZE}" height="{SIZE}">{sheet}'
              f'<rect class="box" x="10" y="10" width="20" height="20" fill="red" {extra} filter="{filter_value}"/></svg>')
    return svg.Document.from_string(markup).rasterize()


def _same(found: np.ndarray, expected: list[float]) -> bool:
    return bool(np.allclose(found, expected, atol=TOLERANCE))


@pytest.mark.parametrize("shadow", ["drop-shadow(4px 4px 0 blue)", "drop-shadow(blue 4px 4px)"])
def test_drop_shadow_draws_the_element_and_its_shadow(shadow: str) -> None:
    pixels = _pixels(shadow)
    assert _same(pixels[INSIDE], [1, 0, 0, 1]) and _same(pixels[SHADOW], [0, 0, 1, 1])


def test_drop_shadow_takes_the_current_color() -> None:
    assert _same(_pixels("drop-shadow(4px 4px)", extra='color="lime"')[SHADOW], [0, 1, 0, 1])


def test_from_a_style_sheet() -> None:
    pixels = _pixels("none", style=".box { filter: drop-shadow(1px 2px 0 rgba(0, 0, 255, 1)) }")
    assert _same(pixels[31, 25], [0, 0, 1, 1])


@pytest.mark.parametrize(("value", "inside"), [
    ("grayscale(100%)", None),
    ("opacity(50%)", [1, 0, 0, 0.5]),
    ("invert(1)", [0, 1, 1, 1]),
    ("brightness(0)", [0, 0, 0, 1]),
])
def test_color_functions(value: str, inside: list[float] | None) -> None:
    pixel = _pixels(value)[INSIDE]
    if inside is None:
        assert pixel[0] == pytest.approx(pixel[1]) == pytest.approx(pixel[2]) and pixel[3] == 1
    else:
        assert _same(pixel, inside)


def test_blur_spreads_the_shape() -> None:
    assert (_pixels("blur(2px)")[..., 3] > 0).sum() > (_pixels("none")[..., 3] > 0).sum()


def test_a_list_applies_in_order() -> None:
    shadow_then_gray = _pixels("drop-shadow(4px 4px 0 blue) grayscale(1)")
    assert shadow_then_gray[SHADOW][0] == pytest.approx(shadow_then_gray[SHADOW][2]) and shadow_then_gray[SHADOW][3] == 1
    gray_then_shadow = _pixels("grayscale(1) drop-shadow(4px 4px 0 blue)")
    assert _same(gray_then_shadow[SHADOW], [0, 0, 1, 1])


def test_transform_and_opacity_act_outside_the_list() -> None:
    pixels = _pixels("drop-shadow(4px 4px 0 blue) grayscale(1)", extra='transform="translate(10 0)" opacity="0.5"')
    assert pixels[INSIDE][3] == pytest.approx(0.5, abs=TOLERANCE) and pixels[13, 13][3] == 0


@pytest.mark.parametrize("value", ["bogus(1)", "blur(-1px)", "grayscale(-1)", "drop-shadow(1px)", "blur(1px) nonsense"])
def test_an_invalid_list_is_ignored(value: str) -> None:
    assert _same(_pixels(value)[INSIDE], [1, 0, 0, 1])


def test_a_missing_reference_still_hides_the_element() -> None:
    assert (_pixels("url(#nothing)")[..., 3] == 0).all()


def test_svg_output_keeps_the_css() -> None:
    doc = svg.Document(10, 10)
    doc.rect(0, 0, 5, 5, filter="blur(1px)")
    doc.rasterize()
    assert 'filter="blur(1px)"' in doc.to_string()
