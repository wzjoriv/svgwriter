"""
Every SVG 1.1 element as a class.

Sub-packages
------------
core        the ``Element`` base, ``ElementFactory`` shortcuts, typed containers, unknown elements
_behavior   attribute groups, transforms, ``PathOperand`` geometry and conversions shared by elements
structure   svg, g, defs, symbol, use, switch, a, desc, title, metadata,
            image, style, view, color-profile
shapes      rect, circle, ellipse, line, polyline, polygon, path
text        text, tspan, tref, textPath, altGlyph, glyphRef, SVG fonts and font-face
paint       linearGradient, radialGradient, stop, pattern, clipPath, mask, marker
filters     filter and all fe* primitives and light sources
animation   animate, set, animateMotion, mpath, animateColor, animateTransform
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

from ._behavior import (
    BaselinePoints,
    ConditionalAttributes,
    CoreAttributes,
    ExternalResourcesAttribute,
    FitToViewBox,
    GraphicsElement,
    PathOperand,
    Positioned,
    PresentationAttributes,
    StyleAttributes,
    StyleKeywords,
    Transformable,
    XLinkAttributes,
    XmlSpace,
)
from .core import (
    AttrValue,
    Category,
    Container,
    ContentModel,
    Element,
    ElementFactory,
    GraphicsContainer,
    UnknownElement,
)
from .filters import *  # noqa: F403
from .filters import __all__ as _filters_all
from .paint import ClipPath, Gradient, LinearGradient, Marker, Mask, Pattern, RadialGradient, Stop
from .shapes import Circle, Connector, Ellipse, Line, Path, Polygon, Polyline, Rect, Shape
from .structure import (
    A,
    ColorProfile,
    Defs,
    Desc,
    Group,
    Image,
    Layer,
    Metadata,
    StyleTag,
    Svg,
    Switch,
    Symbol,
    Title,
    Use,
    View,
)

if TYPE_CHECKING:
    from ._motion import Motion
    from ._motion_events import EventStart
    from .animation import (
        Accumulate,
        Additive,
        Animate,
        AnimateColor,
        AnimateMotion,
        AnimateTransform,
        AnimationElement,
        AnimationFill,
        CalcMode,
        Ease,
        MPath,
        Restart,
        Set,
        TransformType,
    )
    from .text import (
        AltGlyph,
        AltGlyphDef,
        AltGlyphItem,
        Font,
        FontFace,
        FontFaceFormat,
        FontFaceName,
        FontFaceSrc,
        FontFaceUri,
        Glyph,
        GlyphRef,
        HKern,
        MissingGlyph,
        Text,
        TextDecoration,
        TextPath,
        TRef,
        TSpan,
        VKern,
    )

_LAZY: dict[str, str] = {
    "Motion": "._motion",
    "EventStart": "._motion_events",
    "Accumulate": ".animation",
    "Additive": ".animation",
    "Animate": ".animation",
    "AnimateColor": ".animation",
    "AnimateMotion": ".animation",
    "AnimateTransform": ".animation",
    "AnimationElement": ".animation",
    "AnimationFill": ".animation",
    "CalcMode": ".animation",
    "Ease": ".animation",
    "MPath": ".animation",
    "Restart": ".animation",
    "Set": ".animation",
    "TransformType": ".animation",
    "AltGlyph": ".text",
    "AltGlyphDef": ".text",
    "AltGlyphItem": ".text",
    "Font": ".text",
    "FontFace": ".text",
    "FontFaceFormat": ".text",
    "FontFaceName": ".text",
    "FontFaceSrc": ".text",
    "FontFaceUri": ".text",
    "Glyph": ".text",
    "GlyphRef": ".text",
    "HKern": ".text",
    "MissingGlyph": ".text",
    "Text": ".text",
    "TextDecoration": ".text",
    "TextPath": ".text",
    "TRef": ".text",
    "TSpan": ".text",
    "VKern": ".text",
}
"""Text and animation names, imported on first use so ``import svgwriter`` skips their modules."""

__all__ = [
    "A",
    "StyleKeywords",
    "Motion",
    "EventStart",
    "Accumulate",
    "Additive",
    "AltGlyph",
    "AltGlyphDef",
    "AltGlyphItem",
    "BaselinePoints",
    "Animate",
    "AnimateColor",
    "AnimateMotion",
    "AnimateTransform",
    "AnimationElement",
    "AnimationFill",
    "AttrValue",
    "CalcMode",
    "Ease",
    "Category",
    "Circle",
    "ClipPath",
    "Connector",
    "ColorProfile",
    "ConditionalAttributes",
    "Container",
    "ContentModel",
    "CoreAttributes",
    "Defs",
    "Desc",
    "Element",
    "ElementFactory",
    "Ellipse",
    "ExternalResourcesAttribute",
    "FitToViewBox",
    "Font",
    "FontFace",
    "FontFaceFormat",
    "FontFaceName",
    "FontFaceSrc",
    "FontFaceUri",
    "Glyph",
    "GlyphRef",
    "Gradient",
    "GraphicsContainer",
    "GraphicsElement",
    "Group",
    "Layer",
    "HKern",
    "Image",
    "Line",
    "LinearGradient",
    "MPath",
    "Marker",
    "Mask",
    "Metadata",
    "MissingGlyph",
    "Path",
    "PathOperand",
    "Pattern",
    "Polygon",
    "Polyline",
    "Positioned",
    "PresentationAttributes",
    "RadialGradient",
    "Rect",
    "Restart",
    "Set",
    "Shape",
    "Stop",
    "StyleAttributes",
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
    "TransformType",
    "Transformable",
    "UnknownElement",
    "Use",
    "VKern",
    "View",
    "XLinkAttributes",
    "XmlSpace",
    *_filters_all,
]


def __getattr__(name: str) -> Any:
    if name in _LAZY:
        value = getattr(importlib.import_module(_LAZY[name], __name__), name)
        globals()[name] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals(), _LAZY)
