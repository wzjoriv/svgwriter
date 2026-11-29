"""
The ``<style>`` of ``:hover`` rules that ``element.interact.hover(...)`` asks for, held while a document is written.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

from ..model.elements.core._tree import define_references
from ._constants import HOVER_SHEET_ID, HOVER_STYLE

if TYPE_CHECKING:
    from ..model.elements.core import Element
    from ..model.theme.theme import Theme

__all__ = ["add_hover_style", "hover_sheet"]


@contextmanager
def hover_sheet(root: Element, theme: Theme | None = None) -> Generator[None, None, None]:
    """Insert ``#id:hover`` rules for every element under *root* with a hover style; removed on exit.

    Values with ``{palette.name}`` references or ``=`` expressions resolve against *theme*.
    """
    from ..model.attributes.values import format_value
    from ..model.elements.structure import StyleElement, Title
    from ..model.theme.sheet import themed_properties

    rules = []
    for element in root.iter():
        style = element.__dict__.get(HOVER_STYLE)
        if style and element.id:
            style = {name: format_value(value) for name, value in style.items()}
            if theme is not None:
                style = themed_properties(theme, f"#{element.id}.interact.hover", style)
            body = ";".join(f"{name}:{value} !important" for name, value in style.items())
            rules.append(f"#{element.id}:hover {{ {body} }}")
    if not rules:
        yield
        return
    first = next(iter(root.children), None)
    sheet = root.insert(1 if isinstance(first, Title) else 0, StyleElement(" ".join(rules), id=HOVER_SHEET_ID))
    try:
        yield
    finally:
        root.remove(sheet)


def add_hover_style(element: Element, **properties: Any) -> None:
    """Add presentation *properties* (by Python name) to the style *element* takes under the pointer.

    Values may be elements (a filter, gradient or pattern); they are held as references and resolved when written.

    Raises ValueError for a name that is not a presentation property (SVG 1.1 CSS cannot change geometry).
    """
    from ..model.attributes.names import PRESENTATION_ATTRIBUTES, svg_name
    from ..model.elements.core import Element

    style = {}
    for name, value in properties.items():
        key = svg_name(name)
        if key not in PRESENTATION_ATTRIBUTES:
            raise ValueError(f"{name!r} is not a presentation property, so it cannot change on hover")
        style[key] = value.url if isinstance(value, Element) else value
    element.ensure_id()
    element.__dict__[HOVER_STYLE] = {**element.__dict__.get(HOVER_STYLE, {}), **style}
    root = element.root
    if root.tag == "svg":
        define_references(element, root)  # a filter or gradient given as an element joins <defs> like any other paint
