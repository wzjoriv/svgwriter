"""
The tree generation: a counter that moves on every change to any element, so a cached result can tell it is stale.

Layout groups stamp their arrangement with the generation it was made at and arrange again only once the
generation has moved. Every write bumps it: attribute and child edits (through the tracked ``attributes``
and ``children`` containers), instance fields set on an element, inline style edits and the side tables
the cascade and layouts read (class rules, document themes, layout options, registered typefaces).
"""

from __future__ import annotations

from collections.abc import Iterable
from itertools import count
from typing import Any, SupportsIndex, TypeVar

__all__ = ["Attributes", "Children", "bump", "generation", "tracked_attributes", "tracked_children"]

T = TypeVar("T")

_COUNTER = count(1)
_CURRENT = [0]
"""The latest generation; ``next`` on the counter is atomic, so each bump stores a value never seen before."""
_ON = [False]
"""Whether anything reads the generation yet; off until the first layout group, so plain drawing pays almost nothing."""


def enable() -> None:
    """Start counting (called when the first layout group is made; nothing before it can hold a stamp).

    Examples
    --------
    >>> from svgwriter._internal._generation import enable
    >>> enable()
    """
    _ON[0] = True


def bump() -> None:
    """Move the generation on; call it after a change that can affect measuring, layout or output.

    Examples
    --------
    >>> from svgwriter._internal._generation import bump, enable, generation
    >>> enable()
    >>> before = generation()
    >>> bump()
    >>> generation() != before
    True
    """
    if _ON[0]:
        _CURRENT[0] = next(_COUNTER)


def generation() -> int:
    """The current generation; equal values mean nothing changed in between.

    Returns
    -------
    int
        The generation.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._generation import enable, generation
    >>> enable()
    >>> el = svg.rect(0, 0, 1, 1)
    >>> before = generation()
    >>> el.attributes["width"] = 2
    >>> generation() != before
    True
    """
    return _CURRENT[0]


class Attributes(dict[str, Any]):
    """An element's attribute dict that bumps the generation on every write.

    Examples
    --------
    >>> from svgwriter._internal._generation import Attributes, enable, generation
    >>> enable()
    >>> attributes = Attributes(width=1)
    >>> before = generation()
    >>> attributes["width"] = 2
    >>> generation() != before
    True
    """

    __slots__ = ()

    def __setitem__(self, key: str, value: Any) -> None:
        dict.__setitem__(self, key, value)
        if _ON[0]:
            _CURRENT[0] = next(_COUNTER)

    def __delitem__(self, key: str) -> None:
        dict.__delitem__(self, key)
        if _ON[0]:
            _CURRENT[0] = next(_COUNTER)

    def __ior__(self, other: Any) -> Attributes:  # type: ignore[override,misc]
        dict.update(self, other)
        if _ON[0]:
            _CURRENT[0] = next(_COUNTER)
        return self

    def pop(self, *args: Any) -> Any:  # type: ignore[override]
        try:
            return dict.pop(self, *args)
        finally:
            if _ON[0]:
                _CURRENT[0] = next(_COUNTER)

    def popitem(self) -> tuple[str, Any]:
        try:
            return dict.popitem(self)
        finally:
            if _ON[0]:
                _CURRENT[0] = next(_COUNTER)

    def clear(self) -> None:
        dict.clear(self)
        if _ON[0]:
            _CURRENT[0] = next(_COUNTER)

    def update(self, *args: Any, **kwargs: Any) -> None:
        dict.update(self, *args, **kwargs)
        if _ON[0]:
            _CURRENT[0] = next(_COUNTER)

    def setdefault(self, key: str, default: Any = None) -> Any:
        try:
            return dict.setdefault(self, key, default)
        finally:
            if _ON[0]:
                _CURRENT[0] = next(_COUNTER)


class Children(list[T]):
    """An element's child list that bumps the generation on every edit.

    Examples
    --------
    >>> from svgwriter._internal._generation import Children, enable, generation
    >>> enable()
    >>> children = Children()
    >>> before = generation()
    >>> children.append("text")
    >>> generation() != before
    True
    """

    __slots__ = ()

    def __setitem__(self, index: Any, value: Any) -> None:
        list.__setitem__(self, index, value)
        if _ON[0]:
            _CURRENT[0] = next(_COUNTER)

    def __delitem__(self, index: SupportsIndex | slice) -> None:
        list.__delitem__(self, index)
        if _ON[0]:
            _CURRENT[0] = next(_COUNTER)

    def __iadd__(self, other: Iterable[T]) -> Children[T]:  # type: ignore[override,misc]
        list.extend(self, other)
        if _ON[0]:
            _CURRENT[0] = next(_COUNTER)
        return self

    def __imul__(self, times: SupportsIndex) -> Children[T]:  # type: ignore[override,misc]
        list.__imul__(self, times)
        if _ON[0]:
            _CURRENT[0] = next(_COUNTER)
        return self

    def append(self, value: T) -> None:
        list.append(self, value)
        if _ON[0]:
            _CURRENT[0] = next(_COUNTER)

    def extend(self, values: Iterable[T]) -> None:
        list.extend(self, values)
        if _ON[0]:
            _CURRENT[0] = next(_COUNTER)

    def insert(self, index: SupportsIndex, value: T) -> None:
        list.insert(self, index, value)
        if _ON[0]:
            _CURRENT[0] = next(_COUNTER)

    def remove(self, value: T) -> None:
        list.remove(self, value)
        if _ON[0]:
            _CURRENT[0] = next(_COUNTER)

    def pop(self, index: SupportsIndex = -1) -> T:
        try:
            return list.pop(self, index)
        finally:
            if _ON[0]:
                _CURRENT[0] = next(_COUNTER)

    def clear(self) -> None:
        list.clear(self)
        if _ON[0]:
            _CURRENT[0] = next(_COUNTER)

    def sort(self, *args: Any, **kwargs: Any) -> None:
        list.sort(self, *args, **kwargs)
        if _ON[0]:
            _CURRENT[0] = next(_COUNTER)

    def reverse(self) -> None:
        list.reverse(self)
        if _ON[0]:
            _CURRENT[0] = next(_COUNTER)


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
