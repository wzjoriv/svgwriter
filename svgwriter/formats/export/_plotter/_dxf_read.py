"""
Reading DXF drawings: lines, arcs, polylines, splines, fills, text and block references, on their layers.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ...._internal._losses import lost
from ._cnc_read import Label, Stroke, _arc, _document
from ._constants import (
    ACI_COLORS,
    DOT_LENGTH,
    DXF_ACI,
    DXF_BY_LAYER,
    DXF_DEFPOINTS,
    DXF_FROZEN,
    DXF_IDENTITY,
    DXF_LAYER_SEPARATOR,
    DXF_LOCKED,
    DXF_POINT_FIELDS,
    DXF_SKIPPED,
    DXF_TEXT_ANCHORS,
    DXF_TRUE_COLOR,
    DXF_VARIABLE,
    DXF_X,
    DXF_Y,
    HEX_RE,
    INSERT_DEPTH,
    MAX_PAGE_MM,
    MM_PER_USER_UNIT,
    MTEXT_ANCHORS,
    MTEXT_CODE_RE,
    OUTSIDE_LAYERS,
)
from ._dxf_geometry import bulged, ellipse_points, hatch_loops, spline_points, vertices

if TYPE_CHECKING:
    from collections.abc import Callable

    from ....document import Document

__all__ = ["read_dxf"]

Point = tuple[float, float]
Pairs = list[tuple[int, str]]
Entity = tuple[str, Pairs]
Matrix = tuple[float, float, float, float, float, float]


def read_dxf(text: str, *, unit_mm: float = MM_PER_USER_UNIT) -> Document:
    """Read a DXF drawing: ``LINE``, ``POLYLINE`` and ``LWPOLYLINE`` (with bulges and widths), ``CIRCLE``,
    ``ARC``, ``ELLIPSE``, ``SPLINE``, ``SOLID`` and solid ``HATCH`` fills, ``TEXT`` and ``MTEXT``, and
    ``INSERT`` block references (and the blocks drawing dimensions), placed, scaled and turned.

    Each entity takes its true color (group 420), else its color index (62), else its layer's color, else the
    layer name when that is a hex color; its line type's dashes and its line weight. Each layer but ``"0"``
    becomes a :class:`~svgwriter.Layer` holding its entities, hidden when the layer is off or frozen and
    locked when it is locked; a name with ``"$"`` (``"Outer$Inner"``, as svgwriter writes nested layers)
    becomes a layer inside a layer. Entities it cannot draw are named in the read's report.

    Parameters
    ----------
    text : str
        The DXF text.
    unit_mm : float, optional
        Millimeters per user unit. Defaults to 25.4 / 96.

    Returns
    -------
    Document
        The drawing, y flipped to SVG's downward axis.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._plotter._dxf_write import to_dxf
    >>> from svgwriter.formats.export._plotter._dxf_read import read_dxf
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 10, 10, stroke="black", fill="none")
    >>> len(read_dxf(to_dxf(doc)))
    1
    """
    pairs = _pairs(text)
    tables = _tables(pairs)
    reader = _Reader(tables, _blocks(pairs))
    _each(_section(pairs, "ENTITIES"), lambda entity: reader.entity(entity, DXF_IDENTITY, None, 0),
          lambda head, vertices: reader.polyline(head, vertices, DXF_IDENTITY, None))
    reader.report()
    states = {name: (layer.visible, layer.locked) for name, layer in tables.layers.items() if _named(name)}
    return _document(reader.strokes, unit_mm, _page(pairs), states, DXF_LAYER_SEPARATOR, reader.labels)


@dataclass
class _Layer:
    visible: bool = True
    locked: bool = False
    color: str | None = None
    linetype: str | None = None


@dataclass
class _Tables:
    layers: dict[str, _Layer] = field(default_factory=dict)
    linetypes: dict[str, list[float]] = field(default_factory=dict)


@dataclass
class _Block:
    base: Point
    entities: list[Entity]


class _Reader:
    """Turns entities into strokes and labels in DXF space, block references followed through their matrices."""

    def __init__(self, tables: _Tables, blocks: dict[str, _Block]) -> None:
        self.tables = tables
        self.blocks = blocks
        self.strokes: list[Stroke] = []
        self.labels: list[Label] = []
        self.unknown: dict[str, int] = {}
        self.hatches = 0

    def entity(self, entity: Entity, matrix: Matrix, block_layer: str | None, depth: int) -> None:
        kind, fields = entity
        values: dict[int, list[str]] = {}
        for code, value in fields:
            values.setdefault(code, []).append(value)

        def num(code: int, default: float = 0.0) -> float:
            return float(values[code][0]) if code in values else default

        name = values.get(8, [OUTSIDE_LAYERS])[0]
        if name == OUTSIDE_LAYERS and block_layer is not None:
            name = block_layer
        tag = name if _named(name) else None
        color = self._color(values, name)
        flip = num(230, 1.0) < 0

        def at(x: float, y: float) -> Point:
            return _apply(matrix, -x if flip else x, y)

        def add(points: list[Point], closed: bool, filled: bool = False, width: float | None = None) -> None:
            self.strokes.append(Stroke(color, [at(x, y) for x, y in points], closed, tag, filled,
                                       self._dashes(values, name, matrix), width or self._weight(values)))

        if kind == "LINE":
            add([(num(10), num(20)), (num(11), num(21))], False)
        elif kind == "CIRCLE":
            add(_arc(num(10), num(20), num(40), 0.0, 360.0), True)
        elif kind == "ARC":
            add(_arc(num(10), num(20), num(40), num(50), num(51)), False)
        elif kind == "ELLIPSE":
            add(*ellipse_points(num(10), num(20), num(11), num(21), num(40, 1.0), num(41), num(42, math.tau)))
        elif kind == "LWPOLYLINE":
            closed = int(num(70)) & 1 == 1
            add(bulged(vertices(fields, 10), closed), closed, width=num(43) or None)
        elif kind == "SPLINE":
            add(*spline_points(values, fields))
        elif kind == "SOLID":
            corners = [(num(10), num(20)), (num(11), num(21)), (num(13, num(12)), num(23, num(22))),
                       (num(12), num(22))]
            add(corners, True, filled=True)
        elif kind == "HATCH":
            self.hatches += num(70) != 1
            for loop in hatch_loops(fields):
                add(loop, True, filled=True)
        elif kind in ("TEXT", "MTEXT"):
            self._label(kind, values, num, at, matrix, tag, color)
        elif kind in ("INSERT", "DIMENSION"):
            self._insert(kind, values, num, matrix, name, depth)
        elif kind not in DXF_SKIPPED:
            self.unknown[kind] = self.unknown.get(kind, 0) + 1

    def polyline(self, head: Entity, vertices: list[Entity], matrix: Matrix, block_layer: str | None) -> None:
        """A ``POLYLINE`` and its ``VERTEX`` entities as one ``LWPOLYLINE``."""
        fields = [(code, value) for code, value in head[1] if code not in (10, 20, 30, 42)]
        for _, vertex in vertices:
            fields += [(code, value) for code, value in vertex if code in (10, 20, 42)]
        self.entity(("LWPOLYLINE", fields), matrix, block_layer, 0)

    def _color(self, values: dict[int, list[str]], layer: str) -> str:
        if DXF_TRUE_COLOR in values:
            return f"#{int(float(values[DXF_TRUE_COLOR][0])) & 0xFFFFFF:06x}"
        index = int(float(values[DXF_ACI][0])) if DXF_ACI in values else DXF_BY_LAYER
        if 0 < abs(index) < DXF_BY_LAYER:
            return _aci(abs(index))
        own = self.tables.layers.get(layer)
        if own is not None and own.color is not None:
            return own.color
        return f"#{layer.lower()}" if HEX_RE.match(layer) else "black"

    def _dashes(self, values: dict[int, list[str]], layer: str, matrix: Matrix) -> tuple[float, ...] | None:
        name = values.get(6, [""])[0]
        if name.upper() in ("", "BYLAYER"):
            own = self.tables.layers.get(layer)
            name = own.linetype or "" if own is not None else ""
        pattern = self.tables.linetypes.get(name.upper())
        if not pattern:
            return None
        scale = float(values.get(48, ["1"])[0]) * math.sqrt(abs(matrix[0] * matrix[3] - matrix[1] * matrix[2]))
        return tuple(max(abs(part), DOT_LENGTH) * scale for part in pattern)

    @staticmethod
    def _weight(values: dict[int, list[str]]) -> float | None:
        weight = int(float(values[370][0])) if 370 in values else -1
        return weight / 100 if weight > 0 else None

    def _label(self, kind: str, values: dict[int, list[str]], num: Callable[..., float],
               at: Callable[[float, float], Point], matrix: Matrix, tag: str | None, color: str) -> None:
        turn = math.degrees(math.atan2(matrix[1], matrix[0]))
        stretch = math.sqrt(abs(matrix[0] * matrix[3] - matrix[1] * matrix[2]))
        if kind == "TEXT":
            text = values.get(1, [""])[0]
            align = int(num(72))
            point = (num(11), num(21)) if (align or int(num(73))) and 11 in values else (num(10), num(20))
            anchor = DXF_TEXT_ANCHORS.get(align, "start")
            rotation = num(50)
        else:
            text = "".join(values.get(3, [])) + values.get(1, [""])[0]
            text = MTEXT_CODE_RE.sub("", text.replace("\\P", "\n").replace("\\~", " "))
            point = (num(10), num(20))
            anchor = MTEXT_ANCHORS.get((int(num(71, 1)) - 1) % 3 + 1, "start")
            rotation = math.degrees(math.atan2(num(21), num(11))) if 11 in values else num(50)
        x, y = at(*point)
        self.labels.append(Label(text, x, y, num(40, 2.5) * stretch, rotation + turn, anchor, color, tag))

    def _insert(self, kind: str, values: dict[int, list[str]], num: Callable[..., float], matrix: Matrix,
                layer: str, depth: int) -> None:
        block = self.blocks.get(values.get(2, [""])[0])
        if block is None or depth >= INSERT_DEPTH:
            return
        if kind == "DIMENSION":
            local = DXF_IDENTITY
        else:
            angle = math.radians(num(50))
            sx, sy = num(41, 1.0), num(42, 1.0)
            cos, sin = math.cos(angle), math.sin(angle)
            bx, by = block.base
            ox, oy = num(10), num(20)
            local = (cos * sx, sin * sx, -sin * sy, cos * sy,
                     ox - (cos * sx * bx - sin * sy * by), oy - (sin * sx * bx + cos * sy * by))
        combined = _multiply(matrix, local)
        _each(block.entities, lambda entity: self.entity(entity, combined, layer, depth + 1),
              lambda head, vertices: self.polyline(head, vertices, combined, layer))

    def report(self) -> None:
        if self.hatches:
            lost("hatch pattern drawn as a solid fill", "hatch patterns drawn as solid fills", self.hatches)
        for kind, count in self.unknown.items():
            lost("DXF entity skipped", "DXF entities skipped", count, details=[kind])


def _each(entities: list[Entity], one: Callable[[Entity], None],
          polyline: Callable[[Entity, list[Entity]], None]) -> None:
    """Call *one* for every entity, and *polyline* for each ``POLYLINE`` with its vertices."""
    index = 0
    while index < len(entities):
        entity = entities[index]
        if entity[0] == "POLYLINE":
            end = index + 1
            while end < len(entities) and entities[end][0] == "VERTEX":
                end += 1
            flags = int(float(dict(entity[1]).get(70, "0")))
            if not flags & (16 | 64):
                polyline(entity, entities[index + 1:end])
            index = end
            continue
        one(entity)
        index += 1


def _apply(matrix: Matrix, x: float, y: float) -> Point:
    a, b, c, d, e, f = matrix
    return a * x + c * y + e, b * x + d * y + f


def _multiply(outer: Matrix, inner: Matrix) -> Matrix:
    a, b, c, d, e, f = outer
    g, h, i, j, k, m = inner
    return a * g + c * h, b * g + d * h, a * i + c * j, b * i + d * j, a * k + c * m + e, b * k + d * m + f


def _aci(index: int) -> str:
    """The RGB color of AutoCAD Color Index *index* (1 to 255)."""
    if index in ACI_COLORS:
        return ACI_COLORS[index]
    if not 10 <= index <= 249:
        return "black"
    import colorsys

    hue = (index // 10 - 1) * 15 / 360
    step = index % 10
    value = (1.0, 1.0, 0.8, 0.8, 0.6, 0.6, 0.5, 0.5, 0.3, 0.3)[step]
    saturation = 1.0 if step % 2 == 0 else 0.5
    red, green, blue = colorsys.hsv_to_rgb(hue, saturation, value)
    return f"#{round(red * 255):02x}{round(green * 255):02x}{round(blue * 255):02x}"


def _named(layer: str) -> bool:
    """Whether a DXF layer becomes a :class:`~svgwriter.Layer`: any but ``"0"``, AutoCAD's ``Defpoints``
    and hex color names."""
    return layer != OUTSIDE_LAYERS and layer.lower() != DXF_DEFPOINTS and not HEX_RE.match(layer)


def _pairs(text: str) -> Pairs:
    lines = text.splitlines()
    found = []
    for i in range(0, len(lines) - 1, 2):
        try:
            found.append((int(lines[i].strip()), lines[i + 1].strip()))
        except ValueError:
            continue
    return found


def _section(pairs: Pairs, name: str) -> list[Entity]:
    """The entities (each type and its fields) of section *name*."""
    inside, current, entities = False, None, []
    for code, value in pairs:
        if code == 2 and value == name and current is None and not inside:
            inside = True
            continue
        if not inside:
            continue
        if code == 0:
            if value == "ENDSEC":
                break
            current = (value, [])
            entities.append(current)
        elif current is not None:
            current[1].append((code, value))
    return entities


def _tables(pairs: Pairs) -> _Tables:
    """Each layer's state, color and line type, and each line type's dashes (mm, gaps negative)."""
    tables = _Tables()
    for kind, fields in _section(pairs, "TABLES"):
        values = dict(reversed(fields))
        if kind == "LAYER" and 2 in values:
            flags, color = int(float(values.get(70, "0"))), values.get(DXF_ACI, "7").strip()
            true = values.get(DXF_TRUE_COLOR)
            tables.layers[values[2]] = _Layer(
                visible=not color.startswith("-") and not flags & DXF_FROZEN, locked=bool(flags & DXF_LOCKED),
                color=f"#{int(float(true)) & 0xFFFFFF:06x}" if true else _aci(abs(int(float(color)))) if color not in ("7", "-7") else None,
                linetype=values.get(6))
        elif kind == "LTYPE" and 2 in values:
            tables.linetypes[values[2].upper()] = [float(value) for code, value in fields if code == 49]
    return tables


def _blocks(pairs: Pairs) -> dict[str, _Block]:
    blocks: dict[str, _Block] = {}
    current: _Block | None = None
    for kind, fields in _section(pairs, "BLOCKS"):
        if kind == "BLOCK":
            values = dict(reversed(fields))
            current = _Block((float(values.get(10, 0)), float(values.get(20, 0))), [])
            blocks[values.get(2, "")] = current
        elif kind == "ENDBLK":
            current = None
        elif current is not None:
            current.entities.append((kind, fields))
    return blocks


def _page(pairs: Pairs) -> tuple[float, float] | None:
    """The ``$EXTMAX`` corner from the header when ``$EXTMIN`` is the origin (as svgwriter writes it)."""
    marks = {value: index for index, (code, value) in enumerate(pairs) if code == DXF_VARIABLE}

    def corner(name: str) -> tuple[float, float] | None:
        if name not in marks:
            return None
        fields = dict(pairs[marks[name] + 1:marks[name] + DXF_POINT_FIELDS])
        try:
            return float(fields[DXF_X]), float(fields[DXF_Y])
        except (KeyError, ValueError):
            return None

    low, high = corner("$EXTMIN"), corner("$EXTMAX")
    if low != (0.0, 0.0) or high is None or not all(0 < v < MAX_PAGE_MM for v in high):
        return None
    return high
