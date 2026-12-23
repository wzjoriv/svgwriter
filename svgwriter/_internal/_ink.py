"""
Default ink: lines, polylines and open paths that nothing gives a stroke are drawn in the theme's foreground color.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..model.elements.core import Element
    from ..model.theme.theme import Theme

__all__ = ["INK_ROLE", "default_ink"]

INK_ROLE = "ink"
"""The theme role (a ``stroke`` in the foreground color) given to strokeless lines at write time."""

_LINE_TAGS = frozenset({"line", "polyline", "path"})
_SKIPPED = frozenset({"defs", "symbol", "marker", "pattern", "clipPath", "mask", "filter"})
"""Containers whose content takes its stroke from where it is used, so a stroke chosen here could override it."""


def _open(element: Element) -> bool:
    """Whether *element* is a line, a polyline or a path whose last subpath is not closed."""
    if element.tag != "path":
        return True
    from ..model.pathdata.commands import ClosePath

    data = element.d  # type: ignore[attr-defined]
    return len(data) > 0 and not isinstance(data[-1], ClosePath)


def _animated(element: Element) -> bool:
    """Whether an animation child sets the element's stroke."""
    return any(getattr(child, "attributes", {}).get("attributeName") == "stroke" for child in element.children)


@contextmanager
def default_ink(root: Element, theme: Theme) -> Generator[None, None, None]:
    """Give the strokeless lines under *root* the theme's ``ink`` role for the block.

    A line, polyline or open path has no stroke when none is set on it or inherited from a group, and no
    class (a theme role or the document's own rules) or ``style`` gives one. It is drawn in the foreground
    color at the width in force (1 unless set or inherited); the role class is removed again on exit. Content of ``<defs>``, symbols, markers and
    patterns is left alone: it is stroked where it is used.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._ink import default_ink
    >>> doc = svg.Document(10, 10)
    >>> line = doc.line(0, 0, 5, 5)
    >>> with default_ink(doc.root, doc.theme):
    ...     line.get("class")
    'role-ink'
    >>> line.get("class") is None
    True
    """
    from ..model.attributes.cascade import computed
    from ..model.attributes.rules import rule_set, rules_of
    from ..model.theme.theme import Theme, role_state

    if INK_ROLE not in theme._styles:
        yield
        return
    candidates = [e for e in root.iter() if e.tag in _LINE_TAGS and "stroke" not in e.attributes]
    if not candidates:
        yield
        return
    by_class = {Theme.class_name(role): role for role in theme._styles if role_state(role) is None}
    stroked: dict[str, bool] = {}

    def draws(name: str) -> bool:
        if name not in stroked:
            role = by_class.get(name)
            stroked[name] = role is not None and "stroke" in theme._styles[role]
        return stroked[name]

    rules = rule_set(rules_of(root))
    added: list[tuple[Element, object, object]] = []
    for element in candidates:
        if not _open(element) or _animated(element):
            continue
        node: Element | None = element
        skip = False
        while node is not None:
            if node.tag in _SKIPPED or any(draws(name) for name in str(node.attributes.get("class", "")).split()):
                skip = True
                break
            node = node.parent
        if skip or computed(element, "stroke", None, rules) is not None:
            continue
        old = element.attributes.get("class")
        added.append((element, old, getattr(element.attributes, "stamp", None)))
        element.attributes["class"] = f"{old} {Theme.class_name(INK_ROLE)}" if old else Theme.class_name(INK_ROLE)
    try:
        yield
    finally:
        for element, old, stamp in added:
            if old is None:
                element.attributes.pop("class", None)
            else:
                element.attributes["class"] = old
            element.attributes.stamp = stamp  # type: ignore[attr-defined]
