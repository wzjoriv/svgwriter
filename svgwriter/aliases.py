"""
Lowercase aliases for the top-level element classes.

Filter primitives and the SVG-font elements are reached by their class names only (``svg.FeGaussianBlur``,
``svg.elements.Font``).

``svg.circle`` is ``svg.Circle``, ``svg.linear_gradient`` is
``svg.LinearGradient`` and so on: the same class under the SVG-flavoured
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

from .model.elements import (
    A,
    AltGlyph,
    AltGlyphDef,
    AltGlyphItem,
    Animate,
    AnimateColor,
    AnimateMotion,
    AnimateTransform,
    Circle,
    ClipPath,
    ColorProfile,
    Defs,
    Desc,
    Ellipse,
    Filter,
    GlyphRef,
    Group,
    Image,
    Line,
    LinearGradient,
    Marker,
    Mask,
    Metadata,
    MPath,
    Path,
    Pattern,
    Polygon,
    Polyline,
    RadialGradient,
    Rect,
    Set,
    Stop,
    StyleTag,
    Svg,
    Switch,
    Symbol,
    Text,
    TextPath,
    Title,
    TRef,
    TSpan,
    Use,
    View,
)

__all__ = [
    "a",
    "alt_glyph",
    "alt_glyph_def",
    "alt_glyph_item",
    "animate",
    "animate_color",
    "animate_motion",
    "animate_transform",
    "circle",
    "clip_path",
    "color_profile",
    "defs",
    "desc",
    "ellipse",
    "glyph_ref",
    "group",
    "image",
    "line",
    "linear_gradient",
    "marker",
    "mask",
    "metadata",
    "mpath",
    "path",
    "pattern",
    "polygon",
    "polyline",
    "radial_gradient",
    "rect",
    "stop",
    "style_tag",
    "svg",
    "switch",
    "symbol",
    "text",
    "text_path",
    "title",
    "tref",
    "tspan",
    "use",
    "view",
]

a = A
alt_glyph = AltGlyph
alt_glyph_def = AltGlyphDef
alt_glyph_item = AltGlyphItem
animate = Animate
animate_color = AnimateColor
animate_motion = AnimateMotion
animate_transform = AnimateTransform
circle = Circle
clip_path = ClipPath
color_profile = ColorProfile
defs = Defs
desc = Desc
ellipse = Ellipse
filter = Filter
glyph_ref = GlyphRef
group = Group
image = Image
line = Line
linear_gradient = LinearGradient
mpath = MPath
marker = Marker
mask = Mask
metadata = Metadata
path = Path
pattern = Pattern
polygon = Polygon
polyline = Polyline
radial_gradient = RadialGradient
rect = Rect
set = Set
stop = Stop
style_tag = StyleTag
svg = Svg
switch = Switch
symbol = Symbol
tref = TRef
tspan = TSpan
text = Text
text_path = TextPath
title = Title
use = Use
view = View


from ._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
