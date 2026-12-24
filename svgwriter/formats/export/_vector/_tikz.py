"""
TikZ output from a flattened scene.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from ...._internal._constants import DEFAULT_MITER_LIMIT, PX_PER_INCH
from ...._internal._flat._flatten import Item, flatten, to_cubic
from ...._internal._flat._paints import Shading
from ...._internal._losses import lost
from .._units import unit_scale
from ._constants import (
    PX_PER_BP,
    PX_PER_TEX_PT,
    SHADING_TOLERANCE,
    TIKZ_CAPS,
    TIKZ_EMOJI_PIXELS,
    TIKZ_JOINS,
    TIKZ_STANDALONE,
)
from ._tikz_text import text_node, tikz_number, typeset

if TYPE_CHECKING:
    from ....document import Document
    from ....model.color.color import Color
    from ....model.pathdata.data import PathData

__all__ = ["to_tikz"]


def _path(data: PathData) -> str:
    parts = []
    for op, args in to_cubic(data):
        if op == "M":
            parts.append(f"({tikz_number(args[0])},{tikz_number(args[1])})")
        elif op == "L":
            parts.append(f"-- ({tikz_number(args[0])},{tikz_number(args[1])})")
        elif op == "C":
            parts.append(f".. controls ({tikz_number(args[0])},{tikz_number(args[1])}) and ({tikz_number(args[2])},{tikz_number(args[3])}) "
                         f".. ({tikz_number(args[4])},{tikz_number(args[5])})")
        else:
            parts.append("-- cycle")
    return " ".join(parts)


def _painted(item: Item, color: Callable[[Color], str], bp: float, counts: dict[str, int]) -> str | None:
    """The ``\\path`` painting *item*, or None when it paints nothing; *counts* tallies simplified shadings."""
    if not len(item.data):
        return None
    options = []
    if item.shading is not None:
        options += _shading_options(item.shading, color)
        counts["simplified"] += not _shading_exact(item.shading)
        counts["translucent"] += any(opacity < 1 for opacity in item.shading.opacities)
        if item.fill_opacity < 1:
            options.append(f"fill opacity={tikz_number(item.fill_opacity)}")
    elif item.fill is not None:
        options.append(f"fill={color(item.fill)}")
        if item.fill_opacity < 1:
            options.append(f"fill opacity={tikz_number(item.fill_opacity)}")
        if item.evenodd:
            options.append("even odd rule")
    if item.stroke is not None and item.stroke_width > 0:
        join = TIKZ_JOINS.get(item.linejoin, "miter")
        options += [f"draw={color(item.stroke)}", f"line width={tikz_number(item.stroke_width / bp)}bp",
                    f"line cap={TIKZ_CAPS.get(item.linecap, 'butt')}", f"line join={join}"]
        if join == "miter":
            options.append(f"miter limit={tikz_number(item.miter_limit if item.miter_limit >= 1 else DEFAULT_MITER_LIMIT)}")
        if item.stroke_opacity < 1:
            options.append(f"draw opacity={tikz_number(item.stroke_opacity)}")
        if item.dashes:
            pattern = " ".join(f"{'on' if i % 2 == 0 else 'off'} {tikz_number(d / bp)}bp"
                               for i, d in enumerate(item.dashes * (2 if len(item.dashes) % 2 else 1)))
            options.append(f"dash pattern={pattern}")
            if item.dash_offset:
                options.append(f"dash phase={tikz_number(item.dash_offset / bp)}bp")
    if not options:
        return None
    return f"  \\path[{', '.join(options)}] {_path(item.data)};"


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
    return [*keys, f"shading angle={tikz_number(angle)}"]


def _xcolor(color: Color) -> tuple[str, tuple[Any, ...]]:
    """The xcolor model and values of *color*: ``cmyk`` ink for ink colors, else 8-bit ``RGB``."""
    space = color.space
    if space.device and space.size == 4 and (space.profile is None or space.channels[-1] in ("k", "black")):
        return "cmyk", tuple(tikz_number(float(v)) for v in color._channels)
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
    from ...._internal._flat._text_runs import TextRun
    from ....ops._text_ops import color_glyph_items

    scene = flatten(document, keep_text=typeset if text else None, color_glyphs=False, native_clips=True)
    scale = unit_scale(document, units_per_inch)
    bp, tex_pt = PX_PER_BP / scale, PX_PER_TEX_PT / scale
    colors: dict[tuple[str, tuple[Any, ...]], str] = {}

    def color(value: Color) -> str:
        key = _xcolor(value)
        if key not in colors:
            colors[key] = f"svgc{len(colors)}"
        return colors[key]

    body: list[str] = []
    clip: str | None = None
    counts = {"simplified": 0, "translucent": 0}
    for entry in [*scene.painted_with_text(), *color_glyph_items(document, TIKZ_EMOJI_PIXELS)]:
        if isinstance(entry, tuple):
            continue
        source = entry.source
        region = scene.clips.get(id(source)) if source is not None else None
        outline = None if region is None else _path(region)
        if outline != clip:
            body += ["  \\end{scope}"] if clip is not None else []
            body += [f"  \\begin{{scope}}\n    \\clip {outline};"] if outline is not None else []
            clip = outline
        if isinstance(entry, TextRun):
            line = text_node(entry, color, tex_pt) if entry.fill is not None else None
        else:
            line = _painted(entry, color, bp, counts)
        if line is not None:
            body.append(line if clip is None else "  " + line)
    body += ["  \\end{scope}"] if clip is not None else []
    _report_group_opacity(scene.items)
    lost("gradient reduced to a TikZ shading (two or three evenly spaced colors)",
         "gradients reduced to TikZ shadings (two or three evenly spaced colors)", counts["simplified"])
    lost("gradient stop opacity dropped (TikZ shadings are opaque)",
         "gradient stop opacities dropped (TikZ shadings are opaque)", counts["translucent"])
    # each line ends in % so \input-ing the picture adds no stray spaces before it
    definitions = [f"\\definecolor{{{name}}}{{{model}}}{{{','.join(map(str, values))}}}%"
                   for (model, values), name in colors.items()]
    picture = "\n".join([
        *definitions,
        f"\\begin{{tikzpicture}}[x={tikz_number(1 / bp)}bp, y={tikz_number(-1 / bp)}bp]",
        f"  \\useasboundingbox (0,0) rectangle ({tikz_number(scene.width)},{tikz_number(scene.height)});",
        *body,
        "\\end{tikzpicture}",
    ]) + "\n"
    if not standalone:
        return picture
    return TIKZ_STANDALONE + "\\begin{document}\n" + picture + "\\end{document}\n"
