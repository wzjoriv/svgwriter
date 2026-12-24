"""
The ``Batch`` group: many similar items held as numpy columns until they are needed one by one.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING, Any, overload

from ..._internal._constants import PAGE_LENGTH_DIGITS
from ..._internal._generation import bump
from ..._internal._lazy import lazy_numpy
from ..._internal._typing import Self
from ..attributes.cascade import INHERITED
from ..attributes.names import svg_name
from ..elements.core import Category, Element
from ..elements.structure import Defs, Group
from ._columns import Columns, broadcast, frozen
from ._expand import build_items, item_markup_names
from ._kinds import INSTANCES, Kind
from ._markup import item_markup
from ._measure import ItemMeasures
from ._transforms import ItemTransforms

if TYPE_CHECKING:
    import numpy as np

    from ...types import SortKey
    from ..elements.shapes import Path
    from ..pathdata.data import PathData
    from ._motion import BatchMotion
else:
    np = lazy_numpy(globals())

__all__ = ["Batch"]

_NOT_ON_PATH = frozenset({"id", "transform", "clip-path"})
"""Attributes of the ``<g>`` a path made from the batch does not copy: its transform is baked in."""

_BESIDE_ITEMS = frozenset({"defs", "desc", "metadata", "script", "style", "title"})
"""Tags of children that draw nothing among the items, so adding one keeps a batch compact."""


class Batch(ItemTransforms, ItemMeasures, Group):
    """A ``<g>`` of many similar items (circles, ellipses, rects, lines, polylines, polygons, texts or instances).

    Made by :func:`~svgwriter.model.batch.circles` and the other factories of
    :mod:`svgwriter.batch <svgwriter.model.batch>`. While *compact* the items live as numpy
    columns: building, transforming (:meth:`translate`, :meth:`rotate`, :meth:`scale`), restyling
    (:meth:`set`) and writing them are vectorized, and the output is one ordinary SVG element per
    item. Reading an item (``batch[i]``, iteration, :attr:`items`) or animating items
    (:attr:`animate`) *expands* the batch: the items become real child elements, edited like any
    other, and the batch methods keep working on them one by one.

    Values given once for every item go on the ``<g>`` when they are inherited (``fill``,
    ``stroke``, ``font-size``...) and on each item otherwise (``opacity``). Style the whole batch
    through the ``<g>``: ``batch.as_role("dot")``, ``batch.matrix``, ``batch.id``.

    See Also
    --------
    svgwriter.model.batch.circles : Make a batch of circles.

    Notes
    -----
    Exporters that draw shape by shape (PDF, PowerPoint, TikZ, ...) expand a copy; the raster
    renderer draws compact batches directly. Style sheet rules that select items individually
    (``circle { ... }``) style expanded items only. Tree queries for the items' tag or class
    (``find_all("circle")``) expand the batch and return them. Per-item transforms are
    :meth:`translate`, :meth:`rotate`, :meth:`scale`, :meth:`skew`, :meth:`flip_x` and
    :meth:`flip_y`; the 3D ones (``rotate_x``, ``translate_z``...) act on the whole ``<g>``.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> dots = svg.batch.circles(np.arange(3) * 10, 5, 2, fill="teal")
    >>> print(dots.to_string(pretty=False, xml_declaration=False))
    <g fill="teal"><circle cx="0" cy="5" r="2"/><circle cx="10" cy="5" r="2"/><circle cx="20" cy="5" r="2"/></g>
    >>> len(dots), dots.compact
    (3, True)
    >>> dots[1].r = 4
    >>> dots.compact, dots[1].r
    (False, 4.0)
    """

    _kind: Kind
    _count: int
    _columns: dict[str, np.ndarray] | None
    _matrix: np.ndarray | None
    _points: np.ndarray | None
    _offsets: np.ndarray | None
    _content: np.ndarray | None
    _item_z: np.ndarray | None = None
    _pick: np.ndarray | None = None

    @classmethod
    def _create(cls, kind: Kind, columns: Columns, *, points: np.ndarray | None = None,
                offsets: np.ndarray | None = None, content: np.ndarray | None = None,
                shapes: tuple[Element, ...] = ()) -> Batch:
        batch = cls()
        vars(batch).update(_kind=kind, _count=columns.count, _columns=columns.items, _matrix=None,
                              _points=points, _offsets=offsets, _content=content)
        if columns.late:
            vars(batch)["_page_columns"] = columns.late
        for name, value in columns.shared.items():
            batch.set(name, value)
        if shapes:
            Group.add(batch, Defs(*shapes))
        return batch

    def _rescale_page_columns(self, scale: float) -> None:
        """Rescale geometry given as lengths before the batch joined a page counting *scale* user units per pixel."""
        grow = scale - 1.0
        for name, late in vars(self).pop("_page_columns").items():
            if self._columns is not None:
                if name in self._columns:
                    self._columns[name] = frozen(np.round(self._columns[name] + grow * late, PAGE_LENGTH_DIGITS))
                continue
            for item, extra in zip(self.items, late.tolist(), strict=True):
                value = item.attributes.get(name)
                if extra and isinstance(value, (int, float)):
                    item.attributes[name] = round(value + grow * extra, PAGE_LENGTH_DIGITS)

    @property
    def compact(self) -> bool:
        """Whether the items are still columns (True) or real child elements (False).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.batch.circles([1, 2], 0, 1).compact
        True
        """
        return self._columns is not None

    @property
    def item_type(self) -> type[Element]:
        """The element class of every item (``svg.Circle`` for circles and dots, ``svg.Use`` for instances).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.batch.points([1, 2], 0).item_type.__name__
        'Circle'
        """
        return self._kind.element

    @property
    def shape(self) -> Element | None:
        """The element an instance batch repeats (in the batch's ``<defs>``); None for other batches.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.batch.instances(svg.rect(0, 0, 4, 4), [0, 10], 0).shape.tag
        'rect'
        """
        if self._kind is not INSTANCES or not self.children or not isinstance(self.children[0], Defs):
            return None
        return next(iter(self.children[0]), None)

    @property
    def shapes(self) -> list[Element]:
        """Every element an instance batch places (in its ``<defs>``, in the order given); empty for other batches.

        Examples
        --------
        >>> import svgwriter as svg
        >>> marks = svg.batch.instances([svg.rect(0, 0, 4, 4), svg.circle(0, 0, 2)], [0, 10], 0, pick=[1, 0])
        >>> [shape.tag for shape in marks.shapes]
        ['rect', 'circle']
        """
        if self._kind is not INSTANCES or not self.children or not isinstance(self.children[0], Defs):
            return []
        return [child for child in self.children[0] if isinstance(child, Element)]

    @property
    def items(self) -> list[Element]:
        """The items as elements, expanding the batch first.

        Returns
        -------
        list of Element
            One child per item, in drawing order.

        Examples
        --------
        >>> import svgwriter as svg
        >>> [item.tag for item in svg.batch.lines(0, 0, [5, 10], 5).items]
        ['line', 'line']
        """
        self.expand()
        return [child for child in self.children if isinstance(child, Element) and not isinstance(child, Defs)]

    def expand(self) -> Self:
        """Turn the columns into one real child element per item and return the batch.

        Expanding is one-way and happens by itself on ``batch[i]``, iteration, :attr:`items` and
        :attr:`animate`; afterwards every method works item by item.

        Returns
        -------
        Batch
            This batch.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dots = svg.batch.circles([1, 2], 0, 1).expand()
        >>> dots.compact, [child.tag for child in dots.children]
        (False, ['circle', 'circle'])
        """
        if self._columns is not None:
            items = build_items(self)
            if self._item_z is not None:
                for item, depth in zip(items, self._item_z.tolist(), strict=True):
                    item.__dict__["_z"] = depth
            self.children.extend(items)
            vars(self).update(_columns=None, _matrix=None, _points=None, _offsets=None, _content=None,
                                 _item_z=None, _pick=None)
        return self

    def _expand_for(self, child: object) -> None:
        """Expand before *child* joins the items, so it draws in order among them."""
        if self._columns is not None and not (isinstance(child, Element) and (
                child.tag in _BESIDE_ITEMS or child.category is Category.ANIMATION)):
            self.expand()

    def union(self, *others: Any) -> Path:
        """Area covered by any item (and any of *others*), as one ``<path>`` without overlaps.

        The items merge pairwise in a balanced tree, so a thousand circles take a fraction of a
        second; for a single path where overlaps may stay, :meth:`to_path` is much cheaper.

        Parameters
        ----------
        *others : PathOperand, PathData or str
            Further outlines to add.

        Returns
        -------
        Path
            A new ``<path>`` styled like the batch's ``<g>``.

        See Also
        --------
        to_path : The items' outlines in one path, unmerged.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.batch.rects([0, 5], 0, 10, 10).union().exact_bbox.width
        15.0
        """
        from ...ops.boolean import union

        merged = self._placed(union(*self._outlined()))  # type: ignore[arg-type]
        path = self._path_of(union(merged, *others) if others else merged)
        path.discard("fill-rule")
        return path

    def _outlined(self) -> list[Element]:
        """The items as elements, from an expanded copy while compact."""
        source = self.clone().expand() if self._columns is not None else self
        return [item for item in source.items if item.tag != "defs"]

    def _placed(self, data: PathData) -> PathData:
        """*data* in the batch's items' coordinates carried through the ``<g>``'s own transform."""
        return data.transformed(self.matrix) if "transform" in self.attributes else data

    def _path_of(self, data: PathData, **kwargs: Any) -> Path:
        from ..elements.shapes import Path

        path = Path(data)
        path.attributes.update((k, v) for k, v in self.attributes.items() if k not in _NOT_ON_PATH)
        path.update(**kwargs)
        return path

    def to_path(self, **kwargs: Any) -> Path:
        """Every item's outline joined into one ``<path>``, with no boolean merge, and the batch unchanged.

        Overlapping items stay overlapping subpaths (with the default nonzero fill rule they fill
        the same area); per-item styles are dropped and the ``<g>``'s are copied.

        Parameters
        ----------
        **kwargs
            Attributes set on the new path, overriding copied ones.

        Returns
        -------
        Path
            A new ``<path>`` with the batch's own transform baked in.

        Raises
        ------
        TypeError
            If an item has no vector outline (an instance of an image, for example).

        See Also
        --------
        union : Merge the items into one outline without overlaps.

        Examples
        --------
        >>> import svgwriter as svg
        >>> path = svg.batch.rects([0, 20], 0, 5, 5, fill="teal").to_path()
        >>> path.get("fill"), str(path.d)
        ('teal', 'M0 0 H5 V5 H0 Z M20 0 H25 V5 H20 Z')
        """
        from ..pathdata.data import PathData

        items = self._outlined()
        return self._path_of(self._placed(PathData([c for item in items for c in item.outline()])),  # type: ignore[attr-defined]
                             **kwargs)

    def _reveal(self, match: type[Element] | str) -> None:
        """Expand when a query for *match* (a tag or class) would find the items; tree queries call it."""
        if self._columns is not None and (
                self._kind.element.tag == match if isinstance(match, str) else issubclass(self._kind.element, match)):
            self.expand()

    def _add(self, child: Any) -> Any:
        """Add one child after the items and return it, expanding the batch first.

        Titles, descriptions, definitions, style sheets and animations of the ``<g>`` keep the
        batch compact; anything drawn expands it, so the child draws above every item and
        ``len`` counts it.
        """
        self._expand_for(child)
        return super()._add(child)

    def insert(self, index: int, child: Any) -> Any:
        """Insert a child at *index* among the children and return it, expanding as :meth:`add` does.

        Parameters
        ----------
        index : int
            Position among the children (an instance batch's ``<defs>`` counts as the first).
        child : Element or str
            The child to insert.

        Returns
        -------
        Element or str
            The inserted child.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dots = svg.batch.circles([0, 10], 0, 2)
        >>> _ = dots.insert(0, svg.rect(0, 0, 1, 1))
        >>> [item.tag for item in dots]
        ['rect', 'circle', 'circle']
        """
        self._expand_for(child)
        return super().insert(index, child)

    def remove(self, child: Any = None) -> None:
        """Remove a child, expanding the batch first, or with no argument remove the batch from its parent.

        Parameters
        ----------
        child : Element or str, optional
            The child to remove. Defaults to None, which removes the batch itself.

        Raises
        ------
        ValueError
            If the child is not present, or the batch has no parent.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dots = svg.batch.circles([0, 10, 20], 0, 2)
        >>> dots.remove(dots[0])
        >>> len(dots)
        2
        """
        if child is not None:
            self._expand_for(child)
        super().remove(child)

    def __len__(self) -> int:
        return self._count if self._columns is not None else len(self.items)

    def __iter__(self) -> Iterator[Element]:
        return iter(self.items)

    @overload
    def __getitem__(self, index: int) -> Element: ...
    @overload
    def __getitem__(self, index: slice) -> list[Element]: ...
    def __getitem__(self, index: int | slice) -> Element | list[Element]:
        if not isinstance(index, (int, slice)):
            raise TypeError(f"batch items are indexed by position or slice, not {type(index).__name__}")
        return self.items[index]

    @property
    def animate(self) -> BatchMotion:
        """Animation presets applied to every item, optionally staggered: ``batch.animate.fade_in(1, stagger=0.01)``.

        Expands the batch. Array arguments with one value per item go to their own item.
        ``batch.animate.whole`` animates the batch as one unit (``batch.animate.whole.spin(2)``) and keeps it compact.

        Returns
        -------
        BatchMotion
            Every :attr:`Element.animate <svgwriter.model.elements.Element.animate>` preset.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dots = svg.batch.circles([0, 10, 20], 0, 2)
        >>> _ = dots.animate.fade_in(0.5, stagger=0.1)
        >>> [item.children[0].get("begin") for item in dots]
        ['0s', '0.1s', '0.2s']
        """
        from ._motion import BatchMotion

        return BatchMotion(self)

    def column(self, name: str) -> np.ndarray:
        """Every item's value of attribute *name* (Python or SVG spelling), or ``"transform"`` as ``(N, 6)``.

        Parameters
        ----------
        name : str
            The attribute.

        Returns
        -------
        numpy.ndarray
            One value per item (read-only while compact); items without the attribute give None.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.batch.circles([1, 2], 0, [3, 4]).column("r").tolist()
        [3.0, 4.0]
        """
        key = svg_name(name)
        if self._columns is None:
            if key == "transform":
                matrices = [item.matrix for item in self.items]  # type: ignore[attr-defined]
                return np.array([[m.a, m.b, m.c, m.d, m.e, m.f] for m in matrices])
            return np.array([item.get(key) for item in self.items])
        if key == "transform":
            return self._matrices()
        if key not in self._columns:
            return np.full(self._count, None, dtype=object)
        return self._columns[key]

    def set(self, name: str | None = None, value: Any = None, /, **attributes: Any) -> Self:  # type: ignore[override]
        """Set attributes on every item; arrays give each item its own value. Returns the batch.

        Parameters
        ----------
        name, value : str and object, optional
            One attribute by name, as :meth:`Element.set <svgwriter.model.elements.Element.set>` takes it.
        **attributes
            Attributes in Python spelling: scalars apply to every item (inherited ones go on the
            ``<g>``), arrays and color lists broadcast over the items, ``None`` removes.

        Returns
        -------
        Batch
            This batch.

        Raises
        ------
        ValueError
            If an array does not broadcast to one value per item.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dots = svg.batch.circles([0, 10], 0, 2).set(fill=["red", "blue"], r=[1, 5])
        >>> dots.column("fill").tolist(), dots.column("r").tolist()
        (['#ff0000', '#0000ff'], [1.0, 5.0])
        """
        if name is not None:
            attributes[name] = value
        if "_kind" not in self.__dict__:
            for key, given in attributes.items():
                super().set(key, given)
            return self
        removed = [svg_name(key) for key, given in attributes.items() if given is None]
        columns = broadcast({}, attributes, count=len(self))
        if self._columns is None:
            self._set_items(removed, columns)
            return self
        for key in removed:
            self._columns.pop(key, None)
            super().set(key, None)
        for key, column in columns.items.items():
            super().set(key, None)
            self._columns[key] = column
            vars(self).get("_page_columns", {}).pop(key, None)
        for key, given in columns.shared.items():
            self._columns.pop(key, None)
            super().set(key, given)
        return self

    @property
    def item_z(self) -> np.ndarray:
        """Every item's :attr:`~svgwriter.model.elements.Element.z_index`, items without one giving 0.

        Assign a number or one value per item; ``sort(key="z_index")`` then orders the items by it.
        Like ``z`` itself, the values are never written to the SVG output.

        Returns
        -------
        numpy.ndarray
            One float per item.

        Raises
        ------
        ValueError
            If an assigned array does not broadcast to one value per item.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dots = svg.batch.circles([0, 10, 20], 0, 2)
        >>> dots.item_z.tolist()
        [0.0, 0.0, 0.0]
        >>> dots.item_z = [3, 1, 2]
        >>> dots.item_z.tolist()
        [3.0, 1.0, 2.0]
        """
        if self._columns is not None:
            return self._item_z if self._item_z is not None else np.zeros(self._count)
        return np.array([float(item.z_index) for item in self.items])

    @item_z.setter
    def item_z(self, values: Any) -> None:
        depths = np.broadcast_to(np.asarray(values, dtype=float), (len(self),))
        if self._columns is not None:
            vars(self)["_item_z"] = frozen(depths.copy())
            return
        for item, depth in zip(self.items, depths.tolist(), strict=True):
            item.z_index = depth

    def sort(self, key: SortKey | None = None, *, reverse: bool = False) -> Self:
        """Reorder the items by *key*, back to front, and return the batch.

        ``key="z_index"`` orders by :attr:`item_z` and keeps a compact batch compact, reordering its
        columns at once; any other key expands the batch first. The sort is stable.

        Parameters
        ----------
        key : callable or str, optional
            A function of an item, or the name of an attribute read from each one. Defaults to
            None, which compares the items themselves.
        reverse : bool, optional
            Sort front to back instead. Defaults to False.

        Returns
        -------
        Batch
            This batch.

        See Also
        --------
        item_z : The per-item depths.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dots = svg.batch.circles([0, 10, 20], 0, [3, 1, 2]).sort(key="r")
        >>> [dot.r for dot in dots]
        [1.0, 2.0, 3.0]
        >>> deep = svg.batch.circles([0, 10, 20], 0, 2)
        >>> deep.item_z = [3, 1, 2]
        >>> deep.sort(key="z_index").column("cx").tolist(), deep.compact
        ([10.0, 20.0, 0.0], True)
        """
        if key == "z_index" and self._columns is not None:
            return self._sort_columns(reverse)
        self.expand()
        return super().sort(key, reverse=reverse)

    def _sort_columns(self, reverse: bool) -> Self:
        """Reorder a compact batch's columns by :attr:`item_z`, stably."""
        if self._item_z is None or self._columns is None:
            return self
        order = np.argsort(-self._item_z if reverse else self._item_z, kind="stable")
        self._columns = {name: frozen(column[order]) for name, column in self._columns.items()}
        for name in ("_item_z", "_matrix", "_content", "_pick"):
            if self.__dict__.get(name) is not None:
                vars(self)[name] = frozen(self.__dict__[name][order])
        bump()
        if self._points is not None and self._offsets is not None:
            bounds = self._offsets
            pieces = [self._points[bounds[index]:bounds[index + 1]] for index in order.tolist()]
            lengths = np.array([len(piece) for piece in pieces], dtype=bounds.dtype)
            vars(self)["_points"] = frozen(np.concatenate(pieces) if pieces else self._points)
            vars(self)["_offsets"] = frozen(np.concatenate(([0], np.cumsum(lengths))).astype(bounds.dtype))
        return self

    def _set_items(self, removed: list[str], columns: Columns) -> None:
        items = self.items
        for key in removed:
            super().set(key, None)
            for item in items:
                item.set(key, None)
        for key, column in columns.items.items():
            for item, value in zip(items, column.tolist(), strict=True):
                item.set(key, value)
        for key, given in columns.shared.items():
            super().set(key, given)
            if key in INHERITED:
                for item in items:
                    item.set(key, None)

    def _blend(self, other: Batch, t: float) -> Batch:
        """The batch a fraction *t* of the way to *other*; :func:`svgwriter.ops.interpolate` calls it."""
        from ._blend import blend

        return blend(self, other, t)

    def item_markup(self, precision: int = 4) -> list[str]:
        """Each item of a compact batch as SVG text, as the writer puts it inside the ``<g>``.

        Parameters
        ----------
        precision : int, optional
            Maximum decimals for numbers. Defaults to 4.

        Returns
        -------
        list of str
            One element per item; empty once the batch has expanded.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.batch.rects([0, 5], 0, 4, 2.5).item_markup()
        ['<rect x="0" y="0" width="4" height="2.5"/>', '<rect x="5" y="0" width="4" height="2.5"/>']
        """
        return item_markup(self, precision) if self._columns is not None else []

    @property
    def item_attributes(self) -> list[str]:
        """SVG names of the attributes a compact batch writes on every item (empty once expanded).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.batch.circles([1, 2], 0, 1, opacity=[0.5, 1]).item_attributes
        ['cx', 'cy', 'r', 'opacity']
        """
        return item_markup_names(self) if self._columns is not None else []

    def _duplicate(self) -> Any:
        """The deep copy behind :meth:`clone`, sharing the read-only columns.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dots = svg.batch.circles([1, 2], 0, 1)
        >>> copy = dots.clone().translate(5)
        >>> dots.column("transform")[0, 4].item(), copy.column("transform")[0, 4].item()
        (0.0, 5.0)
        """
        duplicate = super()._duplicate()
        if self._columns is not None:
            duplicate.__dict__["_columns"] = dict(self._columns)
        return duplicate
