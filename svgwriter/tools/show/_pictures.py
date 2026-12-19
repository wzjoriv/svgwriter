"""
What ``show()`` draws: any drawable as a document, at a moment of its animation, several side by side.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from ...document import Document
from ...model.elements import Element, Svg
from ._constants import GAP

__all__ = ["document_of", "side_by_side"]


def document_of(item: Any, seconds: float | None = None) -> Document:
    """*item* as a document: a document itself, an element alone in a fitted page, or anything a page can add.

    Raises
    ------
    TypeError
        If *item* has no picture.
    """
    if isinstance(item, Document):
        page = item
    elif isinstance(item, Element):
        page = Document(root=item.clone()) if isinstance(item, Svg) and item.parent is None else item._preview()
    elif hasattr(item, "__svgwriter__") and not hasattr(item, "_repr_svg_"):
        return document_of(item.__svgwriter__(), seconds)
    else:
        page = Document()
        try:
            page.add(item)
        except TypeError:
            raise TypeError(f"show() draws documents, elements, components, charts and other objects with a "
                            f"picture; got {type(item).__name__}") from None
        page.fit_to_content()
    return page.snapshot(seconds) if seconds is not None else page


def side_by_side(pages: Sequence[Document]) -> Document:
    """One document holding *pages* in a row, or the only page itself."""
    if len(pages) == 1:
        return pages[0]
    from ...model.layout import HStack

    row = Document()
    row.add(HStack(*(page.root.clone() for page in pages), gap=GAP))
    return row.fit_to_content()
