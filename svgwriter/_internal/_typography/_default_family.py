"""
The default font family written on the root, so every viewer draws unstyled text in the font svgwriter lays it out in.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...model.elements.core import Element

__all__ = ["default_family"]

_TEXT_TAGS = frozenset({"text", "textArea"})


@contextmanager
def default_family(root: Element) -> Generator[None, None, None]:
    """Set ``font-family`` on *root* for the block when some text under it has none.

    SVG leaves the initial font to the viewer (browsers use a serif); svgwriter measures and draws
    such text in ``sans-serif``, so the root says so. Documents without unstyled text are unchanged.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._typography._default_family import default_family
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.text("a", x=0, y=5)
    >>> with default_family(doc.root):
    ...     doc.root.get("font-family")
    'sans-serif'
    >>> doc.root.get("font-family") is None
    True
    """
    from ...model.attributes.cascade import computed
    from ...model.attributes.rules import rule_set, rules_of
    from .._constants import DEFAULT_FAMILY

    texts = [] if "font-family" in root.attributes else [e for e in root.iter() if e.tag in _TEXT_TAGS]
    rules = rule_set(rules_of(root)) if texts else None
    if not texts or all(computed(e, "font-family", None, rules) is not None for e in texts):
        yield
        return
    root.attributes["font-family"] = DEFAULT_FAMILY
    try:
        yield
    finally:
        root.attributes.pop("font-family", None)
