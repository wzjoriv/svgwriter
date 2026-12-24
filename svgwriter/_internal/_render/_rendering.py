"""
Tree rewrites that make a copy drawable by skia's SVG renderer, and the document ``viewBox`` mapping.
"""

from __future__ import annotations

import importlib
import math
from collections.abc import Callable
from typing import TYPE_CHECKING

from .._boxes import measured_box
from .._color._profiles import resolve_profiles
from .._constants import (
    COLOR_GLYPH_PROVIDER,
    CONTAINERS,
    NO_DECORATION,
    NONE,
    PRIMITIVE_PREFIX,
    TEXT_EFFECTS,
    VISIBILITY,
)
from .._generation import frozen_rules
from .._providers import provider
from .._tree import replace_in_parent
from ._conditions import apply_conditions
from ._instances import expand_uses
from ._keywords import resolve_colors, resolve_keywords
from ._layers import ancestry, drawable_order
from ._links import resolve_links
from ._markers import expand_markers
from ._paint_order import stroke_under_fill
from ._servers import resolve_servers
from ._stops import linear_rgb_stops
from ._tiles import user_space_patterns
from ._viewports import absolute_lengths, clip_images, flatten_viewports

if TYPE_CHECKING:
    from ...document import Document
    from ...model.attributes.viewbox import ViewBox
    from ...model.elements import Text
    from ...model.elements.core import Element
    from ...model.pathdata.data import BBox
    from ...model.transform.matrix import Matrix
    from ...ops._text_ops import GlyphBox

__all__ = [
    "drop_foreign",
    "leaf_visibility",
    "native_text",
    "expand_image_patterns",
    "outlined",
    "page_box",
    "expand_batches",
    "renderable_copy",
    "shapes_as_paths",
    "unfiltered_masks",
    "view_matrix",
    "void_filters",
]


def expand_image_patterns(root: Element) -> None:
    """Shapes filled with a pattern skia cannot paint (holding images, or with a ``viewBox``) become clipped tiles."""
    from ...model.elements import PathOperand, Pattern
    from .._tree import resolve

    for leaf in list(root.iter()):
        pattern = resolve(leaf, leaf.attributes.get("fill"), paint=True) if isinstance(leaf, PathOperand) else None
        if (isinstance(pattern, Pattern) and leaf.parent is not None
                and (pattern.get("viewBox") is not None or any(e.tag == "image" for e in pattern.iter()))):
            try:
                leaf.set("fill", pattern)
                replace_in_parent(leaf, leaf.expand_pattern())
            except (TypeError, ValueError):
                continue


def shapes_as_paths(root: Element) -> None:
    """Replace ``<ellipse>`` and ``<line>`` by equal ``<path>`` elements.

    Skia's SVG renderer paints gradients on both black. A line has no interior, so its path
    gets ``fill="none"`` (skia would paint the fill as a hairline).

    Parameters
    ----------
    root : Element
        A render copy; it is changed in place.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._render._rendering import shapes_as_paths
    >>> group = svg.group(svg.Line(0, 0, 5, 5, fill="red"))
    >>> shapes_as_paths(group)
    >>> group[0].tag, group[0].get("fill")
    ('path', 'none')
    """
    from ...model.elements.shapes import Ellipse, Line, Path

    for shape in [e for e in root.iter() if isinstance(e, (Ellipse, Line))]:
        parent = shape.parent
        if parent is None:
            continue
        path = Path(shape.local_outline())
        path.attributes.update((k, v) for k, v in shape.attributes.items() if k not in shape.geometry_attributes)
        if isinstance(shape, Line):
            path.attributes["fill"] = NONE
        index = parent.children.index(shape)
        parent.remove(shape)
        parent.insert(index, path)


def unfiltered_masks(root: Element) -> None:
    """Drop ``filter`` from every ``<mask>``: a mask is not rendered itself, so no filter applies to it."""
    for mask in [e for e in root.iter() if e.tag == "mask"]:
        mask.attributes.pop("filter", None)


def fixed_layouts(root: Element) -> None:
    """Turn layout groups into plain groups, so the copy keeps their placement while its text becomes paths."""
    from ...model.elements.structure import Group

    for element in root.iter():
        if element._arranges_children:
            element.__class__ = Group


def drop_foreign(root: Element) -> None:
    """Remove elements from other XML namespaces: they are not SVG, so nothing of them renders."""
    for element in [e for e in root.iter() if getattr(e, "namespace", None) is not None]:
        if element.parent is not None:
            element.parent.remove(element)


def void_filters(root: Element) -> None:
    """Hide elements whose ``filter`` names no ``<filter>`` or one without primitives: they render nothing."""
    from .._tree import resolve

    for element in list(root.iter()):
        value = element.attributes.get("filter")
        if value is None or str(value).strip() == NONE:
            continue
        target = resolve(element, value)
        if target is None or target.tag != "filter" or not any(
                not isinstance(child, str) and child.tag.startswith(PRIMITIVE_PREFIX) for child in target):
            element.attributes["display"] = NONE


def leaf_visibility(root: Element) -> None:
    """Move ``visibility`` from containers onto their children, which may override it (skia hides them all)."""
    for element in root.iter():
        if element.tag not in CONTAINERS or VISIBILITY not in element.attributes:
            continue
        value = element.attributes.pop(VISIBILITY)
        for child in element.children if element._arranges_children else element:  # a layout group's own iteration skips its background
            if not isinstance(child, str):
                child.attributes.setdefault(VISIBILITY, value)


def native_text(text: Text) -> bool:
    """Whether *text* can be drawn as real glyphs with the same look as its outlines.

    It can when it and its ancestors carry no filter or mask, every character is painted with a
    plain color (no gradient or pattern) and no decoration, and it holds no complex script (Arabic,
    Hebrew, ...), whose shaped glyphs are placed by their outlines.

    Parameters
    ----------
    text : Text
        A ``<text>`` element of a render copy (styles resolved).

    Returns
    -------
    bool
        True when real glyphs reproduce it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._render._rendering import native_text
    >>> native_text(svg.Text("hi", fill="red"))
    True
    >>> native_text(svg.Text("hi", filter="url(#blur)"))
    False
    """
    from ...model.attributes.cascade import computed
    from .._typography._shaping import shapes_script

    if shapes_script(text.text_content):
        return False
    node: Element | None = text
    while node is not None:
        if any(node.attributes.get(name) is not None for name in TEXT_EFFECTS):
            return False
        node = node.parent
    for source in {id(e): e for e in [text, *text.iter()]}.values():
        for name in ("fill", "stroke"):
            value = computed(source, name, "black" if name == "fill" else "none", [])
            svg_value = getattr(value, "svg_value", None)
            if "url(" in str(svg_value() if svg_value is not None else value):
                return False
        if str(computed(source, "text-decoration", "", [])).strip() not in NO_DECORATION:
            return False
    return True


def outlined(text: Text, boxes: list[GlyphBox] | None = None) -> Element:
    """*text* as a ``<g>`` of per-run outline paths (keeps its transform, clip and opacity).

    *boxes* are its glyph boxes when they are laid out already.
    """
    from ...model.elements.structure import Group

    runs = text._run_outlines(text.glyph_boxes() if boxes is None else boxes, color_glyphs=False)
    group = Group(*runs, id=text.id, transform=text.matrix)
    for name in ("clip-path", "mask", "filter", "opacity", "display", "visibility"):
        if text.has(name):
            group.attributes[name] = text.attributes[name]
    for run in runs:  # the group applies these once, over every run (and the whole text's box)
        for name in ("clip-path", "mask", "filter", "opacity"):
            if text.has(name):
                run.attributes.pop(name, None)
    return group


def expand_batches(root: Element, *, keep_shapes: bool = False) -> None:
    """Expand every compact batch under *root* into real elements (with *keep_shapes*, text batches only)."""
    from ...model.batch import Batch
    from ...model.elements import Text

    for batch in [e for e in root.iter() if isinstance(e, Batch) and e.compact]:
        if not keep_shapes or batch.item_type is Text:
            batch.expand()


def renderable_copy(root: Element, *, keep_text: Callable[[Text], bool] | None = None,
                    color_glyphs: bool = False, color_layers: bool = False, compact_batches: bool = False,
                    pad_spreads: bool = False) -> Element:
    """A copy of *root* with every ``<text>`` replaced by its glyph outlines.

    Skia's SVG renderer draws no text, so text is drawn as paths. Styles are resolved,
    local image links embedded and ellipses converted to paths on the copy.

    Parameters
    ----------
    root : Element
        The tree to copy; it is not modified.
    keep_text : callable, optional
        Texts it accepts stay ``<text>`` elements (to be drawn as real glyphs). Defaults to None,
        which outlines every text.
    color_glyphs : bool, optional
        Follow each outlined, rendered text that has color glyphs (emoji, which have no outline)
        with a copy kept as ``<text>``, from which a canvas draws just those glyphs. Defaults to False.
    color_layers : bool, optional
        Follow each text that has color glyphs with a ``<g>`` of their layers as shapes (paths and gradients;
        emoji that cannot be shapes, such as bitmap ones, are left out), for outputs that keep only outlines;
        see ``svgwriter.ops._text._emoji_layers.emoji_layers``. Defaults to False.
    compact_batches : bool, optional
        Leave compact batches of shapes as they are (their markup draws the same) instead of
        expanding them into elements; text batches always expand. Defaults to False.
    pad_spreads : bool, optional
        Unroll reflecting and repeating gradients into padded ones that draw the same (see
        ``padded_spreads``), so a canvas sees only stops. Defaults to False.

    Returns
    -------
    Element
        A render-ready copy.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._render._rendering import renderable_copy
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 5, 5)
    >>> renderable_copy(doc.root) is doc.root
    False
    """
    from ...model.attributes.cascade import resolve_styles
    from ...model.elements import Text
    from ._perspective import bake_tree

    copy = root.clone()
    expand_batches(copy, keep_shapes=compact_batches)
    fixed_layouts(copy)
    drop_foreign(copy)
    resolve_styles(copy)
    provider("css_filters").css_filters(copy)
    if color_layers:
        copy = importlib.import_module(COLOR_GLYPH_PROVIDER).emoji_layers(copy)
    apply_conditions(copy)
    expand_uses(copy)
    resolve_profiles(copy)
    resolve_keywords(copy)
    resolve_colors(copy)
    resolve_servers(copy)
    linear_rgb_stops(copy)
    absolute_lengths(copy)
    flatten_viewports(copy)
    clip_images(copy)
    resolve_links(copy)
    bake_tree(copy)
    shapes_as_paths(copy)
    unfiltered_masks(copy)
    leaf_visibility(copy)
    void_filters(copy)
    expand_image_patterns(copy)
    user_space_patterns(copy)
    expand_markers(copy)
    if pad_spreads:
        from ._spreads import padded_spreads

        padded_spreads(copy)
    if isinstance(copy, Text):
        if keep_text is not None and keep_text(copy):
            return copy
        boxes = copy.glyph_boxes()
        if color_glyphs and _has_color(boxes):
            from ...model.elements.structure import Group

            whole = Group(outlined(copy, boxes), _color_layer(copy))
        else:
            whole = outlined(copy, boxes)
        stroke_under_fill(whole)
        return whole
    rendered = {id(e) for e in drawable_order(copy)} if color_glyphs else set()
    with frozen_rules():  # swapping a text for its outlines leaves the sheets the other texts match alone
        for text in [e for e in copy.iter() if isinstance(e, Text)]:
            if keep_text is not None and keep_text(text):
                continue
            parent = text.parent
            assert parent is not None
            boxes = text.glyph_boxes()
            outline = outlined(text, boxes)
            index = parent.children.index(text)
            parent.remove(text)
            parent.insert(index, outline)
            if id(text) in rendered and _has_color(boxes):
                parent.insert(index + 1, _color_layer(text))
    stroke_under_fill(copy)
    return copy


def _has_color(boxes: list[GlyphBox]) -> bool:
    return any(box.color is not None for box in boxes)


def _color_layer(text: Text) -> Text:
    """*text* without its id, kept as ``<text>`` so its color glyphs are drawn over its outlines."""
    layer = text.clone()
    layer.attributes.pop("id", None)
    return layer


def view_matrix(document: Document, width: float, height: float, box: ViewBox | None = None) -> Matrix:
    """The ``viewBox`` mapping of *document* onto a *width* by *height* page, centered and uniformly scaled."""
    from ...model.transform.matrix import IDENTITY, Matrix

    box = box or document.root.view_box
    if box is None or not box.width or not box.height:
        return IDENTITY
    s = min(width / box.width, height / box.height)
    return (Matrix.translate((width - box.width * s) / 2, (height - box.height * s) / 2)
            @ Matrix.scale(s) @ Matrix.translate(-box.min_x, -box.min_y))


def page_box(document: Document, element: Element) -> tuple[BBox | None, float]:
    """The box of *element* on the page (ancestor transforms and ``viewBox`` applied) and its linear scale.

    Parameters
    ----------
    document : Document
        The document holding *element*.
    element : Element
        A sized element.

    Returns
    -------
    tuple of (BBox or None, float)
        The page box (None when the element has no size) and the square root
        of the page transform's determinant.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._render._rendering import page_box
    >>> doc = svg.Document(100, 100)
    >>> box = doc.add(svg.Group()).scale(2).add(svg.rect(1, 1, 4, 4))
    >>> page_box(doc, box)
    (BBox(x=2.0, y=2.0, width=8.0, height=8.0), 2.0)
    """
    from ...model.pathdata.data import BBox
    from ...ops._render import page_size

    with document._prepared():
        width, height = page_size(document)
        matrix = view_matrix(document, width, height) @ ancestry(element, document.root)[0]
    box = measured_box(element.local_bbox)  # type: ignore[attr-defined]
    scale = math.sqrt(abs(matrix.determinant))
    if box is None:
        return None, scale
    corners = [(box.x, box.y), (box.x + box.width, box.y), (box.x, box.y + box.height),
               (box.x + box.width, box.y + box.height)]
    return BBox.from_points(matrix.map(*corner) for corner in corners), scale
