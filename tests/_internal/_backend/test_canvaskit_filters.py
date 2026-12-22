from __future__ import annotations

import base64

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._backend import active, select

MEAN_LIMIT = 1.0
"""Mean difference per premultiplied channel in 0..255, as the parity check allows."""
SVG_HEAD = '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="120" height="90">'


def _picture_uri() -> str:
    ys, xs = np.mgrid[0:16, 0:16]
    pixels = np.zeros((16, 16, 4))
    pixels[..., 0], pixels[..., 1], pixels[..., 2], pixels[..., 3] = xs / 15, ys / 15, 0.5, 1
    return "data:image/png;base64," + base64.b64encode(svg.Image(pixels).encode("png")).decode()


PRIMITIVES = {
    "blur": '<feGaussianBlur stdDeviation="3"/>',
    "wide blur": '<feGaussianBlur stdDeviation="6 2"/>',
    "offset": '<feOffset dx="5" dy="-3"/>',
    "color matrix": '<feColorMatrix type="saturate" values="0.3"/>',
    "luminance to alpha": '<feColorMatrix type="luminanceToAlpha"/>',
    "component transfer": '<feComponentTransfer><feFuncR type="gamma" amplitude="1" exponent="2.2"/>'
                          '<feFuncG type="table" tableValues="0 1 0.3"/><feFuncA type="discrete" tableValues="0 0.5 1"/>'
                          '<feFuncB type="linear" slope="0.5" intercept="0.2"/></feComponentTransfer>',
    "flood": '<feFlood flood-color="teal" flood-opacity="0.5"/><feComposite in2="SourceGraphic" operator="in"/>',
    "dilate": '<feMorphology operator="dilate" radius="3 1"/>',
    "erode": '<feMorphology operator="erode" radius="2"/>',
    "multiply": '<feOffset dx="8" dy="6" result="o"/><feBlend in="SourceGraphic" in2="o" mode="multiply"/>',
    "hue": '<feFlood flood-color="purple" result="f"/><feBlend in="SourceGraphic" in2="f" mode="hue"/>',
    "color dodge": '<feFlood flood-color="#808080" result="f"/><feBlend in="SourceGraphic" in2="f" mode="color-dodge"/>',
    "xor": '<feOffset dx="10" dy="6" result="o"/><feComposite in="SourceGraphic" in2="o" operator="xor"/>',
    "arithmetic": '<feOffset dx="10" dy="6" result="o"/><feComposite in="SourceGraphic" in2="o" operator="arithmetic" '
                  'k1="0.5" k2="0.5" k3="0.5" k4="0.1"/>',
    "merge": '<feOffset dx="6" dy="6" result="o"/><feMerge><feMergeNode in="o"/><feMergeNode in="SourceGraphic"/>'
             '</feMerge>',
    "convolve": '<feConvolveMatrix order="3" kernelMatrix="1 0 0 0 1 0 0 0 -1" bias="0.2"/>',
    "displacement": '<feTurbulence baseFrequency="0.05" numOctaves="2" result="t"/><feDisplacementMap '
                    'in="SourceGraphic" in2="t" scale="12" xChannelSelector="R" yChannelSelector="G"/>',
    "turbulence": '<feTurbulence baseFrequency="0.03 0.06" numOctaves="3" seed="4"/>',
    "fractal noise": '<feTurbulence type="fractalNoise" baseFrequency="0.04" numOctaves="2"/>',
    "image pixels": '<feImage x="10" y="10" width="40" height="30" xlink:href="{picture}"/>',
    "image element": '<feImage xlink:href="#target"/>',
    "tile": '<feOffset x="20" y="15" width="12" height="10"/><feTile/>',
    "diffuse distant light": '<feGaussianBlur in="SourceAlpha" stdDeviation="2"/><feDiffuseLighting surfaceScale="4" '
                             'lighting-color="#ffcc88"><feDistantLight azimuth="45" elevation="40"/></feDiffuseLighting>',
    "specular point light": '<feGaussianBlur in="SourceAlpha" stdDeviation="2"/><feSpecularLighting surfaceScale="3" '
                            'specularExponent="12"><fePointLight x="30" y="20" z="40"/></feSpecularLighting>',
    "specular spot light": '<feSpecularLighting in="SourceAlpha" surfaceScale="2"><feSpotLight x="10" y="10" z="60" '
                           'pointsAtX="60" pointsAtY="50" limitingConeAngle="30"/></feSpecularLighting>',
    "fill paint": '<feComposite in="FillPaint" in2="SourceAlpha" operator="in"/>',
    "background image": '<feBlend in="SourceGraphic" in2="BackgroundImage" mode="multiply"/>',
    "bounding box units": '<feOffset dx="0.1" dy="0.05"/><feGaussianBlur stdDeviation="0.03"/>',
    "srgb": '<feGaussianBlur stdDeviation="4"/><feColorMatrix type="hueRotate" values="90"/>',
}
ATTRIBUTES = {"bounding box units": 'primitiveUnits="objectBoundingBox"', "srgb": 'color-interpolation-filters="sRGB"',
              "flood": 'color-interpolation-filters="sRGB"', "displacement": 'color-interpolation-filters="sRGB"'}
"""Flood and displacement run in sRGB: skia's SVG renderer, which draws them on desktop, mixes them in sRGB."""


def _primitive_document(name: str) -> svg.Document:
    body = PRIMITIVES[name].format(picture=_picture_uri())
    return svg.Document.from_string(
        f'{SVG_HEAD}<defs><linearGradient id="g"><stop offset="0" stop-color="#3b82f6"/>'
        '<stop offset="1" stop-color="#facc15"/></linearGradient><circle id="target" cx="40" cy="40" r="15" '
        f'fill="orange"/></defs><filter id="f" {ATTRIBUTES.get(name, "")}>{body}</filter>'
        '<g enable-background="new"><rect width="120" height="90" fill="#e2e8f0"/>'
        '<rect x="60" y="0" width="60" height="45" fill="#14b8a6"/><g filter="url(#f)">'
        '<rect x="20" y="15" width="50" height="40" fill="#ef4444" rx="6"/>'
        '<circle cx="75" cy="55" r="22" fill="url(#g)" stroke="navy" stroke-width="2"/></g></g></svg>')


def _preset_document(name: str, transform: str | None = None) -> svg.Document:
    doc = svg.Document(120, 90)
    doc.rect(0, 0, 120, 90, fill="#f1f5f9")
    group = doc.add(svg.Group(filter=svg.filters.get(name)(), transform=transform))
    group.add(svg.rect(20, 15, 50, 40, fill="#ef4444", rx=6))
    group.add(svg.circle(75, 55, 22, fill=svg.LinearGradient.horizontal("#3b82f6", "#facc15")))
    return doc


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
    assert _gap(lambda: _preset_document(name)) <= MEAN_LIMIT


@pytest.mark.parametrize("scale", [1.0, 2.0])
@pytest.mark.parametrize("name", sorted(PRIMITIVES))
def test_each_filter_primitive_draws_through_canvaskit_as_through_skia(canvaskit: object, name: str,
                                                                       scale: float) -> None:
    assert _gap(lambda: _primitive_document(name), scale) <= MEAN_LIMIT


def test_a_turned_filter_runs_upright_and_is_turned_after(canvaskit: object) -> None:
    assert _gap(lambda: _preset_document("drop_shadow", "rotate(25 60 45)")) <= MEAN_LIMIT
    pixels = _preset_document("bevel", "rotate(25 60 45)").rasterize()
    assert np.abs(pixels[45, 45, :3] - [0.945, 0.961, 0.976]).max() > 0.1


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
