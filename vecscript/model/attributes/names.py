"""
Mapping between Python keyword names and SVG attribute names.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Final

from ._constants import LENGTH_ATTRIBUTES, PLAIN_ATTRIBUTES, PREFIXES

__all__ = [
    "CAMEL_CASE_ATTRIBUTES",
    "CSS_PROPERTIES",
    "KNOWN_ATTRIBUTES",
    "EVENT_ATTRIBUTES",
    "LENGTH_ATTRIBUTES",
    "PRESENTATION_ATTRIBUTES",
    "SVG2_ATTRIBUTES",
    "UNSUPPORTED_ATTRIBUTES",
    "py_name",
    "svg_name",
]

CAMEL_CASE_ATTRIBUTES: Final = frozenset(
    {
        "attributeName", "attributeType", "baseFrequency", "baseProfile",
        "calcMode", "clipPathUnits", "contentStyleType",
        "diffuseConstant", "edgeMode", "externalResourcesRequired",
        "filterRes", "filterUnits", "glyphRef", "gradientTransform",
        "gradientUnits", "kernelMatrix", "kernelUnitLength", "keyPoints",
        "keySplines", "keyTimes", "lengthAdjust", "limitingConeAngle",
        "markerHeight", "markerUnits", "markerWidth", "maskContentUnits",
        "maskUnits", "numOctaves", "pathLength", "patternContentUnits",
        "patternTransform", "patternUnits", "pointsAtX", "pointsAtY",
        "pointsAtZ", "preserveAlpha", "preserveAspectRatio", "primitiveUnits",
        "refX", "refY", "repeatCount", "repeatDur", "requiredExtensions",
        "requiredFeatures", "specularConstant", "specularExponent",
        "spreadMethod", "startOffset", "stdDeviation", "stitchTiles",
        "surfaceScale", "systemLanguage", "tableValues", "targetX", "targetY",
        "textLength", "viewBox", "viewTarget", "xChannelSelector",
        "yChannelSelector", "zoomAndPan",
    }
)

PRESENTATION_ATTRIBUTES: Final = frozenset(
    {
        "alignment-baseline", "baseline-shift", "clip", "clip-path",
        "clip-rule", "color", "color-interpolation",
        "color-interpolation-filters", "color-profile", "color-rendering",
        "direction", "display", "dominant-baseline",
        "enable-background", "fill", "fill-opacity", "fill-rule", "filter",
        "flood-color", "flood-opacity", "font", "font-family", "font-size",
        "font-size-adjust", "font-stretch", "font-style", "font-variant",
        "font-weight", "glyph-orientation-horizontal",
        "glyph-orientation-vertical", "image-rendering", "kerning",
        "letter-spacing", "lighting-color", "marker", "marker-end",
        "marker-mid", "marker-start", "mask", "opacity", "overflow",
        "pointer-events", "shape-rendering", "stop-color", "stop-opacity",
        "stroke", "stroke-dasharray", "stroke-dashoffset", "stroke-linecap",
        "stroke-linejoin", "stroke-miterlimit", "stroke-opacity",
        "stroke-width", "text-anchor", "text-decoration", "text-rendering",
        "unicode-bidi", "visibility", "word-spacing", "writing-mode", "cursor",
    }
)

EVENT_ATTRIBUTES: Final = frozenset(
    {
        "onabort", "onactivate", "onbegin", "onclick", "onend", "onerror",
        "onfocusin", "onfocusout", "onload", "onmousedown", "onmousemove",
        "onmouseout", "onmouseover", "onmouseup", "onrepeat", "onresize",
        "onscroll", "onunload", "onzoom",
    }
)
"""Scripting hooks; vecscript writes static graphics and rejects them."""

CSS_PROPERTIES: Final = frozenset({"font-variation-settings", "font-optical-sizing", "font-kerning",
                                    "font-variant-ligatures"})
"""CSS properties beyond SVG 1.1 that vecscript honors; elements keep them in the inline ``style``."""

SVG2_ATTRIBUTES: Final = frozenset({"paint-order"})
"""SVG 2 presentation attributes vecscript writes and draws (``paint-order`` in every export)."""

UNSUPPORTED_ATTRIBUTES: Final = EVENT_ATTRIBUTES | {"contentScriptType"}
KNOWN_ATTRIBUTES: Final = (CAMEL_CASE_ATTRIBUTES | PRESENTATION_ATTRIBUTES | PLAIN_ATTRIBUTES | CSS_PROPERTIES
                           | SVG2_ATTRIBUTES)
"""Every SVG 1.1 attribute name vecscript writes (web-only ones excluded), plus :data:`CSS_PROPERTIES` and
:data:`SVG2_ATTRIBUTES`."""

_CAMEL_LOOKUP: Final = {
    name.lower(): name for name in CAMEL_CASE_ATTRIBUTES
}


@lru_cache(maxsize=1024)
def svg_name(name: str) -> str:
    """Translate a Python keyword (``stroke_width``) into an SVG name.

    Trailing underscores are dropped (``class_``, ``in_``), ``xlink_`` and
    ``xml_`` become namespace prefixes, known camelCase attributes are
    restored, and remaining underscores become hyphens.

    Parameters
    ----------
    name : str
        Python keyword name.

    Returns
    -------
    str
        The SVG attribute name.

    See Also
    --------
    py_name : The inverse mapping.

    Examples
    --------
    >>> from vecscript.model.attributes import svg_name
    >>> svg_name("stroke_width")
    'stroke-width'
    >>> svg_name("view_box")
    'viewBox'
    >>> svg_name("xlink_href")
    'xlink:href'
    >>> svg_name("class_")
    'class'
    """
    name = name.rstrip("_")
    if ":" in name or name in CAMEL_CASE_ATTRIBUTES:
        return name
    for prefix in PREFIXES:
        if name.startswith(prefix + "_"):
            return f"{prefix}:{name[len(prefix) + 1:].replace('_', '-')}"
    compact = name.replace("_", "").lower()
    if compact in _CAMEL_LOOKUP:
        return _CAMEL_LOOKUP[compact]
    return name.replace("_", "-")


@lru_cache(maxsize=1024)
def py_name(name: str) -> str:
    """Translate an SVG attribute name into a Python keyword.

    Parameters
    ----------
    name : str
        SVG attribute name.

    Returns
    -------
    str
        A valid Python identifier; reserved words get a trailing underscore.

    See Also
    --------
    svg_name : The inverse mapping.

    Examples
    --------
    >>> from vecscript.model.attributes import py_name
    >>> py_name("viewBox")
    'view_box'
    >>> py_name("xlink:href")
    'xlink_href'
    >>> py_name("class")
    'class_'
    """
    if name in CAMEL_CASE_ATTRIBUTES:
        return "".join("_" + c.lower() if c.isupper() else c for c in name)
    py = name.replace(":", "_").replace("-", "_")
    return py + "_" if py in ("class", "in", "from") else py


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
