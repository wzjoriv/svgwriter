"""
The ``drawing`` decorator: a function drawing into a fresh document.
"""

from __future__ import annotations

import functools
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Concatenate, overload

from ..._internal._typing import P
from ...document import Document

if TYPE_CHECKING:
    from ..._document.sizes import PageSize
    from ...types import LengthLike

__all__ = ["drawing"]

Drawer = Callable[Concatenate[Document, P], object]
Decorator = Callable[[Drawer[P]], Callable[P, Document]]


@overload
def drawing(width: Drawer[P], /) -> Callable[P, Document]: ...
@overload
def drawing(width: LengthLike | None = None, height: LengthLike | None = None, *,
            size: str | PageSize | tuple[LengthLike, LengthLike] | None = None, **root: Any) -> Decorator[P]: ...
def drawing(width: Any = None, height: LengthLike | None = None, *,
            size: str | PageSize | tuple[LengthLike, LengthLike] | None = None, **root: Any) -> Any:
    """Turn ``f(doc, *args)`` into ``f(*args) -> Document``.

    The decorated function receives a fresh :class:`~svgwriter.Document` on every call and draws into it;
    its return value is ignored. Used bare (``@svg.drawing``) the document has no set size and takes it
    from its content, like ``svg.Document()``.

    Parameters
    ----------
    width, height : float, str or Length, optional
        Size of the document created for each call.
    size : str, PageSize or (width, height), optional
        The size as one value, as ``svg.Document(size=)`` takes it; not together with *width* and *height*.
    **root
        Attributes forwarded to the :class:`~svgwriter.Document` constructor.

    Returns
    -------
    callable
        A decorator producing a function that returns the finished document; used bare, that function.

    Examples
    --------
    >>> import svgwriter as svg
    >>> @svg.drawing(10, 10)
    ... def dot(doc, color="red"):
    ...     doc.add(svg.Path("M5 5 h1", stroke=color))
    >>> isinstance(dot(), svg.Document)
    True
    >>> @svg.drawing(size="a4")
    ... def page(doc):
    ...     doc.rect(10, 10, 50, 50)
    >>> str(page().root.get("width"))
    '210mm'
    >>> @svg.drawing
    ... def badge(doc):
    ...     doc.circle(5, 5, 5)
    >>> badge().root.get("width") is None
    True
    """
    if callable(width) and not isinstance(width, (int, float)):
        return drawing()(width)

    def decorate(func: Drawer[P]) -> Callable[P, Document]:
        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> Document:
            doc = Document(width, height, size=size, **root)
            func(doc, *args, **kwargs)
            return doc

        return wrapper

    return decorate
