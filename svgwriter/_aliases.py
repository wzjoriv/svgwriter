"""
Lowercase aliases for the top-level element classes.

Filter primitives, the SVG-font elements and the rare or obsolete SVG elements are reached by their class names
under ``svg.elements`` only (``svg.elements.FeGaussianBlur``, ``svg.elements.Font``, ``svg.elements.AnimateColor``).
The animation elements SVG keeps (``animate``, ``animateTransform``, ``animateMotion``, ``set``, ``mpath``) are all
top-level names.

``svg.circle`` is ``svg.Circle``, ``svg.linear_gradient`` is
``svg.LinearGradient`` and so on: the same class under the SVG-flavored
snake_case spelling, for code that reads closer to the markup.

``filter`` and ``set`` shadow builtins, so they are attributes of the
package but left out of ``__all__``; ``from svgwriter import *`` will not
replace the builtins. ``svg.path`` is the ``Path`` element class and the way
to build paths (``svg.path().move_to(0, 0).line_to(5, 5)``); path data
(commands, parsing) lives in the ``svgwriter.model.pathdata`` sub-package.

Examples
--------
>>> import svgwriter as svg
>>> svg.circle is svg.Circle
True
>>> str(svg.circle(5, 5, 2, fill="red"))
'<circle cx="5" cy="5" r="2" fill="red"/>'
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .model.elements import (
    A,
    Circle,
    ClipPath,
    Defs,
    Desc,
    Ellipse,
    Filter,
    Group,
    Image,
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

if TYPE_CHECKING:
    from .model.elements import (
        Animate,
        AnimateMotion,
        AnimateTransform,
        MPath,
        Set,
        Text,
        TextPath,
        TSpan,
    )

__all__ = [
    "a",
    "animate",
    "animate_motion",
    "animate_transform",
    "circle",
    "clip_path",
    "defs",
    "desc",
    "ellipse",
    "group",
    "image",
    "line",
    "linear_gradient",
    "marker",
    "mask",
    "mpath",
    "path",
    "pattern",
    "polygon",
    "polyline",
    "radial_gradient",
    "rect",
    "set",
    "stop",
    "style_tag",
    "svg",
    "symbol",
    "text",
    "text_path",
    "title",
    "tspan",
    "use",
]

a = A
circle = Circle
clip_path = ClipPath
defs = Defs
desc = Desc
ellipse = Ellipse
filter = Filter
group = Group
image = Image
line = Line
linear_gradient = LinearGradient
marker = Marker
mask = Mask
path = Path
pattern = Pattern
polygon = Polygon
polyline = Polyline
radial_gradient = RadialGradient
rect = Rect
stop = Stop
style_tag = StyleTag
svg = Svg
symbol = Symbol
title = Title
use = Use

if TYPE_CHECKING:
    animate = Animate
    animate_motion = AnimateMotion
    animate_transform = AnimateTransform
    mpath = MPath
    set = Set  # noqa: A001
    tspan = TSpan
    text = Text
    text_path = TextPath

_LAZY: dict[str, str] = {
    "animate": "Animate",
    "animate_motion": "AnimateMotion",
    "animate_transform": "AnimateTransform",
    "mpath": "MPath",
    "set": "Set",
    "tspan": "TSpan",
    "text": "Text",
    "text_path": "TextPath",
}
"""Aliases of the text and animation classes, which load on first use."""


def __getattr__(name: str) -> Any:
    if name in _LAZY:
        from .model import elements

        value = globals()[name] = getattr(elements, _LAZY[name])
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


from ._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals(), _LAZY)
