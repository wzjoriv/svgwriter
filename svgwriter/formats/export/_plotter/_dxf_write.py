"""
DXF (R12) drawings out: polylines, circles, line types and text on named layers, in millimeters, y up.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from ...._internal._constants import LAYER_SEPARATOR
from ...._internal._flat._flatten import flatten, polylines
from ...._internal._numbers import format_number
from .._nodes import outline_of
from ._constants import (
    CAP_HEIGHT,
    DEFAULT_TOLERANCE,
    DXF_BAD_NAME_RE,
    DXF_FROZEN,
    DXF_LAYER_SEPARATOR,
    DXF_LOCKED,
    DXF_TRUE_COLOR,
    DXF_VERSION,
    LINETYPE_NAME,
    MM_PER_USER_UNIT,
    OUTSIDE_LAYERS,
    PRECISION,
)

if TYPE_CHECKING:
    from ...._internal._flat._flatten import Item, Point, Scene
    from ...._internal._flat._text_runs import TextRun
    from ....document import Document
    from ....model.color.color import Color

__all__ = ["to_dxf"]


def to_dxf(document: Document, *, tolerance: float = DEFAULT_TOLERANCE, unit_mm: float = MM_PER_USER_UNIT,
           text: bool = False) -> str:
    """AutoCAD DXF R12 in millimeters, y up, on named layers: circles as ``CIRCLE``, other outlines as one
    ``POLYLINE`` per subpath, dashes as line types, and text as ``TEXT`` when asked.

    A document with :class:`~svgwriter.Layer` elements writes each one as a DXF layer of the same name
    (a layer inside a layer as ``"Outer$Inner"``, as DXF forbids ``/`` in names): hidden layers are written switched off and frozen,
    locked layers locked, shapes outside every layer go on layer ``"0"`` and each shape keeps its color
    as a true color. A document without layers puts each color on a layer named by its hex code.

    Parameters
    ----------
    document : Document
        The document to convert.
    tolerance : float, optional
        Maximum deviation (mm) when curves become line segments. Defaults to 0.05.
    unit_mm : float, optional
        Millimeters per user unit. Defaults to 25.4 / 96 (96 user units per inch).
    text : bool, optional
        Write text as ``TEXT`` entities that stay editable in CAD programs, in their font as the program has it.
        Defaults to False: text is drawn as its glyph outlines, exact everywhere and ready for cutting.

    Returns
    -------
    str
        DXF text.

    See Also
    --------
    to_hpgl : Plotter output.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._plotter._dxf_write import to_dxf
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 10, 10, stroke="black", fill="none")
    >>> _ = doc.circle(5, 5, 2, stroke="black", fill="none")
    >>> dxf = to_dxf(doc)
    >>> dxf.count("POLYLINE"), dxf.count("CIRCLE")
    (1, 1)

    With layers:

    >>> doc = svg.Document(10, 10)
    >>> _ = doc.add(svg.Layer(svg.Rect(0, 0, 5, 5, stroke="red", fill="none"), label="Cut"))
    >>> "Cut" in to_dxf(doc).splitlines()
    True
    """
    from ...._internal._flat._text_runs import TextRun
    from .._fallback import every_text

    scene = flatten(document, hidden_layers=True, keep_text=every_text if text else None)
    writer = _Writer(scene, unit_mm, tolerance / unit_mm)
    for entry in scene.painted_with_text():
        if isinstance(entry, tuple):
            continue
        if isinstance(entry, TextRun):
            writer.text(entry)
        else:
            writer.item(entry)
    lines = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", DXF_VERSION, "9", "$INSUNITS", "70", "4",
             "9", "$EXTMIN", "10", "0", "20", "0", "30", "0",
             "9", "$EXTMAX", "10", _n(scene.width * unit_mm), "20", _n(scene.height * unit_mm), "30", "0",
             "0", "ENDSEC"]
    if scene.layers or writer.linetypes:
        lines += ["0", "SECTION", "2", "TABLES", *_linetypes(writer.linetypes), *_layers(scene), "0", "ENDSEC"]
    lines += ["0", "SECTION", "2", "ENTITIES", *writer.lines, "0", "ENDSEC", "0", "EOF"]
    return "\n".join(lines) + "\n"


class _Writer:
    """The entity lines of one drawing, and the line types they use."""

    def __init__(self, scene: Scene, unit_mm: float, tolerance: float) -> None:
        self.scene = scene
        self.unit = unit_mm
        self.tolerance = tolerance
        self.lines: list[str] = []
        self.linetypes: dict[tuple[float, ...], str] = {}

    def xy(self, x: float, y: float) -> list[str]:
        return ["10", _n(x * self.unit), "20", _n((self.scene.height - y) * self.unit), "30", "0"]

    def common(self, kind: str, layer: str, color: Color | None, dashes: tuple[float, ...] = ()) -> None:
        self.lines += ["0", kind, "8", layer]
        if color is not None and self.scene.layers:
            self.lines += [str(DXF_TRUE_COLOR), str(int(color.hex[1:7], 16))]
        if dashes:
            pattern = tuple(round(dash * self.unit, PRECISION) for dash in dashes * (2 if len(dashes) % 2 else 1))
            self.lines += ["6", self.linetypes.setdefault(pattern, LINETYPE_NAME.format(number=len(self.linetypes) + 1))]

    def layer(self, color: Color | None, ref: object) -> str:
        if not self.scene.layers:
            return color.hex[1:].upper() if color is not None else OUTSIDE_LAYERS
        return _dxf_name(ref.name) if ref is not None else OUTSIDE_LAYERS  # type: ignore[attr-defined]

    def item(self, item: Item) -> None:
        color = item.stroke if item.stroke is not None else item.fill
        if item.stroke is None and item.fill is None:
            return
        layer = self.layer(color, item.layer)
        found = outline_of(item)
        if found.kind == "ellipse" and found.box is not None and math.isclose(found.box[2], found.box[3], rel_tol=1e-6):
            x, y, w, _ = found.box
            self.common("CIRCLE", layer, color, item.dashes if item.stroke is not None else ())
            self.lines += [*self.xy(x + w / 2, y + w / 2), "40", _n(w / 2 * self.unit)]
            return
        for points, closed in polylines(item.data, self.tolerance):
            self.polyline(layer, color, points, closed, item.dashes if item.stroke is not None else ())

    def polyline(self, layer: str, color: Color | None, points: list[Point], closed: bool,
                 dashes: tuple[float, ...]) -> None:
        self.common("POLYLINE", layer, color, dashes)
        self.lines += ["66", "1", "70", "1" if closed else "0"]
        for x, y in points[:-1] if closed else points:
            self.lines += ["0", "VERTEX", "8", layer, *self.xy(x, y)]
        self.lines += ["0", "SEQEND", "8", layer]

    def text(self, run: TextRun) -> None:
        matrix = run.matrix
        stretch = math.sqrt(abs(matrix.determinant))
        layer = self.layer(run.fill, _layer_of(run, self.scene))
        self.common("TEXT", layer, run.fill)
        self.lines += [*self.xy(matrix.e, matrix.f), "40", _n(run.size * stretch * CAP_HEIGHT * self.unit),
                       "1", run.text.replace("\n", " ")]
        angle = -math.degrees(math.atan2(matrix.b, matrix.a))
        if abs(angle) > 1e-6:
            self.lines += ["50", _n(angle % 360)]


def _layer_of(run: TextRun, scene: Scene) -> object:
    """The layer reference of the :class:`~svgwriter.Layer` around a text run, or None."""
    node = run.source.parent if run.source is not None else None
    while node is not None and node.get("inkscape:groupmode") != "layer":
        node = node.parent
    if node is None:
        return None
    names = []
    while node is not None:
        if node.get("inkscape:groupmode") == "layer":
            names.append(str(node.get("inkscape:label") or node.get("id") or ""))
        node = node.parent
    name = LAYER_SEPARATOR.join(reversed(names))
    return next((ref for ref in scene.layers if ref.name == name), None)


def _dxf_name(name: str) -> str:
    """*name* as a valid DXF layer name: ``"Outer/Inner"`` becomes ``"Outer$Inner"``, other forbidden
    characters ``_``."""
    return DXF_BAD_NAME_RE.sub("_", name.replace(LAYER_SEPARATOR, DXF_LAYER_SEPARATOR))


def _linetypes(found: dict[tuple[float, ...], str]) -> list[str]:
    """The ``LTYPE`` table: ``CONTINUOUS`` and one dashed line type per dash pattern (mm, gaps negative)."""
    if not found:
        return []
    lines = ["0", "TABLE", "2", "LTYPE", "70", str(len(found) + 1),
             "0", "LTYPE", "2", "CONTINUOUS", "70", "0", "3", "Solid line", "72", "65", "73", "0", "40", "0"]
    for pattern, name in found.items():
        lines += ["0", "LTYPE", "2", name, "70", "0", "3", "Dashed", "72", "65", "73", str(len(pattern)),
                  "40", _n(sum(pattern))]
        for index, length in enumerate(pattern):
            lines += ["49", _n(length if index % 2 == 0 else -length)]
    return [*lines, "0", "ENDTAB"]


def _layers(scene: Scene) -> list[str]:
    """The ``LAYER`` table listing layer ``0`` and every document layer with its on, frozen and locked state."""
    if not scene.layers:
        return []
    states = {OUTSIDE_LAYERS: (True, False)}
    for ref in scene.layers:
        states.setdefault(_dxf_name(ref.name), (ref.visible, ref.locked))
    lines = ["0", "TABLE", "2", "LAYER", "70", str(len(states))]
    for name, (visible, locked) in states.items():
        flags = (0 if visible else DXF_FROZEN) | (DXF_LOCKED if locked else 0)
        lines += ["0", "LAYER", "2", name, "70", str(flags), "62", "7" if visible else "-7", "6", "CONTINUOUS"]
    return [*lines, "0", "ENDTAB"]


def _n(value: float) -> str:
    return format_number(value, PRECISION)
