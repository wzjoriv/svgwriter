"""svgwriter: write SVG 1.1 documents from Python.

Every SVG 1.1 element is a class with keyword arguments for its attributes
(``stroke_width`` becomes ``stroke-width``, ``class_`` becomes ``class``),
also available under a lowercase alias (``svg.circle is svg.Circle``).
Documents and containers have shortcut methods that build, add and return
elements; operators compose them. Documents serialize to pretty or compact
text and parse back into the same object model.

Example
-------
>>> import svgwriter as svg
>>> doc = svg.Document(120, 80)
>>> grad = svg.LinearGradient.horizontal("gold", "tomato")
>>> with doc.group(stroke="black", stroke_width=2) as g:
...     _ = doc.rect(10, 10, 100, 60, rx=8, fill=grad)
...     _ = doc.text("Hello", x=60, y=45, text_anchor="middle")
>>> g += svg.circle(60, 40, 3)
>>> svg.Document.from_string(doc.to_string()).root.find(svg.Rect).get("rx")
'8'

Sub-packages
------------
model
    The object model: ``elements``, ``attributes``, ``pathdata``,
    ``transform``, ``layout``, ``theme`` and ``batch`` (``svg.Rect``, ``svg.Theme``,
    ``svg.batch.circles``).
library
    Ready-made content: ``paths``, ``charts``, ``graphs``, ``geo``, ``patterns``, ``gradients``, ``filters``,
    ``markers``, ``colors``, ``math``, ``space``, ``effects``, ``interactions``, ``registry`` and ``fonts``
    (``fill=svg.patterns.stripes()``, ``svg.colors.tomato``, ``svg.FontBuilder``).
formats
    Files: ``export`` (format registry by name or extension), ``io``
    (writers and the parser) and ``inkscape`` (Inkscape-only settings).
motion
    ``video``: scenes, frame rendering, encoding with ffmpeg and footage.
tools
    ``cli`` (the ``python -m svgwriter`` command line), ``project`` (design
    projects), ``widgets`` (notebook panels and sweeps) and ``clipboard`` (copy and paste).
ops
    Boolean operations, text outlines, measurement, rendering and image
    compositing (skia).

types
    Type aliases for every input form (``svg.types.PointLike``, ``svg.types.ColorLike``).

Every sub-package listed above by name is also an attribute of this
package (``svg.patterns``, ``svg.io``, ``svg.video``), except ``cli`` and ``export``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from . import aliases as _aliases
from . import errors
from ._document.drawing import drawing
from ._document.guides import Guide
from ._document.sizes import PageSize, sizes
from ._internal._constants import SUGGESTIONS as _SUGGESTIONS
from ._internal._presets import Converter
from ._internal._registry import Catalogue, Registry
from .aliases import __all__ as _aliases_all
from .aliases import filter as filter  # noqa: A004
from .document import Document
from .formats import Format
from .formats import io as io
from .formats.io.options import SerializeOptions
from .library import (
    colors,
    components,
    effects,
    filters,
    fonts,
    gradients,
    interactions,
    markers,
    patterns,
    registry,
)
from .library import paths as paths
from .library.components import component
from .library.fonts import FontBuilder
from .model import attributes as attributes
from .model import elements as elements
from .model import pathdata as pathdata
from .model import transform as transform
from .model import units as units
from .model.attributes import (
    IRI,
    Align,
    FuncIRI,
    MeetOrSlice,
    PreserveAspectRatio,
    Style,
    StyleSheet,
    ViewBox,
)
from .model.color import Color, PaintKeyword
from .model.color import Color as color
from .model.elements import (  # the drawing elements and their value types; bases and SVG-font elements stay in svg.elements
    A,
    BlendMode,
    Channel,
    Circle,
    ClipPath,
    ColorMatrixType,
    ColorProfile,
    CompositeOperator,
    Connector,
    Defs,
    Desc,
    EdgeMode,
    Element,
    Ellipse,
    FeBlend,
    FeColorMatrix,
    FeComponentTransfer,
    FeComposite,
    FeConvolveMatrix,
    FeDiffuseLighting,
    FeDisplacementMap,
    FeDistantLight,
    FeFlood,
    FeFuncA,
    FeFuncB,
    FeFuncG,
    FeFuncR,
    FeGaussianBlur,
    FeImage,
    FeMerge,
    FeMergeNode,
    FeMorphology,
    FeOffset,
    FePointLight,
    FeSpecularLighting,
    FeSpotLight,
    FeTile,
    FeTurbulence,
    Filter,
    Group,
    Image,
    Layer,
    Line,
    LinearGradient,
    Marker,
    Mask,
    Metadata,
    MorphologyOperator,
    Path,
    Pattern,
    Polygon,
    Polyline,
    RadialGradient,
    Rect,
    StandardInput,
    Stop,
    StyleTag,
    Svg,
    Switch,
    Symbol,
    Title,
    TransferType,
    TurbulenceType,
    Use,
    View,
    XmlSpace,
)
from .model.pathdata import BBox, PathData
from .model.transform import Matrix, Matrix3D, Point, Transform
from .model.units import (
    Angle,
    Length,
    Quantity,
    Unit,
    angle,
    cm,
    deg,
    em,
    inch,
    length,
    mm,
    percent,
    pt,
    px,
    rad,
    turn,
)
from .tools.show import show

if TYPE_CHECKING:
    from . import ops, types
    from ._internal._platform import capabilities
    from .aliases import *  # noqa: F403
    from .aliases import set as set
    from .formats.io.parser import Strictness
    from .library import charts, geo, graphs, math, path_effects, scene3d
    from .library.catalogs import animations, callouts, converters, events, interpolators, shapes3d
    from .library.math import latex
    from .model import batch as batch
    from .model import layout, theme
    from .model.elements import (
        Accumulate,
        Additive,
        AltGlyph,
        AltGlyphDef,
        AltGlyphItem,
        Animate,
        AnimateColor,
        AnimateMotion,
        AnimateTransform,
        AnimationFill,
        CalcMode,
        Ease,
        EventStart,
        GlyphRef,
        Motion,
        MPath,
        Restart,
        Set,
        Text,
        TextDecoration,
        TextPath,
        TransformType,
        TRef,
        TSpan,
    )
    from .model.elements.structure import Pixels
    from .model.layout import Callout, Cascade, Grid, HStack, Layout, Overlay, Spacer, TextBlock, VStack
    from .model.theme import Theme
    from .model.theme.theme import themes
    from .motion import video
    from .motion.video import Footage, Scene, Video, renderers
    from .ops.typeface import Typeface
    from .tools import clipboard, project, widgets
    from .tools.project import Project
    from .tools.widgets import control, controls, explore, sweep

__version__ = "2.41.0"
__author__ = "Josue N Rivera"

globals().update({name: getattr(_aliases, name) for name in _aliases_all if name not in _aliases._LAZY})

_LAZY: dict[str, tuple[str, str | None]] = {
    "capabilities": ("_internal._platform", "capabilities"),
    "ops": ("ops", None),
    "types": ("types", None),
    "charts": ("library.charts", None),
    "geo": ("library.geo", None),
    "graphs": ("library.graphs", None),
    "math": ("library.math", None),
    "path_effects": ("library.path_effects", None),
    "scene3d": ("library.scene3d", None),
    "video": ("motion.video", None),
    "renderers": ("motion.video", "renderers"),
    "animations": ("library.catalogs", "animations"),
    "callouts": ("library.catalogs", "callouts"),
    "converters": ("library.catalogs", "converters"),
    "events": ("library.catalogs", "events"),
    "interpolators": ("library.catalogs", "interpolators"),
    "shapes3d": ("library.catalogs", "shapes3d"),
    "Footage": ("motion.video", "Footage"),
    "Scene": ("motion.video", "Scene"),
    "Video": ("motion.video", "Video"),
    "Typeface": ("ops.typeface", "Typeface"),
    "clipboard": ("tools.clipboard", None),
    "project": ("tools.project", None),
    "widgets": ("tools.widgets", None),
    "Project": ("tools.project", "Project"),
    "control": ("tools.widgets", "control"),
    "controls": ("tools.widgets", "controls"),
    "explore": ("tools.widgets", "explore"),
    "sweep": ("tools.widgets", "sweep"),
    "latex": ("library.math", "latex"),
    "Pixels": ("model.elements.structure", "Pixels"),
    "Strictness": ("formats.io.parser", "Strictness"),
    "Accumulate": ("model.elements", "Accumulate"),
    "Additive": ("model.elements", "Additive"),
    "AltGlyph": ("model.elements", "AltGlyph"),
    "AltGlyphDef": ("model.elements", "AltGlyphDef"),
    "AltGlyphItem": ("model.elements", "AltGlyphItem"),
    "Animate": ("model.elements", "Animate"),
    "AnimateColor": ("model.elements", "AnimateColor"),
    "AnimateMotion": ("model.elements", "AnimateMotion"),
    "AnimateTransform": ("model.elements", "AnimateTransform"),
    "AnimationFill": ("model.elements", "AnimationFill"),
    "CalcMode": ("model.elements", "CalcMode"),
    "Ease": ("model.elements", "Ease"),
    "EventStart": ("model.elements", "EventStart"),
    "GlyphRef": ("model.elements", "GlyphRef"),
    "Motion": ("model.elements", "Motion"),
    "MPath": ("model.elements", "MPath"),
    "Restart": ("model.elements", "Restart"),
    "Set": ("model.elements", "Set"),
    "Text": ("model.elements", "Text"),
    "TextDecoration": ("model.elements", "TextDecoration"),
    "TextPath": ("model.elements", "TextPath"),
    "TransformType": ("model.elements", "TransformType"),
    "TRef": ("model.elements", "TRef"),
    "TSpan": ("model.elements", "TSpan"),
    "alt_glyph": ("aliases", "alt_glyph"),
    "alt_glyph_def": ("aliases", "alt_glyph_def"),
    "alt_glyph_item": ("aliases", "alt_glyph_item"),
    "animate": ("aliases", "animate"),
    "animate_color": ("aliases", "animate_color"),
    "animate_motion": ("aliases", "animate_motion"),
    "animate_transform": ("aliases", "animate_transform"),
    "glyph_ref": ("aliases", "glyph_ref"),
    "mpath": ("aliases", "mpath"),
    "set": ("aliases", "set"),
    "tref": ("aliases", "tref"),
    "tspan": ("aliases", "tspan"),
    "text": ("aliases", "text"),
    "text_path": ("aliases", "text_path"),
    "batch": ("model.batch", None),
    "layout": ("model.layout", None),
    "theme": ("model.theme", None),
    "Overlay": ("model.layout", "Overlay"),
    "Callout": ("model.layout", "Callout"),
    "Cascade": ("model.layout", "Cascade"),
    "Grid": ("model.layout", "Grid"),
    "HStack": ("model.layout", "HStack"),
    "Layout": ("model.layout", "Layout"),
    "Spacer": ("model.layout", "Spacer"),
    "TextBlock": ("model.layout", "TextBlock"),
    "VStack": ("model.layout", "VStack"),
    "Theme": ("model.theme", "Theme"),
    "themes": ("model.theme.theme", "themes"),
}


_TYPING_NAMES = frozenset({"Any", "TYPE_CHECKING", "annotations"})

_OPEN_HINT = "use svg.Document.open(path)"
_FROM_STRING_HINT = "use svg.Document.from_string(text) (or svg.io.parse for the root element)"
_INSTEAD = {"export": "use doc.export(format) or svg.Document.export_all(documents, format)", "load": _OPEN_HINT,
            "open": _OPEN_HINT, "parse": _FROM_STRING_HINT, "parse_file": _OPEN_HINT, "read": _OPEN_HINT,
            "save": "use doc.save(path)", "to_string": "use doc.to_string()", "write": "use doc.save(path)",
            "write_async": "use await doc.save_async(path)"}
"""Natural guesses that are not top-level names, with what to write instead."""


def __getattr__(name: str) -> Any:
    """Import heavy sub-packages and their names on first use, so ``import svgwriter`` stays cheap."""
    if name in _LAZY:
        import importlib

        module_name, attribute = _LAZY[name]
        module = importlib.import_module(f".{module_name}", __name__)
        value = module if attribute is None else getattr(module, attribute)
        globals()[name] = value
        return value
    if name in _INSTEAD:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}; {_INSTEAD[name]}")
    import difflib

    close = difflib.get_close_matches(name, __dir__(), n=_SUGGESTIONS)
    hint = f"; did you mean {' or '.join(map(repr, close))}?" if close else ""
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}{hint}")


def __dir__() -> list[str]:
    return sorted(name for name in {*globals(), *_LAZY} if not name.startswith("_") and name not in _TYPING_NAMES)


_BUILTIN_SHADOWS = ("filter", "set")
"""Lower-case aliases that would hide Python builtins under ``from svgwriter import *`` (``svg.filter`` still works)."""

__all__ = [
    "BBox",
    "FontBuilder",
    "IRI",
    "Point",
    "Scene",
    "Footage",
    "Video",
    "Align",
    "Color",
    "color",
    "Document",
    "FuncIRI",
    "Length",
    "Matrix",
    "Matrix3D",
    "MeetOrSlice",
    "PageSize",
    "PaintKeyword",
    "PathData",
    "Pixels",
    "PreserveAspectRatio",
    "Quantity",
    "SerializeOptions",
    "Strictness",
    "Style",
    "StyleSheet",
    "themes",
    "sizes",
    "Theme",
    "Transform",
    "Typeface",
    "Unit",
    "ViewBox",
    "__author__",
    "__version__",
    "capabilities",
    "cm",
    "drawing",
    "em",
    "inch",
    "length",
    "angle",
    "Angle",
    "deg",
    "rad",
    "turn",
    "mm",
    "latex",
    "math",
    "scene3d",
    "clipboard",
    "colors",
    "component",
    "charts",
    "components",
    "effects",
    "interactions",
    "filters",
    "fonts",
    "gradients",
    "geo",
    "graphs",
    "layout",
    "Grid",
    "HStack",
    "Overlay",
    "Callout",
    "Cascade",
    "Layout",
    "Spacer",
    "TextBlock",
    "VStack",
    "markers",
    "ops",
    "path_effects",
    "paths",
    "patterns",
    "registry",
    "project",
    "Project",
    "percent",
    "pt",
    "px",
    "renderers",
    "animations",
    "callouts",
    "converters",
    "events",
    "interpolators",
    "shapes3d",
    "Registry",
    "Catalogue",
    "errors",
    "Converter",
    "Format",
    "Guide",
    "theme",
    "types",
    "units",
    "video",
    "widgets",
    "control",
    "controls",
    "explore",
    "show",
    "sweep",
    "A",
    "Accumulate",
    "Additive",
    "AltGlyph",
    "AltGlyphDef",
    "AltGlyphItem",
    "Animate",
    "AnimateColor",
    "AnimateMotion",
    "AnimateTransform",
    "AnimationFill",
    "BlendMode",
    "CalcMode",
    "Channel",
    "Circle",
    "ClipPath",
    "ColorMatrixType",
    "ColorProfile",
    "CompositeOperator",
    "Connector",
    "Defs",
    "Desc",
    "Ease",
    "EdgeMode",
    "Element",
    "Ellipse",
    "EventStart",
    "FeBlend",
    "FeColorMatrix",
    "FeComponentTransfer",
    "FeComposite",
    "FeConvolveMatrix",
    "FeDiffuseLighting",
    "FeDisplacementMap",
    "FeDistantLight",
    "FeFlood",
    "FeFuncA",
    "FeFuncB",
    "FeFuncG",
    "FeFuncR",
    "FeGaussianBlur",
    "FeImage",
    "FeMerge",
    "FeMergeNode",
    "FeMorphology",
    "FeOffset",
    "FePointLight",
    "FeSpecularLighting",
    "FeSpotLight",
    "FeTile",
    "FeTurbulence",
    "Filter",
    "GlyphRef",
    "Group",
    "Image",
    "Layer",
    "Line",
    "LinearGradient",
    "MPath",
    "Marker",
    "Mask",
    "Metadata",
    "MorphologyOperator",
    "Motion",
    "Path",
    "Pattern",
    "Polygon",
    "Polyline",
    "RadialGradient",
    "Rect",
    "Restart",
    "Set",
    "StandardInput",
    "Stop",
    "StyleTag",
    "Svg",
    "Switch",
    "Symbol",
    "TRef",
    "TSpan",
    "Text",
    "TextDecoration",
    "TextPath",
    "Title",
    "TransferType",
    "TransformType",
    "TurbulenceType",
    "Use",
    "View",
    "XmlSpace",
    *[name for name in _aliases_all if name not in _BUILTIN_SHADOWS],
]
