"""
Cached element boxes: ``bbox``, ``local_bbox``, ``visual_bbox`` and ``exact_bbox`` are properties that
remember their value until anything changes.

Each element keeps its boxes with the tree generation (:mod:`._generation`) and the context outside the tree
that measuring reads (the active theme and the static-fonts switch), as layout stamps do; a read with the same
generation and context returns the kept box. A box is kept only when computing it changed nothing (a first read
that arranges a layout moves the generation, so the next read keeps it). The open layout pass is part of the
context: a box measured inside a pass is reused only in that pass, while arranging leaves the tree unchanged.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeVar

from ._errors import RelativeLengthError
from ._generation import LAYOUT_PASS, generation

if TYPE_CHECKING:
    from ..model.elements.core import Element

__all__ = ["BOXES", "cached_box"]

T = TypeVar("T")

BOXES = "_boxes"
"""The instance field holding an element's kept boxes: ``(generation, (pass, theme, static_fonts), {kind: box})``."""

_CONTEXT: list[Any] = []
"""Readers of the layout pass, the active theme and the static-fonts switch, bound on first use."""


def _context() -> list[Any]:
    if not _CONTEXT:
        from ..model.theme.theme import active_theme
        from ._typography._font_match import STATIC_FONTS

        _CONTEXT.extend((LAYOUT_PASS.get, active_theme, STATIC_FONTS.get))
    return _CONTEXT


def _measure(compute: Callable[[], T]) -> T:
    """*compute*'s box, or None when it rests on a percentage with no viewport to resolve against."""
    try:
        return compute()
    except RelativeLengthError:
        return None  # type: ignore[return-value]


def cached_box(element: Element, kind: str, compute: Callable[[], T]) -> T:
    """*element*'s box of *kind*, kept until the tree or the measuring context changes.

    Parameters
    ----------
    element : Element
        The measured element.
    kind : str
        Which box (``"bbox"``, ``"local"``, ``"visual"``, ``"exact"``).
    compute : callable
        Computes the box when it is not kept.

    Returns
    -------
    object
        The box.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._boxes import cached_box
    >>> calls = []
    >>> dot = svg.circle(0, 0, 1)
    >>> first = cached_box(dot, "test", lambda: calls.append(1) or len(calls))
    >>> cached_box(dot, "test", lambda: calls.append(1) or len(calls)), len(calls)
    (1, 1)
    >>> dot.r = 2
    >>> cached_box(dot, "test", lambda: calls.append(1) or len(calls))
    2
    """
    layout, theme, static = _context()
    marker = generation()
    context = (layout(), theme(), static())
    fields = element.__dict__
    kept = fields.get(BOXES)
    if kept is not None and kept[0] is marker and all(old is new for old, new in zip(kept[1], context, strict=True)):
        boxes = kept[2]
        if kind in boxes:
            return boxes[kind]  # type: ignore[no-any-return]
    else:
        kept = None
    value = _measure(compute)
    if generation() is marker:
        if kept is None:
            fields[BOXES] = (marker, context, {kind: value})
        else:
            kept[2][kind] = value
    return value
