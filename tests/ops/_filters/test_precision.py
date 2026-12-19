from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.ops._filters._transfer import transfer_filter

skia = pytest.importorskip("skia")


def dark_ramp(primitive: str) -> np.ndarray:
    doc = svg.Document.from_string(
        '<svg xmlns="http://www.w3.org/2000/svg" width="512" height="64"><defs>'
        f'<filter id="f" primitiveUnits="objectBoundingBox" x="0" y="0" width="1" height="1">{primitive}</filter>'
        '<linearGradient id="g"><stop offset="0" stop-color="#000"/><stop offset="1" stop-color="#404040"/>'
        '</linearGradient></defs><rect width="512" height="64" fill="url(#g)" filter="url(#f)"/></svg>')
    return np.rint(np.asarray(doc.rasterize())[32, 40:-40, 0] * 255)


@pytest.mark.parametrize("primitive", [
    '<feGaussianBlur stdDeviation=".001"/>',
    '<feComponentTransfer><feFuncR type="gamma" exponent="1.2"/></feComponentTransfer>',
    '<feComponentTransfer><feFuncR type="table" tableValues="0 .5 1"/></feComponentTransfer>',
])
def test_linear_light_filters_keep_dark_shades(primitive):
    row = dark_ramp(primitive)
    assert len(np.unique(row)) > 40 and np.abs(np.diff(row)).max() <= 2


@pytest.mark.parametrize(("functions", "expected"), [
    ('<feFuncR type="gamma" amplitude="2" exponent="2" offset=".1"/>', [2 * 0.25 + 0.1, 0.5, 0.5]),
    ('<feFuncR type="table" tableValues="1 0 .5"/>', [0.0, 0.5, 0.5]),
    ('<feFuncR type="discrete" tableValues="0 .2 .9 1"/>', [0.9, 0.5, 0.5]),
    ('<feFuncG type="linear" slope=".5" intercept=".1"/>', [0.5, 0.35, 0.5]),
])
def test_transfer_functions_follow_the_spec(functions, expected):
    doc = svg.Document.from_string('<svg xmlns="http://www.w3.org/2000/svg"><filter>'
                                   f'<feComponentTransfer>{functions}</feComponentTransfer></filter></svg>')
    color_filter = transfer_filter(doc.root.find(svg.elements.FeComponentTransfer))
    surface = skia.Surface.MakeRaster(skia.ImageInfo.Make(1, 1, skia.kRGBA_F32_ColorType, skia.kPremul_AlphaType))
    paint = skia.Paint(Color4f=skia.Color4f(0.5, 0.5, 0.5, 1.0))
    paint.setColorFilter(color_filter)
    surface.getCanvas().drawPaint(paint)
    pixel = surface.makeImageSnapshot().toarray(colorType=skia.kRGBA_F32_ColorType)[0, 0, :3]
    assert pixel.tolist() == pytest.approx(expected, abs=1e-3)


def test_transfer_keeps_alpha_unpremultiplied():
    doc = svg.Document.from_string('<svg xmlns="http://www.w3.org/2000/svg"><filter><feComponentTransfer>'
                                   '<feFuncR type="gamma" exponent="2"/></feComponentTransfer></filter></svg>')
    color_filter = transfer_filter(doc.root.find(svg.elements.FeComponentTransfer))
    surface = skia.Surface.MakeRaster(skia.ImageInfo.Make(1, 1, skia.kRGBA_F32_ColorType, skia.kPremul_AlphaType))
    paint = skia.Paint(Color4f=skia.Color4f(0.5, 0.5, 0.5, 0.5))
    paint.setBlendMode(skia.BlendMode.kSrc)
    paint.setColorFilter(color_filter)
    surface.getCanvas().drawPaint(paint)
    pixel = surface.makeImageSnapshot().toarray(colorType=skia.kRGBA_F32_ColorType, alphaType=skia.kUnpremul_AlphaType)
    assert pixel[0, 0].tolist() == pytest.approx([0.25, 0.5, 0.5, 0.5], abs=1e-3)
