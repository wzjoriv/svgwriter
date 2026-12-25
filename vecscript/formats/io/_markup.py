"""
Small serialization helpers: attribute order, namespaces, inline content and text files.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from typing import IO, TYPE_CHECKING, Any

from ..._internal._component import maker_of
from ..._internal._constants import SVG_NS, XLINK_NS
from ...model.elements.core import Category, Element
from ._constants import NAMESPACE_DECLARATION, RANK, STANDARD_NAMESPACES, STANDARD_PREFIXES

if TYPE_CHECKING:
    from ...types import PathLike

__all__ = ["default_namespaces", "inline_content", "is_foreign_attribute", "is_foreign_element", "open_text", "ordered", "split_name",
           "used_namespaces"]


def ordered(attributes: dict[str, Any]) -> list[tuple[str, Any]]:
    """``id`` and geometry first (in a conventional order), then the rest as inserted."""
    lead = sorted((item for item in attributes.items() if item[0] in RANK), key=lambda item: RANK[item[0]])
    return lead + [item for item in attributes.items() if item[0] not in RANK]


def default_namespaces() -> dict[str, str]:
    """The ``xmlns`` and ``xmlns:xlink`` declarations written on a root."""
    return {"xmlns": SVG_NS, "xmlns:xlink": XLINK_NS}


def is_foreign_element(element: Element) -> bool:
    """Whether *element* is in a namespace other than SVG (``<sodipodi:namedview>``, a future metadata tag)."""
    namespace = getattr(element, "namespace", None)
    return bool(namespace) and namespace != SVG_NS


def is_foreign_attribute(key: str) -> bool:
    """Whether attribute *key* (``{uri}name``, ``prefix:name`` or an ``xmlns:prefix`` declaration) is outside the
    standard SVG, XLink and XML namespaces. Plain SVG output drops exactly these."""
    if key.startswith("{"):
        return key[1:].partition("}")[0] not in STANDARD_NAMESPACES
    prefix, colon, local = key.partition(":")
    if not colon:
        return False
    return (local if prefix == NAMESPACE_DECLARATION else prefix) not in STANDARD_PREFIXES


def inline_content(element: Element) -> bool:
    """Whether *element*'s children are written on one line (text content or mixed text)."""
    return element.category is Category.TEXT_CONTENT or any(isinstance(c, str) for c in element.children)


def used_namespaces(element: Element, components: list[Element] | None = None) -> tuple[set[str], set[str], set[str]]:
    """Prefixes of ``prefix:name`` attributes, URIs of ``{uri}name`` attributes and foreign element URIs in the tree.

    Components met on the way are appended to *components* when it is given.
    """
    prefixes: set[str] = set()
    attribute_uris: set[str] = set()
    element_uris: set[str] = set()
    for node in element.iter():
        if components is not None and maker_of(node) is not None:
            components.append(node)
        namespace = getattr(node, "namespace", None)
        if namespace and namespace != SVG_NS:
            element_uris.add(namespace)
        for key in (*node.attributes, *getattr(node, "item_attributes", ())):
            if key.startswith("{"):
                attribute_uris.add(key[1:].partition("}")[0])
            elif ":" in key:
                prefix = key.partition(":")[0]
                if prefix != NAMESPACE_DECLARATION:
                    prefixes.add(prefix)
    return prefixes, attribute_uris, element_uris


@contextmanager
def open_text(path: PathLike, encoding: str) -> Generator[IO[str], None, None]:
    """Open *path* for writing text with LF line endings."""
    with open(path, "w", encoding=encoding, newline="\n") as handle:
        yield handle


def split_name(name: str) -> tuple[str | None, str]:
    """The namespace URI (None without one) and local part of an ElementTree name (``{uri}local``).

    Examples
    --------
    >>> from vecscript.formats.io._markup import split_name
    >>> split_name("{http://www.w3.org/1999/xlink}href"), split_name("rect")
    (('http://www.w3.org/1999/xlink', 'href'), (None, 'rect'))
    """
    if name.startswith("{"):
        namespace, _, local = name[1:].partition("}")
        return namespace, local
    return None, name
