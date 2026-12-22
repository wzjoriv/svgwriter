"""
Emoji drawn as shapes next to their text, for outputs that keep only outlines (plotters, CAD, TikZ).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, SupportsFloat, cast

from .._constants import NONE
from .._generation import frozen_rules

if TYPE_CHECKING:
    from ...model.elements import Group, Text
    from ...model.elements.core import Element

__all__ = ["emoji_layers", "text_emoji"]

_CARRIED = ("clip-path", "mask", "filter", "opacity", "display", "visibility")
"""Attributes of a text that its emoji layers take over, since they are drawn beside it rather than in it."""


def text_emoji(text: Text) -> Group | None:
    """The color glyphs of *text* as one ``<g>`` of editable layers, placed like the text; None without emoji.

    Each glyph's layers drawn in the text color take its run's fill (``currentColor`` through ``color``)
    and its fill opacity. The group carries the text's transform, clip, mask, filter and opacity.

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
    >>> from svgwriter._internal._render._emoji_layers import text_emoji
    >>> text_emoji(svg.Text("plain", x=0, y=10)) is None
    True
    """
    from ...model.attributes.cascade import computed
    from ...model.elements import Group
    from ...model.transform.matrix import Matrix
    from .._typography._color_glyphs import color_group
    from .._typography._emoji import may_draw_color

    if not may_draw_color(text):
        return None
    boxes = [box for box in text.glyph_boxes() if box.color is not None]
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
    >>> from svgwriter._internal._render._emoji_layers import emoji_layers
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
