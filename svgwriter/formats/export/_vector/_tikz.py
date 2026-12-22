"""
TikZ output from a flattened scene.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from ...._internal._constants import DEFAULT_MITER_LIMIT, GENERIC_FAMILIES, PX_PER_INCH
from ...._internal._flat._flatten import Item, flatten, to_cubic
from ...._internal._flat._paints import Shading, _paint
from ...._internal._losses import lost
from ...._internal._numbers import format_number
from ...._internal._typography._emoji import color_glyph_items
from .._units import unit_scale
from ._constants import (
    ANGLE_EPSILON,
    LATEX_SPECIALS,
    LINE_SPREAD,
    MONOSPACE_WORDS,
    PX_PER_BP,
    PX_PER_TEX_PT,
    SERIF_WORDS,
    SHADING_TOLERANCE,
    TIKZ_CAPS,
    TIKZ_EMOJI_PIXELS,
    TIKZ_FONT_COMMENT,
    TIKZ_FONT_PRECISION,
    TIKZ_JOINS,
    TIKZ_PRECISION,
    TIKZ_STANDALONE,
)

if TYPE_CHECKING:
    from ....document import Document
    from ....model.color.color import Color

__all__ = ["to_tikz"]


def _n(value: float) -> str:
    return format_number(value, TIKZ_PRECISION)


def _path(item: Item) -> str:
    parts = []
    for op, args in to_cubic(item.data):
        if op == "M":
            parts.append(f"({_n(args[0])},{_n(args[1])})")
        elif op == "L":
            parts.append(f"-- ({_n(args[0])},{_n(args[1])})")
        elif op == "C":
            parts.append(f".. controls ({_n(args[0])},{_n(args[1])}) and ({_n(args[2])},{_n(args[3])}) "
                         f".. ({_n(args[4])},{_n(args[5])})")
        else:
            parts.append("-- cycle")
    return " ".join(parts)


def _escape(text: str) -> str:
    return "".join(LATEX_SPECIALS.get(char, char) for char in text)


def _family(family: str) -> str:
    """The LaTeX family switch for a CSS family list: monospace, serif, else sans-serif."""
    names = family.lower()
    if any(word in names for word in MONOSPACE_WORDS):
        return r"\ttfamily"
    if any(word in names for word in SERIF_WORDS) or ("serif" in names and "sans" not in names):
        return r"\rmfamily"
    return r"\sffamily"


def _named_family(family: str) -> str | None:
    """The first font name of a CSS family list, or None when it starts with a generic family."""
    first = family.split(",")[0].strip().strip("'\"")
    return first if first and first.lower() not in GENERIC_FAMILIES else None


def _node(run: Any, color: Callable[[Color], str], tex_pt: float, fill: Color | None) -> str:
    """A text run as a ``\\node`` anchored at its baseline start, sized, colored (*fill*) and turned like the SVG.

    LaTeX picks the family by kind (serif, sans or monospace); a named font is kept in a trailing comment.
    """
    matrix = run.matrix
    size = run.size * math.sqrt(abs(matrix.determinant)) / tex_pt
    angle = math.degrees(math.atan2(matrix.b, matrix.a))
    exact = format_number(size, TIKZ_FONT_PRECISION)
    leading = format_number(float(exact) * LINE_SPREAD, TIKZ_FONT_PRECISION)
    font = f"\\fontsize{{{exact}}}{{{leading}}}\\selectfont"
    font += _family(run.family)
    font += "\\bfseries" if run.bold else ""
    font += "\\itshape" if run.italic else ""
    options = ["anchor=base west", "inner sep=0pt", "outer sep=0pt", f"font={font}"]
    if fill is not None:
        options.append(f"text={color(fill)}")
    if run.opacity < 1:
        options.append(f"text opacity={_n(run.opacity)}")
    if abs(angle) > ANGLE_EPSILON:
        options.append(f"rotate={_n(-angle)}")
    named = _named_family(run.family)
    comment = f"% {TIKZ_FONT_COMMENT}{named}" if named else ""
    return f"  \\node[{', '.join(options)}] at ({_n(matrix.e)},{_n(matrix.f)}) {{{_escape(run.text)}}};{comment}"


def _nodes(runs: list[Any], color: Callable[[Color], str], tex_pt: float, document: Document) -> list[str]:
    """The text runs as nodes; LaTeX fills text but cannot stroke it, so a stroke is reported (or stands in for no fill)."""
    from ...._internal._flat._flatten import NONE
    from ....model.attributes.rules import rules_of

    rules = rules_of(document.root)
    nodes, stroked, outlined = [], set(), set()
    for run in runs:
        fill = run.fill
        stroke = _paint(run.source, "stroke", NONE, rules) if run.source is not None else None
        if stroke is not None:
            (stroked if fill is not None else outlined).add(id(run.source))
            fill = fill or stroke
        if fill is not None:
            nodes.append(_node(run, color, tex_pt, fill))
    lost("text stroke dropped", "text strokes dropped", len(stroked))
    lost("outlined text filled with its stroke color", "outlined texts filled with their stroke color",
         len(outlined))
    return nodes


def _report_group_opacity(items: list[Item]) -> None:
    """Report groups whose opacity TikZ receives shape by shape, so their overlapping shapes show through."""
    counts: dict[int, int] = {}
    for item in items:
        node = item.source.parent if item.source is not None else None
        while node is not None and node.tag != "svg":
            if float(node.get("opacity", 1.0)) < 1:
                counts[id(node)] = counts.get(id(node), 0) + 1
            node = node.parent
    lost("group opacity applied shape by shape (overlaps show through)",
         "group opacities applied shape by shape (overlaps show through)",
         sum(1 for count in counts.values() if count > 1))


def _shading_exact(shading: Shading) -> bool:
    """Whether TikZ's shading keys hold the gradient: stops at 0 and 1, plus one at 0.5 for three, no focal shift."""
    offsets = [offset for offset, _ in shading.stops]
    even = [0.0, 1.0] if len(offsets) == 2 else [0.0, 0.5, 1.0] if len(offsets) == 3 else None
    if shading.kind == "radial" and len(offsets) != 2:
        return False
    if even is None or any(abs(a - b) > SHADING_TOLERANCE for a, b in zip(offsets, even, strict=True)):
        return False
    if shading.kind == "radial":
        fx, fy, _, cx, cy, _ = shading.coords
        return abs(fx - cx) <= SHADING_TOLERANCE and abs(fy - cy) <= SHADING_TOLERANCE
    return True


def _shading_options(shading: Shading, color: Callable[[Color], str]) -> list[str]:
    """TikZ shading keys for a gradient: axis shading at the gradient's angle, or radial; stretched over the shape."""
    first, last = shading.stops[0][1], shading.stops[-1][1]
    if shading.kind == "radial":
        return ["shading=radial", f"inner color={color(first)}", f"outer color={color(last)}"]
    x1, y1, x2, y2 = shading.coords
    start, end = shading.matrix.map(x1, y1), shading.matrix.map(x2, y2)
    dx, dy = end.x - start.x, -(end.y - start.y)
    angle = math.degrees(math.atan2(dx, -dy))
    keys = ["shading=axis", f"top color={color(first)}", f"bottom color={color(last)}"]
    if len(shading.stops) > 2:
        keys.append(f"middle color={color(shading.stops[len(shading.stops) // 2][1])}")
    return [*keys, f"shading angle={_n(angle)}"]


def _xcolor(color: Color) -> tuple[str, tuple[Any, ...]]:
    """The xcolor model and values of *color*: ``cmyk`` ink for ink colors, else 8-bit ``RGB``."""
    space = color.space
    if space.device and space.size == 4 and (space.profile is None or space.channels[-1] in ("k", "black")):
        return "cmyk", tuple(_n(float(v)) for v in color._channels)
    return "RGB", tuple(color.uint8[:3])


def to_tikz(document: Document, *, standalone: bool = False, text: bool = True,
            units_per_inch: float = PX_PER_INCH) -> str:
    """A ``tikzpicture`` at the document's physical size: 1 user unit = 0.75 bp (96 per inch), y down as in SVG.

    The document is flattened first: gradients become TikZ shadings and images are skipped. Text is
    written as ``\\node`` commands typeset by LaTeX (``text=False`` writes glyph outlines instead).
    LaTeX cannot typeset color emoji, so they are drawn as shapes: their color layers (needs fontTools),
    or small filled pixel cells for bitmap emoji.

    Parameters
    ----------
    document : Document
        The drawing.
    standalone : bool, optional
        Wrap in a compilable ``standalone`` LaTeX document. Defaults to False.
    text : bool, optional
        Keep text as LaTeX text; False draws the exact glyph outlines. Defaults to True.
    units_per_inch : float, optional
        User units per inch of a document sized in pixels; 72 draws one unit as one point.
        Sizes in ``mm``, ``cm``, ``in``, ``pt`` or ``pc`` are kept. Defaults to 96.

    Returns
    -------
    str
        LaTeX source.

    See Also
    --------
    svgwriter.formats.export._vector._eps.to_eps : Another flattened vector format.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._vector._tikz import to_tikz
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 10, 10, fill="red")
    >>> "begin{tikzpicture}" in to_tikz(doc)
    True
    """
    scene = flatten(document, text=text, color_glyphs=False)
    scale = unit_scale(document, units_per_inch)
    bp, tex_pt = PX_PER_BP / scale, PX_PER_TEX_PT / scale
    colors: dict[tuple[str, tuple[Any, ...]], str] = {}

    def color(value: Color) -> str:
        key = _xcolor(value)
        if key not in colors:
            colors[key] = f"svgc{len(colors)}"
        return colors[key]

    body = []
    simplified = translucent = 0
    for item in [*scene.items, *color_glyph_items(document, TIKZ_EMOJI_PIXELS)]:
        if not len(item.data):
            continue
        options = []
        if item.shading is not None:
            options += _shading_options(item.shading, color)
            simplified += not _shading_exact(item.shading)
            translucent += any(opacity < 1 for opacity in item.shading.opacities)
            if item.fill_opacity < 1:
                options.append(f"fill opacity={_n(item.fill_opacity)}")
        elif item.fill is not None:
            options.append(f"fill={color(item.fill)}")
            if item.fill_opacity < 1:
                options.append(f"fill opacity={_n(item.fill_opacity)}")
            if item.evenodd:
                options.append("even odd rule")
        if item.stroke is not None and item.stroke_width > 0:
            options += [f"draw={color(item.stroke)}", f"line width={_n(item.stroke_width / bp)}bp",
                        f"line cap={TIKZ_CAPS.get(item.linecap, 'butt')}", f"line join={TIKZ_JOINS.get(item.linejoin, 'miter')}"]
            if TIKZ_JOINS.get(item.linejoin, "miter") == "miter":
                options.append(f"miter limit={_n(item.miter_limit if item.miter_limit >= 1 else DEFAULT_MITER_LIMIT)}")
            if item.stroke_opacity < 1:
                options.append(f"draw opacity={_n(item.stroke_opacity)}")
            if item.dashes:
                pattern = " ".join(f"{'on' if i % 2 == 0 else 'off'} {_n(d / bp)}bp"
                                   for i, d in enumerate(item.dashes * (2 if len(item.dashes) % 2 else 1)))
                options.append(f"dash pattern={pattern}")
                if item.dash_offset:
                    options.append(f"dash phase={_n(item.dash_offset / bp)}bp")
        if not options:
            continue
        body.append(f"  \\path[{', '.join(options)}] {_path(item)};")
    body += _nodes(scene.texts, color, tex_pt, document)
    _report_group_opacity(scene.items)
    lost("gradient reduced to a TikZ shading (two or three evenly spaced colors)",
         "gradients reduced to TikZ shadings (two or three evenly spaced colors)", simplified)
    lost("gradient stop opacity dropped (TikZ shadings are opaque)",
         "gradient stop opacities dropped (TikZ shadings are opaque)", translucent)
    # each line ends in % so \input-ing the picture adds no stray spaces before it
    definitions = [f"\\definecolor{{{name}}}{{{model}}}{{{','.join(map(str, values))}}}%"
                   for (model, values), name in colors.items()]
    picture = "\n".join([
        *definitions,
        f"\\begin{{tikzpicture}}[x={_n(1 / bp)}bp, y={_n(-1 / bp)}bp]",
        f"  \\useasboundingbox (0,0) rectangle ({_n(scene.width)},{_n(scene.height)});",
        *body,
        "\\end{tikzpicture}",
    ]) + "\n"
    if not standalone:
        return picture
    return TIKZ_STANDALONE + "\\begin{document}\n" + picture + "\\end{document}\n"
