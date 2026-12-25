"""
Raster painting: the canvas, paint layers, element painting and native text drawing.
"""

from __future__ import annotations

from ._canvas import make_surface, paint_svg, read_pixels
from ._layers import concealed, draw_image, hidden, layers, local_box, referenced, skia_matrix
from ._markup import layer_markup, layer_pass, lifted
from ._native_text import draw_text
from ._painting import paint_tree, render_tree
from ._shapes import paint_shapes

__all__ = [
    "concealed",
    "draw_image",
    "draw_text",
    "hidden",
    "layer_markup",
    "layer_pass",
    "layers",
    "lifted",
    "local_box",
    "make_surface",
    "paint_shapes",
    "paint_svg",
    "paint_tree",
    "read_pixels",
    "referenced",
    "render_tree",
    "skia_matrix",
]
