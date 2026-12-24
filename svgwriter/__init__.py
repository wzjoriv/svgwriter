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
    Ready-made content: ``paths``, ``charts``, ``mockups``, ``ui``, ``graphs``, ``geo``, ``patterns``, ``gradients``,
    ``filters``, ``markers``, ``colors``, ``math``, ``space``, ``effects``, ``interactions``, ``registry`` and
    ``fonts`` (``fill=svg.patterns.stripes()``, ``svg.colors.tomato``, ``svg.FontBuilder``).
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

``dir(svg)`` lists the public names: element classes and their snake_case factories, the building blocks
and values, the common units, a few functions and the namespaces (``svg.patterns``, ``svg.io``,
``svg.video``). Rare and obsolete elements and filter primitives live in ``svg.elements``, keyword enums in
``svg.types``, scenes and footage in ``svg.video``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from . import _aliases, errors
from ._aliases import __all__ as _aliases_all
from ._aliases import filter as filter  # noqa: A004
from ._document.drawing import drawing
from ._document.guides import Guide
from ._internal._constants import SUGGESTIONS as _SUGGESTIONS
from ._internal._registry import Catalog
from .document import Document
from .formats import io as io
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
from .model import elements as elements
from .model import units as units
from .model.attributes import PreserveAspectRatio, Style, ViewBox
from .model.color import Color
from .model.elements import (  # the common drawing elements; the rest stay in svg.elements
    A,
    Circle,
    ClipPath,
    Connector,
    Defs,
    Desc,
    Element,
    Ellipse,
    Filter,
    Group,
    Image,
    Layer,
    Line,
    LinearGradient,
    Marker,
    Mask,
    Path,
    Pattern,
    Polygon,
    Polyline,
    RadialGradient,
    Rect,
    Stop,
    StyleTag,
    Svg,
    Symbol,
    Title,
    Use,
)
from .model.pathdata import BBox, PathData
from .model.transform import Matrix, Matrix3D, Point, Transform
from .model.units import (
    Angle,
    Length,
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
from .model.units.sizes import PageSize, sizes
from .tools.show import show

if TYPE_CHECKING:
    from . import formats, ops, types
    from ._aliases import *  # noqa: F403
    from ._internal._platform import capabilities
    from .library import charts, geo, graphs, icons, math, mockups, path_effects, scene3d, ui
    from .library.catalogs import animations, callouts, converters, events, interpolators, shapes3d
    from .library.code import CodeBlock
    from .library.icons import icon
    from .library.math import latex
    from .library.scene3d.model import Model3D
    from .model import batch as batch
    from .model import layout as _layout  # noqa: F401  (svgwriter.model.layout for annotations)
    from .model.elements import (
        Animate,
        AnimateMotion,
        AnimateTransform,
        Ease,
        MPath,
        Set,
        Text,
        TextPath,
        TSpan,
    )
    from .model.elements.structure import Pixels
    from .model.layout import Callout, Cascade, Grid, HStack, Layout, Overlay, Spacer, TextBlock, VStack
    from .model.theme import Theme
    from .model.theme.theme import themes
    from .motion import video
    from .motion.video import Video, renderers
    from .ops.typeface import Typeface
    from .tools import clipboard, widgets
    from .tools.project import Project
    from .tools.widgets import control, controls, explore, sweep

__version__ = "2.49.0"
__author__ = "Josue N Rivera"

globals().update({name: getattr(_aliases, name) for name in _aliases_all if name not in _aliases._LAZY})

_LAZY: dict[str, tuple[str, str | None]] = {
    "capabilities": ("_internal._platform", "capabilities"),
    "formats": ("formats", None),
    "ops": ("ops", None),
    "types": ("types", None),
    "charts": ("library.charts", None),
    "CodeBlock": ("library.code", "CodeBlock"),
    "Model3D": ("library.scene3d.model", "Model3D"),
    "geo": ("library.geo", None),
    "graphs": ("library.graphs", None),
    "icons": ("library.icons", None),
    "icon": ("library.icons", "icon"),
    "math": ("library.math", None),
    "mockups": ("library.mockups", None),
    "ui": ("library.ui", None),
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
    "Video": ("motion.video", "Video"),
    "Typeface": ("ops.typeface", "Typeface"),
    "clipboard": ("tools.clipboard", None),
    "widgets": ("tools.widgets", None),
    "Project": ("tools.project", "Project"),
    "control": ("tools.widgets", "control"),
    "controls": ("tools.widgets", "controls"),
    "explore": ("tools.widgets", "explore"),
    "sweep": ("tools.widgets", "sweep"),
    "latex": ("library.math", "latex"),
    "Pixels": ("model.elements.structure", "Pixels"),
    "Animate": ("model.elements", "Animate"),
    "AnimateMotion": ("model.elements", "AnimateMotion"),
    "AnimateTransform": ("model.elements", "AnimateTransform"),
    "MPath": ("model.elements", "MPath"),
    "Set": ("model.elements", "Set"),
    "Ease": ("model.elements", "Ease"),
    "Text": ("model.elements", "Text"),
    "TextPath": ("model.elements", "TextPath"),
    "TSpan": ("model.elements", "TSpan"),
    "animate": ("_aliases", "animate"),
    "animate_motion": ("_aliases", "animate_motion"),
    "animate_transform": ("_aliases", "animate_transform"),
    "mpath": ("_aliases", "mpath"),
    "set": ("_aliases", "set"),
    "tspan": ("_aliases", "tspan"),
    "text": ("_aliases", "text"),
    "text_path": ("_aliases", "text_path"),
    "batch": ("model.batch", None),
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
_ELEMENTS = ("AltGlyph", "AltGlyphDef", "AltGlyphItem", "ColorProfile", "GlyphRef", "Metadata", "Switch", "TRef", "View", "FeBlend", "FeColorMatrix", "FeComponentTransfer", "FeComposite",
             "FeConvolveMatrix", "FeDiffuseLighting", "FeDisplacementMap", "FeDistantLight", "FeFlood", "FeFuncA",
             "FeFuncB", "FeFuncG", "FeFuncR", "FeGaussianBlur", "FeImage", "FeMerge", "FeMergeNode", "FeMorphology",
             "FeOffset", "FePointLight", "FeSpecularLighting", "FeSpotLight", "FeTile", "FeTurbulence")
_FACTORIES = {"alt_glyph": "AltGlyph", "alt_glyph_def": "AltGlyphDef", "alt_glyph_item": "AltGlyphItem",
              "color_profile": "ColorProfile", "glyph_ref": "GlyphRef",
              "metadata": "Metadata", "switch": "Switch", "tref": "TRef", "view": "View"}
_TYPES = ("Accumulate", "Additive", "Align", "AnimationFill", "BlendMode", "CalcMode", "Channel", "ColorMatrixType",
          "CompositeOperator", "EdgeMode", "EventStart", "FuncIRI", "IRI", "MeetOrSlice", "MorphologyOperator",
          "Motion", "PaintKeyword", "Quantity", "Restart", "StandardInput", "Strictness", "StyleSheet",
          "TextDecoration", "TransferType", "TransformType", "TurbulenceType", "XmlSpace")
_INSTEAD = {
    "export": "use doc.export(format) or svg.Document.export_all(documents, format)", "load": _OPEN_HINT,
    "open": _OPEN_HINT, "parse": _FROM_STRING_HINT, "parse_file": _OPEN_HINT, "read": _OPEN_HINT,
    "save": "use doc.save(path)", "to_string": "use doc.to_string()", "write": "use doc.save(path)",
    "write_async": "use await doc.save_async(path)",
    **{name: f"use svg.elements.{name}" for name in _ELEMENTS},
    **{name: f"use svg.elements.{cls}" for name, cls in _FACTORIES.items()},
    **{name: f"use svg.types.{name}" for name in _TYPES},
    **dict.fromkeys(("AnimateColor", "animate_color"), "use svg.Animate(attribute_name='fill', ...), which animates "
                    "colors too; svg.elements.AnimateColor writes the SVG 1.1 element"),
    "Catalogue": "use svg.Catalog", "Scene": "use svg.video.Scene", "Footage": "use svg.video.Footage",
    "Registry": "use svg.registry.Registry", "Converter": "use svg.formats.Converter",
    "Format": "use svg.formats.Format", "SerializeOptions": "use svg.io.SerializeOptions",
    "color": "use svg.Color (or svg.colors for the named colors)", "theme": "use svg.Theme or svg.themes",
    "layout": "use svg.HStack, svg.VStack, svg.Grid or svg.Overlay (svg.ops.settle to arrange a tree now)",
    "transform": "use svg.Transform or svg.Matrix", "pathdata": "use svg.PathData",
    "attributes": "use svg.Style, svg.ViewBox or svg.PreserveAspectRatio",
    "project": "use svg.Project (svg.Project.presets for the starter folders)",
    "aliases": "the snake_case factories are top-level names (svg.circle)",
    "frames": "use svg.mockups (svg.frames.DeviceFrame is svg.mockups.Mockup; svg.frames.phone(...) is "
              "svg.mockups.Phone(...), and so on)",
}
"""Natural guesses and former top-level names that are not top-level names, with what to write instead."""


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
    return sorted({*__all__, *_BUILTIN_SHADOWS} - {"__author__", "__version__"})


_BUILTIN_SHADOWS = ("filter", "set")
"""Lower-case aliases that would hide Python builtins under ``from svgwriter import *`` (``svg.filter`` and ``svg.set``
still work); this module's own code must not call the builtins of these names."""

__all__ = [
    "A",
    "Animate",
    "AnimateMotion",
    "AnimateTransform",
    "Circle",
    "ClipPath",
    "Defs",
    "Desc",
    "Ellipse",
    "Filter",
    "Group",
    "Image",
    "Line",
    "LinearGradient",
    "Marker",
    "Mask",
    "MPath",
    "Path",
    "Pattern",
    "Polygon",
    "Polyline",
    "RadialGradient",
    "Rect",
    "Set",
    "Stop",
    "StyleTag",
    "Svg",
    "Symbol",
    "Text",
    "TextPath",
    "Title",
    "TSpan",
    "Use",
    "Video",
    "Model3D",
    "Document",
    "Element",
    "Callout",
    "Cascade",
    "CodeBlock",
    "Connector",
    "Grid",
    "HStack",
    "VStack",
    "Overlay",
    "Layer",
    "Layout",
    "Spacer",
    "TextBlock",
    "Guide",
    "Angle",
    "BBox",
    "Color",
    "Length",
    "Matrix",
    "Matrix3D",
    "PageSize",
    "PathData",
    "Pixels",
    "Point",
    "PreserveAspectRatio",
    "Style",
    "Theme",
    "Transform",
    "Typeface",
    "Unit",
    "ViewBox",
    "Ease",
    "Catalog",
    "Project",
    "FontBuilder",
    "px",
    "pt",
    "mm",
    "cm",
    "inch",
    "em",
    "percent",
    "deg",
    "rad",
    "turn",
    "angle",
    "length",
    "drawing",
    "show",
    "explore",
    "control",
    "controls",
    "sweep",
    "latex",
    "capabilities",
    "component",
    "batch",
    "charts",
    "clipboard",
    "colors",
    "components",
    "effects",
    "elements",
    "errors",
    "filters",
    "fonts",
    "formats",
    "geo",
    "gradients",
    "graphs",
    "icon",
    "icons",
    "interactions",
    "io",
    "markers",
    "math",
    "mockups",
    "ops",
    "path_effects",
    "paths",
    "patterns",
    "registry",
    "renderers",
    "scene3d",
    "sizes",
    "themes",
    "types",
    "ui",
    "units",
    "video",
    "widgets",
    "animations",
    "callouts",
    "converters",
    "events",
    "interpolators",
    "shapes3d",
    "__author__",
    "__version__",
    *[name for name in _aliases_all if name not in _BUILTIN_SHADOWS],
]
