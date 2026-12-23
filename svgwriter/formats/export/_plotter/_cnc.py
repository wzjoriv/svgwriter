"""
Polyline formats for plotters and CNC machines: HPGL and G-code.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from ...._internal._flat._flatten import Point, Scene, flatten, polylines
from ...._internal._numbers import format_number
from ._constants import (
    DEFAULT_TOLERANCE,
    HPGL_UNITS_PER_MM,
    MM_PER_USER_UNIT,
    OUTSIDE_LAYERS,
    PRECISION,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from ....document import Document
    from ....model.color.color import Color

__all__ = ["number", "to_gcode", "to_hpgl"]


Path = tuple["Color | None", list[Point], bool]


def number(value: float) -> str:
    """A plotter or CAD coordinate in millimeters: at most 4 decimals, no trailing zeros.

    Examples
    --------
    >>> number(12.5), number(1 / 3), number(-0.00001)
    ('12.5', '0.3333', '0')
    """
    return format_number(value, PRECISION)


def _paths(scene: Scene, tolerance_units: float) -> list[Path]:
    return [path for _, paths in _passes(scene, tolerance_units) for path in paths]


def _passes(scene: Scene, tolerance_units: float) -> list[tuple[str, list[Path]]]:
    """The polylines grouped by layer name (``"0"`` outside every layer), layers in order of first use."""
    groups: dict[str, list[Path]] = {}
    for item in scene.items:
        color = item.stroke if item.stroke is not None else item.fill
        if item.stroke is None and item.fill is None:
            continue
        group = groups.setdefault(item.layer.name if item.layer else OUTSIDE_LAYERS, [])
        for points, closed in polylines(item.data, tolerance_units):
            group.append((color, points, closed))
    return list(groups.items())


def to_hpgl(document: Document, *, tolerance: float = DEFAULT_TOLERANCE, unit_mm: float = MM_PER_USER_UNIT,
            pens: Mapping[str, int] | None = None) -> str:
    """HPGL for pen plotters and cutters: one pen per layer, or per distinct color (40 units/mm, y up).

    A document with :class:`~svgwriter.Layer` elements plots one pass per layer, in the order the layers
    are first drawn, each with its own pen (1, 2, ... unless *pens* says otherwise) and announced by an
    HP-GL/2 comment ``CO"name";``; shapes outside every layer make the pass named ``"0"`` and hidden
    layers are left out. Without layers each distinct color
    gets the next pen.

    The page is recorded as the scaling points ``IP0,0,width,height``, which change nothing without an
    ``SC`` command, so the file reads back on its page.

    Parameters
    ----------
    document : Document
        The document to convert.
    tolerance : float, optional
        Maximum deviation (mm) when curves become line segments. Defaults to 0.05.
    unit_mm : float, optional
        Millimeters per user unit. Defaults to 25.4 / 96 (96 user units per inch).
    pens : mapping of str to int, optional
        Pen number for each layer, by layer name (``"Outer/Inner"`` for a layer in a layer, ``"0"`` for
        shapes outside every layer); layers not named keep their place in the order. Defaults to None.

    Returns
    -------
    str
        HPGL text.

    See Also
    --------
    to_gcode : Machine toolpaths.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._plotter._cnc import to_hpgl
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 10, 10, stroke="black", fill="none")
    >>> to_hpgl(doc).splitlines()[:3]
    ['IN;', 'IP0,0,106,106;', 'SP1;PU0,106;']

    With layers, one pen each:

    >>> doc = svg.Document(10, 10)
    >>> _ = doc.add(svg.Layer(svg.Rect(0, 0, 5, 5, stroke="black", fill="none"), label="Outline"))
    >>> _ = doc.add(svg.Layer(svg.Rect(2, 2, 5, 5, stroke="black", fill="none"), label="Detail"))
    >>> [line for line in to_hpgl(doc, pens={"Detail": 3}).splitlines() if "SP" in line]
    ['CO"Outline";SP1;', 'CO"Detail";SP3;', 'SP0;']
    """
    scene = flatten(document)
    scale = unit_mm * HPGL_UNITS_PER_MM
    commands = ["IN;", f"IP0,0,{round(scene.width * scale)},{round(scene.height * scale)};"]

    def plot(points: list[Point]) -> tuple[str, str]:
        coords = [(round(x * scale), round((scene.height - y) * scale)) for x, y in points]
        return f"PU{coords[0][0]},{coords[0][1]};", "PD" + ",".join(f"{x},{y}" for x, y in coords[1:]) + ";"

    if scene.layers:
        for index, (name, paths) in enumerate(_passes(scene, tolerance / unit_mm), 1):
            commands.append(f'CO"{name.replace(chr(34), chr(39))}";SP{(pens or {}).get(name, index)};')
            for _, points, _ in paths:
                commands += plot(points)
        commands += ["PU;", "SP0;"]
        return "\n".join(commands) + "\n"
    by_color: dict[str, int] = {}
    for color, points, _ in _paths(scene, tolerance / unit_mm):
        key = color.hex if color is not None else "#000000"
        by_color.setdefault(key, len(by_color) + 1)
        move, draw = plot(points)
        commands += [f"SP{by_color[key]};{move}", draw]
    commands.append("PU;SP0;")
    return "\n".join(commands) + "\n"


def to_gcode(
    document: Document,
    *,
    tolerance: float = DEFAULT_TOLERANCE,
    unit_mm: float = MM_PER_USER_UNIT,
    feed: float = 1000.0,
    travel_z: float = 2.0,
    cut_z: float = -0.5,
    mode: Literal["mill", "laser"] = "mill",
    power: float = 1000.0,
    feeds: Mapping[str, float] | None = None,
    powers: Mapping[str, float] | None = None,
) -> str:
    """G-code toolpaths along every outline (millimeters, absolute, y up).

    A document with :class:`~svgwriter.Layer` elements cuts one pass per layer, in the order the layers
    are first drawn, each opened by a ``(layer <name>)`` comment; shapes outside every layer make the pass
    named ``"0"`` and hidden layers are left out. *feeds* and *powers* set a pass's feed rate and laser power.
    The feed rate is modal: an ``F`` word is written only where the rate changes.

    Parameters
    ----------
    document : Document
        The document to convert.
    tolerance : float, optional
        Maximum deviation (mm) when curves become line segments. Defaults to 0.05.
    unit_mm : float, optional
        Millimeters per user unit (96 user units per inch by default). Defaults to 25.4 / 96.
    feed : float, optional
        Cutting feed rate in mm/min. Defaults to 1000.0.
    travel_z, cut_z : float, optional
        Tool heights for ``mode="mill"``. Default to 2.0 and -0.5.
    mode : {"mill", "laser"}, optional
        Raise and lower Z, or switch the laser with ``M3 S<power>``/``M5``. Defaults to "mill".
    power : float, optional
        Laser power for ``mode="laser"``. Defaults to 1000.0.
    feeds, powers : mapping of str to float, optional
        Feed rate and laser power for each layer, by layer name (``"Outer/Inner"`` for a layer in a layer,
        ``"0"`` for shapes outside every layer); other layers use *feed* and *power*. Default to None.

    Returns
    -------
    str
        G-code text.

    See Also
    --------

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._plotter._cnc import to_gcode
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 10, 10, stroke="black", fill="none")
    >>> to_gcode(doc).splitlines()[:3]
    ['G21 (millimeters)', 'G90 (absolute)', 'G17']

    A slower pass for one layer:

    >>> doc = svg.Document(10, 10)
    >>> _ = doc.add(svg.Layer(svg.Rect(0, 0, 5, 5, stroke="black", fill="none"), label="Engrave"))
    >>> "(layer Engrave)" in to_gcode(doc, feeds={"Engrave": 300}).splitlines()
    True
    """
    scene = flatten(document)
    out = ["G21 (millimeters)", "G90 (absolute)", "G17",
           f"(page {number(scene.width * unit_mm)} x {number(scene.height * unit_mm)} mm)"]
    up = ["M5"] if mode == "laser" else [f"G0 Z{number(travel_z)}"]
    out += up
    modal = ""
    for name, paths in _passes(scene, tolerance / unit_mm):
        rate = f" F{number((feeds or {}).get(name, feed))}"
        if scene.layers:
            out.append(f"(layer {name.replace('(', '[').replace(')', ']')})")
        for _, points, _ in paths:
            x0, y0 = points[0]
            out.append(f"G0 X{number(x0 * unit_mm)} Y{number((scene.height - y0) * unit_mm)}")
            if mode == "laser":
                out.append(f"M3 S{number((powers or {}).get(name, power))}")
            else:
                out.append(f"G1 Z{number(cut_z)}{'' if rate == modal else rate}")
                modal = rate
            for x, y in points[1:]:
                out.append(f"G1 X{number(x * unit_mm)} Y{number((scene.height - y) * unit_mm)}{'' if rate == modal else rate}")
                modal = rate
            out += up
    out += ["M2"]
    return "\n".join(out) + "\n"

