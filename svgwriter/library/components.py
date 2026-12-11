"""Components: browse them (``list``, ``get``, ``swatches``) and make them (``@svg.component``).

A component is an element class or a function marked with ``@svg.component``: it is listed here, a class
draws itself from typed parameters, and saved files keep the arguments next to the plain SVG, so opening
the file calls the class or function again. The library's own shape classes
(``svg.paths.Star``) and layouts (``svg.VStack``) are components too, under the categories ``"shapes"`` and
``"layout"``.

Examples
--------
>>> import svgwriter as svg
>>> "star" in svg.components.list(), "star" in svg.components.list(category="shapes")
(True, True)
"""

from __future__ import annotations

import builtins
from typing import TYPE_CHECKING, Any

from .._internal._component import COMPONENTS, FunctionComponent, component
from .._internal._presets import browsing

if TYPE_CHECKING:
    from ..document import Document


__all__ = ["FunctionComponent", "categories", "component", "get", "list", "swatches"]

_UNSORTED = "other"
"""The category of components that declare none."""

_all, get, _sheet = browsing(COMPONENTS, __name__)


def list(category: str | None = None) -> builtins.list[str]:  # noqa: A001
    """Every component name, built-in and registered, alphabetically; or those of one category.

    Parameters
    ----------
    category : str, optional
        Only the components that declared this category (``"shapes"``). Defaults to None, all of them.

    Returns
    -------
    list of str
        The names.

    Examples
    --------
    >>> import svgwriter as svg
    >>> "vstack" in svg.components.list("layout"), "vstack" in svg.components.list("shapes")
    (True, False)
    """
    names = _all()
    if category is None:
        return names
    return [name for name in names if (COMPONENTS.category_of(name) or _UNSORTED) == category]


def categories() -> builtins.list[str]:
    """The categories components declared, alphabetically (``"other"`` for those without one).

    Returns
    -------
    list of str
        The category names.

    Examples
    --------
    >>> import svgwriter as svg
    >>> {"layout", "shapes"} <= set(svg.components.categories())
    True
    """
    return sorted({COMPONENTS.category_of(name) or _UNSORTED for name in _all()})


def swatches() -> Document:
    """A sheet of every component drawn from its example call, one section per category.

    Returns
    -------
    Document
        The sheet; a notebook shows it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.components.swatches().width > 0
    True
    """
    from .._internal._previews import registry_picture
    from ..document import Document

    margin, gap = 8.0, 16.0
    pictures = [registry_picture(COMPONENTS, names=list(name), title=name) for name in categories()]
    boxes = [picture.visual_bbox for picture in pictures]
    width = max(box.width for box in boxes) + 2 * margin
    height = sum(box.height for box in boxes) + gap * (len(boxes) - 1) + 2 * margin
    doc = Document(width, height)
    y = margin
    for picture, box in zip(pictures, boxes, strict=True):
        doc.add(picture)
        picture.translate(margin - box.x, y - box.y)
        y += box.height + gap
    return doc


def __getattr__(name: str) -> Any:
    """A component by name (``svg.components.star``); names with dots go through :func:`get`."""
    if name.startswith("_"):
        raise AttributeError(name)
    found = COMPONENTS.find(name)
    if found is None:
        raise COMPONENTS.missing(name)
    return found


from .._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
