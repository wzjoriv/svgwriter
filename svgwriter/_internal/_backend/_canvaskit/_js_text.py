"""
Typefaces, glyph measuring and glyph drawing over CanvasKit itself; fonts made in CanvasKit are kept by their
:class:`FontSpec` and deleted after.
"""

from __future__ import annotations

import importlib
from collections import OrderedDict
from typing import Any, Final

from ._adapter import FontSpec, Metrics, PaintSpec
from ._support import FFI_MODULE

__all__ = ["JsText"]

FONT_CACHE: Final = 32
"""How many CanvasKit fonts are kept for reuse, least recently used dropped first."""


def _absent(value: Any) -> bool:
    return value is None or value is importlib.import_module(FFI_MODULE).jsnull


def _numbers(array: Any) -> list[float]:
    return array.to_py().tolist()


def _line(metrics: Any, thickness: str, position: str) -> tuple[float, float] | None:
    """A decoration line's thickness and position, or None when the font has none."""
    width, offset = getattr(metrics, thickness, None), getattr(metrics, position, None)
    if width is None or offset is None or _absent(width) or _absent(offset):
        return None
    return float(width), float(offset)


class JsText:
    """The text half of :class:`~._js.JsAdapter`."""

    _ck: Any
    _to_js: Any
    _float32: Any
    _paint: Any

    def _start_text(self) -> None:
        self._fonts: OrderedDict[FontSpec, Any] = OrderedDict()

    def _font(self, spec: FontSpec) -> Any:
        """The CanvasKit font for *spec*, kept among the recently used; its advances are unhinted, as skia's are."""
        made = self._fonts.get(spec)
        if made is not None:
            self._fonts.move_to_end(spec)
            return made
        made = self._ck.Font.new(spec.typeface._handle, spec.size, spec.scale_x, spec.skew_x)
        made.setLinearMetrics(True)
        self._fonts[spec] = made
        if len(self._fonts) > FONT_CACHE:
            self._fonts.popitem(last=False)[1].delete()
        return made

    def make_typeface(self, data: bytes) -> Any:
        made = self._ck.Typeface.MakeTypefaceFromData(self._to_js(data).buffer)
        return None if _absent(made) else made

    def family_name(self, typeface: Any) -> str:
        return str(typeface.getFamilyName())

    def glyph_ids(self, typeface: Any, text: str) -> list[int]:
        return [int(glyph) for glyph in typeface.getGlyphIDs(text).to_py().tolist()]

    def glyph_widths(self, font: FontSpec, glyphs: list[int]) -> list[float]:
        return _numbers(self._font(font).getGlyphWidths(self._to_js(glyphs)))

    def glyph_bounds(self, font: FontSpec, glyphs: list[int]) -> list[float]:
        return _numbers(self._font(font).getGlyphBounds(self._to_js(glyphs)))

    def font_metrics(self, font: FontSpec) -> Metrics:
        found = self._font(font).getMetrics()
        bounds = getattr(found, "bounds", None)
        left_top_right_bottom = None if _absent(bounds) else tuple(_numbers(bounds))
        return Metrics(float(found.ascent), float(found.descent), float(found.leading),
                       left_top_right_bottom,  # type: ignore[arg-type]
                       _line(found, "underlineThickness", "underlinePosition"),
                       _line(found, "strikeoutThickness", "strikeoutPosition"))

    def draw_glyphs(self, canvas: Any, font: FontSpec, glyphs: list[int], transforms: list[float],
                    paint: PaintSpec) -> None:
        blob = self._ck.TextBlob.MakeFromRSXformGlyphs(self._to_js(glyphs), self._float32.new(self._to_js(transforms)),
                                                       self._font(font))
        if _absent(blob):
            return
        try:
            canvas.drawTextBlob(blob, 0, 0, self._paint(paint))
        finally:
            blob.delete()
