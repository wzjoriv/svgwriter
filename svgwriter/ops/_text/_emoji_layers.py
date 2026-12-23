"""
Emoji drawn as shapes: next to their text for outputs that keep only outlines (plotters, CAD), and as filled
paths in page coordinates for vector formats without color fonts (TikZ).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, SupportsFloat, cast

from ..._internal._constants import NONE
from ..._internal._generation import frozen_rules

if TYPE_CHECKING:
    from ..._internal._flat._flatten import Item
    from ...document import Document
    from ...model.elements import Group, Text
    from ...model.elements.core import Element

__all__ = ["color_glyph_items", "emoji_layers", "text_emoji"]

_CARRIED = ("clip-path", "mask", "filter", "opacity", "display", "visibility")
"""Attributes of a text that its emoji layers take over, since they are drawn beside it rather than in it."""


def text_emoji(text: Text) -> Group | None:
    """The color glyphs of *text* as one ``<g>`` of editable layers, placed like the text; None without emoji.

    Each glyph's layers drawn in the text color take its run's fill (``currentColor`` through ``color``)
    and its fill opacity. The group carries the text's transform, clip, mask, filter and opacity. Emoji
    that cannot become shapes (bitmap glyphs, or any without fontTools, see
    :func:`~svgwriter._internal._typography._color_tables.drawn_as_shapes`) are left out; the caller reports them.

    Parameters
    ----------
    text : Text
        A text element.

    Returns
    -------
    Group or None
        The emoji layers in the text's parent coordinates.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops._text._emoji_layers import text_emoji
    >>> text_emoji(svg.Text("plain", x=0, y=10)) is None
    True
    """
    from ..._internal._typography._color_tables import drawn_as_shapes
    from ..._internal._typography._emoji import may_draw_color
    from ...model.attributes.cascade import computed
    from ...model.elements import Group
    from ...model.transform.matrix import Matrix
    from ._color_glyphs import color_group

    if not may_draw_color(text):
        return None
    boxes = [box for box in text.glyph_boxes()
             if box.color is not None and drawn_as_shapes(box.color.font.getTypeface(), box.color.glyphs)]
    if not boxes:
        return None
    layer = Group(transform=text.matrix)
    for name in _CARRIED:
        if text.has(name):
            layer.attributes[name] = text.attributes[name]
    for box in boxes:
        assert box.color is not None
        fill = computed(box.source, "fill", "black", [])
        writer = getattr(fill, "svg_value", None)
        written = str(writer() if writer is not None else fill)
        if written == NONE:
            continue
        glyph = color_group(box.color)
        glyph.transform = Matrix.translate(box.x, box.y) @ Matrix.rotate(box.angle)
        if "url(" not in written:
            glyph.set("color", fill)
        opacity = computed(box.source, "fill-opacity", None, [])
        if opacity is not None and float(cast("SupportsFloat | str", opacity)) != 1:
            glyph.set("opacity", opacity)
        layer.add(glyph)
    return layer if len(layer) else None


def emoji_layers(root: Element) -> Element:
    """Put each text's emoji, as shapes, right after the text; a lone text comes back in a ``<g>`` with them.

    Only emoji that can be drawn as shapes are added, as :func:`text_emoji` says.

    Parameters
    ----------
    root : Element
        A render copy, styles resolved; it is changed in place.

    Returns
    -------
    Element
        *root*, or a new group holding *root* and its emoji.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops._text._emoji_layers import emoji_layers
    >>> text = svg.Text("plain", x=0, y=10)
    >>> emoji_layers(text) is text
    True
    """
    from ...model.elements import Group, Text

    if isinstance(root, Text):
        layer = text_emoji(root)
        return root if layer is None else Group(root, layer)
    with frozen_rules():
        for text in [e for e in root.iter() if isinstance(e, Text)]:
            layer = text_emoji(text)
            parent = text.parent
            if layer is None or parent is None:
                continue
            parent.insert(parent.children.index(text) + 1, layer)
    return root


def color_glyph_items(document: Document, pixels_per_em: float) -> list[Item]:
    """Each emoji of *document* as filled paths in page coordinates, for vector formats without color fonts (TikZ).

    Emoji of COLR and SVG fonts become their layers (solid and gradient fills); bitmap emoji, and every
    emoji when fontTools is missing, become pixel cells (see
    :func:`~svgwriter._internal._typography._emoji.color_glyph_cells`).

    Parameters
    ----------
    document : Document
        The document.
    pixels_per_em : float
        Resolution of the pixel cells, in cells per font size.

    Returns
    -------
    list of Item
        Filled paths in page coordinates, in paint order.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops._text._emoji_layers import color_glyph_items
    >>> color_glyph_items(svg.Document(10, 10), 24)
    []
    """
    from ..._internal._flat._flatten import flatten
    from ..._internal._typography._color_tables import drawn_as_shapes
    from ..._internal._typography._emoji import color_glyph_boxes, pixel_cells, render_color_glyphs
    from ...model.attributes.cascade import computed
    from .._render import page_size
    from ._color_glyphs import color_group

    boxes = list(color_glyph_boxes(document))
    if not boxes:
        return []
    with document._prepared():
        width, height = page_size(document)
    page = type(document)(width, height)
    pictures = []
    for box, matrix, alpha in boxes:
        assert box.color is not None
        if not drawn_as_shapes(box.color.font.getTypeface(), box.color.glyphs):
            pixels, grid = render_color_glyphs(box.color, alpha, pixels_per_em)
            pictures.append((pixels, matrix @ grid))
            continue
        fill = computed(box.source, "fill", "black", [])
        writer = getattr(fill, "svg_value", None)
        written = str(writer() if writer is not None else fill)
        glyph = color_group(box.color, "black" if "url(" in written else written)
        glyph.transform = matrix
        if alpha != 1:
            glyph.set("opacity", alpha)
        page.add(glyph)
    items = flatten(page, color_glyphs=False).items if len(page.root) else []
    return items + pixel_cells(pictures)
