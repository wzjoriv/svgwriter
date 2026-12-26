"""
Reference resolution and geometry for ``<use>``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...._internal._boxes import measured_box
from ...._internal._typing import Self
from ...attributes.names import PRESENTATION_ATTRIBUTES
from ...pathdata.data import BBox, PathData
from ...transform.matrix import IDENTITY, Matrix
from .._behavior import PathOperand, positioned_bbox, user_units
from ..core import Element

if TYPE_CHECKING:
    from ..shapes import Path
    from ._containers import Group

__all__ = ["UseGeometry"]

_USE_OWN = frozenset({"xlink:href", "href", "x", "y", "width", "height", "transform", "id"})
"""Attributes of a ``<use>`` that place or name the instance, which its unlinked copy does not take over."""
_VISIBLE = frozenset({"visible", "auto"})
"""``overflow`` values that let a symbol's drawing show past its viewport."""


def _viewport_size(symbol: Element, use: Element) -> tuple[float, float] | None:
    """The viewport a ``<use>`` gives a ``<symbol>``: its own width and height, else the symbol's, else 100%."""
    from ...._internal._render._layers import viewport_size

    around = viewport_size(use)
    sizes = []
    for index, (name, axis) in enumerate((("width", "x"), ("height", "y"))):
        value = use.get(name)
        value = symbol.get(name) if value is None else value
        if value is not None:
            sizes.append(user_units(value, use, axis))
        elif around is not None:
            sizes.append(around[index])
    return (sizes[0], sizes[1]) if len(sizes) == 2 else None


def _viewport_matrix(symbol: Element, use: Element) -> Matrix:
    """The map from a ``<symbol>``'s ``viewBox`` into its viewport in *use* (identity without one)."""
    from ...._internal._render._layers import fit_box
    from ...attributes.viewbox import PreserveAspectRatio, ViewBox

    box = symbol.get("viewBox")
    if box is None:
        return IDENTITY
    view = box if isinstance(box, ViewBox) else ViewBox.from_string(str(box))
    width, height = _viewport_size(symbol, use) or (view.width, view.height)
    ratio_text = symbol.get("preserveAspectRatio")
    ratio = ratio_text if isinstance(ratio_text, PreserveAspectRatio) else (
        PreserveAspectRatio.from_string(str(ratio_text)) if ratio_text is not None else PreserveAspectRatio())
    return fit_box(width, height, view.width, view.height, ratio) @ Matrix.translate(-view.min_x, -view.min_y)


def _symbol_outline(symbol: Element, use: Element) -> PathData:
    """A ``<symbol>``'s children as one outline, its ``viewBox`` fitted into the ``<use>``'s width and height."""
    from .._behavior import union_outline

    return union_outline(symbol).transformed(_viewport_matrix(symbol, use))


def _symbol_box(symbol: Element, use: Element) -> BBox | None:
    """The box of what a ``<symbol>`` draws in *use*, before ``x``/``y``, cut to the viewport unless it overflows."""
    from .._behavior._transformable import children_bbox

    content = children_bbox(symbol)
    if content is None:
        return None
    matrix = _viewport_matrix(symbol, use)
    box = BBox.from_points([matrix.map(content.x, content.y), matrix.map(content.x + content.width, content.y + content.height)])
    size = _viewport_size(symbol, use)
    if size is None or str(symbol.get("overflow") or "hidden") in _VISIBLE:
        return box
    left, top = max(box.x, 0.0), max(box.y, 0.0)
    right, bottom = min(box.x + box.width, size[0]), min(box.y + box.height, size[1])
    return BBox(left, top, right - left, bottom - top) if right >= left and bottom >= top else None

if TYPE_CHECKING:
    from .._behavior import PathOperand as _Host
else:
    _Host = object


class UseGeometry(_Host):
    """Referenced element, bounds and outline of a ``<use>``; mixed into :class:`~vecscript.model.elements.structure.Use`."""

    __slots__ = ()

    if TYPE_CHECKING:
        def __init__(self, href: str | Element | None = None, **kwargs: Any) -> None: ...
        @property
        def target(self) -> str | None: ...

    @classmethod
    def of(cls, element: Element, **kwargs: Any) -> Self:
        """Create a ``<use>`` referencing an element.

        Parameters
        ----------
        element : Element
            The element to reference; it gets an id if it has none.
        **kwargs
        Presentation, core and other SVG attributes in Python spelling.

        Returns
        -------
        Use
            The new instance.

        Examples
        --------
        >>> import vecscript as vs
        >>> str(vs.Use.of(vs.Rect(0, 0, 5, 5, id="r"), y=2))
        '<use xmlns:xlink="http://www.w3.org/1999/xlink" y="2" xlink:href="#r"/>'
        """
        return cls(element, **kwargs)

    def referenced(self) -> Element | None:
        """The element this ``<use>`` renders, if it can be found.

        Found through the reference itself when the target was given as an
        element (so it works before both are in a document), otherwise by id
        in this element's tree.

        Returns
        -------
        Element or None
            The target element, or None when it cannot be resolved.

        Examples
        --------
        >>> import vecscript as vs
        >>> dot = vs.circle(0, 0, 2, id="dot")
        >>> vs.Use(dot).referenced() is dot
        True
        """
        target = getattr(self.attributes.get("xlink:href"), "element", None)
        if isinstance(target, Element):
            return target
        return self.root.get_element_by_id(self.target) if self.target else None

    def unlinked(self) -> Group:
        """This linked clone as an unlinked one: a ``<g>`` holding a copy of what the ``<use>`` shows, drawn the same.

        The group takes the ``<use>``'s attributes (style, class, transform) and places the copy where the
        ``<use>`` draws it: moved by ``x``/``y``, and for a ``<symbol>`` its children fitted from the ``viewBox``
        into the ``width`` and ``height`` (clipped to them only when its shapes reach outside). Put it in
        the ``<use>``'s place to edit one instance on its own.

        Returns
        -------
        Group
            The copy; the original and the ``<use>`` are unchanged.

        Raises
        ------
        ValueError
            If the reference does not resolve to an element.

        See Also
        --------
        Element.clone : ``clone(linked=True)`` makes a linked clone.

        Examples
        --------
        >>> import vecscript as vs
        >>> mark = vs.Symbol(vs.circle(12, 12, 10), view_box=(0, 0, 24, 24))
        >>> link = mark.clone(linked=True)
        >>> link.width, link.height
        (24.0, 24.0)
        >>> link.width = link.height = 48
        >>> copy = link.unlinked()
        >>> copy[0].tag, copy.bbox
        ('circle', BBox(x=4.0, y=4.0, width=40.0, height=40.0))
        """
        from ..shapes import Rect
        from ._containers import Group

        target = self.referenced()
        if target is None:
            raise ValueError(f"this <use> refers to {self.target or 'nothing'!r}, which is not in its document")
        offset = Matrix.translate(user_units(self.get("x"), self, "x"), user_units(self.get("y"), self, "y"))
        if target.tag == "symbol":
            inner = Group(*(child.clone() for child in target.children if isinstance(child, Element)))
            inner.matrix = offset @ _viewport_matrix(target, self)
        else:
            inner = Group(target.clone())
            inner.matrix = offset
        kept = {key: value for key, value in self.attributes.items() if key not in _USE_OWN}
        view = positioned_bbox(self) if target.tag == "symbol" else None
        painted = measured_box(inner.bbox) if view is not None else None
        clipped = (view is not None and painted is not None and view.union(painted) != view
                   and str(target.get("overflow") or "hidden") not in _VISIBLE)
        if not kept and self.matrix.is_identity and not clipped:  # type: ignore[attr-defined]
            return inner
        holder = Group(inner, attributes=kept)
        holder.matrix = self.matrix  # type: ignore[attr-defined]
        if clipped:
            holder.clip(Rect(view.x, view.y, view.width, view.height))  # type: ignore[union-attr]
        return holder

    def _local_bbox(self) -> BBox | None:
        """Box of what the reference draws, moved by ``x``/``y``.

        A ``<symbol>`` counts its drawing, fitted from its ``viewBox`` into the ``<use>``'s viewport and cut to
        it unless the symbol's overflow is visible, not the viewport itself.

        Returns
        -------
        BBox or None
            The box of the target at this position, or None when the target
            cannot be resolved or has no extent.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.Use(vs.circle(0, 0, 2), x=10, y=20).local_bbox
        BBox(x=8.0, y=18.0, width=4.0, height=4.0)
        >>> mark = vs.Symbol(vs.circle(12, 12, 6), view_box=(0, 0, 24, 24))
        >>> vs.Use(mark, width=48, height=48).local_bbox
        BBox(x=12.0, y=12.0, width=24.0, height=24.0)
        """
        from .._behavior import Transformable

        target = self.referenced()
        if target is not None and target.tag == "symbol":
            inner = _symbol_box(target, self)
        else:
            box = positioned_bbox(self)
            if box is not None:
                return box
            inner = measured_box(target.bbox) if isinstance(target, Transformable) else None
        if inner is None:
            return None
        return BBox(inner.x + user_units(self.get("x"), self, "x"), inner.y + user_units(self.get("y"), self, "y"), inner.width, inner.height)

    def to_path(self, **kwargs: Any) -> Path:
        """Convert the referenced outline to a ``<path>``.

        The target's own presentation attributes win; anything it does not
        set is inherited from the ``<use>``.

        Parameters
        ----------
        **kwargs
            Attributes to set on the resulting path.

        Returns
        -------
        Path
            The offset outline, styled as SVG renders it.

        Raises
        ------
        TypeError
            If the reference does not resolve to an element with an outline.

        Examples
        --------
        >>> import vecscript as vs
        >>> r = vs.Rect(0, 0, 5, 5, id="r", fill="red")
        >>> doc = vs.Svg(vs.Defs(r), vs.Use(r, x=3, stroke="blue"))
        >>> str(doc.find("use").to_path())
        '<path d="M3 0 L8 0 L8 5 L3 5 Z" stroke="blue" fill="red"/>'
        """
        path = super().to_path()
        target = self.referenced()
        if isinstance(target, PathOperand):
            path.attributes.update(
                (k, v) for k, v in target.attributes.items()
                if k in PRESENTATION_ATTRIBUTES and k not in target.geometry_attributes and k != "clip-path"
            )
        path.update(**kwargs)
        return path

    def local_outline(self) -> PathData:
        """Outline of the referenced element, moved by ``x``/``y``.

        Returns
        -------
        PathData
            The target's outline translated to this position.

        Raises
        ------
        TypeError
            If the target cannot be resolved or has no outline.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.Use(vs.circle(0, 0, 2), x=10, y=20).local_outline().bbox
        BBox(x=8.0, y=18.0, width=4.0, height=4.0)
        """
        target = self.referenced()
        offset = Matrix.translate(user_units(self.get("x"), self, "x"), user_units(self.get("y"), self, "y"))
        if target is not None and target.tag == "symbol":
            return _symbol_outline(target, self).transformed(offset)
        if not isinstance(target, PathOperand):
            raise TypeError(f"<use> refers to {'nothing' if target is None else '<' + target.tag + '>'}, which has no outline")
        return target.outline().transformed(offset)
