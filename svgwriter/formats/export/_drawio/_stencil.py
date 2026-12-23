"""
draw.io stencils: an outline as an inline ``shape=stencil(...)`` that keeps its curves, and stencils read back as paths.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING
from xml.etree import ElementTree

from ._codec import compress, decompress

if TYPE_CHECKING:
    from ...._internal._flat._flatten import Point
    from ....model.pathdata import PathData

__all__ = ["StencilPart", "stencil_parts", "stencil_style"]

_OPS = {"M": ("move", ("x", "y")), "L": ("line", ("x", "y")), "C": ("curve", ("x1", "y1", "x2", "y2", "x3", "y3"))}


def _value(number: float) -> str:
    text = f"{number:.3f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def stencil_style(data: PathData, origin: Point, size: tuple[float, float]) -> str:
    """The ``stencil(...)`` shape name drawing *data* inside the box at *origin* of *size*, scaling with it.

    The stencil fills and strokes with the cell's own colors and stroke width, so the shape stays
    recolorable in draw.io.

    Examples
    --------
    >>> import svgwriter as svg
    >>> name = stencil_style(svg.PathData("M10 10 L20 10 L20 30 Z"), (10, 10), (10, 20))
    >>> name.startswith("stencil(") and stencil_parts(name, 10, 20)[0].d
    'M0 0 L10 0 L10 20 Z'
    """
    from ...._internal._flat._flatten import to_cubic

    shape = ElementTree.Element("shape", {"aspect": "variable", "w": _value(size[0]), "h": _value(size[1]),
                                          "strokewidth": "inherit"})
    ElementTree.SubElement(shape, "connections")
    path = ElementTree.SubElement(ElementTree.SubElement(shape, "background"), "path")
    x0, y0 = origin
    for letter, values in to_cubic(data):
        if letter == "Z":
            ElementTree.SubElement(path, "close")
            continue
        tag, names = _OPS[letter]
        ElementTree.SubElement(path, tag, {name: _value(value - (x0 if index % 2 == 0 else y0))
                                           for index, (name, value) in enumerate(zip(names, values, strict=True))})
    ElementTree.SubElement(ElementTree.SubElement(shape, "foreground"), "fillstroke")
    return f"stencil({compress(ElementTree.tostring(shape, encoding='unicode'))})"


@dataclass(frozen=True)
class StencilPart:
    """One drawn path of a stencil, in the cell's box: its outline and whether it is filled and stroked."""

    d: str
    fill: bool
    stroke: bool


def _number(node: ElementTree.Element, name: str) -> float:
    return float(node.get(name) or 0)


class _Pen:
    """Writes path data in the cell's box from stencil coordinates."""

    def __init__(self, scale_x: float, scale_y: float, dx: float, dy: float) -> None:
        self.sx, self.sy, self.dx, self.dy = scale_x, scale_y, dx, dy
        self.words: list[str] = []

    def point(self, node: ElementTree.Element, x: str = "x", y: str = "y") -> str:
        return f"{_value(self.dx + _number(node, x) * self.sx)} {_value(self.dy + _number(node, y) * self.sy)}"

    def add(self, node: ElementTree.Element) -> None:
        tag = node.tag
        if tag == "move":
            self.words.append("M" + self.point(node))
        elif tag == "line":
            self.words.append("L" + self.point(node))
        elif tag == "quad":
            self.words.append(f"Q{self.point(node, 'x1', 'y1')} {self.point(node, 'x2', 'y2')}")
        elif tag == "curve":
            self.words.append(f"C{self.point(node, 'x1', 'y1')} {self.point(node, 'x2', 'y2')} "
                              f"{self.point(node, 'x3', 'y3')}")
        elif tag == "arc":
            self.words.append(f"A{_value(_number(node, 'rx') * self.sx)} {_value(_number(node, 'ry') * self.sy)} "
                              f"{_value(_number(node, 'x-axis-rotation'))} {int(_number(node, 'large-arc-flag'))} "
                              f"{int(_number(node, 'sweep-flag'))} {self.point(node)}")
        elif tag == "close":
            self.words.append("Z")

    def shape(self, node: ElementTree.Element) -> None:
        """A ``rect``, ``roundrect`` or ``ellipse`` stencil primitive as path data."""
        x, y = self.dx + _number(node, "x") * self.sx, self.dy + _number(node, "y") * self.sy
        w, h = _number(node, "w") * self.sx, _number(node, "h") * self.sy
        if node.tag == "ellipse":
            rx, ry = w / 2, h / 2
            self.words.append(f"M{_value(x)} {_value(y + ry)} A{_value(rx)} {_value(ry)} 0 1 1 {_value(x + w)} "
                              f"{_value(y + ry)} A{_value(rx)} {_value(ry)} 0 1 1 {_value(x)} {_value(y + ry)} Z")
            return
        r = min(w, h) * float(node.get("arcsize") or 15) / 100 if node.tag == "roundrect" else 0.0
        if r <= 0:
            self.words.append(f"M{_value(x)} {_value(y)} H{_value(x + w)} V{_value(y + h)} H{_value(x)} Z")
            return
        self.words.append(
            f"M{_value(x + r)} {_value(y)} H{_value(x + w - r)} A{_value(r)} {_value(r)} 0 0 1 {_value(x + w)} "
            f"{_value(y + r)} V{_value(y + h - r)} A{_value(r)} {_value(r)} 0 0 1 {_value(x + w - r)} {_value(y + h)} "
            f"H{_value(x + r)} A{_value(r)} {_value(r)} 0 0 1 {_value(x)} {_value(y + h - r)} V{_value(y + r)} "
            f"A{_value(r)} {_value(r)} 0 0 1 {_value(x + r)} {_value(y)} Z")


def stencil_parts(name: str, width: float, height: float) -> list[StencilPart]:
    """The paths an inline ``stencil(...)`` draws in a cell box of *width* by *height* at the origin.

    Parameters
    ----------
    name : str
        The ``shape`` style value, ``stencil(`` compressed XML ``)``.
    width, height : float
        The cell's size.

    Returns
    -------
    list of StencilPart
        Each painted path in order; text and images inside the stencil are left out.

    Raises
    ------
    ValueError
        If the stencil cannot be decoded.
    """
    try:
        shape = ElementTree.fromstring(decompress(name[len("stencil("):-1]))
    except Exception as error:  # noqa: BLE001 - any decoding failure is one bad stencil
        raise ValueError(f"unreadable draw.io stencil ({error})") from error
    w, h = float(shape.get("w") or width or 1), float(shape.get("h") or height or 1)
    sx, sy, dx, dy = width / w if w else 1.0, height / h if h else 1.0, 0.0, 0.0
    if shape.get("aspect") == "fixed":
        scale = min(sx, sy)
        dx, dy, sx, sy = (width - w * scale) / 2, (height - h * scale) / 2, scale, scale
    parts: list[StencilPart] = []
    for section in (shape.find("background"), shape.find("foreground")):
        pen = _Pen(sx, sy, dx, dy)
        for node in section if section is not None else ():
            if node.tag == "path":
                for step in node:
                    pen.add(step)
            elif node.tag in ("rect", "roundrect", "ellipse"):
                pen.shape(node)
            elif node.tag in ("fill", "stroke", "fillstroke") and pen.words:
                parts.append(StencilPart(" ".join(pen.words), node.tag != "stroke", node.tag != "fill"))
                pen.words = []
        if pen.words and section is not None and section.tag == "background":
            pending = " ".join(pen.words)
            foreground = shape.find("foreground")
            first = next(iter(foreground), None) if foreground is not None else None
            kind = first.tag if first is not None and first.tag in ("fill", "stroke", "fillstroke") else "fillstroke"
            parts.append(StencilPart(pending, kind != "stroke", kind != "fill"))
            if first is not None and first.tag == kind and foreground is not None:
                foreground.remove(first)
    return parts
