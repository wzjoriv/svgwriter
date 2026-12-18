"""
CSS transform lists (``rotateY(60deg) translate3d(...)``) read into a :class:`~svgwriter.Matrix3D`.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from ..model.transform.matrix3d import Matrix3D

__all__ = ["parse_css_transform"]

_FUNCTION: Final = re.compile(r"([a-zA-Z0-9]+)\s*\(([^)]*)\)")
_VALUE: Final = re.compile(r"^([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)([a-zA-Z%]*)$")
_ANGLES: Final = {"": 1.0, "deg": 1.0, "rad": 180 / math.pi, "grad": 0.9, "turn": 360.0}
_LENGTHS: Final = {"": 1.0, "px": 1.0}
_NUMBERS: Final = {"": 1.0}


def _values(body: str, units: list[dict[str, float]]) -> list[float]:
    """The comma- or space-separated arguments of *body*, each in the unit table its position names."""
    parts = [p for p in re.split(r"[\s,]+", body.strip()) if p]
    if not parts or len(parts) > len(units):
        raise ValueError(f"wrong argument count: {body!r}")
    values = []
    for part, table in zip(parts, units, strict=False):
        match = _VALUE.match(part)
        if match is None or match.group(2).lower() not in table:
            raise ValueError(f"unsupported value {part!r}")
        values.append(float(match.group(1)) * table[match.group(2).lower()])
    return values


def _function(name: str, body: str) -> Matrix3D:
    """One CSS (or SVG) transform function as a matrix."""
    from ..model.transform.matrix import Matrix
    from ..model.transform.matrix3d import Matrix3D

    a, n, length = _ANGLES, _NUMBERS, _LENGTHS
    makers: dict[str, tuple[list[dict[str, float]], int, Callable[..., Matrix3D]]] = {
        "matrix": ([n] * 6, 6, lambda *v: Matrix3D.from_matrix(Matrix(*v))),
        "matrix3d": ([n] * 16, 16, lambda *v: Matrix3D(tuple(v[(i % 4) * 4 + i // 4] for i in range(16)))),
        "translate": ([length] * 2, 1, lambda x, y=0.0: Matrix3D.translate(x, y)),
        "translatex": ([length], 1, lambda x: Matrix3D.translate(x)),
        "translatey": ([length], 1, lambda y: Matrix3D.translate(0, y)),
        "translatez": ([length], 1, lambda z: Matrix3D.translate(0, 0, z)),
        "translate3d": ([length] * 3, 3, Matrix3D.translate),
        "scale": ([n] * 2, 1, lambda x, y=None: Matrix3D.scale(x, x if y is None else y)),
        "scalex": ([n], 1, lambda x: Matrix3D.scale(x, 1)),
        "scaley": ([n], 1, lambda y: Matrix3D.scale(1, y)),
        "scalez": ([n], 1, lambda z: Matrix3D.scale(1, 1, z)),
        "scale3d": ([n] * 3, 3, Matrix3D.scale),
        "rotate": ([a, length, length], 1, _rotate),
        "rotatex": ([a], 1, Matrix3D.rotate_x),
        "rotatey": ([a], 1, Matrix3D.rotate_y),
        "rotatez": ([a], 1, Matrix3D.rotate_z),
        "rotate3d": ([n, n, n, a], 4, Matrix3D.rotate_3d),
        "skew": ([a] * 2, 1, _skew),
        "skewx": ([a], 1, _skew),
        "skewy": ([a], 1, lambda y: _skew(0.0, y)),
        "perspective": ([length], 1, lambda d: Matrix3D() if d <= 0 else Matrix3D.perspective(d)),
    }
    if name.lower() not in makers:
        raise ValueError(f"unknown transform function {name!r}")
    units, least, make = makers[name.lower()]
    values = _values(body, units)
    if len(values) < least or (name.lower() == "rotate" and len(values) == 2):
        raise ValueError(f"{name}() needs more arguments: {body!r}")
    return make(*values)


def _skew(x: float, y: float = 0.0) -> Matrix3D:
    """CSS ``skew(x, y)``: both angles at once."""
    from ..model.transform.matrix import Matrix
    from ..model.transform.matrix3d import Matrix3D

    return Matrix3D.from_matrix(Matrix(1, math.tan(math.radians(y)), math.tan(math.radians(x)), 1, 0, 0))


def _rotate(degrees: float, cx: float | None = None, cy: float | None = None) -> Matrix3D:
    """``rotate(a)``, or SVG's ``rotate(a cx cy)`` about a point."""
    from ..model.transform.matrix3d import Matrix3D

    turn = Matrix3D.rotate_z(degrees)
    if cx is None or cy is None:
        return turn
    return Matrix3D.translate(cx, cy) @ turn @ Matrix3D.translate(-cx, -cy)


def parse_css_transform(text: str) -> Matrix3D:
    """Read a CSS transform list, 2D or 3D, as one matrix.

    Parameters
    ----------
    text : str
        Transform functions such as ``"perspective(200px) rotateY(30deg)"``; ``none`` is the identity.
        Angles take ``deg`` (the default), ``rad``, ``grad`` or ``turn``; lengths take ``px`` or no unit.

    Returns
    -------
    Matrix3D
        The functions composed left to right, as CSS applies them.

    Raises
    ------
    ValueError
        If the text holds anything else, such as relative lengths or percentages.

    Examples
    --------
    >>> from svgwriter._internal._css_transform import parse_css_transform
    >>> parse_css_transform("translateX(10px) rotateY(60deg)").map(10, 0)
    Point(x=15.0, y=0.0)
    """
    from ..model.transform.matrix3d import Matrix3D

    result = Matrix3D()
    if text.strip().lower() == "none":
        return result
    position = 0
    for match in _FUNCTION.finditer(text):
        if text[position:match.start()].strip(" \t\r\n,"):
            raise ValueError(f"invalid transform: {text!r}")
        position = match.end()
        result = result @ _function(*match.groups())
    if position == 0 or text[position:].strip(" \t\r\n,"):
        raise ValueError(f"invalid transform: {text!r}")
    return result
