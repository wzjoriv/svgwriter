"""
The skia-shaped namespace over CanvasKit that ``sk`` is bound to in the browser.
"""

from __future__ import annotations

from typing import Any, Final

from .._names import GEOMETRY_NAMES
from ._effects import DashPathEffect, DiscretePathEffect, Path1DPathEffect
from ._measure import Paint, PathMeasure, StrokeRec
from ._path import AsWinding, Op, Path, PathDirection, PathFillType, PathOp, Simplify
from ._support import CANVASKIT_TITLE, unsupported
from ._values import IPoint, IRect, ISize, Matrix, Point, Point3, Rect, Size

__all__ = ["PROVIDED_NAMES", "CanvasKitNamespace"]

PROVIDED_NAMES: Final = GEOMETRY_NAMES | {"Paint"}
"""The skia names CanvasKit stands in for; ``Paint`` only strokes paths so far."""


class CanvasKitNamespace:
    """The skia-shaped namespace over CanvasKit; a name it lacks raises an ImportError naming the action."""

    __slots__ = ("_action",)
    __name__ = "canvaskit"

    AsWinding = staticmethod(AsWinding)
    DashPathEffect = DashPathEffect
    DiscretePathEffect = DiscretePathEffect
    IPoint = IPoint
    IRect = IRect
    ISize = ISize
    Matrix = Matrix
    Op = staticmethod(Op)
    Paint = Paint
    Path = Path
    Path1DPathEffect = Path1DPathEffect
    PathDirection = PathDirection
    PathFillType = PathFillType
    PathMeasure = PathMeasure
    PathOp = PathOp
    Point = Point
    Point3 = Point3
    Rect = Rect
    Simplify = staticmethod(Simplify)
    Size = Size
    StrokeRec = StrokeRec

    def __init__(self, action: str | None = None) -> None:
        self._action = action

    def for_action(self, action: str) -> CanvasKitNamespace:
        """The namespace whose errors name *action*."""
        return CanvasKitNamespace(action)

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        raise unsupported(f"skia's {name}", self._action)

    def __repr__(self) -> str:
        return f"<{CANVASKIT_TITLE} drawing backend>"
