"""
The tree generation: a marker that moves on every change to any element, so a cached result can tell it is stale.

Layout groups stamp their arrangement with the generation it was made at and arrange again only once the
generation has moved. Every write bumps it: attribute and child edits (through the tracked ``attributes``
and ``children`` containers), instance fields set on an element, inline style edits and the side tables
the cascade and layouts read (class rules, document themes, layout options, registered typefaces).
"""

from __future__ import annotations

from collections.abc import Generator, Iterable
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, SupportsIndex, TypeVar

__all__ = ["FROZEN_RULES", "LAYOUT_PASS", "Attributes", "Children", "arranged", "attributes_stamp", "bump",
           "frozen_rules", "generation", "id_epoch", "moved", "set_generation", "shape_generation", "tracked_attributes",
           "tracked_children"]

T = TypeVar("T")

_CURRENT: list[object | None] = [None]
"""The current generation, a fresh object made on demand; every change resets it to None.

A write is a single store, and two reads with no change between them get the same object.
"""

_SHAPES: list[object | None] = [None]
"""The shape generation, a fresh object made on demand; every change resets it to None except a move.

A move (an element's own transform written through ``matrix``, or a layout recording its arranged size) changes
no element's own geometry, so the boxes of shapes in their own coordinates stay valid across it.
"""

_IDS: list[object | None] = [None]
"""The id epoch, a fresh object made on demand; an id write or a child-list edit resets it to None.

Attribute writes other than ``id`` leave it alone, so a document's id index survives styling and moving.
"""

LAYOUT_PASS: ContextVar[Any] = ContextVar("svgwriter_layout_pass", default=None)
"""The open layout pass (set by the layout package), during which arranging changes the tree as it measures."""

FROZEN_RULES: ContextVar[dict[int, Any] | None] = ContextVar("svgwriter_frozen_rules", default=None)
"""Each tree's style rules while a :func:`frozen_rules` block is open, by root id; the root is kept so a reused id
never matches."""


def bump() -> None:
    """Move the generation on; call it after a change that can affect measuring, layout or output.

    Examples
    --------
    >>> from svgwriter._internal._generation import bump, generation
    >>> before = generation()
    >>> bump()
    >>> generation() is before
    False
    """
    _CURRENT[0] = _SHAPES[0] = None


def generation() -> object:
    """The current generation; the same object means nothing changed in between.

    Returns
    -------
    object
        A marker compared by identity.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._generation import generation
    >>> el = svg.rect(0, 0, 1, 1)
    >>> before = generation()
    >>> generation() is before
    True
    >>> el.attributes["width"] = 2
    >>> generation() is before
    False
    """
    current = _CURRENT[0]
    if current is None:
        current = _CURRENT[0] = object()
    return current


def shape_generation() -> object:
    """The current shape generation; the same object means nothing changed in between but moves.

    Returns
    -------
    object
        A marker compared by identity.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._generation import shape_generation
    >>> el = svg.rect(0, 0, 1, 1)
    >>> before = shape_generation()
    >>> el.translate(5, 0) and shape_generation() is before
    True
    >>> el.width = 2
    >>> shape_generation() is before
    False
    """
    current = _SHAPES[0]
    if current is None:
        current = _SHAPES[0] = object()
    return current


def moved(attributes: dict[str, Any], key: str, value: Any) -> None:
    """Write (or with *value* None, remove) the transform attribute *key*: the generation moves, the shape
    generation stays.

    Examples
    --------
    >>> from svgwriter._internal._generation import Attributes, generation, moved, shape_generation
    >>> attributes = Attributes(width=1)
    >>> before, shapes = generation(), shape_generation()
    >>> moved(attributes, "transform", "translate(1)")
    >>> generation() is before, shape_generation() is shapes, attributes["transform"]
    (False, True, 'translate(1)')
    """
    if value is None:
        if key not in attributes:
            return
        dict.__delitem__(attributes, key)
    else:
        dict.__setitem__(attributes, key, value)
    _CURRENT[0] = None
    if type(attributes) is Attributes:
        attributes.stamp = None


def arranged(element: Any, name: str, value: Any) -> None:
    """Set a layout's arranged field *name* (its size): the generation moves, the shape generation stays,
    since only layout boxes read it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._generation import arranged, generation, shape_generation
    >>> stack = svg.VStack()
    >>> before, shapes = generation(), shape_generation()
    >>> arranged(stack, "_size", (1.0, 2.0))
    >>> generation() is before, shape_generation() is shapes
    (False, True)
    """
    object.__setattr__(element, name, value)
    _CURRENT[0] = None


def id_epoch() -> object:
    """The current id epoch; the same object means no id was written and no child list edited in between.

    Returns
    -------
    object
        A marker compared by identity.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._generation import id_epoch
    >>> el = svg.rect(0, 0, 1, 1)
    >>> before = id_epoch()
    >>> el.attributes["width"] = 2
    >>> id_epoch() is before
    True
    >>> el.attributes["id"] = "a"
    >>> id_epoch() is before
    False
    """
    current = _IDS[0]
    if current is None:
        current = _IDS[0] = object()
    return current


def attributes_stamp(attributes: Any) -> object:
    """A marker for the current contents of a tracked attribute dict; the same object means no write since.

    Examples
    --------
    >>> from svgwriter._internal._generation import Attributes, attributes_stamp
    >>> attributes = Attributes(width=1)
    >>> before = attributes_stamp(attributes)
    >>> attributes_stamp(attributes) is before
    True
    >>> attributes["width"] = 2
    >>> attributes_stamp(attributes) is before
    False
    """
    marker = getattr(attributes, "stamp", None)
    if marker is None:
        marker = object()
        try:
            attributes.stamp = marker
        except AttributeError:
            return marker
    return marker


def set_generation(marker: object) -> None:
    """Put the generation back to *marker*, after work that changed only throwaway elements.

    Examples
    --------
    >>> from svgwriter._internal._generation import bump, generation, set_generation
    >>> before = generation()
    >>> bump()
    >>> set_generation(before)
    >>> generation() is before
    True
    """
    _CURRENT[0] = marker



@contextmanager
def frozen_rules() -> Generator[None, None, None]:
    """Collect each tree's style rules once for the block, for many lookups while no ``<style>`` changes.

    Joins an enclosing block, so nesting is free.

    Yields
    ------
    None

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.attributes.rules import frozen_rules, rules_of
    >>> doc = svg.io.parse('<svg xmlns="http://www.w3.org/2000/svg"><style>.a{fill:red}</style></svg>')
    >>> with frozen_rules():
    ...     rules_of(doc) is rules_of(doc)
    True
    """
    if FROZEN_RULES.get() is not None:
        yield
        return
    token = FROZEN_RULES.set({})
    try:
        yield
    finally:
        FROZEN_RULES.reset(token)


class Attributes(dict[str, Any]):
    """An element's attribute dict that bumps the generation on every write.

    Each write also clears its own :attr:`stamp`, so :func:`attributes_stamp` tells whether this one dict
    changed (followers check their sources this way without measuring them).

    Examples
    --------
    >>> from svgwriter._internal._generation import Attributes, generation
    >>> attributes = Attributes(width=1)
    >>> before = generation()
    >>> attributes["width"] = 2
    >>> generation() is not before
    True
    """

    __slots__ = ("stamp",)

    def __setitem__(self, key: str, value: Any) -> None:
        dict.__setitem__(self, key, value)
        _CURRENT[0] = _SHAPES[0] = self.stamp = None
        if key == "id":
            _IDS[0] = None

    def __delitem__(self, key: str) -> None:
        dict.__delitem__(self, key)
        _CURRENT[0] = _SHAPES[0] = self.stamp = None
        if key == "id":
            _IDS[0] = None

    def __ior__(self, other: Any) -> Attributes:  # type: ignore[override,misc]
        dict.update(self, other)
        _CURRENT[0] = _SHAPES[0] = _IDS[0] = self.stamp = None
        return self

    def pop(self, key: str, *default: Any) -> Any:  # type: ignore[override]
        if key not in self:
            return dict.pop(self, key, *default)
        value = dict.pop(self, key)
        _CURRENT[0] = _SHAPES[0] = self.stamp = None
        if key == "id":
            _IDS[0] = None
        return value

    def popitem(self) -> tuple[str, Any]:
        try:
            return dict.popitem(self)
        finally:
            _CURRENT[0] = _SHAPES[0] = _IDS[0] = self.stamp = None

    def clear(self) -> None:
        dict.clear(self)
        _CURRENT[0] = _SHAPES[0] = _IDS[0] = self.stamp = None

    def update(self, *args: Any, **kwargs: Any) -> None:
        items = dict(*args, **kwargs)
        dict.update(self, items)
        _CURRENT[0] = _SHAPES[0] = self.stamp = None
        if "id" in items:
            _IDS[0] = None

    def setdefault(self, key: str, default: Any = None) -> Any:
        if key in self:
            return dict.__getitem__(self, key)
        self[key] = default
        return default


class Children(list[T]):
    """An element's child list that bumps the generation on every edit.

    Examples
    --------
    >>> from svgwriter._internal._generation import Children, generation
    >>> children = Children()
    >>> before = generation()
    >>> children.append("text")
    >>> generation() is not before
    True
    """

    __slots__ = ()

    def __setitem__(self, index: Any, value: Any) -> None:
        list.__setitem__(self, index, value)
        _CURRENT[0] = _SHAPES[0] = _IDS[0] = None

    def __delitem__(self, index: SupportsIndex | slice) -> None:
        list.__delitem__(self, index)
        _CURRENT[0] = _SHAPES[0] = _IDS[0] = None

    def __iadd__(self, other: Iterable[T]) -> Children[T]:  # type: ignore[override,misc]
        list.extend(self, other)
        _CURRENT[0] = _SHAPES[0] = _IDS[0] = None
        return self

    def __imul__(self, times: SupportsIndex) -> Children[T]:  # type: ignore[override,misc]
        list.__imul__(self, times)
        _CURRENT[0] = _SHAPES[0] = _IDS[0] = None
        return self

    def append(self, value: T) -> None:
        list.append(self, value)
        _CURRENT[0] = _SHAPES[0] = _IDS[0] = None

    def extend(self, values: Iterable[T]) -> None:
        list.extend(self, values)
        _CURRENT[0] = _SHAPES[0] = _IDS[0] = None

    def insert(self, index: SupportsIndex, value: T) -> None:
        list.insert(self, index, value)
        _CURRENT[0] = _SHAPES[0] = _IDS[0] = None

    def remove(self, value: T) -> None:
        list.remove(self, value)
        _CURRENT[0] = _SHAPES[0] = _IDS[0] = None

    def pop(self, index: SupportsIndex = -1) -> T:
        try:
            return list.pop(self, index)
        finally:
            _CURRENT[0] = _SHAPES[0] = _IDS[0] = None

    def clear(self) -> None:
        list.clear(self)
        _CURRENT[0] = _SHAPES[0] = _IDS[0] = None

    def sort(self, *args: Any, **kwargs: Any) -> None:
        list.sort(self, *args, **kwargs)
        _CURRENT[0] = _SHAPES[0] = _IDS[0] = None

    def reverse(self) -> None:
        list.reverse(self)
        _CURRENT[0] = _SHAPES[0] = _IDS[0] = None


def tracked_attributes(value: Any) -> Attributes:
    """*value* as a tracked attribute dict: itself when it already is one, else a tracked copy.

    Parameters
    ----------
    value : mapping
        The attributes.

    Returns
    -------
    Attributes
        The tracked dict.

    Examples
    --------
    >>> from svgwriter._internal._generation import tracked_attributes
    >>> type(tracked_attributes({"x": 1})).__name__
    'Attributes'
    """
    return value if type(value) is Attributes else Attributes(value)


def tracked_children(value: Any) -> Children[Any]:
    """*value* as a tracked child list: itself when it already is one, else a tracked copy.

    Parameters
    ----------
    value : iterable
        The children.

    Returns
    -------
    Children
        The tracked list.

    Examples
    --------
    >>> from svgwriter._internal._generation import tracked_children
    >>> type(tracked_children(["a"])).__name__
    'Children'
    """
    return value if type(value) is Children else Children(value)
