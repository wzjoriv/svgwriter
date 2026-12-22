from __future__ import annotations

from typing import Any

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


@pytest.mark.parametrize("name", ["drop_shadow", "bevel", "mosaic", "emboss"])
def test_a_turned_filter_draws_through_canvaskit_as_through_skia(canvaskit: object, name: str) -> None:
    assert _gap(lambda: preset_document(name, "rotate(25 60 45)")) <= MEAN_LIMIT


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
    info = skia.ImageInfo.Make(pixels.shape[1], pixels.shape[0], skia.kRGBA_F32_ColorType, skia.kPremul_AlphaType)
    surface = skia.Surface.MakeRaster(info)
    paint = skia.Paint()
    paint.setImageFilter(made)
    surface.getCanvas().drawImage(image, 0, 0, skia.SamplingOptions(), paint)
    return surface.makeImageSnapshot().toarray(colorType=skia.kRGBA_F32_ColorType,
                                               alphaType=skia.kPremul_AlphaType).astype(float) * 255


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
    assert np.abs(ours - theirs).max() <= 1e-3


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
    assert np.abs(ours - theirs).max() <= 0.25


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


def _picture_filtered() -> svg.Document:
    return svg.Document.from_string(
        f'{SVG_HEAD}<defs><filter id="blur"><feGaussianBlur stdDeviation="2"/></filter>'
        '<circle id="target" cx="40" cy="40" r="15" fill="orange" filter="url(#blur)"/></defs>'
        '<filter id="f"><feImage xlink:href="#target"/></filter><rect width="80" height="80" filter="url(#f)"/></svg>')


def test_a_filtered_element_inside_a_picture_draws_through_canvaskit_as_through_skia(canvaskit: object) -> None:
    pixels = _picture_filtered().rasterize()
    assert pixels[40, 40, 3] == pytest.approx(1.0) and 0.0 < pixels[40, 56, 3] < 0.5
    assert _gap(_picture_filtered) <= MEAN_LIMIT


def test_a_layer_saved_with_an_image_filter_in_a_picture_is_filtered_where_the_picture_is_drawn(
        canvaskit: object) -> None:
    sk = active("drawing")

    def draw(canvas: Any) -> None:
        canvas.translate(4, 2)
        canvas.saveLayer(None, sk.Paint(ImageFilter=sk.ImageFilters.Blur(1.5, 1.5, sk.TileMode.kDecal, None)))
        canvas.drawRect(sk.Rect.MakeXYWH(4, 4, 8, 8), sk.Paint(Color4f=sk.Color4f(0, 0, 1, 1)))
        canvas.restore()

    direct = sk.Surface(24, 24)
    direct.getCanvas().scale(1.5, 1.5)
    draw(direct.getCanvas())
    recorder = sk.PictureRecorder()
    draw(recorder.beginRecording(sk.Rect.MakeWH(24, 24)))
    played = sk.Surface(24, 24)
    played.getCanvas().drawPicture(recorder.finishRecordingAsPicture(), sk.Matrix.Scale(1.5, 1.5))
    want = direct.makeImageSnapshot().toarray(colorType=sk.kRGBA_8888_ColorType)
    assert 0 < want[6, 9, 3] < 255
    assert np.array_equal(played.makeImageSnapshot().toarray(colorType=sk.kRGBA_8888_ColorType), want)


def test_a_picture_keeps_what_it_recorded_and_undoes_its_saves(canvaskit: object) -> None:
    sk = active("drawing")
    paint = sk.Paint(Color4f=sk.Color4f(0, 1, 0, 1))
    path = sk.Path().moveTo(0, 0).lineTo(2, 0).lineTo(2, 2).lineTo(0, 2).close()
    recorder = sk.PictureRecorder()
    recording = recorder.beginRecording(sk.Rect.MakeWH(4, 4))
    recording.save()
    recording.setMatrix(sk.Matrix.Translate(2, 0))
    recording.drawPath(path, paint)
    picture = recorder.finishRecordingAsPicture()
    paint.setColor4f(sk.Color4f(1, 0, 0, 1))
    path.moveTo(0, 2).lineTo(2, 2).lineTo(2, 4).lineTo(0, 4).close()
    surface = sk.Surface(8, 8)
    canvas = surface.getCanvas()
    canvas.translate(0, 4)
    canvas.drawPicture(picture)
    assert canvas.getSaveCount() == 1 and list(canvas.getTotalMatrix()._values) == [1, 0, 0, 0, 1, 4, 0, 0, 1]
    pixels = surface.makeImageSnapshot().toarray(colorType=sk.kRGBA_8888_ColorType)
    assert pixels[5, 3].tolist() == [0, 255, 0, 255] and pixels[7, 3, 3] == 0 and pixels[1, 3, 3] == 0
