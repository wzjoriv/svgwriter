"""
draw.io styles read as SVG: paints, dashes, arrowheads and labels.
"""

from __future__ import annotations

import html
import re
from typing import TYPE_CHECKING, Any

from ._constants import DEFAULT_FONT, DEFAULT_STROKE, HTML_BREAK_RE, HTML_TAG_RE, LINE_HEIGHT, PERCENT

if TYPE_CHECKING:
    from ....model.elements.core import Element

__all__ = ["label_lines", "label_texts", "marker", "paints"]

_LIGHT_DARK_RE = re.compile(r"light-dark\(\s*([^,()]+)", re.IGNORECASE)
_DEFAULTS = {"fillColor": "#ffffff", "strokeColor": DEFAULT_STROKE, "fontColor": DEFAULT_STROKE}
_BARE = frozenset({"text", "edgeLabel", "group"})
"""Base styles that paint no box unless they say so."""
_MARKERS = {"classic": "arrow", "classicThin": "arrow", "block": "arrow", "blockThin": "arrow",
            "open": "open_arrow", "openThin": "open_arrow", "openAsync": "open_arrow", "async": "arrow",
            "oval": "dot", "circle": "dot", "circlePlus": "dot", "dot": "dot", "diamond": "diamond",
            "diamondThin": "diamond", "dash": "bar", "ERmandOne": "bar", "ERone": "bar", "baseDash": "bar"}


def color(style: dict[str, str], key: str, edge: bool = False) -> str:
    """The SVG paint of a color key: ``"none"``, a color, or draw.io's default for it."""
    value = style.get(key)
    if value is None:
        bare = edge and key == "fillColor" or any(name in style for name in _BARE) and key != "fontColor"
        return "none" if bare else _DEFAULTS.get(key, "none")
    value = value.strip()
    found = _LIGHT_DARK_RE.match(value)
    if found:
        value = found.group(1).strip()
    if value in ("default", "inherit", ""):
        return _DEFAULTS.get(key, "none")
    return "none" if value == "none" else value


def _share(style: dict[str, str], key: str) -> float:
    return float(style.get(key, PERCENT)) / PERCENT


def paints(style: dict[str, str], box: tuple[float, float, float, float] | None = None, *,
           edge: bool = False) -> dict[str, Any]:
    """SVG presentation attributes for a cell style: fill (a gradient too), stroke, width, dashes, opacity.

    Examples
    --------
    >>> paints({"fillColor": "#ff0000", "strokeWidth": "2", "dashed": "1"})
    {'fill': '#ff0000', 'stroke': '#000000', 'stroke_width': 2.0, 'stroke_dasharray': '6 6'}
    >>> paints({"text": ""})
    {'fill': 'none', 'stroke': 'none', 'stroke_width': 1.0}
    """
    attributes: dict[str, Any] = {"fill": color(style, "fillColor", edge), "stroke": color(style, "strokeColor"),
                                  "stroke_width": float(style.get("strokeWidth") or 1)}
    gradient = style.get("gradientColor")
    if attributes["fill"] != "none" and gradient not in (None, "none", ""):
        attributes["fill"] = _gradient(attributes["fill"], color(style, "gradientColor"),
                                       style.get("gradientDirection", "south"))
    if style.get("dashed") == "1":
        width = attributes["stroke_width"]
        pattern = [float(part) for part in (style.get("dashPattern") or "3 3").split()]
        scale = 1.0 if style.get("fixDash") == "1" else width
        attributes["stroke_dasharray"] = " ".join(f"{part * scale:g}" for part in pattern)
    for key, name in (("opacity", "opacity"), ("fillOpacity", "fill_opacity"), ("strokeOpacity", "stroke_opacity")):
        if key in style and _share(style, key) < 1:
            attributes[name] = _share(style, key)
    return attributes


def _gradient(start: str, end: str, direction: str) -> Any:
    from ....model.elements.paint import LinearGradient, RadialGradient, Stop

    if direction == "radial":
        return RadialGradient(Stop(0, start), Stop(1, end))
    if direction in ("east", "west"):
        return LinearGradient.horizontal(*((start, end) if direction == "east" else (end, start)))
    return LinearGradient.vertical(*((start, end) if direction != "north" else (end, start)))


def marker(style: dict[str, str], end: str) -> str | None:
    """The svgwriter marker name for an edge's ``endArrow`` or ``startArrow`` (``end`` is ``"end"``/``"start"``)."""
    default = "classic" if end == "end" else "none"
    found = style.get(f"{end}Arrow", default)
    return _MARKERS.get(found) if found not in ("none", "") else None


def label_lines(value: str, is_html: bool) -> list[str]:
    """A label's lines: HTML labels lose their markup, breaks and blocks becoming new lines.

    Examples
    --------
    >>> label_lines("<b>One</b><br>two &amp; three", True)
    ['One', 'two & three']
    >>> label_lines("a\\nb", False)
    ['a', 'b']
    """
    if is_html:
        value = HTML_BREAK_RE.sub("\n", value)
        value = re.sub(r"<(?:div|p)[^>]*>", "\n", value, flags=re.IGNORECASE)
        value = html.unescape(HTML_TAG_RE.sub("", value)).replace("\u00a0", " ")
    lines = value.split("\n")
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return lines


def label_texts(value: str, style: dict[str, str], box: tuple[float, float, float, float], *,
                edge: bool = False) -> list[Element]:
    """The ``<text>`` lines of a cell's label inside *box*, placed by its align, vertical align and spacing.

    Examples
    --------
    >>> [(t.get("x"), t.get("y"), t.get("text-anchor")) for t in label_texts("Hi", {}, (0, 0, 100, 40))]
    [(50.0, 25.0, 'middle')]
    """
    from ....model.elements.text import Text

    lines = label_lines(value, style.get("html") == "1")
    if not lines or style.get("noLabel") == "1":
        return []
    size = float(style.get("fontSize") or (11 if edge else 12))
    spacing = float(style.get("spacing") or (0 if "text" in style and "spacing" not in style else 2))
    x, y, w, h = box
    left, right = x + spacing + float(style.get("spacingLeft") or 0), x + w - spacing - float(style.get("spacingRight") or 0)
    top, bottom = y + spacing + float(style.get("spacingTop") or 0), y + h - spacing - float(style.get("spacingBottom") or 0)
    align = style.get("align", "left" if "text" in style and "align" not in style and not edge else "center")
    valign = style.get("verticalAlign", "top" if "text" in style and not edge else "middle")
    if style.get("verticalLabelPosition") == "bottom":
        top, bottom, valign = y + h + spacing, y + h + spacing, "top"
    line_height = round(size * LINE_HEIGHT)
    height = size + (len(lines) - 1) * line_height
    first = {"top": top, "bottom": bottom - height}.get(valign, (top + bottom) / 2 - height / 2) + size - 1
    anchor = {"left": "start", "right": "end"}.get(align, "middle")
    ax = {"start": left, "end": right}.get(anchor, (left + right) / 2)
    bits = int(float(style.get("fontStyle") or 0))
    family = style.get("fontFamily") or DEFAULT_FONT
    attributes: dict[str, Any] = {"font_size": size, "font_family": family, "text_anchor": anchor,
                                  "fill": color(style, "fontColor"), "xml_space": "preserve"}
    if bits & 1:
        attributes["font_weight"] = "bold"
    if bits & 2:
        attributes["font_style"] = "italic"
    decorations = [name for bit, name in ((4, "underline"), (8, "line-through")) if bits & bit]
    if decorations:
        attributes["text_decoration"] = " ".join(decorations)
    if "textOpacity" in style and _share(style, "textOpacity") < 1:
        attributes["opacity"] = _share(style, "textOpacity")
    return [Text(line, x=ax, y=first + index * line_height, **attributes) for index, line in enumerate(lines)]
