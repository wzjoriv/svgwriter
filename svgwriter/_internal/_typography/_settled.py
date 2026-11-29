"""
Text measurements remembered for a block in which no text, font or style changes.
"""

from __future__ import annotations

from collections.abc import Callable, Generator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ...model.elements.core import Element

__all__ = ["settled_text", "settled_value"]

_SETTLED: ContextVar[dict[tuple[int, str], tuple[Element, Any]] | None] = ContextVar(
    "svgwriter_settled_text", default=None)


@contextmanager
def settled_text() -> Generator[None, None, None]:
    """Measure each text once for the block, while no text, font or style changes (joins an open block).

    Painting serializes a tree once per layer between real-glyph texts, and every serialization asks
    for the boxes of transformed groups; inside the block each text's box is computed once.

    Yields
    ------
    None

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._typography._settled import settled_text
    >>> label = svg.text("7", font_size=20)
    >>> with settled_text():
    ...     label.local_bbox() is label.local_bbox()
    True
    """
    if _SETTLED.get() is not None:
        yield
        return
    token = _SETTLED.set({})
    try:
        yield
    finally:
        _SETTLED.reset(token)


def settled_value(text: Element, name: str, compute: Callable[[], Any]) -> Any:
    """``compute()`` for *text*, remembered under *name* inside a :func:`settled_text` block.

    Parameters
    ----------
    text : Element
        The text the value belongs to.
    name : str
        Which value (``"bbox"``, ...).
    compute : callable
        Makes the value.

    Returns
    -------
    object
        The value, computed once per block.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._typography._settled import settled_value
    >>> settled_value(svg.text("a"), "answer", lambda: 42)
    42
    """
    cache = _SETTLED.get()
    if cache is None:
        return compute()
    known = cache.get((id(text), name))
    if known is None or known[0] is not text:
        known = cache[(id(text), name)] = (text, compute())
    return known[1]
