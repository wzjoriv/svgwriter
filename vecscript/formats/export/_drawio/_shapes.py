"""
Outlines of draw.io's built-in shapes (``shape=rhombus``, ``shape=cylinder3``, ...), for reading diagrams.
"""

from __future__ import annotations

from collections.abc import Callable

__all__ = ["shape_outline"]

Parts = list[tuple[str, bool]]
"""Path data in the cell's box at the origin, each with whether it takes the fill (inner lines do not)."""


def _n(value: float) -> str:
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def _poly(points: list[tuple[float, float]]) -> str:
    return "M" + " L".join(f"{_n(x)} {_n(y)}" for x, y in points) + " Z"


def _size(style: dict[str, str], default: float, extent: float, relative: bool = True) -> float:
    """A shape's ``size`` style: a share of *extent* unless the shape uses absolute sizes."""
    value = float(style.get("size") or default)
    absolute = style.get("fixedSize") == "1" or not relative
    return value if absolute else value * extent


def _turn(points: list[tuple[float, float]], w: float, h: float, direction: str) -> list[tuple[float, float]]:
    """Points of an east-pointing outline in a *w* by *h* box turned to *direction*."""
    if direction == "west":
        return [(w - x, y) for x, y in points]
    if direction == "south":
        return [(w * y / h, h * x / w) for x, y in points]
    if direction == "north":
        return [(w * y / h, h - h * x / w) for x, y in points]
    return points


def _triangle(w: float, h: float, s: dict[str, str]) -> Parts:
    return [(_poly(_turn([(0, 0), (w, h / 2), (0, h)], w, h, s.get("direction", "east"))), True)]


def _hexagon(w: float, h: float, s: dict[str, str]) -> Parts:
    d = _size(s, 0.25, w)
    return [(_poly([(d, 0), (w - d, 0), (w, h / 2), (w - d, h), (d, h), (0, h / 2)]), True)]


def _parallelogram(w: float, h: float, s: dict[str, str]) -> Parts:
    d = _size(s, 0.2, w)
    return [(_poly([(d, 0), (w, 0), (w - d, h), (0, h)]), True)]


def _trapezoid(w: float, h: float, s: dict[str, str]) -> Parts:
    d = _size(s, 0.2, w)
    return [(_poly([(0, h), (d, 0), (w - d, 0), (w, h)]), True)]


def _step(w: float, h: float, s: dict[str, str]) -> Parts:
    d = _size(s, 0.2, w)
    return [(_poly([(0, 0), (w - d, 0), (w, h / 2), (w - d, h), (0, h), (d, h / 2)]), True)]


def _process(w: float, h: float, s: dict[str, str]) -> Parts:
    d = _size(s, 0.1, w)
    return [(_poly([(0, 0), (w, 0), (w, h), (0, h)]), True),
            (f"M{_n(d)} 0 V{_n(h)} M{_n(w - d)} 0 V{_n(h)}", False)]


def _cylinder(w: float, h: float, s: dict[str, str]) -> Parts:
    dy = min(_size(s, 15, h, relative=False), h / 2)
    rx, ry = w / 2, dy
    body = (f"M0 {_n(ry)} A{_n(rx)} {_n(ry)} 0 0 1 {_n(w)} {_n(ry)} V{_n(h - ry)} "
            f"A{_n(rx)} {_n(ry)} 0 0 1 0 {_n(h - ry)} Z")
    return [(body, True), (f"M0 {_n(ry)} A{_n(rx)} {_n(ry)} 0 0 0 {_n(w)} {_n(ry)}", False)]


def _document(w: float, h: float, s: dict[str, str]) -> Parts:
    dy = _size(s, 0.3, h) / 2
    return [(f"M0 0 H{_n(w)} V{_n(h - dy)} C{_n(w * 0.75)} {_n(h - 3 * dy)} {_n(w * 0.25)} {_n(h + dy)} "
             f"0 {_n(h - dy)} Z", True)]


def _note(w: float, h: float, s: dict[str, str]) -> Parts:
    d = min(_size(s, 30, w, relative=False), w, h)
    return [(_poly([(0, 0), (w - d, 0), (w, d), (w, h), (0, h)]), True),
            (f"M{_n(w - d)} 0 V{_n(d)} H{_n(w)}", False)]


def _card(w: float, h: float, s: dict[str, str]) -> Parts:
    d = min(_size(s, 30, w, relative=False), w, h)
    return [(_poly([(d, 0), (w, 0), (w, h), (0, h), (0, d)]), True)]


def _callout(w: float, h: float, s: dict[str, str]) -> Parts:
    d = min(_size(s, 30, h, relative=False), h)
    tip = float(s.get("position") or 0.5) * w
    base = float(s.get("base") or 20)
    return [(_poly([(0, 0), (w, 0), (w, h - d), (tip + base / 2, h - d), (tip, h), (tip - base / 2, h - d),
                    (0, h - d)]), True)]


def _cloud(w: float, h: float, s: dict[str, str]) -> Parts:
    points = [(0.25, 0.25), (0.4, 0.1), (0.6, 0.1), (0.75, 0.25), (0.875, 0.5), (0.8, 0.8), (0.55, 0.9),
              (0.3, 0.85), (0.1, 0.7), (0.0625, 0.4)]
    words = [f"M{_n(0.25 * w)} {_n(0.25 * h)}"]
    for (x0, y0), (x1, y1) in zip(points, [*points[1:], points[0]], strict=True):
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        cx, cy = 0.5 + (mx - 0.5) * 1.6, 0.5 + (my - 0.5) * 1.6
        words.append(f"Q{_n(cx * w)} {_n(cy * h)} {_n(x1 * w)} {_n(y1 * h)}")
    return [(" ".join(words) + " Z", True)]


def _actor(w: float, h: float, s: dict[str, str]) -> Parts:
    head = f"M{_n(w * 0.5)} 0 A{_n(w * 0.2)} {_n(h * 0.2)} 0 1 1 {_n(w * 0.5)} {_n(h * 0.4)} " \
           f"A{_n(w * 0.2)} {_n(h * 0.2)} 0 1 1 {_n(w * 0.5)} 0 Z"
    body = f"M0 {_n(h)} C0 {_n(h * 0.55)} {_n(w)} {_n(h * 0.55)} {_n(w)} {_n(h)} Z"
    return [(head, True), (body, True)]


def _cross(w: float, h: float, s: dict[str, str]) -> Parts:
    d = _size(s, 0.2, min(w, h))
    x0, x1, y0, y1 = (w - d) / 2, (w + d) / 2, (h - d) / 2, (h + d) / 2
    return [(_poly([(x0, 0), (x1, 0), (x1, y0), (w, y0), (w, y1), (x1, y1), (x1, h), (x0, h), (x0, y1), (0, y1),
                    (0, y0), (x0, y0)]), True)]


def _double_ellipse(w: float, h: float, s: dict[str, str]) -> Parts:
    inset = min(w, h) * 0.1

    def ring(x: float, y: float, rw: float, rh: float) -> str:
        return (f"M{_n(x)} {_n(y + rh / 2)} A{_n(rw / 2)} {_n(rh / 2)} 0 1 1 {_n(x + rw)} {_n(y + rh / 2)} "
                f"A{_n(rw / 2)} {_n(rh / 2)} 0 1 1 {_n(x)} {_n(y + rh / 2)} Z")
    return [(ring(0, 0, w, h), True), (ring(inset, inset, w - 2 * inset, h - 2 * inset), False)]


def _line(w: float, h: float, s: dict[str, str]) -> Parts:
    return [(f"M0 {_n(h / 2)} H{_n(w)}", False)]


def _manual_input(w: float, h: float, s: dict[str, str]) -> Parts:
    d = min(_size(s, 30, h, relative=False), h)
    return [(_poly([(0, d), (w, 0), (w, h), (0, h)]), True)]


def _off_page(w: float, h: float, s: dict[str, str]) -> Parts:
    d = _size(s, 0.375, h)
    return [(_poly([(0, 0), (w, 0), (w, h - d), (w / 2, h), (0, h - d)]), True)]


_SHAPES: dict[str, Callable[[float, float, dict[str, str]], Parts]] = {
    "rhombus": lambda w, h, s: [(_poly([(w / 2, 0), (w, h / 2), (w / 2, h), (0, h / 2)]), True)],
    "triangle": _triangle, "hexagon": _hexagon, "parallelogram": _parallelogram, "trapezoid": _trapezoid,
    "step": _step, "process": _process, "cylinder": _cylinder, "cylinder3": _cylinder, "datastore": _cylinder,
    "document": _document, "note": _note, "card": _card, "callout": _callout, "cloud": _cloud, "actor": _actor,
    "umlActor": _actor, "cross": _cross, "doubleEllipse": _double_ellipse, "line": _line,
    "manualInput": _manual_input, "offPageConnector": _off_page,
    "mxgraph.flowchart.decision": lambda w, h, s: _SHAPES["rhombus"](w, h, s),
    "mxgraph.flowchart.document": _document, "mxgraph.flowchart.process": _process,
    "mxgraph.flowchart.database": _cylinder, "mxgraph.flowchart.manual_input": _manual_input,
}


def shape_outline(name: str, width: float, height: float, style: dict[str, str]) -> Parts | None:
    """The outline of draw.io's shape *name* in a *width* by *height* box at the origin, or None when unknown.

    Examples
    --------
    >>> shape_outline("rhombus", 10, 4, {})
    [('M5 0 L10 2 L5 4 L0 2 Z', True)]
    >>> shape_outline("mxgraph.aws4.lambda", 10, 4, {}) is None
    True
    """
    outline = _SHAPES.get(name)
    return None if outline is None else outline(width, height, style)
