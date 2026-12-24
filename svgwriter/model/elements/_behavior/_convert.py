"""
``Convertible``: conversions and clipping shared by every graphics element.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, TypeVar

from ...._internal._boxes import measured_box
from ...._internal._constants import SVG_NS, XLINK_NS
from ...._internal._frames import spaced_box
from ...._internal._raster_size import raster_size
from ..core import Element, references_of
from ._transformable import Transformable

if TYPE_CHECKING:
    import numpy as np

    from ...._internal._typing import CoordinateUnits
    from ....types import ColorLike
    from ...pathdata.data import BBox
    from ..filters import Filter
    from ..paint import ClipPath
    from ..shapes import Path
    from ..structure import Group, Image

__all__ = ["Convertible"]

E = TypeVar("E", bound="Convertible")


class Convertible(Transformable):
    """Conversions (``to_path``, ``to_group``, ``rasterize``), ``filtered`` and ``clip``.

    Every conversion returns a new element or array and leaves this one
    unchanged. A conversion that cannot be done raises ``TypeError`` naming
    the element and the alternatives.

    See Also
    --------
    svgwriter.model.elements.Transformable : Transforms and anchors.

    Examples
    --------
    >>> import svgwriter as svg
    >>> box = svg.rect(0, 0, 10, 5, fill="red")
    >>> type(box.to_path()).__name__
    'Path'
    >>> box.rasterize().shape
    (5, 10, 4)
    """

    def to_path(self, **kwargs: Any) -> Path:
        """An equivalent ``<path>``.

        Shapes override this to return their outline; the base implementation
        is for elements that have none.

        Parameters
        ----------
        **kwargs
            Options understood by the overriding implementations.

        Returns
        -------
        Path
            A new ``<path>`` element.

        Raises
        ------
        TypeError
            When the element has no vector outline (an ``<image>``, for
            instance).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.circle(5, 5, 2).to_path().tag
        'path'
        """
        raise TypeError(
            f"<{self.tag}> has no vector outline and cannot become a path; "
            "use rasterize() for pixels or bbox for its box"
        )

    def to_group(self, **kwargs: Any) -> Group:
        """A ``<g>`` holding a copy of this element; keywords become group attributes.

        A group returns a copy of itself.

        Parameters
        ----------
        **kwargs
            Attributes set on the group.

        Returns
        -------
        Group
            A new ``<g>``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> g = svg.circle(5, 5, 2).to_group(opacity=0.5)
        >>> g.tag, len(g)
        ('g', 1)
        """
        from ..structure import Group

        if isinstance(self, Group):
            group = self.clone()
            group.update(**kwargs)
            return group
        return Group(self.clone(), **kwargs)

    def to_image(self, *, scale: float = 1.0, padding: float = 0.0, background: ColorLike | None = None) -> Image:
        """Rasterize into an ``<image>`` placed over this element's bounds.

        Parameters
        ----------
        scale : float, optional
            Pixels per user unit. Defaults to 1.0.
        padding : float, optional
            Extra margin in user units. Defaults to 0.0.
        background : color, optional
            Painted under the element. Defaults to None (transparent).

        Returns
        -------
        Image
            Embedded pixels positioned where the element was drawn.

        Examples
        --------
        >>> import svgwriter as svg
        >>> img = svg.circle(10, 10, 5, fill="red").to_image(scale=2)
        >>> img.shape, (img.x, img.y, img.width)
        ((20, 20), (5.0, 5.0, 10.0))
        """
        return _to_image(self, scale, padding, background)

    def filtered(self: E, filter: Filter | str) -> E:
        """A copy of this element drawn through *filter*; ``el.filter = f`` sets it in place instead.

        Parameters
        ----------
        filter : Filter or str
            The filter, or a ``url(#id)`` reference to one.

        Returns
        -------
        Convertible
            A new element; this one keeps its own filter.

        See Also
        --------
        svgwriter.Filter : Filters and the operators that combine them.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.rect(0, 0, 40, 20, fill="gold")
        >>> soft = card.filtered(svg.filters.blur(2))
        >>> soft.get("filter").element.tag, card.get("filter")
        ('filter', None)
        """
        copy = self.clone()
        copy.set("filter", filter)
        return copy

    def clip(self: E, *shapes: Element, units: CoordinateUnits | None = None) -> E:
        """Clip to the union of *shapes* (or a ``ClipPath``) and return ``self``.

        Shapes are in this element's local coordinates, so the clip moves
        with the element. The ``<clipPath>`` goes into ``<defs>`` when the
        element is in a document.

        Parameters
        ----------
        *shapes : Element
            Shapes, text or ``<use>``; a single :class:`ClipPath` is used as is.
        units : {"userSpaceOnUse", "objectBoundingBox"}, optional
            ``clipPathUnits`` for a new clip path. Defaults to None.

        Returns
        -------
        Convertible
            This element.

        Raises
        ------
        TypeError
            If no shape is given.

        See Also
        --------
        unclip : Remove the clip.

        Notes
        -----
        :meth:`to_path` (or :meth:`flatten_clip`) bakes the clip into one
        path with a boolean intersection.

        Examples
        --------
        >>> import svgwriter as svg
        >>> art = svg.rect(0, 0, 100, 100, fill="teal").clip(svg.circle(50, 50, 40))
        >>> art.clip_region.tag
        'clipPath'
        """
        from ..paint import ClipPath

        if not shapes:
            raise TypeError("clip() needs at least one shape; use unclip() to remove the clip")
        if len(shapes) == 1 and isinstance(shapes[0], ClipPath):
            region = shapes[0]
        else:
            region = ClipPath(*shapes, clip_path_units=units)
        self.set("clip-path", region)
        return self

    def unclip(self: E) -> E:
        """Remove the clip and return ``self``.

        Returns
        -------
        Convertible
            This element.

        Examples
        --------
        >>> import svgwriter as svg
        >>> art = svg.rect(0, 0, 9, 9).clip(svg.circle(4, 4, 3)).unclip()
        >>> art.clip_region is None
        True
        """
        self.discard("clip-path")
        return self

    @property
    def clip_region(self) -> ClipPath | None:
        """The ``<clipPath>`` this element is clipped by, if it can be found.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 9, 9).clip_region is None
        True
        """
        from ...._internal._tree import resolve
        from ..paint import ClipPath

        region = resolve(self, self.attributes.get("clip-path"))
        return region if isinstance(region, ClipPath) else None

    @property
    def visual_bbox(self) -> BBox:
        """Bounding box of what is painted, in parent coordinates: :attr:`bbox` plus the effects.

        The geometric box grows by half the stroke width, by markers and by the filter's effects
        (shadow offsets, blurs, dilation, glows), clipped to the filter region, then cut to the box of
        its ``clip-path``. Groups take the union of their children's visual boxes. Layouts and
        :meth:`Document.fit_to_content` measure this box, so shadows and glows keep clear of neighbors and
        content a clip hides takes no room; :attr:`bbox` stays the geometry.

        Returns
        -------
        BBox
            The box; :attr:`BBox.empty` at the element's origin when it has no extent, no child paints or
            the clip hides everything.

        See Also
        --------
        bbox : The geometric box.

        Notes
        -----
        A blur counts two standard deviations, past which it is too faint to see; floods, turbulence and lighting fill the filter
        region (``-10%``/``120%`` of the bounding box unless the filter sets ``x``, ``y``,
        ``width`` and ``height``). Markers count by their full size on every side, an upper bound.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 10, 10, stroke="black", stroke_width=2).visual_bbox
        BBox(x=-1.0, y=-1.0, width=12.0, height=12.0)
        >>> card = svg.rect(0, 0, 40, 20)
        >>> card.filter = svg.filters.drop_shadow(dx=3, dy=3, blur=1)
        >>> card.bbox, card.visual_bbox
        (BBox(x=0.0, y=0.0, width=40.0, height=20.0), BBox(x=0.0, y=0.0, width=45.0, height=25.0))
        >>> svg.rect(0, 0, 100, 100).clip(svg.rect(10, 10, 20, 20)).visual_bbox
        BBox(x=10.0, y=10.0, width=20.0, height=20.0)
        """
        from ...._internal._boxes import cached_box

        box = cached_box(self, "visual", self._visual_bbox)
        return spaced_box(box if box is not None else self._empty_bbox(), self.parent)  # type: ignore[no-any-return]

    @property
    def layout_bbox(self) -> BBox:
        """The box a parent layout measures this element by, in parent coordinates.

        Stacks, grids and the other layouts place and space each child by this box. It is
        :attr:`visual_bbox` unless the element says otherwise: a layout with a set size or a :attr:`box`
        is held to that box on those axes, so its children's shadows paint outside it without moving its
        neighbors, and a chart part takes the room its marks and labels need. An element class sets its
        own by overriding ``_layout_bbox()``, which returns the box in parent coordinates or None.

        Returns
        -------
        BBox
            The box; :attr:`BBox.empty` at the element's origin when nothing is measured.

        See Also
        --------
        visual_bbox : The box of what is painted.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.rect(0, 0, 40, 20)
        >>> card.filter = svg.filters.drop_shadow(dx=3, dy=3, blur=1)
        >>> card.layout_bbox == card.visual_bbox
        True
        >>> held = svg.VStack(card, width=40, height=20)
        >>> held.layout_bbox, held.visual_bbox
        (BBox(x=0.0, y=0.0, width=40.0, height=20.0), BBox(x=0.0, y=0.0, width=45.0, height=25.0))
        """
        from ...._internal._boxes import cached_box

        box = cached_box(self, "layout", self._layout_bbox)
        return spaced_box(box if box is not None else self._empty_bbox(), self.parent)  # type: ignore[no-any-return]

    def _layout_bbox(self) -> BBox | None:
        """Compute :attr:`layout_bbox`, None when nothing is measured: :attr:`visual_bbox`, unless a class overrides this."""
        box = self.visual_bbox
        return None if box.empty else box

    def _visual_bbox(self) -> BBox | None:
        """Compute :attr:`visual_bbox`; layout frames override this."""
        from ...._internal._boxes import cached_shape_box, shape_bounded
        from ...._internal._constants import ANIMATION_TAGS, NOT_RENDERED
        from ...._internal._tree import settle_parent
        from ...._internal._visual import CONTAINER_TAGS, clipped_box, filter_box

        settle_parent(self)
        geometry = measured_box(self.local_bbox)
        if self.tag in CONTAINER_TAGS:
            from ...layout import settled

            own = getattr(type(self), "_arranges_children", False)    # a layout's own box counts; a group's is its children's
            painted, members = geometry if own else None, False
            with settled(self):    # each child settles its parent: arrange every layout group once, not per child
                for child in self.children:
                    if not isinstance(child, Element) or child.tag in ANIMATION_TAGS or child.tag in NOT_RENDERED:
                        continue
                    members = True
                    measure = "visual_bbox" if hasattr(type(child), "visual_bbox") else "bbox"
                    part = measured_box(getattr(child, measure, None))
                    if part is not None:
                        painted = part if painted is None else painted.union(part)
            if not members:
                painted = geometry    # content kept as columns (a compact batch) has no child elements
            box = clipped_box(self, filter_box(self, geometry, painted))
        elif shape_bounded(self):
            box = clipped_box(self, cached_shape_box(self, "painted", lambda: _painted(self, geometry)))
        else:
            box = clipped_box(self, _painted(self, geometry))
        if box is None or not box.width and not box.height and "clip-path" in self.attributes:
            return None
        m = self.matrix
        if m.is_identity:
            return box
        corners = [(box.x, box.y), (box.x + box.width, box.y), (box.x, box.y + box.height),
                   (box.x + box.width, box.y + box.height)]
        return type(box).from_points(m.map(*p) for p in corners)

    def rasterize(
        self, *, scale: float = 1.0, pixels: tuple[int, int] | int | None = None, padding: float = 0.0,
        background: ColorLike | None = None,
    ) -> np.ndarray:
        """Render this element alone into an RGBA array.

        The canvas is the element's :attr:`visual_bbox` in parent
        coordinates, plus *padding* on every side.

        Parameters
        ----------
        scale : float, optional
            Pixels per user unit. Defaults to 1.0.
        pixels : (int, int) or int, optional
            Exact output ``(columns, rows)``, or one int for the longer side (the other follows the
            element's aspect); the element is fitted and centered, and *scale* is ignored. Defaults to None.
        padding : float, optional
            Extra margin in user units. Defaults to 0.0.
        background : color, optional
            Painted under the element. Defaults to None (transparent).

        Returns
        -------
        numpy.ndarray
            ``float32`` array, shape ``(rows, columns, 4)``, straight RGBA in ``0..1``.

        Raises
        ------
        TypeError
            When the element's size is unknown (an ``<image>`` without width
            and height, for instance).

        See Also
        --------
        to_image : This element as an ``<image>`` that can be added and saved.
        svgwriter.Image : Wrap an array (``svg.Image(arr)``) to place or save the pixels.

        Notes
        -----
        The result is a plain array, so it has no ``.save``; use :meth:`to_image` or
        ``svg.Image(arr)`` for an element.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 8, 4, fill="red").rasterize(scale=2).shape
        (8, 16, 4)
        >>> svg.Image(svg.rect(0, 0, 8, 4, fill="red").rasterize()).tag
        'image'
        """
        box = self.visual_bbox
        if box.empty:
            from ._viewport import unsized_error

            raise unsized_error(self, "; give it width and height or rasterize the document")  # type: ignore[arg-type]
        canvas = type(box)(box.x - padding, box.y - padding, box.width + 2 * padding, box.height + 2 * padding)
        if pixels is not None:
            canvas, scale = _fit(canvas, raster_size(pixels, canvas.width, canvas.height))
        return render_box(self, canvas, scale, background)


def _painted(element: Element, geometry: BBox | None) -> BBox | None:
    """*geometry*, a shape's box, grown by its stroke, markers and filter effects, in its own coordinates."""
    from ...._internal._visual import filter_box, painted_box

    return filter_box(element, geometry, None if geometry is None else painted_box(element, geometry))


def _fit(box: BBox, size: tuple[int, int]) -> tuple[BBox, float]:
    """Grow *box* about its center to the aspect of *size*; return it with the matching scale."""
    columns, rows = size
    scale = min(columns / box.width, rows / box.height) if box.width and box.height else 1.0
    width, height = columns / scale, rows / scale
    return type(box)(box.x - (width - box.width) / 2, box.y - (height - box.height) / 2, width, height), scale


def render_box(element: Element, box: BBox, scale: float, background: ColorLike | None = None) -> np.ndarray:
    """Render *element* alone onto the canvas *box* (parent coordinates) as straight RGBA.

    Parameters
    ----------
    element : Element
        The element to draw; any definitions it references are carried along.
    box : BBox
        The canvas rectangle in the element's parent coordinates.
    scale : float
        Pixels per user unit.
    background : str, optional
        Color painted under the element. Defaults to None (transparent).

    Returns
    -------
    numpy.ndarray
        ``float32`` array, shape ``(rows, columns, 4)``, straight RGBA in ``0..1``.

    See Also
    --------
    Convertible.rasterize : Render an element on its own bounds.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.elements._behavior._convert import render_box
    >>> render_box(svg.rect(0, 0, 4, 4, fill="red"), svg.BBox(0, 0, 8, 4), 1.0).shape
    (4, 8, 4)
    """
    from ....ops._render import render_tree
    from ...transform.matrix import Matrix
    from ..structure import Group

    x, y, width, height = box.x, box.y, box.width, box.height
    definitions = _definitions(element)
    if definitions:  # alongside the element, so references by id (``url(#f)``) resolve while preparing the tree
        element = Group(*(node.clone() for node in definitions), element.clone())

    def wrap(body: str) -> str:
        return (
            f'<svg xmlns="{SVG_NS}" xmlns:xlink="{XLINK_NS}" '
            f'viewBox="{x} {y} {width} {height}" width="{width}" height="{height}">{body}</svg>'
        )

    return render_tree(element, wrap, width, height, view=Matrix.translate(-x, -y), scale=scale, background=background)


def _to_image(element: Convertible, scale: float, padding: float, background: ColorLike | None) -> Image:
    from ..structure import Image

    box = element.visual_bbox
    pixels = element.rasterize(scale=scale, padding=padding, background=background)
    return Image(pixels, box.x - padding, box.y - padding, box.width + 2 * padding, box.height + 2 * padding)


def _definitions(element: Element) -> list[Element]:
    """Elements *element* needs from outside its subtree: the root ``<defs>`` and unplaced references."""
    found: list[Element] = []
    root = element.root
    if root.tag == "svg" and root is not element:
        found.extend(child for child in root if child.tag == "defs")
    pending = [element]
    seen: set[int] = set()
    while pending:
        node = pending.pop()
        for item in node.iter():
            for target in references_of(item):
                if isinstance(target, Element) and target.parent is None and id(target) not in seen:
                    seen.add(id(target))
                    found.append(target)
                    pending.append(target)
    return found
