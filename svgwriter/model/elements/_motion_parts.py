"""
The parts the reveal and stagger presets work on: contours, inked shapes, texts, subpaths and soft wipe masks.
"""

from __future__ import annotations

from copy import copy
from typing import TYPE_CHECKING, Any, cast

from ..._internal._constants import (
    CONTAINERS,
    CREATE_DRAW_SHARE,
    FOLLOWERS,
    ISOLATED_LAYERS,
    PART_LAYER,
    WIPE_PAD,
)
from ._motion_transform import timing
from .animation import Animate

if TYPE_CHECKING:
    from ...types import EaseLike
    from .core import Element
    from .text import Text

__all__ = ["accepted", "create_part", "ink", "longest_contour", "parts", "paths", "soft_window", "subpath_layers",
           "texts"]




def longest_contour(element: Element) -> float:
    from ...ops.measure import length

    outline = element.local_outline()  # type: ignore[attr-defined]
    return max((length(part) for part in outline.subpaths()), default=0.0)




def parts(element: Element) -> list[Element]:
    from .core import Element

    if element.tag in CONTAINERS:
        return [child for child in element.children if isinstance(child, Element)]
    return [element]


def ink(element: Element) -> tuple[bool, float]:
    """Give *element* a stroke to draw with (its fill, or black) when it has none; return (filled, fill opacity)."""
    fill = element.get("fill")
    filled = fill is None or str(fill) != "none"
    if element.get("stroke") in (None, "none"):
        element.set("stroke", fill if filled and fill is not None else "black")
    opacity = element.get("fill-opacity")
    return filled, 1.0 if opacity is None else float(opacity)


def texts(element: Element) -> list[Text]:
    """The ``<text>`` elements in *element* (itself included), without the layers their character ranges made.

    Layout groups are arranged first, so a text block has its lines.
    """
    from ..layout import settle

    settle(element)
    texts =[node for node in element.iter() if node.tag == "text"]
    layers = {id(layer) for text in texts for layer in text.__dict__.get(ISOLATED_LAYERS, {}).values()}
    return [cast("Text", text) for text in texts if id(text) not in layers and not text.__dict__.get(PART_LAYER)]


def paths(element: Element) -> list[Element]:
    """The ``<path>`` elements in *element* (itself included), without the layers a stagger made of them."""
    return [node for node in element.iter() if node.tag == "path" and not node.__dict__.get(PART_LAYER)]


def subpath_layers(path: Element) -> list[Element]:
    """Move each subpath of *path* onto a ``<path>`` of its own with the same style, placed right after it.

    *path* stays, hidden, so its geometry and id still answer; the layers draw it piece by piece.
    """
    from .shapes import Path

    pieces = path.local_outline().subpaths()  # type: ignore[attr-defined]
    keep = {key: value if isinstance(value, str) else copy(value) for key, value in path.attributes.items()
            if key not in ("id", "d")}
    layers = []
    for piece in pieces:
        layer = Path(str(piece), attrs=keep)
        vars(layer)[PART_LAYER] = True
        layers.append(layer)
    path.set("visibility", "hidden")
    parent = path.parent
    if parent is None:
        path.__dict__.setdefault(FOLLOWERS, []).extend(layers)
    else:
        at = parent.children.index(path) + 1
        for offset, layer in enumerate(layers):
            parent.insert(at + offset, layer)
    return layers


def accepted(element: Element) -> str:
    """How *element* can be staggered, for an error message."""
    kinds = ["'child'"]
    if any(True for _ in paths(element)):
        kinds.append("'subpath'")
    if any(node.tag == "text" for node in element.iter()):
        kinds += ["'letter'", "'word'", "'line'"]
    return f"<{element.tag}> staggers by {' or '.join(kinds)}"


def soft_window(box: Any, side: str, soft: float, out: bool, clock: dict[str, Any]) -> Element:
    """A ``<mask>`` over *box* whose gradient-painted shape sweeps in from *side* (grows, for the centre).

    The shape carries an opaque part as large as the box and a fading edge *soft* times the box's size;
    its gradient is in its own bounding box, so moving the shape (or growing the circle) moves the edge.
    """
    import math

    from .paint import LinearGradient, Mask, RadialGradient, Stop
    from .shapes import Circle, Rect

    def stops(solid: float) -> list[Stop]:
        return [Stop(offset=0, stop_color="white"), Stop(offset=round(solid, 6), stop_color="white"),
                Stop(offset=1, stop_color="white", stop_opacity=0)]

    def sweep(shape: Element, name: str, start: float, end: float) -> None:
        first, last = (end, start) if out else (start, end)
        shape.set(name, first)
        shape.append(Animate(attribute_name=name, from_=first, to=last, **clock))

    pad = max(box.width, box.height) * WIPE_PAD
    if side == "center":
        reach = math.hypot(box.width, box.height) / 2 + pad
        shape: Element = Circle(box.x + box.width / 2, box.y + box.height / 2, 0,
                                fill=RadialGradient(*stops(1 / (1 + soft))))
        sweep(shape, "r", 0, reach * (1 + soft))
    else:
        horizontal = side in ("left", "right")
        size = box.width if horizontal else box.height
        span, edge = size + 2 * pad, size * soft
        forward = side in ("left", "top")
        far = (1, 0) if horizontal else (0, 1)
        (x1, y1), (x2, y2) = ((0, 0), far) if forward else (far, (0, 0))
        paint = LinearGradient(*stops(span / (span + edge)), x1=x1, y1=y1, x2=x2, y2=y2)
        low = (box.x if horizontal else box.y) - pad
        if horizontal:
            shape = Rect(0, box.y - pad, span + edge, box.height + 2 * pad, fill=paint)
        else:
            shape = Rect(box.x - pad, 0, box.width + 2 * pad, span + edge, fill=paint)
        hidden, shown = (low - span - edge, low) if forward else (low + span, low - edge)
        sweep(shape, "x" if horizontal else "y", hidden, shown)
    return Mask(shape, mask_units="userSpaceOnUse", x=box.x - pad, y=box.y - pad,
                width=box.width + 2 * pad, height=box.height + 2 * pad)




def create_part(element: Element, length: float, paint: tuple[bool, float], duration: float, begin: float,
                freeze: bool,
            *, reverse: bool = False, ease: EaseLike | None = None) -> None:
    """Stroke drawn on (or off) by its dash offset, with the fill faded in after (or out before)."""
    filled, opacity = paint
    drawing = duration * CREATE_DRAW_SHARE if filled else duration
    dash = f"{length:.4g}"
    element.set("stroke-dasharray", f"{dash} {dash}")
    if not reverse or element.get("stroke-dashoffset") is None:
        element.set("stroke-dashoffset", 0 if reverse else dash)
    if reverse:
        stroke, fade = (0, dash, begin + duration - drawing), (opacity, 0, begin)
    else:
        stroke, fade = (dash, 0, begin), (0, opacity, begin + drawing)
        if filled:
            element.set("fill-opacity", 0)
    element.append(Animate(attribute_name="stroke-dashoffset", from_=stroke[0], to=stroke[1],
                           **timing(drawing, stroke[2], None, freeze, ease)))
    if filled:
        element.append(Animate(attribute_name="fill-opacity", from_=fade[0], to=fade[1],
                               **timing(duration - drawing, fade[2], None, freeze, ease)))

