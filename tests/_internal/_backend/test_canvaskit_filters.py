from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._backend import active, select

from .filter_cases import PRIMITIVES, SVG_HEAD, filtered_demo, preset_document, primitive_document

MEAN_LIMIT = 1.0
"""Mean difference per premultiplied channel in 0..255, as the parity check allows."""


def _premultiplied(pixels: np.ndarray) -> np.ndarray:
    return np.concatenate([pixels[..., :3] * pixels[..., 3:], pixels[..., 3:]], axis=-1) * 255


def _gap(make: object, scale: float = 1.0) -> float:
    ours = make().rasterize(scale=scale)  # type: ignore[operator]
    select("skia")
    theirs = make().rasterize(scale=scale)  # type: ignore[operator]
    select("canvaskit")
    assert ours.shape == theirs.shape
    return float(np.abs(_premultiplied(ours) - _premultiplied(theirs)).mean())


@pytest.mark.parametrize("name", svg.filters.list())
def test_each_filter_preset_draws_through_canvaskit_as_through_skia(canvaskit: object, name: str) -> None:
    assert _gap(lambda: preset_document(name)) <= MEAN_LIMIT


@pytest.mark.parametrize("scale", [1.0, 2.0])
@pytest.mark.parametrize("name", sorted(PRIMITIVES))
def test_each_filter_primitive_draws_through_canvaskit_as_through_skia(canvaskit: object, name: str,
                                                                       scale: float) -> None:
    assert _gap(lambda: primitive_document(name), scale) <= MEAN_LIMIT


def test_a_turned_filter_runs_upright_and_is_turned_after(canvaskit: object) -> None:
    assert _gap(lambda: preset_document("drop_shadow", "rotate(25 60 45)")) <= MEAN_LIMIT
    pixels = preset_document("bevel", "rotate(25 60 45)").rasterize()
    assert np.abs(pixels[45, 45, :3] - [0.945, 0.961, 0.976]).max() > 0.1


def test_a_drawing_using_filters_like_the_demos_draws_through_canvaskit_as_through_skia(canvaskit: object) -> None:
    assert _gap(filtered_demo) <= MEAN_LIMIT


def test_runtime_color_filters_run_only_the_component_transfer(canvaskit: object) -> None:
    from svgwriter._internal._backend._canvaskit._color_math import TRANSFER_MAIN
    from svgwriter.ops._constants import TRANSFER_SHADER

    assert TRANSFER_SHADER.format(helpers="").endswith(TRANSFER_MAIN)
    sk = active("drawing")
    with pytest.raises(RuntimeError, match="only feComponentTransfer"):
        sk.RuntimeEffect.MakeForColorFilter("half4 main(half4 color) { return color; }")


def _skia_pixels(made: object, pixels: np.ndarray) -> np.ndarray:
    import skia

    image = skia.Image.fromarray(pixels, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
    surface = skia.Surface(pixels.shape[1], pixels.shape[0])
    paint = skia.Paint()
    paint.setImageFilter(made)
    surface.getCanvas().drawImage(image, 0, 0, skia.SamplingOptions(), paint)
    return surface.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType,
                                               alphaType=skia.kPremul_AlphaType).astype(float)


def _sample_pixels() -> np.ndarray:
    ys, xs = np.mgrid[0:12, 0:12]
    alpha = np.clip(255 - 12 * np.hypot(xs - 6, ys - 6), 0, 255)
    color = np.stack([xs * 20, ys * 20, np.full_like(xs, 90), alpha], axis=-1)
    color[..., :3] = color[..., :3] * alpha[..., None] / 255
    return np.rint(color).astype(np.uint8)


@pytest.mark.parametrize("mode", ["kMultiply", "kScreen", "kOverlay", "kDarken", "kLighten", "kColorDodge",
                                  "kColorBurn", "kHardLight", "kSoftLight", "kDifference", "kExclusion", "kHue",
                                  "kSaturation", "kColor", "kLuminosity", "kXor", "kSrcATop", "kPlus"])
def test_blend_modes_match_skia(mode: str) -> None:
    import skia

    from svgwriter._internal._backend._canvaskit._color_math import blend
    from svgwriter._internal._backend._canvaskit._paint import BlendMode

    pixels = _sample_pixels()
    color = skia.Color(200, 60, 120, 180)
    theirs = _skia_pixels(skia.ImageFilters.ColorFilter(skia.ColorFilters.Blend(color, getattr(skia.BlendMode, mode))),
                          pixels)
    source = np.broadcast_to(np.array([200 * 180, 60 * 180, 120 * 180, 180 * 255]) / 255 ** 2, pixels.shape)
    ours = blend(getattr(BlendMode, mode), source, pixels.astype(np.float32) / 255) * 255
    assert np.abs(ours - theirs).max() <= 2


def test_lighting_matches_skia_exactly(canvaskit: object) -> None:
    import skia

    from svgwriter._internal._backend._canvaskit._image_filters import run_filter

    sk = active("drawing")
    pixels = _sample_pixels()
    location, target = (2, 3, 10), (8, 8, 0)
    theirs = _skia_pixels(skia.ImageFilters.SpotLitSpecular(skia.Point3(*location), skia.Point3(*target), 2, 40,
                                                             0xFFFFEEDD, 3, 1.5, 8), pixels)
    made = sk.ImageFilters.SpotLitSpecular(sk.Point3(*location), sk.Point3(*target), 2, 40, 0xFFFFEEDD, 3, 1.5, 8)
    ours = run_filter(made, pixels.astype(np.float32) / 255, (12, 12)) * 255
    assert np.abs(ours - theirs).max() <= 1


def test_table_color_filters_match_skia(canvaskit: object) -> None:
    import skia

    from svgwriter._internal._backend._canvaskit._image_filters import run_filter

    sk = active("drawing")
    pixels = _sample_pixels()
    table = [255 - value for value in range(256)]
    theirs = _skia_pixels(skia.ImageFilters.ColorFilter(skia.TableColorFilter.MakeARGB(None, table, None, table)),
                          pixels)
    made = sk.ImageFilters.ColorFilter(sk.TableColorFilter.MakeARGB(None, table, None, table))
    ours = run_filter(made, pixels.astype(np.float32) / 255, (12, 12)) * 255
    assert np.abs(ours - theirs).max() <= 1


def test_a_layer_saved_with_an_image_filter_is_filtered_on_restore(canvaskit: object) -> None:
    def draw(sk: object) -> np.ndarray:
        surface = sk.Surface(30, 20)  # type: ignore[attr-defined]
        canvas = surface.getCanvas()
        canvas.clipRect(sk.Rect(2, 2, 28, 18))  # type: ignore[attr-defined]
        canvas.translate(3, 1)
        layer = sk.Paint()  # type: ignore[attr-defined]
        layer.setImageFilter(sk.ImageFilters.Offset(4, 2, None))  # type: ignore[attr-defined]
        canvas.saveLayer(None, layer)
        canvas.drawRect(sk.Rect(2, 2, 10, 8), sk.Paint(Color4f=sk.Color4f(0, 0, 1, 1)))  # type: ignore[attr-defined]
        canvas.restore()
        return surface.makeImageSnapshot().toarray(colorType=sk.kRGBA_8888_ColorType)  # type: ignore[attr-defined]

    ours = draw(active("drawing"))
    select("skia")
    theirs = draw(active("drawing"))
    select("canvaskit")
    assert np.array_equal(ours, theirs)


def test_color_filters_map_single_colors(canvaskit: object) -> None:
    sk = active("drawing")
    swap = sk.ColorFilters.Matrix([0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0])
    assert swap.filterColor(sk.Color(255, 0, 0)) == sk.Color(0, 0, 255)


def test_a_filtered_element_inside_a_picture_says_it_is_not_supported(canvaskit: object) -> None:
    doc = svg.Document.from_string(
        f'{SVG_HEAD}<defs><filter id="blur"><feGaussianBlur stdDeviation="2"/></filter>'
        '<circle id="target" cx="40" cy="40" r="15" fill="orange" filter="url(#blur)"/></defs>'
        '<filter id="f"><feImage xlink:href="#target"/></filter><rect width="80" height="80" filter="url(#f)"/></svg>')
    with pytest.raises(ImportError, match="saveLayer with an image filter while recording a picture"):
        doc.rasterize()
