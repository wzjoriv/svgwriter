"""
Constants for the Excalidraw exporter and reader.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    from ....types import TextAnchor

__all__ = [
    "ARROWHEAD_KEYS",
    "SCENE_SHAPES",
    "ANCHORS", "ARROWHEADS", "ARROWHEAD_SIZE", "ASCENT", "CLIPBOARD_TYPE", "CURVE_SAMPLES", "CUSTOM_KEY", "DASHED",
    "DOTTED", "EXPORT_FAMILIES", "EXPORT_TOLERANCE", "FONTS", "FRAME_TYPES", "GENERATED_ID", "GENERATED_PREFIX",
    "GROUP_PREFIX", "LABEL_TOLERANCE", "LINE_HEIGHT", "MARKERS", "OPACITY_SCALE", "PAGE_KEY", "ROUNDNESS_ADAPTIVE",
    "ROUNDNESS_PROPORTIONAL", "ROUND_FRACTION", "ROUND_RADIUS", "SCENE_TYPE", "SOURCE", "TRANSPARENT",
]

TRANSPARENT: Final = "transparent"
SCENE_TYPE: Final = "excalidraw"
CLIPBOARD_TYPE: Final = "excalidraw/clipboard"
"""The ``type`` of the JSON Excalidraw copies to the clipboard: elements and files, no app state."""
FONTS: Final = {1: "Virgil, Segoe Print, cursive", 2: "Helvetica, Arial, sans-serif",
                3: "Cascadia Code, Consolas, monospace", 5: "Excalifont, Segoe Print, cursive",
                6: "Nunito, Arial, sans-serif", 7: "Lilita One, Arial, sans-serif",
                8: "Comic Shanns, Comic Sans MS, cursive"}
ANCHORS: Final[dict[str, TextAnchor]] = {"left": "start", "center": "middle", "right": "end"}
ROUND_RADIUS: Final = 32.0
"""Excalidraw's corner radius of a large rounded rectangle (``roundness`` type 3 without a ``value``)."""
ROUND_FRACTION: Final = 0.25
"""The share of its shorter side a small or proportionally rounded rectangle's corner radius is."""
ROUNDNESS_PROPORTIONAL: Final = 2
ROUNDNESS_ADAPTIVE: Final = 3
"""Excalidraw's ``roundness`` types: rounded lines and proportional corners, and adaptive corners."""
LINE_HEIGHT: Final = 1.25
ASCENT: Final = 0.8
ARROWHEAD_SIZE: Final = 16.0
"""How wide an arrowhead read from Excalidraw is, in page units, whatever the arrow's stroke width."""
OPACITY_SCALE: Final = 100.0
EXPORT_TOLERANCE: Final = 0.1
LABEL_TOLERANCE: Final = 0.2
"""Largest offset of a text's center from a shape's center, as a share of the shape's box, to be bound to it."""
CURVE_SAMPLES: Final = 5
"""Points a curved connector is written through; Excalidraw draws a smooth curve through them."""
DASHED: Final = (8.0, 8.0)
DOTTED: Final = (1.5, 6.0)
"""Excalidraw's dash and gap lengths of its dashed and dotted lines; the gap grows by the stroke width."""
SOURCE: Final = "vecscript"
PAGE_KEY: Final = "page"
"""The top-level scene entry where vecscript records the page size, so a scene reads back on its page."""
CUSTOM_KEY: Final = "vecscript"
"""The entry of an element's ``customData`` where vecscript keeps what Excalidraw has no field for (layer,
connector kind and ends)."""
GENERATED_ID: Final = "svgw{number}"
"""The id of a written element whose SVG element has none; reading leaves these ids out."""
GENERATED_PREFIX: Final = "svgw"
GROUP_PREFIX: Final = "group-"
"""Put before a group id read from Excalidraw that an element already has."""
FRAME_TYPES: Final = frozenset({"frame", "magicframe"})
EXPORT_FAMILIES: Final = {"mono": 3, "consolas": 3, "courier": 3, "cursive": 1, "comic": 8}
MARKERS: Final[dict[str, tuple[str, dict[str, Any]]]] = {
    "arrow": ("open_arrow", {}), "triangle": ("arrow", {}), "triangle_outline": ("hollow_arrow", {}),
    "dot": ("dot", {}), "circle": ("dot", {}), "circle_outline": ("ring", {}), "bar": ("bar", {}),
    "diamond": ("diamond", {}), "diamond_outline": ("hollow_diamond", {}), "crowfoot_one": ("bar", {}),
    "crowfoot_many": ("crow_foot", {}), "crowfoot_one_or_many": ("crow_foot", {"minimum": 1}),
}
"""The :mod:`vecscript.markers` marker (name and options) drawing each Excalidraw arrowhead."""
ARROWHEADS: Final = {"triangle": "triangle", "arrow": "arrow", "diamond": "diamond", "oval": "circle"}
"""The Excalidraw arrowhead of each line end a marker is recognized as (see ``head_kind``)."""

SCENE_SHAPES: Final = {"rect": "rectangle", "ellipse": "ellipse", "diamond": "diamond"}
"""The Excalidraw element type of each outline drawn natively."""
ARROWHEAD_KEYS: Final = {"marker-start": "startArrowhead", "marker-end": "endArrowhead"}
"""The Excalidraw arrowhead field of each marker property."""
