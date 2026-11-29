"""
Type aliases for every input form the API accepts, for annotating your own code.

Each alias names the union a parameter takes, so a helper that forwards to svgwriter can be typed the same
way: ``def badge(at: svg.types.PointLike, fill: svg.types.ColorLike) -> svg.Group``.

Each alias is documented below with the forms it covers; ``svg.types`` is the one place they live.

Examples
--------
>>> import svgwriter as svg
>>> def dot(at: svg.types.PointLike, fill: svg.types.ColorLike = "black") -> svg.Circle:
...     x, y = at
...     return svg.Circle(x, y, 2, fill=fill)
>>> dot((3, 4)).get("cx")
3
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import TYPE_CHECKING, Any, BinaryIO, Literal, TypeAlias

import numpy as np

from ._internal._typing import BlendModeName as _BlendModeName
from .model.attributes.style import Style
from .model.attributes.viewbox import ViewBox
from .model.color.color import Color
from .model.elements.animation import Ease
from .model.elements.core import Element
from .model.elements.filters import BlendMode, CompositeOperator, Filter, FilterPrimitive, StandardInput
from .model.pathdata.commands import PathCommand
from .model.pathdata.data import PathData
from .model.transform.matrix import Matrix, Point
from .model.transform.ops import TransformOp
from .model.transform.transform import Transform
from .model.units.angles import Angle
from .model.units.lengths import Length

if TYPE_CHECKING:
    import numpy.typing as npt

    from ._internal._presets import Event
    from .document import Document
    from .model.elements import PathOperand
    from .model.theme import Palette, Theme
    from .motion.video import RGBAArray
    from .ops import Corner

__all__ = [
    "AlphaLike",
    "Anchor",
    "AngleLike",
    "ArrayLike",
    "BlendModeName",
    "Cap",
    "Child",
    "Clock",
    "ColorLike",
    "Coordinates",
    "CornerFilter",
    "EaseLike",
    "EaseName",
    "EventLike",
    "EventName",
    "Fillet",
    "FilterInput",
    "FilterLike",
    "FontSource",
    "FontWeight",
    "FrameData",
    "Geometry",
    "Join",
    "LayoutLength",
    "LayoutMeasure",
    "LengthLike",
    "MarkerOrient",
    "Operator",
    "PaddingLike",
    "PaletteSource",
    "PathDataLike",
    "Pivot",
    "PointLike",
    "PointsLike",
    "Renderer",
    "RepeatCount",
    "RoleSource",
    "SortKey",
    "StampOrient",
    "StopSpec",
    "StyleLike",
    "TrackLike",
    "TracksLike",
    "TransformLike",
    "Update",
    "ViewBoxLike",
]

# geometry
PointLike: TypeAlias = tuple[float, float] | Point
"""A :class:`~svgwriter.Point` or an ``(x, y)`` pair."""
PointsLike: TypeAlias = np.ndarray | Sequence[Sequence[float]]
"""An ``(N, 2)`` array or a sequence of ``(x, y)`` pairs."""
Pivot: TypeAlias = PointLike | str
"""A point or an anchor name (``"center"``, ``"top-left"``)."""
PathDataLike: TypeAlias = PathData | str | Iterable[PathCommand]
"""A :class:`~svgwriter.PathData`, a ``d`` string, or path commands."""
TransformLike: TypeAlias = Transform | TransformOp | Matrix | str
"""A :class:`~svgwriter.Transform`, one transform op, a :class:`~svgwriter.Matrix`, or a transform string."""
ViewBoxLike: TypeAlias = ViewBox | tuple[float, float, float, float] | str
"""A :class:`~svgwriter.ViewBox`, a ``(x, y, width, height)`` tuple, or a ``viewBox`` string."""
Geometry: TypeAlias = "PathOperand | PathData | str"
"""Anything with an outline, as ``svg.ops`` takes it: a shape, text, path data or ``d`` text."""
Cap: TypeAlias = Literal["butt", "round", "square"]
"""A stroke line cap (``stroked(cap=)``)."""
Join: TypeAlias = Literal["miter", "round", "bevel"]
"""A stroke line join (``stroked(join=)``)."""
Fillet: TypeAlias = Literal["arc", "quad"]
"""The curve that rounds a corner (``round_corners(fillet=)``): a circular arc or a quadratic curve."""
CornerFilter: TypeAlias = "Callable[[Corner], bool] | Iterable[int] | None"
"""Which corners to round: a test of each :class:`~svgwriter.ops.Corner`, corner indices, or None for all."""
StampOrient: TypeAlias = Literal["rotate", "translate", "morph"]
"""How a stamped shape follows the path (``stamp(orient=)``): turned, only moved, or bent along it."""

# units
LengthLike: TypeAlias = Length | float | int | str
"""A :class:`~svgwriter.Length`, a number of user units, or a length string (``"5mm"``)."""
AngleLike: TypeAlias = Angle | float
"""An :class:`~svgwriter.Angle` or a number of degrees."""
Coordinates: TypeAlias = LengthLike | Sequence[LengthLike]
"""One length or a list of them (``x=``, ``dy=`` on text)."""

# paint and style
ColorLike: TypeAlias = Color | str | Sequence[float]
"""A :class:`~svgwriter.Color`, a color string, or a 3/4-sequence of floats in ``0..1``."""
StopSpec: TypeAlias = tuple[float, Color | str] | tuple[float, Color | str, float]
"""A gradient stop: ``(offset, color)`` or ``(offset, color, opacity)``."""
StyleLike: TypeAlias = Style | Mapping[str, object] | str
"""A :class:`~svgwriter.Style`, a mapping of properties, or a CSS declaration string."""
MarkerOrient: TypeAlias = float | Literal["auto"]
"""A marker orientation: degrees or ``"auto"``."""
FilterLike: TypeAlias = Filter | FilterPrimitive
"""A filter operand: a whole :class:`~svgwriter.Filter` or one primitive (``svg.FeGaussianBlur(3)``)."""
BlendModeName: TypeAlias = _BlendModeName
"""A CSS blend mode name (``"multiply"``, ``"screen"``, ...), for ``mix_blend_mode=`` and filter blends."""
Operator: TypeAlias = CompositeOperator | BlendMode | str
"""A compositing operator: a Porter-Duff operator or blend mode, as an enum member or its name."""
FilterInput: TypeAlias = StandardInput | str | FilterPrimitive
"""A filter primitive input: a standard input (``"SourceAlpha"``), a result name, or an earlier primitive."""
PaletteSource: TypeAlias = "ColorLike | Callable[[Palette], ColorLike]"
"""A palette entry: a color, or a function of the palette that returns one."""
RoleSource: TypeAlias = "StyleLike | Callable[[Theme], StyleLike]"
"""A theme role: a style, or a function of the theme that returns one."""

# text
Anchor: TypeAlias = Literal["start", "middle", "end"]
"""A text anchor: where the text sits against its ``x``."""
FontWeight: TypeAlias = int | Literal["normal", "bold"]
"""A font weight: a number from 100 to 900, ``"normal"`` or ``"bold"``."""
FontSource: TypeAlias = str | os.PathLike[str] | bytes | BinaryIO
"""A font file: a path, its bytes, or an open binary file."""

# arrays and pixels
ArrayLike: TypeAlias = "npt.ArrayLike"
"""Anything numpy turns into an array: an array, nested sequences of numbers, or a scalar."""
AlphaLike: TypeAlias = "float | npt.ArrayLike"
"""Image alpha: one opacity, or an array broadcastable to the image's ``(H, W)``."""

# structure
Child: TypeAlias = Element | str
"""A child of an element: another element or a text node."""
SortKey: TypeAlias = Callable[[Element], Any] | str
"""A drawing-order key: a function of each element, or an attribute name (``"y"``, ``"opacity"``)."""

# animation
EaseName: TypeAlias = Literal["linear", "ease", "ease-in", "ease-out", "ease-in-out", "step-start", "step-end"]
"""A named ease (``-`` or ``_``): the CSS curves and the one-step jumps."""
EaseLike: TypeAlias = Ease | EaseName | tuple[float, float, float, float] | tuple[Any, ...] | Callable[[float], float]
"""Anything ``ease=`` takes: an ``Ease``, a curve name, a bézier 4-tuple, ``("steps", n)`` or a function."""
Clock: TypeAlias = str | float
"""An animation time: seconds as a number or an SVG clock string."""
RepeatCount: TypeAlias = float | Literal["indefinite"]
"""A number of repeats or ``"indefinite"``."""
FrameData: TypeAlias = "bytes | bytearray | memoryview | RGBAArray"
"""One rendered frame: PNG bytes or an ``(H, W, 4)`` RGBA array."""
Renderer: TypeAlias = "Callable[[Document, float], FrameData]"
"""A frame renderer: draws a document at a time in seconds."""
Update: TypeAlias = "Callable[[Document, float], object]"
"""A per-frame callback: changes the document before the frame at a time in seconds is drawn."""
EventName: TypeAlias = Literal[
    "click", "hover", "leave", "press", "release", "focus", "blur", "mousedown", "mouseup", "mouseover",
    "mousemove", "mouseout", "focusin", "focusout", "activate", "DOMActivate", "DOMFocusIn", "DOMFocusOut", "load",
    "SVGLoad",
]
"""A built-in event name from ``svg.registry.event``."""
EventLike: TypeAlias = "EventName | Event | str"
"""What starts an animation (``el.animate.on(...)``): a built-in event name, a registered one, or an ``Event``."""

# layout
LayoutLength: TypeAlias = float | str | Length
"""A layout size: user units, a CSS length string, or a :class:`~svgwriter.Length`."""
LayoutMeasure: TypeAlias = Literal["visual", "geometry"]
"""What a layout measures: ``"visual"`` boxes (stroke and filter effects included) or ``"geometry"``."""
PaddingLike: TypeAlias = LayoutLength | Sequence[LayoutLength]
"""One :data:`LayoutLength` for every side, or a CSS-style sequence of 2 or 4."""
TrackLike: TypeAlias = float | str | Length
"""One grid track: a size, ``"auto"``, a fraction such as ``"1fr"``, or a :class:`~svgwriter.Length`."""
TracksLike: TypeAlias = int | str | Sequence[TrackLike]
"""A track count, a track string, or a sequence of :data:`TrackLike`."""


from ._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
