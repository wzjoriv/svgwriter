"""
Reading DXF, HPGL and G-code back into documents of paths.
"""

from __future__ import annotations

import math
import re
from typing import TYPE_CHECKING, Any, NamedTuple

from ...._internal._constants import MM_PER_INCH
from ._constants import (
    ARC_STEP_DEGREES,
    CAP_HEIGHT,
    GCODE_LAYER_RE,
    GCODE_PAGE_RE,
    GCODE_WORD_RE,
    HPGL_PENS,
    HPGL_RE,
    HPGL_UNITS_PER_MM,
    LINE_SPACING,
    MM_PER_USER_UNIT,
    OUTSIDE_LAYERS,
    STROKE_WIDTH,
)

if TYPE_CHECKING:
    from ....document import Document
    from ....model.elements.core import Element
    from ....types import TextAnchor

__all__ = ["Label", "Stroke", "read_gcode", "read_hpgl"]

Point = tuple[float, float]
LayerStates = dict[str, tuple[bool, bool]]


class Stroke(NamedTuple):
    """One outline read from a file: color, points (mm, y up), whether it closes, its layer and how it is drawn."""

    color: str
    points: list[Point]
    closed: bool
    layer: str | None
    filled: bool = False
    dashes: tuple[float, ...] | None = None
    width: float | None = None


class Label(NamedTuple):
    """One text read from a file: anchor point (mm, y up), height (mm), turn (degrees counter-clockwise)."""

    text: str
    x: float
    y: float
    height: float
    rotation: float
    anchor: TextAnchor
    color: str
    layer: str | None


def _layer(doc: Document, layers: dict[str, Element], states: LayerStates, name: str, separator: str) -> Element:
    """The :class:`~svgwriter.Layer` called *name* (``"Outer/Inner"`` nested, with *separator* ``"/"``),
    added with its parents if new."""
    from ....model.elements.structure import Layer

    if name not in layers:
        outer, _, own = name.rpartition(separator)
        parent = _layer(doc, layers, states, outer, separator) if outer else doc.root
        visible, locked = states.get(name, (True, False))
        layers[name] = parent.add(Layer(label=own, visible=visible, locked=locked))
    return layers[name]


def _document(strokes: list[Stroke], unit_mm: float, page: tuple[float, float] | None = None,
              states: LayerStates | None = None, separator: str = "/", labels: list[Label] | None = None) -> Document:
    """Paths and texts in user units with y pointing down, each in its :class:`~svgwriter.Layer` when it has one.

    With the *page* size (mm) the file recorded, y flips about the page and the document
    takes its size, so svgwriter's own output reads back in place; otherwise y flips about
    the drawing's top and the document fits the drawing. *states* gives each layer's
    visibility and lock; layers are added as first drawn, empty ones after, and layers
    met only on strokes are visible and unlocked. *separator* splits a nested layer's name.
    """
    from ....document import Document
    from ....model.elements.shapes import Path
    from ....model.elements.text import Text

    drawn = [stroke for stroke in strokes if len(stroke.points) >= 2]
    labels = labels or []
    tops = [y for stroke in drawn for _, y in stroke.points] + [label.y + label.height for label in labels]
    top = page[1] if page else max(tops, default=0.0)
    doc = Document(page[0] / unit_mm, page[1] / unit_mm) if page else Document()
    states = states or {}
    layers: dict[str, Element] = {}

    def holder(layer: str | None) -> Element:
        return _layer(doc, layers, states, layer, separator) if layer is not None else doc.root

    for stroke in drawn:
        width = stroke.width / unit_mm if stroke.width else STROKE_WIDTH
        paints: dict[str, Any] = ({"fill": stroke.color, "stroke": "none"} if stroke.filled else
                  {"fill": "none", "stroke": stroke.color, "stroke_width": width})
        if stroke.dashes and not stroke.filled:
            paints["stroke_dasharray"] = " ".join(f"{dash / unit_mm:g}" for dash in stroke.dashes)
        path = Path(**paints)
        path.move_to(stroke.points[0][0] / unit_mm, (top - stroke.points[0][1]) / unit_mm)
        for x, y in stroke.points[1:]:
            path.line_to(x / unit_mm, (top - y) / unit_mm)
        if stroke.closed:
            path.close()
        holder(stroke.layer).add(path)
    for label in labels:
        x, y = label.x / unit_mm, (top - label.y) / unit_mm
        lines = label.text.split("\n")
        size = label.height / CAP_HEIGHT / unit_mm
        for index, line in enumerate(lines):
            text = Text(line, x=x, y=y + index * size * LINE_SPACING, font_size=size, text_anchor=label.anchor,
                        fill=label.color, xml_space="preserve")
            if label.rotation:
                text.rotate(-label.rotation, about=(x, y))
            holder(label.layer).add(text)
    for name in states:
        _layer(doc, layers, states, name, separator)
    return doc if page else doc.fit_to_content()


def _arc(cx: float, cy: float, r: float, start: float, end: float) -> list[Point]:
    while end <= start:
        end += 360.0
    steps = max(1, math.ceil((end - start) / ARC_STEP_DEGREES))
    return [(cx + r * math.cos(math.radians(start + (end - start) * i / steps)),
             cy + r * math.sin(math.radians(start + (end - start) * i / steps))) for i in range(steps + 1)]


def _bulge(p: Point, q: Point, bulge: float) -> list[Point]:
    """Points along a DXF bulge arc from *p* to *q* (excluding *p*); positive bulge turns counter-clockwise."""
    chord = math.dist(p, q)
    if not bulge or not chord:
        return [q]
    sweep = 4 * math.atan(bulge)
    distance = chord / 2 / math.tan(sweep / 2)
    nx, ny = -(q[1] - p[1]) / chord, (q[0] - p[0]) / chord
    cx, cy = (p[0] + q[0]) / 2 + nx * distance, (p[1] + q[1]) / 2 + ny * distance
    radius = math.dist(p, (cx, cy))
    start = math.atan2(p[1] - cy, p[0] - cx)
    steps = max(1, math.ceil(abs(math.degrees(sweep)) / ARC_STEP_DEGREES))
    return [(cx + radius * math.cos(start + sweep * i / steps), cy + radius * math.sin(start + sweep * i / steps))
            for i in range(1, steps + 1)]


def read_hpgl(text: str, *, unit_mm: float = MM_PER_USER_UNIT) -> Document:
    """Read HPGL ``PU``/``PD``/``PA``/``PR``/``SP`` pen moves; pens use the standard color palette.

    A ``CO"name";`` comment, as svgwriter writes before each layer's pass, puts the moves after it in a
    :class:`~svgwriter.Layer` of that name (``"0"`` means outside every layer).

    Scaling points ``IP0,0,width,height`` (as svgwriter writes them) give the page; without them the
    document fits the drawing.

    Parameters
    ----------
    text : str
        The HPGL text.
    unit_mm : float, optional
        Millimeters per user unit. Defaults to 25.4 / 96.

    Returns
    -------
    Document
        The drawing, with one stroked path per pen-down run.

    See Also
    --------
    read_dxf : Read CAD files.

    Examples
    --------
    >>> from svgwriter.formats.export._plotter._cnc_read import read_hpgl
    >>> len(read_hpgl("IN;SP1;PU0,0;PD400,0,400,400;PU;"))
    1
    """
    strokes: list[Stroke] = []
    page: tuple[float, float] | None = None
    pen, down, relative = 1, False, False
    layer: str | None = None
    x = y = 0.0
    current: list[Point] = []

    def flush() -> None:
        nonlocal current
        if len(current) > 1:
            strokes.append(Stroke(HPGL_PENS.get(pen, "black"), current, False, layer))
        current = []

    for comment, command, args in HPGL_RE.findall(text):
        if command == "" and comment is not None:
            flush()
            layer = None if comment == OUTSIDE_LAYERS else comment
            continue
        command = command.upper()
        numbers = [float(v) for v in re.findall(r"[-+]?\d*\.?\d+", args)]
        if command == "SP":
            flush()
            pen = int(numbers[0]) if numbers else 0
            continue
        if command in ("PU", "PD", "PA", "PR"):
            if command == "PU":
                flush()
                down = False
            elif command == "PD":
                down = True
            elif command in ("PA", "PR"):
                relative = command == "PR"
            for i in range(0, len(numbers) - 1, 2):
                nx, ny = numbers[i] / HPGL_UNITS_PER_MM, numbers[i + 1] / HPGL_UNITS_PER_MM
                x, y = (x + nx, y + ny) if relative else (nx, ny)
                if down:
                    if not current:
                        current = [(x, y)]
                    current.append((x, y))
                else:
                    current = [(x, y)]
            if down and not current:
                current = [(x, y)]
        elif command == "IN":
            flush()
            x = y = 0.0
        elif command == "IP" and len(numbers) == 4 and numbers[:2] == [0.0, 0.0] and min(numbers[2:]) > 0:
            page = (numbers[2] / HPGL_UNITS_PER_MM, numbers[3] / HPGL_UNITS_PER_MM)
    flush()
    return _document(strokes, unit_mm, page)


def read_gcode(text: str, *, unit_mm: float = MM_PER_USER_UNIT) -> Document:
    """Read G-code cutting moves (``G1``/``G2``/``G3`` while Z <= 0 or the laser is on) as paths.

    Inch programs (``G20``) are converted to millimeters. A ``(layer <name>)`` comment, as svgwriter writes
    before each layer's pass, puts the moves after it in a :class:`~svgwriter.Layer` of that name.

    Parameters
    ----------
    text : str
        The G-code text.
    unit_mm : float, optional
        Millimeters per user unit. Defaults to 25.4 / 96.

    Returns
    -------
    Document
        The drawing, with one stroked path per cutting run.

    See Also
    --------
    read_hpgl : Read plotter files.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._plotter._cnc import to_gcode
    >>> from svgwriter.formats.export._plotter._cnc_read import read_gcode
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 10, 10, stroke="black", fill="none")
    >>> len(read_gcode(to_gcode(doc)))
    1
    """
    strokes: list[Stroke] = []
    x = y = 0.0
    z = 0.0
    laser = None
    scale = 1.0
    absolute = True
    motion = 0
    current: list[Point] = []
    layer: str | None = None

    def cutting() -> bool:
        return laser if laser is not None else z <= 0

    def flush() -> None:
        nonlocal current
        if len(current) > 1:
            strokes.append(Stroke("black", current, False, layer))
        current = []

    for raw in text.splitlines():
        named = GCODE_LAYER_RE.match(raw.strip())
        if named:
            flush()
            layer = named[1] if named[1] != OUTSIDE_LAYERS else None
            continue
        line = re.sub(r"\(.*?\)|;.*", "", raw).upper()
        words = GCODE_WORD_RE.findall(line)
        if not words:
            continue
        codes = {(letter, float(value)) for letter, value in words if letter in "GM"}
        params = {letter: float(value) for letter, value in words if letter not in "GMN"}
        for letter, value in codes:
            if letter == "G" and value in (0, 1, 2, 3):
                motion = int(value)
            elif letter == "G" and value == 20:
                scale = MM_PER_INCH
            elif letter == "G" and value == 21:
                scale = 1.0
            elif letter == "G" and value in (90, 91):
                absolute = value == 90
            elif letter == "M" and value in (3, 4):
                laser = True
            elif letter == "M" and value == 5:
                laser = False
                flush()
        if "Z" in params:
            z = params["Z"] * scale if absolute else z + params["Z"] * scale
            if not cutting():
                flush()
        if "X" not in params and "Y" not in params:
            continue
        nx = params.get("X", x / scale) * scale if absolute else x + params.get("X", 0.0) * scale
        ny = params.get("Y", y / scale) * scale if absolute else y + params.get("Y", 0.0) * scale
        if motion == 0 or not cutting():
            flush()
            x, y = nx, ny
            continue
        if not current:
            current = [(x, y)]
        if motion in (2, 3) and ("I" in params or "J" in params):
            cx, cy = x + params.get("I", 0.0) * scale, y + params.get("J", 0.0) * scale
            a0 = math.degrees(math.atan2(y - cy, x - cx))
            a1 = math.degrees(math.atan2(ny - cy, nx - cx))
            if motion == 2:
                a0, a1 = a1, a0
            points = _arc(cx, cy, math.dist((x, y), (cx, cy)), a0, a1)
            current += (points[::-1] if motion == 2 else points)[1:]
        else:
            current.append((nx, ny))
        x, y = nx, ny
    flush()
    found = GCODE_PAGE_RE.search(text)
    return _document(strokes, unit_mm, (float(found[1]), float(found[2])) if found else None)
