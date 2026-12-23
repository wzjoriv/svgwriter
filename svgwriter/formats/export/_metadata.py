"""
A document's own title and description, which formats with metadata fields write and read back.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...document import Document

__all__ = ["described", "description_of", "title_of"]


def title_of(document: Document) -> str | None:
    """The text of the document's ``<title>`` (a child of its root, as ``accessible_title`` adds), or None.

    Parameters
    ----------
    document : Document
        The document.

    Returns
    -------
    str or None
        The title, stripped; None when there is none or it is empty.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.accessible_title("Sales")
    >>> title_of(doc)
    'Sales'
    """
    return _child_text(document, "title")


def description_of(document: Document) -> str | None:
    """The text of the document's ``<desc>`` (a child of its root), or None.

    Parameters
    ----------
    document : Document
        The document.

    Returns
    -------
    str or None
        The description, stripped; None when there is none or it is empty.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.accessible_description("Q3 sales by region")
    >>> description_of(doc)
    'Q3 sales by region'
    """
    return _child_text(document, "desc")


def described(document: Document, title: str | None, description: str | None = None) -> Document:
    """*document* with the title and description a file recorded, added as its ``<title>`` and ``<desc>``.

    Parameters
    ----------
    document : Document
        A document just read; changed in place.
    title, description : str or None
        The recorded texts; None or empty adds nothing.

    Returns
    -------
    Document
        *document*.

    Examples
    --------
    >>> import svgwriter as svg
    >>> title_of(described(svg.Document(10, 10), "Read back"))
    'Read back'
    """
    if title and title.strip():
        document.accessible_title(title.strip())
    if description and description.strip():
        document.accessible_description(description.strip())
    return document


def _child_text(document: Document, tag: str) -> str | None:
    found = next((child for child in document.root.children
                  if not isinstance(child, str) and child.tag == tag), None)
    text = found.text_content.strip() if found is not None and found.text_content else ""
    return text or None
