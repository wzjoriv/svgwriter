"""
Followers: elements drawn from other elements (connectors, kept placements, callout tails), redrawn lazily.

A follower names what it follows (``_follow_sources``) and how to draw itself again (``_follow_redo``).
:func:`follow` runs before output and when a follower is measured: when the tree generation has not moved
since the last pass it returns at once; otherwise each follower whose sources changed is redrawn, the
followers it follows first. Whether a source changed is read from change markers, not by measuring: a
shape's own attributes and those of every ancestor (each attribute dict's
:func:`~svgwriter._internal._generation.attributes_stamp`), and the follower's own the same way; anything
else (groups, text) is compared by its box on the page. A loop raises
:class:`~svgwriter.errors.FollowCycleError`; a source that left the follower's document warns once with
:class:`~svgwriter.errors.FollowWarning`.
"""

from __future__ import annotations

import warnings
import weakref
from collections.abc import Generator
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

from ._boxes import measured_box
from ._constants import FOLLOW_KEY, FOLLOW_LEAF_TAGS, FOLLOW_LOST, FOLLOW_PARSED, FOLLOW_PASS
from ._errors import FollowCycleError, FollowWarning
from ._frames import space_matrix, top_space
from ._generation import attributes_stamp, generation

if TYPE_CHECKING:
    from ..model.elements.core import Element

__all__ = ["box_exit", "box_in", "follow", "follow_now", "follow_one", "holding", "is_follower", "settle_read", "track",
           "untrack"]

_LIVE: weakref.WeakValueDictionary[int, Any] = weakref.WeakValueDictionary()
"""Every follower, by ``id``."""

_STATE: list[Any] = [None, set(), 0, 0]
"""The generation of the last full pass, the ids of followers being redrawn now, how many outputs hold them, and
how many times a follower started following."""


def track(element: Element) -> None:
    """Make *element* a follower: it is redrawn whenever what it follows changes.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._follow import is_follower
    >>> doc = svg.Document(60, 20)
    >>> is_follower(doc.line(doc.rect(0, 0, 10, 10), doc.rect(40, 0, 10, 10)))
    True
    """
    _LIVE[id(element)] = element
    element.__dict__.pop(FOLLOW_KEY, None)
    element.__dict__.pop(FOLLOW_LOST, None)
    _STATE[0] = None
    _STATE[3] += 1


def untrack(element: Element) -> None:
    """Stop *element* following anything.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._follow import is_follower, untrack
    >>> doc = svg.Document(60, 20)
    >>> wire = doc.line(doc.rect(0, 0, 10, 10), doc.rect(40, 0, 10, 10))
    >>> untrack(wire)
    >>> is_follower(wire)
    False
    """
    if _LIVE.get(id(element)) is element:
        del _LIVE[id(element)]
    element.__dict__.pop(FOLLOW_KEY, None)


def is_follower(element: Any) -> bool:
    """Whether *element* is a follower.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._follow import is_follower
    >>> is_follower(svg.rect(0, 0, 1, 1))
    False
    """
    return _LIVE.get(id(element)) is element


def follow(root: Element | None = None) -> None:
    """Redraw every follower whose sources changed since it was drawn.

    Parameters
    ----------
    root : Element, optional
        Only redraw the followers in the tree *root* is in; a follower draws from its own tree only, so the
        others are left for when their tree is output. Defaults to None (every follower).

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._follow import follow
    >>> doc = svg.Document(100, 20)
    >>> a, b = doc.rect(0, 0, 10, 10), doc.rect(40, 0, 10, 10)
    >>> wire = doc.line(a, b)
    >>> _ = b.translate(40, 0)
    >>> follow(doc.root)
    >>> str(wire.d)
    'M10 5 L80 5'
    """
    if not _LIVE or _STATE[0] is generation() or _STATE[2]:
        return
    if root is None:
        for element in list(_LIVE.values()):
            _update(element, ())
        _STATE[0] = generation()
        return
    home = top_space(root)
    seen = home.__dict__.get(FOLLOW_PASS)
    if seen is not None and seen[0] is generation() and seen[1] == _STATE[3]:
        return
    for element in [element for element in _LIVE.values() if top_space(element) is home]:
        _update(element, ())
    object.__setattr__(home, FOLLOW_PASS, (generation(), _STATE[3]))


def follow_one(element: Element) -> None:
    """Redraw *element* (and the followers it follows) when what it follows changed; a no-op while drawing it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._follow import follow_one
    >>> doc = svg.Document(100, 20)
    >>> a, b = doc.rect(0, 0, 10, 10), doc.rect(40, 0, 10, 10)
    >>> wire = doc.line(a, b)
    >>> _ = a.translate(0, 0)
    >>> follow_one(wire)
    >>> str(wire.d)
    'M10 5 L40 5'
    """
    if _LIVE.get(id(element)) is element and _STATE[0] is not generation() and not _STATE[2]:
        _update(element, ())


@contextmanager
def holding(root: Element | None = None) -> Generator[None, None, None]:
    """Bring the followers in *root*'s tree (None: every follower) up to date, then keep every follower as it is
    for the block (output changes the tree for a while, with role classes and effects, and puts it back).

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._follow import holding
    >>> doc = svg.Document(100, 20)
    >>> a, b = doc.rect(0, 0, 10, 10), doc.rect(40, 0, 10, 10)
    >>> wire = doc.line(a, b)
    >>> with holding():
    ...     _ = b.translate(40, 0)
    ...     str(wire.d)
    'M10 5 L40 5'
    """
    follow(root)
    _STATE[2] += 1
    try:
        yield
    finally:
        _STATE[2] -= 1


def follow_now(element: Element) -> None:
    """Draw *element* from its sources now, as when it starts following; raises on a loop.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._follow import follow_now
    >>> doc = svg.Document(100, 20)
    >>> wire = doc.line(doc.rect(0, 0, 10, 10), doc.rect(40, 0, 10, 10))
    >>> follow_now(wire)
    >>> str(wire.d)
    'M10 5 L40 5'
    """
    _update(element, ())


def settle_read(root: Element) -> None:
    """Take the followers read from a file into *root*'s tree as drawn: each draws again once a source moves.

    A file keeps a connector's line as it was saved (or as another program drew it); reopening and saving
    writes it unchanged, while moving an end afterwards draws it again.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(100, 40)
    >>> _ = doc.line(doc.rect(0, 0, 20, 20), doc.rect(80, 0, 20, 20))
    >>> text = doc.to_string().replace('d="M20 10 L80 10"', 'd="M20 10 L50 12 L80 10"')
    >>> opened = svg.Document.from_string(text)
    >>> wire = opened.root[-1]
    >>> str(wire.d)
    'M20 10 L50 12 L80 10'
    >>> _ = wire.target.translate(0, 5)
    >>> str(wire.d)
    'M20 10.625 L80 14.375'
    """
    home = top_space(root)
    for element in list(_LIVE.values()):
        if FOLLOW_PARSED not in element.__dict__ or top_space(element) is not home:
            continue
        del element.__dict__[FOLLOW_PARSED]
        sources = element._follow_sources()  # type: ignore[attr-defined]
        if all(source is not None and top_space(source) is home for source in sources):
            object.__setattr__(element, FOLLOW_KEY, _key(element, sources))


def box_in(element: Element | None, space: Element | None) -> tuple[float, ...] | None:
    """*element*'s box in the user space of *space* (None: the page), as a tuple; None when it has none.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._follow import box_in
    >>> doc = svg.Document(100, 100)
    >>> g = doc.add(svg.Group()).translate(10, 0)
    >>> box_in(g.rect(0, 0, 5, 5), doc.root), box_in(g[0], g)
    ((10.0, 0.0, 5.0, 5.0), (0.0, 0.0, 5.0, 5.0))
    """
    box = measured_box(getattr(element, "bbox", None))
    if element is None or box is None:
        return None
    if element.parent is space:
        return tuple(box)
    inner = space_matrix(element.parent) if element.parent is not None else None
    outer = space_matrix(space).inverse() if space is not None else None
    corners = ((box.x, box.y), (box.right, box.y), (box.x, box.bottom), (box.right, box.bottom))
    for matrix in (inner, outer):
        if matrix is not None:
            corners = tuple(tuple(matrix.map(*point)) for point in corners)  # type: ignore[assignment]
    xs, ys = [point[0] for point in corners], [point[1] for point in corners]
    return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)


def box_exit(box: Any, dx: float, dy: float) -> tuple[float, float]:
    """Where the ray from the center of *box* (``x, y, width, height``) along ``(dx, dy)`` leaves it.

    Examples
    --------
    >>> from svgwriter._internal._follow import box_exit
    >>> box_exit((0, 0, 10, 4), 1, 1)
    (7.0, 4.0)
    """
    x, y, width, height = box
    cx, cy = x + width / 2, y + height / 2
    reach = [half / abs(step) for half, step in ((width / 2, dx), (height / 2, dy)) if step]
    t = min(reach) if reach else 0.0
    return cx + dx * t, cy + dy * t


def _update(element: Element, chain: tuple[Element, ...]) -> None:
    busy: set[int] = _STATE[1]
    if id(element) in busy:
        return
    if any(link is element for link in chain):
        names = " through ".join(_name(link) for link in chain[1:]) or _name(element)
        raise FollowCycleError(f"{_name(element)} follows itself through {names}; drop keep=True on one of them")
    sources = element._follow_sources()  # type: ignore[attr-defined]
    for source in sources:
        if source is not None and _LIVE.get(id(source)) is source:
            _update(source, (*chain, element))
    if not _present(element, sources):
        return
    key = _key(element, sources)
    if element.__dict__.get(FOLLOW_KEY) == key:
        return
    busy.add(id(element))
    try:
        element._follow_redo()  # type: ignore[attr-defined]
    finally:
        busy.discard(id(element))
    object.__setattr__(element, FOLLOW_KEY, _key(element, element._follow_sources()))  # type: ignore[attr-defined]


def _key(element: Element, sources: tuple[Element | None, ...]) -> tuple[Any, ...]:
    """What *element* was drawn from: a change marker for each source and for its own place in the tree."""
    marks = tuple(_chain(source) if source.tag in FOLLOW_LEAF_TAGS else box_in(source, None)
                  for source in sources if source is not None)
    return marks, _chain(element)


def _chain(element: Element) -> tuple[object, ...]:
    """The attribute markers of *element* and each of its ancestors."""
    marks = []
    node: Element | None = element
    while node is not None:
        marks.append(attributes_stamp(node.attributes))
        node = node.parent
    return tuple(marks)


def _name(element: Element) -> str:
    return f"<{element.tag} id={element.id!r}>" if element.id else f"<{element.tag}>"


def _present(element: Element, sources: tuple[Element | None, ...]) -> bool:
    """Whether every source is in *element*'s tree; warns once when one left the document *element* is in."""
    home = top_space(element)
    lost = any(source is None or top_space(source) is not home for source in sources)
    if lost and home.tag != "svg":
        return False
    if lost and not element.__dict__.get(FOLLOW_LOST):
        object.__setattr__(element, FOLLOW_LOST, True)
        warnings.warn(f"<{element.tag}> follows an element that is no longer in its document; "
                      "it stays where it was drawn last", FollowWarning, stacklevel=4)
    elif not lost and element.__dict__.get(FOLLOW_LOST):
        object.__setattr__(element, FOLLOW_LOST, False)
    return not lost
