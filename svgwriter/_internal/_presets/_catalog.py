"""The browsing functions (``list``, ``get``, ``swatches``) and attribute lookup of catalog modules."""

from __future__ import annotations

import builtins
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Final, TypeVar

from .._constants import SHEET_LIMIT
from .._registry import Registry

if TYPE_CHECKING:
    from ...document import Document

T = TypeVar("T")




def catalog(registry: Registry[Any], module: str) -> tuple[Callable[[str], Any], Callable[[], list[str]]]:
    """``__getattr__`` and ``__dir__`` for a catalog module answering with *registry*'s presets by name.

    Looking presets up at access time keeps replacements (``replace=True``) and user presets visible.
    """

    def lookup(name: str) -> Any:
        found = None if name.startswith("__") else registry.find(name)
        if found is None:
            if name.startswith("__"):
                raise AttributeError(f"module {module!r} has no attribute {name!r}")
            raise registry._missing(name, attribute=True)
        return found

    def names() -> list[str]:
        return sorted({*registry.list(), *BROWSING})

    return lookup, names


BROWSING: Final = ("get", "list", "swatches")
"""The browsing functions every catalog module has: ``list()``, ``get(name)`` and ``swatches()``."""


def catalog_sheet(registry: Registry[Any], *, limit: int | None = SHEET_LIMIT) -> Document:
    """A document showing each entry of *registry* under its name, sized to fit; at most *limit* (None: all)."""
    from ...document import Document
    from .._previews import registry_picture

    picture = registry_picture(registry, limit=limit)
    box = picture.visual_bbox
    margin = 8
    doc = Document(box.width + 2 * margin, box.height + 2 * margin)
    doc.add(picture)
    picture.translate(margin - box.x, margin - box.y)
    return doc


def browsing(registry: Registry[T], module: str, path: str | None = None, *, limit: int | None = SHEET_LIMIT) -> tuple[
        Callable[[], list[str]], Callable[[str], T], Callable[[], Document]]:
    """``list``, ``get`` and ``swatches`` for the catalog module *module* over *registry*.

    Every catalog module (``svg.patterns``, ``svg.filters``, ``svg.paths``, ...) browses the same way as
    ``svg.colors`` and ``svg.themes``: ``list()`` names the entries, ``get(name)`` looks one up from a variable
    and ``swatches()`` is a sheet of them all. *path* is the module's name under ``svg`` when it is not the last
    part of *module* (``scene3d.materials``). The sheet shows at most *limit* entries (None: all).
    """
    short = path or module.rsplit(".", 1)[-1]
    kind = registry.kind.replace("_", " ")

    def list_() -> builtins.list[str]:
        return sorted(registry.list())

    def get(name: str) -> T:
        return registry.get(name)

    def swatches() -> Document:
        return catalog_sheet(registry, limit=limit)

    list_.__doc__ = f"""Every {kind} name, built-in and registered, alphabetically.

    Returns
    -------
    list of str
        The names.

    Examples
    --------
    >>> import svgwriter as svg
    >>> names = svg.{short}.list()
    >>> names == sorted(names)
    True
    """
    get.__doc__ = f"""The {kind} called *name*; the lookup behind ``svg.{short}.<name>``, for names held in a variable.

    Parameters
    ----------
    name : str
        A {kind} name, as ``list()`` gives it.

    Returns
    -------
    object
        The entry, as ``svg.{short}.<name>`` gives it.

    Raises
    ------
    UnknownNameError
        If there is no such {kind}; the message suggests the closest names.

    Examples
    --------
    >>> import svgwriter as svg
    >>> all(svg.{short}.get(name) is not None for name in svg.{short}.list()[:1])
    True
    """
    swatches.__doc__ = f"""A sheet of every {kind} with its name, as a document (``doc.add(svg.{short}.swatches())``).

    Returns
    -------
    Document
        The sheet; a notebook shows it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> sheet = svg.{short}.swatches()
    >>> sheet.width > 0
    True
    """
    for function, name in ((list_, "list"), (get, "get"), (swatches, "swatches")):
        function.__name__ = function.__qualname__ = name
        function.__module__ = module
    return list_, get, swatches
