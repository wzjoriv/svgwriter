"""
Type aliases for every input form the API accepts, for annotating your own code.

Each alias names the union a parameter takes, so a helper that forwards to vecscript can be typed the same
way: ``def badge(at: vs.types.PointLike, fill: vs.types.ColorLike) -> vs.Group``.

Each alias is documented below with the forms it covers; ``vs.types`` is the one place they live.

Examples
--------
>>> import vecscript as vs
>>> def dot(at: vs.types.PointLike, fill: vs.types.ColorLike = "black") -> vs.Circle:
...     x, y = at
...     return vs.Circle(x, y, 2, fill=fill)
>>> dot((3, 4)).get("cx")
3
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import TYPE_CHECKING, Any, BinaryIO, Concatenate, Literal, Protocol, TypeAlias

from ._internal._presets import Event
from ._internal._typing import AttributeType as _AttributeType
from ._internal._typing import BlendModeName as _BlendModeName
from ._internal._typing import Cap as _Cap
from ._internal._typing import CoordinateUnits as _CoordinateUnits
from ._internal._typing import FillRule as _FillRule
from ._internal._typing import Join as _Join
from ._internal._typing import LengthAdjust as _LengthAdjust
from ._internal._typing import P as _P
from ._internal._typing import SpreadMethod as _SpreadMethod
from .model.attributes.style import Style as _Style
from .model.attributes.viewbox import ViewBox as _ViewBox
from .model.color import ColorSpaceDefinition
from .model.color.color import Color as _Color
from .model.color.paint import Paint as _Paint
from .model.elements import StyleKeywords
from .model.elements import Transformable as _Transformable
from .model.elements.core import Element as _Element
from .model.elements.filters import BlendMode as _BlendMode
from .model.elements.filters import CompositeOperator as _CompositeOperator
from .model.elements.filters import Filter as _Filter
from .model.elements.filters import FilterPrimitive as _FilterPrimitive
from .model.elements.filters import StandardInput as _StandardInput
from .model.elements.paint import Marker as _Marker
from .model.pathdata.commands import PathCommand as _PathCommand
from .model.pathdata.data import PathData as _PathData
from .model.theme.roles import Role as Role
from .model.transform.matrix import Matrix as _Matrix
from .model.transform.matrix import Point as _Point
from .model.transform.ops import TransformOp as _TransformOp
from .model.transform.transform import Transform as _Transform
from .model.units.angles import Angle as _Angle
from .model.units.lengths import Length as _Length

if TYPE_CHECKING:
    import lcms2
    import numpy as np
    import numpy.typing as npt
    import pyproj

    from ._internal._enums import Strictness as Strictness
    from .document import Document
    from .model.attributes import IRI as IRI
    from .model.attributes import Align as Align
    from .model.attributes import FuncIRI as FuncIRI
    from .model.attributes import MeetOrSlice as MeetOrSlice
    from .model.attributes import StyleSheet as StyleSheet
    from .model.color import PaintKeyword as PaintKeyword
    from .model.elements import EventStart as EventStart
    from .model.elements import Motion as Motion
    from .model.elements import PathOperand
    from .model.elements import TextDecoration as TextDecoration
    from .model.elements import XmlSpace as XmlSpace
    from .model.elements.animation import Accumulate as Accumulate
    from .model.elements.animation import Additive as Additive
    from .model.elements.animation import AnimationFill as AnimationFill
    from .model.elements.animation import CalcMode as CalcMode
    from .model.elements.animation import Ease
    from .model.elements.animation import Restart as Restart
    from .model.elements.animation import TransformType as TransformType
    from .model.elements.core import Element
    from .model.elements.filters import BlendMode as BlendMode
    from .model.elements.filters import Channel as Channel
    from .model.elements.filters import ColorMatrixType as ColorMatrixType
    from .model.elements.filters import CompositeOperator as CompositeOperator
    from .model.elements.filters import EdgeMode as EdgeMode
    from .model.elements.filters import MorphologyOperator as MorphologyOperator
    from .model.elements.filters import StandardInput as StandardInput
    from .model.elements.filters import TransferType as TransferType
    from .model.elements.filters import TurbulenceType as TurbulenceType
    from .model.elements.text import Character, CharacterRange
    from .model.pathdata.data import PathData
    from .model.theme import Palette, Theme
    from .model.units import Quantity as Quantity
    from .motion.video import RGBAArray, VideoBackend
    from .ops import Corner
    from .ops.typeface import Typeface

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
    "ColorSpaceDefinition",
    "ColorSpaceName",
    "Copyable",
    "CRSLike",
    "DataFrameLike",
    "TableRows",
    "TimelineEvents",
    "ProfileLike",
    "Coordinates",
    "CornerFilter",
    "Cutter",
    "Drawable",
    "EaseLike",
    "EaseName",
    "EffectFunction",
    "Event",
    "EventLike",
    "EventName",
    "FillRule",
    "Fillet",
    "FilterInput",
    "FilterLike",
    "FontFamilyLike",
    "FontKerning",
    "FontStyle",
    "FontSource",
    "FontVariantLigatures",
    "FontVariations",
    "FontWeight",
    "FrameData",
    "Geometry",
    "EdgeLines",
    "GroundShadow",
    "HiddenEdges",
    "HiddenFaces",
    "HueMethod",
    "InterpolatorFunction",
    "Join",
    "LayerOperation",
    "LayoutLength",
    "SizingMode",
    "LengthAdjust",
    "LigatureKeyword",
    "LengthLike",
    "LegendEntries",
    "MarkerLike",
    "MarkerOrient",
    "MeshShading",
    "NumbersLike",
    "Operator",
    "OpticalSizing",
    "PaddingLike",
    "PaintLike",
    "PaintOrder",
    "PaletteSource",
    "PathDataLike",
    "PathLike",
    "Pivot",
    "Pivot3D",
    "Point3DLike",
    "Points3DLike",
    "PointLike",
    "PointsLike",
    "RadiusLike",
    "Renderer",
    "RendererName",
    "FormatName",
    "RepeatCount",
    "Role",
    "RoleLike",
    "RoleSource",
    "SortKey",
    "SpreadMethod",
    "StampOrient",
    "StopSpec",
    "StyleKeywords",
    "StyleLike",
    "StylerFunction",
    "TrackLike",
    "TracksLike",
    "TransformLike",
    "TurnDirection",
    "CoordinateUnits",
    "Update",
    "VideoBackendLike",
    "VideoBackendName",
    "ViewBoxLike",
    "View3DExport",
    "Visibility3D",
    "TextAnchor",
    "DominantBaseline",
    "AlignmentBaseline",
    "Display",
    "Visibility",
    "Overflow",
    "PointerEvents",
    "Direction",
    "UnicodeBidi",
    "WritingMode",
    "FontVariant",
    "FontStretch",
    "ColorInterpolation",
    "RenderingHint",
    "ImageRendering",
    "ShapeRendering",
    "TextRendering",
    "Cursor",
]

PointLike: TypeAlias = tuple[float, float] | _Point
"""A :class:`~vecscript.Point` or an ``(x, y)`` pair."""
if TYPE_CHECKING:  # built on first use (see __getattr__), so vs.types needs no numpy
    PointsLike: TypeAlias = np.ndarray | Sequence[Sequence[float]]
    """An ``(N, 2)`` array or a sequence of ``(x, y)`` pairs."""
Point3DLike: TypeAlias = "tuple[LengthLike, LengthLike, LengthLike] | Sequence[float] | npt.NDArray[np.floating]"
"""A point or direction in 3D space: an ``(x, y, z)`` triple (coordinates may be lengths such as ``"2cm"``) or a
``(3,)`` array."""
Points3DLike: TypeAlias = "npt.NDArray[np.floating] | Sequence[Point3DLike]"
"""An ``(N, 3)`` array or a sequence of 3D points."""
Pivot3D: TypeAlias = "Point3DLike | str"
"""A 3D point or a point name of a node's box (``"bottom_center"``, ``"top_left_front"``)."""
Visibility3D: TypeAlias = Literal["exact", "sort"]
"""How a 3D view orders faces (``View3D(visibility=)``): split by planes, always right, or sorted by distance."""
HiddenFaces: TypeAlias = Literal["drop", "keep"]
"""What a 3D view does with faces wholly covered by others (``View3D(hidden=)``): leave them out or keep them."""
View3DExport: TypeAlias = Literal["picture", "model"]
"""How Office and HTML exports write a 3D view (``view3d=``): as its drawing, or as a model the reader can turn."""
EdgeLines: TypeAlias = Literal["silhouette", "crease", "all"]
"""Which edges a 3D view draws as lines (``View3D(edges=)``): outlines, outlines and folds, or every edge."""
HiddenEdges: TypeAlias = Literal["dashed"]
"""How a 3D view draws the hidden parts of its edge lines (``View3D(hidden_edges=)``)."""
GroundShadow: TypeAlias = Literal["planar", "contact"]
"""The shadows a 3D ground catches (``Ground(shadow=)``): each mesh's outline along the light, or a soft spot under each object."""
MeshShading: TypeAlias = Literal["flat", "smooth"]
"""How a 3D mesh's faces shade (``Mesh(shading=)``): each face one tone, or smoothly across faces by vertex normals."""
LayerOperation: TypeAlias = Literal["cut", "draw"]
"""What a cutting machine does with a layer's lines (``vs.Layer(operation=)``): cut along them or draw them."""
Cutter: TypeAlias = Literal["print-then-cut", "cut-only"]
"""The cutting-machine file an SVG is written as (``doc.save("x.svg", cutter=)``): printed art with its cut
lines, or the cut lines alone."""
Pivot: TypeAlias = PointLike | str
"""A point or an anchor name (``"center"``, ``"top_left"``)."""
PathDataLike: TypeAlias = "_PathData | str | Iterable[_PathCommand] | PathOperand"
"""A :class:`~vecscript.PathData`, a ``d`` string, path commands, or a shape (its outline)."""
TransformLike: TypeAlias = _Transform | _TransformOp | _Matrix | str
"""A :class:`~vecscript.Transform`, one transform op, a :class:`~vecscript.Matrix`, or a transform string."""
ViewBoxLike: TypeAlias = _ViewBox | tuple[float, float, float, float] | str
"""A :class:`~vecscript.ViewBox`, a ``(x, y, width, height)`` tuple, or a ``viewBox`` string."""
Geometry: TypeAlias = "PathOperand | PathData | str"
"""Anything with an outline, as ``vs.ops`` takes it: a shape, text, path data or ``d`` text."""
Cap: TypeAlias = _Cap
"""A stroke line cap (``stroked(cap=)``)."""
Join: TypeAlias = _Join
"""A stroke line join (``stroked(join=)``)."""
Fillet: TypeAlias = Literal["arc", "quad"]
"""The curve that rounds a corner (``round_corners(fillet=)``): a circular arc or a quadratic curve."""
CornerFilter: TypeAlias = "Callable[[Corner], bool] | Iterable[int] | int | None"
"""Which corners to round: a test of each :class:`~vecscript.ops.Corner`, corner indices, or None for all."""
StampOrient: TypeAlias = Literal["rotate", "translate", "morph"]
"""How a stamped shape follows the path (``stamp(orient=)``): turned, only moved, or bent along it."""

LengthLike: TypeAlias = _Length | float | int | str
"""A :class:`~vecscript.Length`, a number of user units, or a length string (``"5mm"``)."""
AngleLike: TypeAlias = _Angle | float | str
"""An :class:`~vecscript.Angle`, a number of degrees, or an angle string (``"90deg"``, ``"0.25turn"``)."""
Coordinates: TypeAlias = LengthLike | Sequence[LengthLike]
"""One length or a list of them (``x=``, ``dy=`` on text)."""

ColorLike: TypeAlias = _Color | str | Sequence[float]
"""A :class:`~vecscript.Color`, a color string, or a 3/4-sequence of floats in ``0..1``."""
PaintLike: TypeAlias = _Paint | str | _Element | Sequence[float] | None
"""A ``fill`` or ``stroke``: a color (name, CSS text, 0-1 tuple or array), keyword, reference, paint server or None."""
ColorSpaceName: TypeAlias = Literal[
    "srgb", "srgb-linear", "display-p3", "a98-rgb", "rec2020", "lab", "oklab", "xyz", "xyz-d65", "xyz-d50",
    "hsl", "hwb", "lch", "oklch",
] | str
"""A color space by its CSS ``color-mix()`` name (``-`` or ``_``) or a name registered in ``vs.registry.color_space``,
for ``Color.mix(space=)``, ``color.to()`` and ``to_css()``."""
ProfileLike: TypeAlias = "bytes | str | os.PathLike[str] | lcms2.Profile"
"""An ICC profile: a name from ``vs.colors.profiles``, its bytes, a path to the file, or a loaded ``lcms2.Profile``
(``Color(..., profile=)``)."""
HueMethod: TypeAlias = Literal["shorter", "longer", "increasing", "decreasing"]
"""A CSS hue interpolation method: which way a hue travels round the wheel when mixing in a polar space."""
TurnDirection: TypeAlias = Literal["shorter", "clockwise", "counterclockwise"]
"""Which way round ``Angle.difference`` and ``Angle.interpolate`` turn: the shorter arc or a fixed direction on screen."""
FillRule: TypeAlias = _FillRule
"""How overlapping subpaths fill (``fill_rule=``, ``clip_rule=``)."""
SpreadMethod: TypeAlias = _SpreadMethod
"""What a gradient does past its ends (``spread_method=``): pad, reflect or repeat."""
CoordinateUnits: TypeAlias = _CoordinateUnits
"""The coordinate system of a paint server, clip, mask or filter (``gradient_units=``, ``clip_path_units=``, ...)."""
StopSpec: TypeAlias = tuple[float, _Color | str] | tuple[float, _Color | str, float]
"""A gradient stop: ``(offset, color)`` or ``(offset, color, opacity)``."""
StyleLike: TypeAlias = _Style | Mapping[str, object] | str
"""A :class:`~vecscript.Style`, a mapping of properties, or a CSS declaration string."""
MarkerLike: TypeAlias = str | _Marker | _Element
"""A ``marker_start``/``marker_mid``/``marker_end``: a preset name (``"arrow"``), a :class:`~vecscript.Marker`, or
any drawn element (an icon, a shape, a group), which becomes a marker that turns with the line."""
MarkerOrient: TypeAlias = float | Literal["auto"]
"""A marker orientation: degrees or ``"auto"``."""
FilterLike: TypeAlias = _Filter | _FilterPrimitive
"""A filter operand: a whole :class:`~vecscript.Filter` or one primitive (``vs.elements.FeGaussianBlur(3)``)."""
BlendModeName: TypeAlias = _BlendModeName
"""A CSS blend mode name (``"multiply"``, ``"screen"``, ...), for ``mix_blend_mode=`` and filter blends."""
Operator: TypeAlias = _CompositeOperator | _BlendMode | str
"""A compositing operator: a Porter-Duff operator or blend mode, as an enum member or its name."""
FilterInput: TypeAlias = _StandardInput | str | _FilterPrimitive
"""A filter primitive input: a standard input (``"SourceAlpha"``), a result name, or an earlier primitive."""
PaletteSource: TypeAlias = "ColorLike | Callable[[Palette], ColorLike]"
"""A palette entry: a color, or a function of the palette that returns one."""
RoleSource: TypeAlias = "StyleLike | Callable[[Theme], StyleLike]"
"""A theme role: a style, or a function of the theme that returns one."""
RoleLike: TypeAlias = "str | Role"
"""A theme role to mark or read: its name (``"arrow.head"``) or a role read from a theme (``theme.roles.arrow.head``)."""

PathLike: TypeAlias = str | os.PathLike[str]
"""A file system path: a string or a :class:`pathlib.Path` (any ``os.PathLike``)."""
Copyable: TypeAlias = "Document | Element | str | Sequence[Any] | Any"
"""What ``vs.clipboard.copy`` takes: a document, an element, text, a list of those, or anything
:meth:`Document.from_object <vecscript.Document.from_object>` reads (a matplotlib figure, a pixel array)."""
ClipboardPlatform: TypeAlias = Literal["windows", "macos", "linux", "browser"]
"""A system with a clipboard, as clipboard formats name it."""


class DataFrameLike(Protocol):
    """A data frame (a pandas or polars-style table): named ``columns`` and rows from ``itertuples``."""

    @property
    def columns(self) -> Iterable[object]: ...

    def itertuples(self, index: bool = ...) -> Iterable[Sequence[object]]: ...


TableRows: TypeAlias = (
    "Sequence[Sequence[object]] | Sequence[Mapping[str, object]] | Mapping[str, Sequence[object]] | DataFrameLike"
)
"""What ``vs.ui.Table`` shows: rows of cells, rows as mappings, columns by name, or a data frame."""
TimelineEvents: TypeAlias = (
    "Iterable[tuple[object, object] | tuple[object, object, object] | Mapping[str, object]] | Mapping[object, object]"
)
"""What ``vs.ui.Timeline`` shows: ``(date, title)`` or ``(date, title, text)`` tuples, mappings with those keys,
or one mapping of dates to titles."""

CRSLike: TypeAlias = "str | int | pyproj.CRS"
"""A coordinate reference system: text such as ``"EPSG:32633"`` or a PROJ string, an EPSG code, or a
``pyproj.CRS``."""
LegendEntries: TypeAlias = "Iterable[tuple[str, RoleLike, Literal['area', 'line', 'point']]]"
"""What ``vs.geo.Legend`` lists: ``(name, role, swatch)`` triples, the role a name or a role read from a theme,
the swatch an ``"area"``, a ``"line"`` or a ``"point"`` drawn in the role's style."""

Anchor: TypeAlias = Literal["start", "middle", "end"]
"""A text anchor: where the text sits against its ``x``."""
FontWeight: TypeAlias = int | Literal["normal", "bold"]
"""A font weight: a number from 100 to 900, ``"normal"`` or ``"bold"``."""
FontStyle: TypeAlias = Literal["normal", "italic", "oblique"]
"""A font style: ``"italic"`` and ``"oblique"`` pick the slanted face."""
FontKerning: TypeAlias = Literal["auto", "normal", "none"]
"""``font-kerning``: ``"auto"`` and ``"normal"`` apply the font's pair kerning, as browsers do; ``"none"`` turns it off."""
LigatureKeyword: TypeAlias = Literal[
    "normal", "none", "common-ligatures", "no-common-ligatures", "discretionary-ligatures",
    "no-discretionary-ligatures", "historical-ligatures", "no-historical-ligatures", "contextual", "no-contextual"]
"""One ``font-variant-ligatures`` keyword."""
PaintOrder: TypeAlias = Literal[
    "normal", "fill", "stroke", "markers", "fill stroke", "fill markers", "stroke fill", "stroke markers",
    "markers fill", "markers stroke", "fill stroke markers", "fill markers stroke", "stroke fill markers",
    "stroke markers fill", "markers fill stroke", "markers stroke fill"]
"""``paint-order``: which of fill, stroke and markers paints first (``"stroke"`` puts the outline under the fill,
for outlined text); the parts left out follow in their usual order."""
TextAnchor: TypeAlias = Literal["start", "middle", "end", "inherit"]
"""``text-anchor``: which end of the text, or its middle, sits on ``x``."""
DominantBaseline: TypeAlias = Literal[
    "auto", "use-script", "no-change", "reset-size", "ideographic", "alphabetic", "hanging", "mathematical",
    "central", "middle", "text-after-edge", "text-before-edge", "text-top", "text-bottom", "inherit"]
"""``dominant-baseline``: the baseline text sits on (``"central"`` and ``"middle"`` center it on ``y``)."""
AlignmentBaseline: TypeAlias = Literal[
    "auto", "baseline", "before-edge", "text-before-edge", "middle", "central", "after-edge", "text-after-edge",
    "ideographic", "alphabetic", "hanging", "mathematical", "top", "center", "bottom", "text-top", "text-bottom",
    "inherit"]
"""``alignment-baseline``: the baseline of a span aligned to its parent's."""
Display: TypeAlias = Literal["inline", "block", "none", "inherit"] | str
"""``display``: ``"none"`` leaves an element out of rendering; any CSS display value is written as given."""
Visibility: TypeAlias = Literal["visible", "hidden", "collapse", "inherit"]
"""``visibility``: a hidden element keeps its place and can still be shown by a child."""
Overflow: TypeAlias = Literal["visible", "hidden", "scroll", "auto", "clip", "inherit"]
"""``overflow``: whether a viewport, pattern or marker clips what is drawn outside it."""
PointerEvents: TypeAlias = Literal[
    "visiblePainted", "visibleFill", "visibleStroke", "visible", "painted", "fill", "stroke", "all", "none",
    "bounding-box", "inherit"]
"""``pointer-events``: which parts of an element take clicks and hovers."""
Direction: TypeAlias = Literal["ltr", "rtl", "inherit"]
"""``direction``: the inline direction of text."""
UnicodeBidi: TypeAlias = Literal[
    "normal", "embed", "isolate", "bidi-override", "isolate-override", "plaintext", "inherit"]
"""``unicode-bidi``: how text of mixed direction is ordered."""
WritingMode: TypeAlias = Literal[
    "horizontal-tb", "vertical-rl", "vertical-lr", "lr-tb", "rl-tb", "tb-rl", "lr", "rl", "tb", "inherit"]
"""``writing-mode``: horizontal lines, or vertical columns (``"vertical-rl"``, SVG 1.1 ``"tb"``)."""
FontVariant: TypeAlias = Literal["normal", "small-caps", "inherit"] | str
"""``font-variant``: ``"small-caps"``, or any CSS ``font-variant`` value as given."""
FontStretch: TypeAlias = Literal[
    "normal", "wider", "narrower", "ultra-condensed", "extra-condensed", "condensed", "semi-condensed",
    "semi-expanded", "expanded", "extra-expanded", "ultra-expanded", "inherit"] | str
"""``font-stretch``: a width keyword, or a percentage such as ``"75%"``."""
ColorInterpolation: TypeAlias = Literal["auto", "sRGB", "linearRGB", "inherit"]
"""``color-interpolation`` and ``color-interpolation-filters``: the space gradients, blends and filters work in."""
RenderingHint: TypeAlias = Literal["auto", "optimizeSpeed", "optimizeQuality", "inherit"]
"""``color-rendering``: speed or quality."""
ImageRendering: TypeAlias = Literal["auto", "optimizeSpeed", "optimizeQuality", "pixelated", "crisp-edges",
                                    "smooth", "high-quality", "inherit"]
"""``image-rendering``: smooth scaling, or hard pixels (``"pixelated"``)."""
ShapeRendering: TypeAlias = Literal["auto", "optimizeSpeed", "crispEdges", "geometricPrecision", "inherit"]
"""``shape-rendering``: antialiased edges, or crisp ones (``"crispEdges"``)."""
TextRendering: TypeAlias = Literal["auto", "optimizeSpeed", "optimizeLegibility", "geometricPrecision", "inherit"]
"""``text-rendering``: what the renderer favors when drawing text."""
Cursor: TypeAlias = Literal[
    "auto", "crosshair", "default", "pointer", "move", "e-resize", "ne-resize", "nw-resize", "n-resize",
    "se-resize", "sw-resize", "s-resize", "w-resize", "text", "wait", "help", "grab", "grabbing", "not-allowed",
    "inherit"] | str
"""``cursor``: a cursor keyword, or a CSS cursor value such as ``"url(hand.svg), pointer"``."""
FontVariantLigatures: TypeAlias = LigatureKeyword | Sequence[LigatureKeyword]
"""``font-variant-ligatures``: ``"normal"`` draws the font's common and contextual ligatures (``fi``, ``ffl``),
``"none"`` none; a list of keywords picks each kind (``["common-ligatures", "discretionary-ligatures"]``)."""
FontFamilyLike: TypeAlias = "str | Typeface | Sequence[str | Typeface]"
"""A ``font_family``: a family name or CSS list (``"Inter, sans-serif"``), a :class:`~vecscript.Typeface`, or a list of
them; text falls back through the list for characters a family lacks."""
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

Child: TypeAlias = _Element | str
"""A child of an element: another element or a text node."""
Drawable: TypeAlias = _Transformable
"""An element that moves and places: ``matrix``, ``translate``/``rotate``/``scale``, ``place``, ``align`` and the
named points. Every drawn element is one (shapes, text, groups, images); annotate per-frame animations with it:
``def drift(element: vs.types.Drawable, seconds: float) -> None``."""
"""A child of an element: another element or a text node."""
SortKey: TypeAlias = Callable[[_Element], Any] | str
"""A drawing-order key: a function of each element, or an attribute name (``"y"``, ``"opacity"``)."""

EaseName: TypeAlias = Literal["linear", "ease", "ease-in", "ease-out", "ease-in-out", "step-start", "step-end",
                              "ease_in", "ease_out", "ease_in_out", "step_start", "step_end"]
"""A named ease (``-`` or ``_``): the CSS curves and the one-step jumps."""
if TYPE_CHECKING:  # built on first use (see __getattr__), so vs.types does not load the animation elements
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
RendererName: TypeAlias = Literal["raster"] | str
"""A renderer by its name in ``vs.registry.renderer``: the built-in ``"raster"`` or one registered later."""
VideoBackendName: TypeAlias = Literal["ffmpeg", "pyav", "webcodecs", "builtin"] | str
"""A video backend by its name in ``vs.registry.video_backend``: a built-in one or one registered later."""
VideoBackendLike: TypeAlias = "VideoBackend | VideoBackendName"
"""What ``encoder=`` and ``decoder=`` take: a video backend's name, or a backend itself (a configured one too)."""
FormatName: TypeAlias = Literal[
    "bmp", "d2", "docx", "dot", "drawio", "dxf", "emf", "eps", "excalidraw", "fcm", "gcode", "geojson", "gif", "hpgl", "html", "icns", "ico",
    "jpeg", "markdown", "mermaid", "pdf", "plantuml", "png", "pnm", "pptx", "sprite", "svg",
    "svgz", "text", "tiff", "tikz", "video", "webp", "wkt", "xlsx"] | str
"""A file format by its name in ``vs.formats`` (``save(format=)``, ``export()``, ``open(format=)``); a format
registered later is named the same way."""
Update: TypeAlias = "Callable[[Document, float], object]"
"""A per-frame callback: changes the document before the frame at a time in seconds is drawn."""
AttributeType: TypeAlias = _AttributeType
"""Where an animated attribute lives (``attribute_type=``): a CSS property, an XML attribute, or ``"auto"``."""
EventName: TypeAlias = Literal[
    "click", "hover", "enter", "leave", "press", "release", "focus", "blur", "mousedown", "mouseup", "mouseover",
    "mousemove", "mouseout", "focusin", "focusout", "activate", "DOMActivate", "DOMFocusIn", "DOMFocusOut", "load",
    "SVGLoad", "double_click", "dblclick", "mouseenter", "mouseleave",
]
"""A built-in event name from ``vs.registry.event``."""
EventLike: TypeAlias = "EventName | Event | str"
"""What starts an animation (``el.animate.on(...)``): a built-in event name, a registered one, or an ``Event``."""

LayoutLength: TypeAlias = LengthLike
"""A layout size: the same as :data:`LengthLike` (user units, a CSS length string or a :class:`~vecscript.Length`),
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

StylerFunction: TypeAlias = Callable[Concatenate[_Element, _P], object]
"""What ``@vs.registry.effect`` decorates: a function that styles an element in place, with its own options."""
EffectFunction: TypeAlias = Callable[Concatenate["Element | CharacterRange | Character", _P], _Element]
"""A registered effect: applies a :data:`StylerFunction` to an element, text range or character and returns it."""
InterpolatorFunction: TypeAlias = Callable[[Any, Any, float], Any]
"""An interpolator (``vs.registry.interpolator``): blends two values at a fraction from 0 to 1."""


_CLASSES: dict[str, str] = {
    **dict.fromkeys(("Accumulate", "Additive", "AnimationFill", "CalcMode", "Restart", "TransformType"),
                    "model.elements.animation"),
    **dict.fromkeys(("EventStart", "Motion", "TextDecoration", "XmlSpace"), "model.elements"),
    **dict.fromkeys(("BlendMode", "Channel", "ColorMatrixType", "CompositeOperator", "EdgeMode", "MorphologyOperator",
                     "StandardInput", "TransferType", "TurbulenceType"), "model.elements.filters"),
    **dict.fromkeys(("Align", "MeetOrSlice", "IRI", "FuncIRI", "StyleSheet"), "model.attributes"),
    "PaintKeyword": "model.color",
    "Quantity": "model.units",
    "Strictness": "_internal._enums",
}
"""The keyword enums and value classes that annotate inputs (``vs.types.BlendMode``), loaded on first use.
Type checkers read them from the imports under ``TYPE_CHECKING``."""


def __getattr__(name: str) -> Any:
    """Build the aliases that need numpy or the animation elements, and load the enums, on first use."""
    if name in _CLASSES:
        import importlib

        value: Any = getattr(importlib.import_module(f".{_CLASSES[name]}", __package__), name)
    elif name == "PointsLike":
        import numpy as np

        value = np.ndarray | Sequence[Sequence[float]]
    elif name == "EaseLike":
        from .model.elements.animation import Ease

        value = (Ease | EaseName | tuple[float, float, float, float] | tuple[Any, ...] | Callable[[float], float]
                 | list[Any])
    else:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    globals()[name] = value
    return value


from ._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals(), ("EaseLike", "PointsLike", *_CLASSES))
