"""
Flatten a document into filled and stroked paths in page coordinates for simple vector formats.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

from .._boxes import measured_box
from .._constants import (
    DEFAULT_MITER,
    DROPPED_EFFECTS,
    EFFECT_FREE,
    LAYER_SEPARATOR,
    MAX_SEGMENTS,
    NONE,
    UNSHAPED_EMOJI_BITMAP,
    UNSHAPED_EMOJI_NO_FONTTOOLS,
)
from .._losses import lost
from .._tree import ancestors
from ._paints import _paint, _shading
from ._patterns import _ancestry, _expand_patterns
from ._text_runs import TextRun

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from ...document import Document
    from ...model.color.color import Color
    from ...model.elements.core import Element
    from ...model.pathdata.data import PathData
    from ._paints import Shading

__all__ = ["Item", "LayerRef", "Point", "Scene", "flatten", "polylines", "stroke_area", "to_cubic"]

Point = tuple[float, float]


@dataclass(frozen=True)
class LayerRef:
    """The :class:`~vecscript.Layer` an item sits in, for formats with named layers.

    Attributes
    ----------
    name : str
        The layer's name; a layer inside layers joins the names outermost first with ``"/"``
        (``"Outer/Inner"``). An unnamed layer is called by its ``id``, else ``"Layer N"``.
    visible : bool
        Whether the layer and every layer around it are visible.
    locked : bool
        Whether the layer or a layer around it is locked.
    operation : {"cut", "draw"} or None
        The operation of the innermost layer around the item that has one (``vs.Layer(operation=)``).

    See Also
    --------
    Item : Carries the reference.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript._internal._flat._flatten import flatten
    >>> doc = vs.Document(10, 10)
    >>> _ = doc.add(vs.Layer(vs.Rect(0, 0, 5, 5), label="Cut", locked=True))
    >>> flatten(doc).items[0].layer
    LayerRef(name='Cut', visible=True, locked=True, operation=None)
    """

    name: str
    visible: bool = True
    locked: bool = False
    operation: str | None = None


@dataclass
class Item:
    """One painted path: geometry in page units plus solid paints.

    Attributes
    ----------
    data : PathData
        Outline in page coordinates.
    fill, stroke : Color or None
        Solid paints; None means no paint.
    fill_opacity, stroke_opacity : float
        Opacity of each paint, group opacity included.
    evenodd : bool
        Whether the fill uses the even-odd rule.
    stroke_width : float
        Stroke width in page units.
    linecap, linejoin : str
        ``stroke-linecap`` and ``stroke-linejoin`` values.
    miter_limit : float
        ``stroke-miterlimit``.
    dashes : tuple of float
        Dash lengths in page units; empty for a solid stroke.
    dash_offset : float
        ``stroke-dashoffset`` in page units.
    shading : Shading or None
        The gradient behind the fill, for formats that can write gradients.
    stroke_shading : Shading or None
        The gradient behind the stroke, for formats that can write gradient lines.
    link : str or None
        The ``href`` of the nearest enclosing ``<a>``, for formats that keep links.
    source : Element or None
        The element painted, in the flattening's copy of the tree (its
        ancestors and attributes intact), for formats that keep animation.
    layer : LayerRef or None
        The innermost :class:`~vecscript.Layer` around the element; None outside every layer.

    See Also
    --------
    flatten : Produce items from a document.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript._internal._flat._flatten import flatten
    >>> doc = vs.Document(10, 10)
    >>> _ = doc.rect(0, 0, 10, 10, fill="red")
    >>> item = flatten(doc).items[0]
    >>> item.fill.hex, item.stroke
    ('#ff0000', None)
    """

    data: PathData
    fill: Color | None
    fill_opacity: float
    evenodd: bool
    stroke: Color | None
    stroke_opacity: float
    stroke_width: float
    linecap: str
    linejoin: str
    miter_limit: float
    dashes: tuple[float, ...]
    dash_offset: float = 0.0
    shading: Shading | None = None
    stroke_shading: Shading | None = None
    link: str | None = None
    source: Element | None = field(default=None, compare=False, repr=False)
    layer: LayerRef | None = None


@dataclass
class Scene:
    """The flattened page: size in user units and its items in paint order.

    Attributes
    ----------
    width, height : float
        Page size in user units.
    items : list of Item
        Painted paths, first painted first.
    texts : list of TextRun
        Text runs when flattening with ``text=True``; empty otherwise.
    skipped : list of str
        Descriptions of elements that could not be represented.
    images : list of (int, Image, Matrix)
        With ``"image"`` in ``handled``: each embedded image, the number of items painted before it and
        the matrix from its pixel grid to the page, in paint order.
    layers : list of LayerRef
        Every :class:`~vecscript.Layer` in the document, empty and hidden ones included, in document order.
    fallbacks : frozenset of int
        ``id`` of each image in :attr:`images` that stands in for an element with a filter or mask
        (flattening with ``effect_scale``).
    text_at : list of int
        Flattening with ``keep_text``: for each run in :attr:`texts`, the number of items painted before it.
    clips : dict of int to PathData
        Flattening with ``native_clips``: the clip region in page coordinates of each clipped element drawn
        (by ``id()`` of the item's :attr:`Item.source`, the ``<image>`` or the ``<text>``); elements with the
        same clips share one region object, so consecutive items can share one clip.

    See Also
    --------
    flatten : Produce a scene from a document.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript._internal._flat._flatten import flatten
    >>> scene = flatten(vs.Document(10, 5))
    >>> (scene.width, scene.height, scene.items)
    (10.0, 5.0, [])
    """

    width: float
    height: float
    items: list[Item]
    skipped: list[str]
    texts: list[TextRun] = field(default_factory=list)
    images: list[tuple[int, Any, Any]] = field(default_factory=list)
    layers: list[LayerRef] = field(default_factory=list)
    fallbacks: frozenset[int] = frozenset()
    text_at: list[int] = field(default_factory=list)
    clips: dict[int, PathData] = field(default_factory=dict)

    def painted(self) -> Iterator[Item | tuple[Any, Any]]:
        """Items and ``(image, matrix)`` pairs in paint order."""
        for entry in self.painted_with_text():
            if not isinstance(entry, TextRun):
                yield entry

    def painted_with_text(self) -> Iterator[Item | tuple[Any, Any] | TextRun]:
        """Items, ``(image, matrix)`` pairs and (flattening with ``keep_text``) text runs in paint order."""
        inserted = sorted([(at, order, (image, matrix)) for order, (at, image, matrix) in enumerate(self.images)]
                          + [(at, len(self.images) + order, run)
                             for order, (at, run) in enumerate(zip(self.text_at, self.texts, strict=False))],
                          key=lambda entry: (entry[0], entry[1]))
        pending = iter(inserted)
        entry = next(pending, None)
        for index, item in enumerate([*self.items, None]):
            while entry is not None and entry[0] <= index:
                yield entry[2]
                entry = next(pending, None)
            if item is not None:
                yield item


def to_cubic(data: PathData) -> list[tuple[str, tuple[float, ...]]]:
    """``M``/``L``/``C``/``Z`` operations (quadratics and arcs converted) for PostScript-like targets.

    Parameters
    ----------
    data : PathData
        The outline to convert.

    Returns
    -------
    list of (str, tuple of float)
        Each operation letter with its absolute coordinates.

    See Also
    --------
    flatten : Build the items whose data this converts.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript._internal._flat._flatten import to_cubic
    >>> to_cubic(vs.PathData("M0 0 L10 0 Z"))
    [('M', (0.0, 0.0)), ('L', (10.0, 0.0)), ('Z', ())]
    """
    from ...model.pathdata.commands import ClosePath, CurveTo, LineTo, MoveTo, QuadTo
    from ...ops import from_skia, to_skia

    ops: list[tuple[str, tuple[float, ...]]] = []
    current = (0.0, 0.0)
    for command in from_skia(to_skia(data)):
        if isinstance(command, MoveTo):
            current = (command.x, command.y)
            ops.append(("M", current))
        elif isinstance(command, LineTo):
            current = (command.x, command.y)
            ops.append(("L", current))
        elif isinstance(command, QuadTo):
            (x0, y0), (qx, qy), (x, y) = current, (command.x1, command.y1), (command.x, command.y)
            ops.append(("C", (x0 + 2 / 3 * (qx - x0), y0 + 2 / 3 * (qy - y0),
                              x + 2 / 3 * (qx - x), y + 2 / 3 * (qy - y), x, y)))
            current = (x, y)
        elif isinstance(command, CurveTo):
            ops.append(("C", (command.x1, command.y1, command.x2, command.y2, command.x, command.y)))
            current = (command.x, command.y)
        elif isinstance(command, ClosePath):
            ops.append(("Z", ()))
    return ops


def _number(element: Element, name: str, default: float, rules: list) -> float:
    from ...model.attributes.cascade import computed
    from ...model.units.lengths import Length

    value = computed(element, name, default, rules)
    try:
        return float(Length.from_string(value).to_user_units())
    except (TypeError, ValueError):
        return default


def _hidden(leaf: Element, root: Element, *, hidden_layers: bool = False) -> bool:
    from ...model.attributes.cascade import computed
    from ...model.elements.structure import Layer

    node: Element | None = leaf
    while node is not None and node is not root:
        if str(node.get("display", "")) == NONE and not (hidden_layers and isinstance(node, Layer)):
            return True
        node = node.parent
    return str(computed(leaf, "visibility", "visible")) in ("hidden", "collapse")


def _layer_refs(root: Element) -> dict[int, LayerRef]:
    """Each :class:`~vecscript.Layer` under *root* (by ``id()``) with its full name and effective state."""
    from ...model.elements.structure import Layer

    refs: dict[int, LayerRef] = {}
    count = 0
    for element in root.iter():
        if not isinstance(element, Layer):
            continue
        count += 1
        own = element.label or str(element.get("id") or "") or f"Layer {count}"
        outer = next((refs[id(node)] for node in ancestors(element) if id(node) in refs), None)
        refs[id(element)] = LayerRef(
            name=f"{outer.name}{LAYER_SEPARATOR}{own}" if outer else own,
            visible=element.visible and (outer is None or outer.visible),
            locked=element.locked or (outer is not None and outer.locked),
            operation=element.operation or (outer.operation if outer else None),
        )
    return refs


def _layer_of(leaf: Element, refs: dict[int, LayerRef]) -> LayerRef | None:
    return next((refs[id(node)] for node in ancestors(leaf) if id(node) in refs), None) if refs else None


def _effects_and_link(leaf: Element, root: Element) -> tuple[list[tuple[str, int]], str | None]:
    """The masks and filters on *leaf* or its ancestors (dropped by flattening), each with the outermost element
    that has it, and the link."""
    dropped: dict[str, int] = {}
    link: str | None = None
    node: Element | None = leaf
    while node is not None and node is not root:
        dropped |= {name: id(node) for name, attributes in DROPPED_EFFECTS.items()
                    if any(node.get(a) for a in attributes)}
        if link is None and node.tag == "a":
            link = str(node.get("href") or node.get("xlink:href") or "") or None
        node = node.parent
    return list(dropped.items()), link


def _effects_as_images(root: Element, scale: float, editable_text: tuple[type, ...] = ()) -> frozenset[int]:
    """Replace each outermost element with a filter or mask by an ``<image>`` of how it looks, returning the pictures' ids.

    With *editable_text* (the element classes that draw), the texts under the effect stay text: the
    picture leaves them out, and they follow it in place (inherited styles and transforms kept) without
    the effect."""
    effects = [attribute for attributes in DROPPED_EFFECTS.values() for attribute in attributes]
    pictures: set[int] = set()
    for element in list(root.iter()):
        if element is root or element.parent is None or not any(element.get(name) for name in effects):
            continue
        if any(node.tag in EFFECT_FREE for node in ancestors(element)):
            continue
        texts = ([node for node in element.iter() if node.tag == "text" and node.get("display") != "none"]
                 if editable_text else [])
        if texts:
            _hide(texts)
            if not _has_drawing(element, editable_text):
                _keep_only(element, texts, effects)
                continue
        try:
            picture = element.to_image(scale=scale)  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001 - what cannot be rendered keeps its effect dropped, as before
            if texts:
                _keep_only(element, texts, effects)
            continue
        parent = element.parent
        parent.insert(parent.children.index(element), picture)
        if texts:
            _keep_only(element, texts, effects)
        else:
            parent.remove(element)
        pictures.add(id(picture))
    lost("element with filters or masks drawn as an image (fallback='drop' keeps it as shapes)",
         "elements with filters or masks drawn as images (fallback='drop' keeps them as shapes)", len(pictures))
    return frozenset(pictures)


def _hide(texts: list[Element]) -> None:
    for node in texts:
        node.set("display", "none")


def _has_drawing(element: Element, drawable: tuple[type, ...]) -> bool:
    """Whether *element* draws anything besides hidden text: an instance of *drawable* shown."""
    return any(isinstance(node, drawable) and node.get("display") != "none"
               and not any(parent.tag == "text" for parent in ancestors(node))
               for node in element.iter() if node.tag != "text")


def _keep_only(element: Element, texts: list[Element], effects: list[str]) -> None:
    """Leave only *texts* drawn in *element*, shown again, and drop the effects on the way to them."""
    keep = {id(node) for text in texts for node in (text, *ancestors(text))}
    inside = {id(node) for text in texts for node in text.iter()}
    for node in list(element.iter()):
        if id(node) in inside:
            continue
        if id(node) not in keep:
            node.set("display", "none")
            continue
        for name in effects:
            if node.get(name):
                node.set(name, None)
    for text in texts:
        text.set("display", None)


def _effect_texts(root: Element) -> int:
    """How many ``<text>`` elements carry a filter or mask, themselves or through an ancestor (text written
    as real text loses it)."""
    effects = [attribute for attributes in DROPPED_EFFECTS.values() for attribute in attributes]
    return sum(1 for element in root.iter() if element.tag == "text" and any(
        node.get(name) for node in (element, *ancestors(element)) for name in effects))


def flatten(document: Document, *, handled: frozenset[str] = frozenset(), text: bool = False,
            color_glyphs: bool = True, effect_scale: float | None = None, hidden_layers: bool = False,
            keep_text: Callable[[Any], bool] | None = None, patterns: bool = True,
            native_clips: bool = False) -> Scene:
    """Reduce *document* to :class:`Item` paths in its user space (``viewBox`` applied).

    Parameters
    ----------
    document : Document
        The document to flatten.
    text : bool, optional
        Leave ``<text>`` out of the outlines and return it as :attr:`Scene.texts`
        runs, for formats that write real text. With ``keep_text``, it keeps text editable: text under a
        filter or mask stays text without the effect (reported) instead of going into the effect's
        picture, and runs are not split where the renderer's font changes (the format picks its own
        fallback fonts). Defaults to False.
    handled : frozenset of str, optional
        Tags the caller draws itself (``{"image"}`` for formats that embed
        pictures), left out of the warning. Defaults to an empty set.
    color_glyphs : bool, optional
        Draw emoji: outlined text is followed by its color glyphs' layers as shapes (paths with solid and
        gradient fills), and text runs keep them. False leaves them out when the caller places them itself,
        see :func:`~vecscript.ops._text._emoji_layers.color_glyph_items`. Emoji that cannot be drawn as
        shapes (bitmap fonts such as Apple Color Emoji, or any emoji without fontTools) are left out of
        the outlines with a loss warning that says why. Defaults to True.
    effect_scale : float, optional
        Draw each element with a filter or mask as a picture of how it looks, at this many pixels per user unit,
        instead of dropping the effect (for callers that embed images). Defaults to None (effects dropped).
    hidden_layers : bool, optional
        Keep the content of hidden :class:`~vecscript.Layer` elements (their :attr:`Item.layer` says
        they are hidden), for formats that store hidden layers. Defaults to False (hidden layers left out).
    keep_text : callable, optional
        Texts of the render tree it accepts become :attr:`Scene.texts` runs in paint order
        (:attr:`Scene.text_at`), each with the font the renderer uses; the rest are outlined like
        shapes. Unlike ``text`` alone, text reached through ``<use>`` is placed as drawn, and text under a
        filter or mask goes into the effect's picture unless ``text`` is also set. Defaults to None.
    patterns : bool, optional
        Expand pattern fills into their tiles cut to the outline; False leaves them as one item (for
        callers that paint patterns themselves from :attr:`Item.source`). Defaults to True.
    native_clips : bool, optional
        Leave outlines whole and give each clipped element's clip region in :attr:`Scene.clips`, for formats that
        clip natively (strokes, text and images then clip exactly). Defaults to False: every outline is cut
        to the clip paths on it and on its ancestors.

    Returns
    -------
    Scene
        The page size and the painted paths.

    Warns
    -----
    vecscript.errors.ExportLossWarning
        When elements cannot be represented and are skipped (joined into the export's one report).

    See Also
    --------
    to_cubic : Convert an item's outline for PostScript-like targets.

    Notes
    -----
    Gradients become their average color along the axis (with the gradient kept in
    :attr:`Item.shading`), patterns are expanded into their tiles and markers
    into shapes; images, masks and filters are not represented and are listed in ``skipped``.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript._internal._flat._flatten import flatten
    >>> doc = vs.Document(10, 10)
    >>> _ = doc.rect(0, 0, 10, 10, fill="red")
    >>> scene = flatten(doc)
    >>> len(scene.items), scene.skipped
    (1, [])
    """
    from ...model.attributes.cascade import computed
    from ...model.attributes.rules import rules_of
    from ...model.elements import Image, PathOperand, Text
    from ...ops._render import page_size
    from .._render._layers import ancestry, drawable_order, image_matrix
    from .._render._perspective import drawn_flat
    from .._render._rendering import expand_batches, renderable_copy, view_matrix

    with document._prepared():
        width, height = page_size(document)
        view = view_matrix(document, width, height)
        source = document.root
        if text:
            lost("text effect dropped (the text stays editable)", "text effects dropped (the text stays editable)",
                 _effect_texts(source))
        if text and keep_text is None:
            source = source.clone()
            expand_batches(source, keep_shapes=True)
            for element in [e for e in source.iter() if e.tag == "text" and drawn_flat(e)]:
                if element.parent is not None:
                    element.parent.remove(element)
        layers = color_glyphs and not text and keep_text is None and _has_emoji(document)
        root = renderable_copy(source, keep_text=keep_text, pad_spreads=True, color_layers=layers)
        drawable = (PathOperand, Image) if text else ()
        fallbacks = (_effects_as_images(root, effect_scale, drawable) if effect_scale and "image" in handled
                     else frozenset())
        if patterns:
            _expand_patterns(root)
    rules = rules_of(root)
    items: list[Item] = []
    skipped: list[str] = []
    effect_owners: dict[str, set[int]] = {}
    images: list[tuple[int, Any, Any]] = []
    texts: list[Any] = []
    text_at: list[int] = []
    kept: list[tuple[Any, int]] = []
    refs = _layer_refs(root)
    regions = _ClipRegions(root, view, PathOperand)
    clips: dict[int, PathData] = {}
    for leaf in drawable_order(root):
        if _hidden(leaf, root, hidden_layers=hidden_layers):
            continue
        region = regions.of(leaf, own=native_clips) if native_clips else None
        if region is not None:
            clips[id(leaf)] = region
        if isinstance(leaf, Image) and "image" in handled:
            if leaf.has_pixels:
                images.append((len(items), leaf, view @ ancestry(leaf, root)[0] @ image_matrix(leaf)))
            continue
        if keep_text is not None and isinstance(leaf, Text):
            kept.append((leaf, len(items)))
            continue
        if not isinstance(leaf, PathOperand):
            skipped.append(f"<{leaf.tag}>")
            continue
        try:
            outline = _unclipped(leaf)
        except TypeError as exc:
            skipped.append(str(exc))
            continue
        inherited, opacity = _ancestry(leaf, root)
        dropped, link = _effects_and_link(leaf, root)
        for name, owner in dropped:
            effect_owners.setdefault(name, set()).add(owner)
        matrix = view @ inherited
        opacity *= float(leaf.get("opacity", 1.0))
        stretch = math.sqrt(abs((matrix @ leaf.matrix).determinant)) or 1.0
        dashes = computed(leaf, "stroke-dasharray", NONE, rules)
        data = outline.transformed(matrix)
        around = None if native_clips else regions.of(leaf, own=True)
        item = Item(
            data=data,
            fill=_paint(leaf, "fill", "black", rules),
            fill_opacity=opacity * _number(leaf, "fill-opacity", 1.0, rules),
            evenodd=str(computed(leaf, "fill-rule", "nonzero", rules)) == "evenodd",
            stroke=_paint(leaf, "stroke", NONE, rules),
            stroke_opacity=opacity * _number(leaf, "stroke-opacity", 1.0, rules),
            stroke_width=_number(leaf, "stroke-width", 1.0, rules) * stretch,
            linecap=str(computed(leaf, "stroke-linecap", "butt", rules)),
            linejoin=str(computed(leaf, "stroke-linejoin", "miter", rules)),
            miter_limit=_number(leaf, "stroke-miterlimit", DEFAULT_MITER, rules),
            dashes=() if str(dashes) == NONE else tuple(
                v * stretch for v in (float(p) for p in str(dashes).replace(",", " ").split())),
            dash_offset=_number(leaf, "stroke-dashoffset", 0.0, rules) * stretch,
            shading=_shading(leaf, matrix @ leaf.matrix, rules),
            stroke_shading=_shading(leaf, matrix @ leaf.matrix, rules, "stroke"),
            link=link,
            source=leaf,
            layer=_layer_of(leaf, refs),
        )
        items += [item] if around is None else _clipped(item, around)
    if kept:
        from ._text_runs import runs_of

        with document._prepared():
            for leaf, at in kept:
                placement, opacity = ancestry(leaf, root)
                runs = runs_of(leaf, view @ placement, opacity, rules, color_glyphs=color_glyphs, fonts=not text)
                texts += runs
                text_at += [at] * len(runs)
    if layers:
        _report_unshaped(document)
    skipped += sorted(effect_owners)
    _report(skipped, effect_owners, handled)
    if text and keep_text is None:
        from ._text_runs import text_runs

        texts = text_runs(document, color_glyphs=color_glyphs)
    return Scene(width, height, items, skipped, texts, images, list(refs.values()), fallbacks, text_at, clips)


class _ClipRegions:
    """The clip regions of a render tree in page coordinates, worked out once per element and shared."""

    def __init__(self, root: Element, view: Any, shapes: type) -> None:
        self.root = root
        self.view = view
        self.shapes = shapes
        self.placed: dict[int, Any] = {}
        self.regions: dict[int, PathData | None] = {}

    def of(self, element: Element, *, own: bool) -> PathData | None:
        """The region the clip paths of *element*'s ancestors (and its own, with *own*) leave, or None."""
        parent = element.parent
        around = self._region(parent) if parent is not None and parent is not self.root else None
        if not own:
            return around
        clip = self._clip(element)
        return around if clip is None else clip if around is None else _cut(clip, around)

    def _region(self, node: Element) -> PathData | None:
        if id(node) not in self.regions:
            parent = node.parent
            around = self._region(parent) if parent is not None and parent is not self.root else None
            clip = self._clip(node)
            self.regions[id(node)] = around if clip is None else clip if around is None else _cut(clip, around)
        return self.regions[id(node)]

    def _clip(self, node: Element) -> PathData | None:
        """*node*'s own clip path in page coordinates, or None."""
        from .._tree import clip_outline

        if node.attributes.get("clip-path") in (None, NONE):
            return None
        local = _group_clip(node) if self._bounding_box_units(node) else clip_outline(node)
        return None if local is None else local.transformed(self._placed(node))

    def _placed(self, node: Element) -> Any:
        """The matrix from *node*'s user space (its own transform applied) to the page."""
        from .._render._layers import ancestry

        if id(node) not in self.placed:
            self.placed[id(node)] = self.view @ ancestry(node, self.root)[0]
        return self.placed[id(node)]

    def _bounding_box_units(self, node: Element) -> bool:
        """Whether *node* is a container whose clip path is in ``objectBoundingBox`` units."""
        from .._tree import resolve

        clip = resolve(node, node.attributes.get("clip-path"))
        return (clip is not None and not isinstance(node, self.shapes)
                and str(clip.get("clipPathUnits", "userSpaceOnUse")) == "objectBoundingBox")


def _group_clip(node: Element) -> PathData | None:
    """A container's ``objectBoundingBox`` clip path, laid over the box of what it holds."""
    from .._tree import resolve

    clip = resolve(node, node.attributes.get("clip-path"))
    box = measured_box(getattr(node, "local_bbox", None))
    if clip is None or box is None:
        return None
    return clip.outline().transformed(  # type: ignore[attr-defined]
        f"matrix({box.width!r} 0 0 {box.height!r} {box.x!r} {box.y!r})")


def _cut(data: PathData, region: PathData) -> PathData:
    from .._providers import provider

    return provider("boolean").intersection(data, region)


def _clipped(item: Item, region: PathData) -> list[Item]:
    """*item* cut to the clip *region*; the stroke of an open path, which encloses no area to cut, is cut as the
    outline it paints."""
    pieces = [piece for piece in item.data.subpaths() if len(piece) > 1]
    if item.stroke is None or all(str(piece).rstrip().upper().endswith("Z") for piece in pieces):
        return [replace(item, data=_cut(item.data, region))]
    painted = [replace(item, data=_cut(item.data, region), stroke=None)] if item.fill is not None else []
    return [*painted, replace(item, data=_cut(stroke_area(item), region), fill=item.stroke,
                              fill_opacity=item.stroke_opacity, evenodd=False, shading=item.stroke_shading,
                              stroke=None, stroke_shading=None, dashes=(), dash_offset=0.0)]


def stroke_area(item: Item) -> PathData:
    """The area *item*'s stroke paints, dashes included, in page coordinates.

    Parameters
    ----------
    item : Item
        A flattened item with a stroke.

    Returns
    -------
    PathData
        The stroke as an outline to fill.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript._internal._flat._flatten import flatten, stroke_area
    >>> doc = vs.Document(20, 20)
    >>> _ = doc.line(0, 10, 20, 10, stroke="black", stroke_width=2)
    >>> stroke_area(flatten(doc).items[0]).bbox
    BBox(x=0.0, y=9.0, width=20.0, height=2.0)
    """
    from .._providers import provider

    data = provider("path_effects").dash(item.data, *item.dashes, offset=item.dash_offset) if item.dashes else item.data
    cap = item.linecap if item.linecap in ("butt", "round", "square") else "butt"
    join = item.linejoin if item.linejoin in ("miter", "round", "bevel") else "miter"
    return provider("measure").stroked(data, item.stroke_width, cap=cap, join=join, miter_limit=item.miter_limit)  # type: ignore[arg-type]


def _unclipped(leaf: Element) -> PathData:
    """*leaf*'s outline in its parent's coordinates, without its own clip path."""
    clip = leaf.attributes.pop("clip-path", None)
    try:
        return leaf.outline()  # type: ignore[attr-defined]
    finally:
        if clip is not None:
            leaf.attributes["clip-path"] = clip


def _report(skipped: list[str], effect_owners: dict[str, set[int]], handled: frozenset[str]) -> None:
    """Note what flattening left out: effects by the elements that had them, skipped elements by tag."""
    why = "" if "image" in handled else " (this format cannot hold pictures to draw them)"
    names = list(effect_owners)
    for name in names:
        note = why if name == names[-1] else ""
        lost(f"{name} dropped{note}", f"{name}s dropped{note}", len(effect_owners[name]))
    counts: dict[str, int] = {}
    for entry in skipped:
        if entry not in effect_owners and entry.strip("<>") not in handled:
            counts[entry] = counts.get(entry, 0) + 1
    for entry, count in counts.items():
        if entry.startswith("<"):
            lost(f"{entry} element skipped", f"{entry} elements skipped", count)
        else:
            lost(f"{entry} dropped", f"{entry} dropped", count)


def _report_unshaped(document: Document) -> None:
    """Note the emoji left out of the outlines because they cannot be drawn as shapes, with why."""
    from .._typography._color_tables import drawn_as_shapes, has_layers
    from .._typography._emoji import color_glyph_boxes

    families: list[str] = []
    for box, _, _ in color_glyph_boxes(document):
        assert box.color is not None
        typeface = box.color.font.getTypeface()
        if not drawn_as_shapes(typeface, box.color.glyphs):
            families.append(str(typeface.getFamilyName()))
    if not has_layers(warn=False):
        lost(f"color emoji dropped ({UNSHAPED_EMOJI_NO_FONTTOOLS})", count=len(families))
    else:
        lost(f"color emoji dropped ({UNSHAPED_EMOJI_BITMAP})", count=len(families), details=families)


def _has_emoji(document: Document) -> bool:
    from .._typography._emoji import color_glyph_boxes

    return next(color_glyph_boxes(document), None) is not None


def polylines(data: object, tolerance: float) -> list[tuple[list[Point], bool]]:
    """Subpaths as point lists (curves subdivided to within *tolerance*), each with a closed flag.

    Parameters
    ----------
    data : PathData
        The outline to flatten.
    tolerance : float
        Maximum deviation allowed when curves become line segments, in the data's units.

    Returns
    -------
    list of (list of (float, float), bool)
        One entry per subpath: its points and whether it was closed. Closed subpaths repeat
        their first point at the end.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript._internal._flat._flatten import polylines
    >>> polylines(vs.PathData("M0 0 L10 0 L10 10 Z"), 0.1)
    [([(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 0.0)], True)]
    """
    result: list[tuple[list[Point], bool]] = []
    points: list[Point] = []
    current: Point = (0.0, 0.0)
    for op, args in to_cubic(data):  # type: ignore[arg-type]
        if op == "M":
            if len(points) > 1:
                result.append((points, False))
            current = (args[0], args[1])
            points = [current]
        elif op == "L":
            current = (args[0], args[1])
            points.append(current)
        elif op == "C":
            p0, p1, p2, p3 = current, (args[0], args[1]), (args[2], args[3]), (args[4], args[5])
            dd = max(math.hypot(p0[0] - 2 * p1[0] + p2[0], p0[1] - 2 * p1[1] + p2[1]),
                     math.hypot(p1[0] - 2 * p2[0] + p3[0], p1[1] - 2 * p2[1] + p3[1]))
            steps = min(MAX_SEGMENTS, max(1, math.ceil(math.sqrt(0.75 * dd / tolerance)))) if tolerance > 0 else 1
            for i in range(1, steps + 1):
                t = i / steps
                u = 1 - t
                points.append((u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                               u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))
            current = p3
        elif op == "Z" and points:
            if points[-1] != points[0]:
                points.append(points[0])
            result.append((points, True))
            current = points[0]
            points = [current]
    if len(points) > 1:
        result.append((points, False))
    return result
