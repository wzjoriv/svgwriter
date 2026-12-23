"""
The skia names svgwriter reads from the backend, by area; a backend provides each with skia-python's behavior.
"""

from __future__ import annotations

from typing import Final

__all__ = ["GEOMETRY_NAMES", "NAMES", "OUTPUT_NAMES", "PAINT_NAMES", "PIXEL_NAMES", "TEXT_NAMES"]

GEOMETRY_NAMES: Final = frozenset({
    "AsWinding", "DashPathEffect", "DiscretePathEffect", "IPoint", "IRect", "ISize", "Matrix", "Op", "Path",
    "Path1DPathEffect", "PathDirection", "PathFillType", "PathMeasure", "PathOp", "Point", "Point3", "Rect",
    "Simplify", "Size", "StrokeRec",
})
PAINT_NAMES: Final = frozenset({
    "BlendMode", "Color", "Color4f", "ColorChannel", "ColorFilters", "GradientShader", "ImageFilters", "LumaColorFilter", "Paint",
    "PerlinNoiseShader", "PictureRecorder", "RuntimeEffect", "SamplingOptions", "FilterMode", "TableColorFilter", "TileMode",
})
PIXEL_NAMES: Final = frozenset({
    "Codec", "ColorSpace", "Data", "Image", "ImageInfo", "Surface", "kPremul_AlphaType", "kRGBA_8888_ColorType",
    "kRGBA_F16_ColorType", "kUnknown_ColorType", "kUnpremul_AlphaType",
})
TEXT_NAMES: Final = frozenset({"Font", "FontArguments", "FontHinting", "FontMgr", "FontStyle", "RSXform", "TextBlob", "TextBlobBuilder", "Typeface"})
OUTPUT_NAMES: Final = frozenset({"DynamicMemoryWStream", "MemoryStream", "PDF", "SVGCanvas", "SVGDOM"})
"""Streams and the vector outputs (PDF, SVG canvas, SVG DOM) only some backends have; see ``Backend.features``."""
NAMES: Final = GEOMETRY_NAMES | PAINT_NAMES | PIXEL_NAMES | TEXT_NAMES | OUTPUT_NAMES
"""Every name read as ``sk.<name>``."""
