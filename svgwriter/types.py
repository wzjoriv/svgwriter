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
from typing import TYPE_CHECKING, Any, BinaryIO, Concatenate, Literal, TypeAlias

from ._internal._typing import AttributeType as _AttributeType
from ._internal._typing import BlendModeName as _BlendModeName
from ._internal._typing import Cap as _Cap
from ._internal._typing import FillRule as _FillRule
from ._internal._typing import Join as _Join
from ._internal._typing import LengthAdjust as _LengthAdjust
from ._internal._typing import P as _P
from ._internal._typing import SpreadMethod as _SpreadMethod
from ._internal._typing import Units as _Units
from .model.attributes.style import Style
from .model.attributes.viewbox import ViewBox
from .model.color.color import Color
from .model.color.paint import Paint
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
    import lcms2
    import numpy as np
    import numpy.typing as npt

    from ._internal._presets import Event
    from .document import Document
    from .model.elements import PathOperand
    from .model.elements.animation import Ease
    from .model.elements.text import Character, CharacterRange
    from .model.theme import Palette, Theme
    from .motion.video import RGBAArray
    from .ops import Corner

__all__ = [
    "AlphaLike",
    "Anchor",
    "AngleLike",
    "ArrayLike",
    "AttributeType",
    "BlendModeName",
    "Cap",
    "Child",
    "ClipboardPlatform",
    "Clock",
    "ColorLike",
    "ColorSpaceName",
    "Copyable",
    "ProfileLike",
    "Coordinates",
    "CornerFilter",
    "EaseLike",
    "EaseName",
    "EffectFunction",
    "EventLike",
    "EventName",
    "FillRule",
    "Fillet",
    "FilterInput",
    "FilterLike",
    "FontKerning",
    "FontStyle",
    "FontSource",
    "FontVariantLigatures",
    "FontVariations",
    "FontWeight",
    "FrameData",
    "Geometry",
    "HiddenFaces",
    "HueMethod",
    "InterpolatorFunction",
    "Join",
    "LayoutLength",
    "SizingMode",
    "LengthAdjust",
    "LigatureKeyword",
    "LengthLike",
    "MarkerOrient",
    "NumbersLike",
    "Operator",
    "OpticalSizing",
    "PaddingLike",
    "PaintLike",
    "PaletteSource",
    "PathDataLike",
    "PathLike",
    "Pivot",
    "Point3DLike",
    "PointLike",
    "PointsLike",
    "RadiusLike",
    "Renderer",
    "RepeatCount",
    "RoleSource",
    "SortKey",
    "SpreadMethod",
    "StampOrient",
    "StopSpec",
    "StyleLike",
    "StylerFunction",
    "TrackLike",
    "TracksLike",
    "TransformLike",
    "Units",
    "Update",
    "ViewBoxLike",
    "Visibility3D",
]

PointLike: TypeAlias = tuple[float, float] | Point
"""A :class:`~svgwriter.Point` or an ``(x, y)`` pair."""
if TYPE_CHECKING:  # built on first use (see __getattr__), so svg.types needs no numpy
    PointsLike: TypeAlias = np.ndarray | Sequence[Sequence[float]]
    """An ``(N, 2)`` array or a sequence of ``(x, y)`` pairs."""
Point3DLike: TypeAlias = "tuple[float, float, float] | Sequence[float] | npt.NDArray[np.floating]"
"""A point or direction in 3D space: an ``(x, y, z)`` triple or a ``(3,)`` array."""
Visibility3D: TypeAlias = Literal["exact", "sort"]
"""How a 3D view orders faces (``View3D(visibility=)``): split by planes, always right, or sorted by distance."""
HiddenFaces: TypeAlias = Literal["drop", "keep"]
"""What a 3D view does with faces wholly covered by others (``View3D(hidden=)``): leave them out or keep them."""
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
Cap: TypeAlias = _Cap
"""A stroke line cap (``stroked(cap=)``)."""
Join: TypeAlias = _Join
"""A stroke line join (``stroked(join=)``)."""
Fillet: TypeAlias = Literal["arc", "quad"]
"""The curve that rounds a corner (``round_corners(fillet=)``): a circular arc or a quadratic curve."""
CornerFilter: TypeAlias = "Callable[[Corner], bool] | Iterable[int] | int | None"
"""Which corners to round: a test of each :class:`~svgwriter.ops.Corner`, corner indices, or None for all."""
StampOrient: TypeAlias = Literal["rotate", "translate", "morph"]
"""How a stamped shape follows the path (``stamp(orient=)``): turned, only moved, or bent along it."""

LengthLike: TypeAlias = Length | float | int | str
"""A :class:`~svgwriter.Length`, a number of user units, or a length string (``"5mm"``)."""
AngleLike: TypeAlias = Angle | float
"""An :class:`~svgwriter.Angle` or a number of degrees."""
Coordinates: TypeAlias = LengthLike | Sequence[LengthLike]
"""One length or a list of them (``x=``, ``dy=`` on text)."""

ColorLike: TypeAlias = Color | str | Sequence[float]
"""A :class:`~svgwriter.Color`, a color string, or a 3/4-sequence of floats in ``0..1``."""
PaintLike: TypeAlias = Paint | str | Element | Sequence[float] | None
"""A ``fill`` or ``stroke``: a color (name, CSS text, 0-1 tuple or array), keyword, reference, paint server or None."""
ColorSpaceName: TypeAlias = Literal[
    "srgb", "srgb-linear", "display-p3", "a98-rgb", "rec2020", "lab", "oklab", "xyz", "xyz-d65", "xyz-d50",
    "hsl", "hwb", "lch", "oklch",
] | str
"""A color space by its CSS ``color-mix()`` name (``-`` or ``_``) or a name registered in ``svg.registry.color_space``,
for ``Color.mix(space=)``, ``color.to()`` and ``to_css()``."""
ProfileLike: TypeAlias = "bytes | str | os.PathLike[str] | lcms2.Profile"
"""An ICC profile: a name from ``svg.colors.profiles``, its bytes, a path to the file, or a loaded ``lcms2.Profile``
(``Color(..., profile=)``)."""
HueMethod: TypeAlias = Literal["shorter", "longer", "increasing", "decreasing"]
"""A CSS hue interpolation method: which way a hue travels round the wheel when mixing in a polar space."""
FillRule: TypeAlias = _FillRule
"""How overlapping subpaths fill (``fill_rule=``, ``clip_rule=``)."""
SpreadMethod: TypeAlias = _SpreadMethod
"""What a gradient does past its ends (``spread_method=``): pad, reflect or repeat."""
Units: TypeAlias = _Units
"""The coordinate system of a paint server, clip, mask or filter (``gradient_units=``, ``clip_path_units=``, ...)."""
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

PathLike: TypeAlias = str | os.PathLike[str]
"""A file system path: a string or a :class:`pathlib.Path` (any ``os.PathLike``)."""
Copyable: TypeAlias = "Document | Element | str | Sequence[Any] | Any"
"""What ``svg.clipboard.copy`` takes: a document, an element, text, a list of those, or anything
:meth:`Document.from_object <svgwriter.Document.from_object>` reads (a matplotlib figure, a pixel array)."""
ClipboardPlatform: TypeAlias = Literal["windows", "macos", "linux"]
"""A system with a clipboard, as clipboard formats name it."""

Anchor: TypeAlias = Literal["start", "middle", "end"]
"""A text anchor: where the text sits against its ``x``."""
FontWeight: TypeAlias = int | Literal["normal", "bold"]
FontStyle: TypeAlias = Literal["normal", "italic", "oblique"]
"""A font style: ``"italic"`` and ``"oblique"`` pick the slanted face."""
"""A font weight: a number from 100 to 900, ``"normal"`` or ``"bold"``."""
FontKerning: TypeAlias = Literal["auto", "normal", "none"]
"""``font-kerning``: ``"auto"`` and ``"normal"`` apply the font's pair kerning, as browsers do; ``"none"`` turns it off."""
LigatureKeyword: TypeAlias = Literal[
    "normal", "none", "common-ligatures", "no-common-ligatures", "discretionary-ligatures",
    "no-discretionary-ligatures", "historical-ligatures", "no-historical-ligatures", "contextual", "no-contextual"]
"""One ``font-variant-ligatures`` keyword."""
FontVariantLigatures: TypeAlias = LigatureKeyword | Sequence[LigatureKeyword]
"""``font-variant-ligatures``: ``"normal"`` draws the font's common and contextual ligatures (``fi``, ``ffl``),
``"none"`` none; a list of keywords picks each kind (``["common-ligatures", "discretionary-ligatures"]``)."""
FontSource: TypeAlias = PathLike | bytes | BinaryIO
"""A font file: a path, its bytes, or an open binary file."""
FontVariations: TypeAlias = Mapping[str, float] | str
"""Variable font axis values: ``{"wght": 650, "GRAD": 50}`` or the CSS text ``'"wght" 650, "GRAD" 50'``."""
OpticalSizing: TypeAlias = Literal["auto", "none"]
"""``font-optical-sizing``: ``"auto"`` sets a font's ``opsz`` axis to the font size, ``"none"`` leaves it."""
LengthAdjust: TypeAlias = _LengthAdjust
"""How text stretches to its ``text_length``: spacing only, or spacing and glyphs."""

ArrayLike: TypeAlias = "npt.ArrayLike"
"""Anything numpy turns into an array: an array, nested sequences of numbers, or a scalar."""
AlphaLike: TypeAlias = "float | npt.ArrayLike"
"""Image alpha: one opacity, or an array broadcastable to the image's ``(H, W)``."""
NumbersLike: TypeAlias = "float | npt.ArrayLike"
"""One number, or numbers to broadcast (numpy rules): shape functions then draw one subpath per item."""

Child: TypeAlias = Element | str
"""A child of an element: another element or a text node."""
SortKey: TypeAlias = Callable[[Element], Any] | str
"""A drawing-order key: a function of each element, or an attribute name (``"y"``, ``"opacity"``)."""

EaseName: TypeAlias = Literal["linear", "ease", "ease-in", "ease-out", "ease-in-out", "step-start", "step-end"]
"""A named ease (``-`` or ``_``): the CSS curves and the one-step jumps."""
if TYPE_CHECKING:  # built on first use (see __getattr__), so svg.types does not load the animation elements
    EaseLike: TypeAlias = (Ease | EaseName | tuple[float, float, float, float] | tuple[Any, ...]
                           | Callable[[float], float] | list[Any])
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
AttributeType: TypeAlias = _AttributeType
"""Where an animated attribute lives (``attribute_type=``): a CSS property, an XML attribute, or ``"auto"``."""
EventName: TypeAlias = Literal[
    "click", "hover", "enter", "leave", "press", "release", "focus", "blur", "mousedown", "mouseup", "mouseover",
    "mousemove", "mouseout", "focusin", "focusout", "activate", "DOMActivate", "DOMFocusIn", "DOMFocusOut", "load",
    "SVGLoad",
]
"""A built-in event name from ``svg.registry.event``."""
EventLike: TypeAlias = "EventName | Event | str"
"""What starts an animation (``el.animate.on(...)``): a built-in event name, a registered one, or an ``Event``."""

LayoutLength: TypeAlias = LengthLike
"""A layout size: the same as :data:`LengthLike` (user units, a CSS length string or a :class:`~svgwriter.Length`),
named for what layouts take it for."""
SizingMode: TypeAlias = Literal["visual", "geometry"]
"""What a layout measures: ``"visual"`` boxes (stroke and filter effects included) or ``"geometry"``."""
PaddingLike: TypeAlias = LayoutLength | Sequence[LayoutLength]
"""One :data:`LayoutLength` for every side, or a CSS-style sequence of 2 or 4."""
RadiusLike: TypeAlias = LayoutLength | Sequence[LayoutLength]
"""One :data:`LayoutLength` for every corner, or four: top left, top right, bottom right, bottom left."""
TrackLike: TypeAlias = LengthLike
"""One grid track: a :data:`LengthLike` size, which also covers ``"auto"`` and fractions such as ``"1fr"``."""
TracksLike: TypeAlias = int | str | Sequence[TrackLike]
"""A track count, a track string, or a sequence of :data:`TrackLike`."""

StylerFunction: TypeAlias = Callable[Concatenate[Element, _P], object]
"""What ``@svg.registry.effect`` decorates: a function that styles an element in place, with its own options."""
EffectFunction: TypeAlias = Callable[Concatenate["Element | CharacterRange | Character", _P], Element]
"""A registered effect: applies a :data:`StylerFunction` to an element, text range or character and returns it."""
InterpolatorFunction: TypeAlias = Callable[[Any, Any, float], Any]
"""An interpolator (``svg.registry.interpolator``): blends two values at a fraction from 0 to 1."""


def __getattr__(name: str) -> Any:
    """Build the aliases that need numpy or the animation elements on first use."""
    if name == "PointsLike":
        import numpy as np

        value: Any = np.ndarray | Sequence[Sequence[float]]
    elif name == "EaseLike":
        from .model.elements.animation import Ease

        value = (Ease | EaseName | tuple[float, float, float, float] | tuple[Any, ...] | Callable[[float], float]
                 | list[Any])
    else:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    globals()[name] = value
    return value


from ._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals(), ("EaseLike", "PointsLike"))
