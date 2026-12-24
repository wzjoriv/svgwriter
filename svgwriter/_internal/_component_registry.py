"""
The component registry (``svg.registry.component``): names, categories, examples, native writers.
"""

from __future__ import annotations

import builtins
import inspect
import warnings
from collections.abc import Callable, Iterable, Mapping
from typing import TYPE_CHECKING, Any

from ._registry import Registry, importing_library

if TYPE_CHECKING:
    from typing_extensions import dataclass_transform

    from ..model.elements.core import Element
else:

    def dataclass_transform(**_: Any) -> Any:
        return lambda function: function
from ._component_state import (
    _CATEGORY,
    _CLASSES,
    _NAME,
    _PREVIEW,
    _SAVED,
    _TAGS,
    FunctionComponent,
    Maker,
    Preview,
    _load_builtins,
    _qualified,
    _top,
    constructor_signature,
    record_calls,
)

__all__ = ["COMPONENTS", "ComponentRegistry", "describe_component", "saved_name"]


class ComponentRegistry(Registry[Maker]):
    """The registry of components (``svg.registry.component``), by the name saved in files.

    Classes and functions join with ``@svg.component`` (under their module path, or the name it is given)
    or the call form ``svg.registry.component(cls, name=...)``; the registry lists and browses them
    (``svg.components``). Element subclasses outside it still save and reopen as themselves, under their
    import path, while their module is loaded. Packages add an entry point in the ``svgwriter.component``
    group; every name an entry point brings in starts with the package's import name and a dot
    (``"avatar.face"``), so two packages never clash. Opening a file never imports a module named in it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> "star" in svg.registry.component.list(), svg.registry.component.get("vstack") is svg.VStack
    (True, True)
    """

    def __init__(self) -> None:
        super().__init__("component", _load_builtins)
        self.natives: dict[type, dict[str, Callable[..., Any]]] = {}

    def _name_of(self, item: object) -> str:
        """The name *item* is saved under: the one it was registered with, else its module path."""
        if isinstance(item, FunctionComponent):
            return item.name
        if not isinstance(item, type):
            if callable(item) and hasattr(item, "__qualname__"):
                return _qualified(item)
            raise TypeError(f"a component is an element class or a function, got {item!r}")
        own = item.__dict__.get(_NAME)
        return own if isinstance(own, str) else _qualified(item)

    def _prepare(self, name: str, item: Maker) -> Maker:
        """Check *item*: an element class records its constructor calls, a function is wrapped to record its calls."""
        from ..model.elements.core import Element

        if isinstance(item, FunctionComponent):
            item.name = name
            return item
        if not isinstance(item, type):
            if not callable(item):
                raise TypeError(f"a component is an element class or a function, got {item!r}")
            return FunctionComponent(item, name)
        if not issubclass(item, Element):
            raise TypeError(f"a component is a subclass of an SVG element class, got {item!r}")
        if not isinstance(item.__dict__.get(_NAME), str):
            type.__setattr__(item, _NAME, name)
        record_calls(item)
        _CLASSES.clear()
        return item

    def unregister(self, name: str) -> Maker:
        """Remove the class saved as *name*; files naming it then open as its nearest component ancestor.

        Parameters
        ----------
        name : str
            The saved name.

        Returns
        -------
        type
            The removed class.

        Examples
        --------
        >>> import svgwriter as svg
        >>> @svg.component("doc-tag")
        ... class Tag(svg.Group):
        ...     pass
        >>> svg.registry.component.unregister("doc-tag") is Tag
        True
        """
        item = super().unregister(name)
        if isinstance(item, type) and item.__dict__.get(_NAME) == name:
            type.__delattr__(item, _NAME)
        _CLASSES.clear()
        return item

    def claim(self, item: Maker, name: str, *, replace: bool = False) -> Maker:
        """Register *item* as it is defined; defining the same class or function again (a re-run cell), or
        *replace*, replaces the entry."""
        if isinstance(item, type):
            type.__setattr__(item, _NAME, name)
            if importing_library(item) and self._load_builtins is not None:
                self._add_builtin(name, self._prepare(name, item))
                return item
        current = self.find(name, plugins=False)
        same = current is not None and _qualified(current) == _qualified(item)
        return self._add(name, self._prepare(name, item), replace=replace or current is None or same)

    def _plugins(self) -> bool:
        """Load the entry points, keeping only names that start with their package's import name and a dot."""
        if self._plugins_loaded:
            return False
        self._plugins_loaded = True
        from importlib.metadata import entry_points

        for point in entry_points(group=self.group):
            prefix = _top(point.value.partition(":")[0].strip()) + "."
            if not point.name.startswith(prefix):
                warnings.warn(f"component plugin {point.name!r} ({point.value}) was skipped: package components are "
                              f"named {prefix}<name>, so name the entry point {prefix}{point.name.rpartition('.')[2]}",
                              RuntimeWarning, stacklevel=3)
                continue
            before = set(self.user)
            try:
                loaded = point.load()
                if point.name not in self.user and not set(self.user) - before:
                    self.register(loaded, name=point.name)
            except Exception as error:
                warnings.warn(f"component plugin {point.name!r} ({point.value}) failed to load: {error}",
                              RuntimeWarning, stacklevel=3)
                continue
            for name in set(self.user) - before:
                if not name.startswith(prefix):
                    self.unregister(name)
                    warnings.warn(f"component {name!r} from {point.value} was skipped: package components are named "
                                  f"{prefix}<name>", RuntimeWarning, stacklevel=3)
        return True

    def category_of(self, name: str) -> str | None:
        """The category the component saved as *name* declared, or None.

        Parameters
        ----------
        name : str
            The saved name.

        Returns
        -------
        str or None
            The category (``"shapes"``, ``"layout"``).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.registry.component.category_of("star"), svg.registry.component.category_of("vstack")
        ('shapes', 'layout')
        """
        item = self.get(name)
        if isinstance(item, FunctionComponent):
            return item.category
        found = item.__dict__.get(_CATEGORY)
        return found if isinstance(found, str) else None

    def tags_of(self, name: str) -> tuple[str, ...]:
        """The tags the component saved as *name* declared, finer than its category; empty when it has none.

        Parameters
        ----------
        name : str
            The saved name.

        Returns
        -------
        tuple of str
            The tags (``("device",)`` for ``mockups.phone``).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.registry.component.tags_of("mockups.phone"), svg.registry.component.tags_of("star")
        (('device',), ())
        """
        item = self.get(name)
        if isinstance(item, FunctionComponent):
            return item.tags
        found = item.__dict__.get(_TAGS)
        return found if isinstance(found, tuple) else ()

    def preview(self, name: str) -> Element | None:
        """A small preview of the component saved as *name*, from its declared preview, or None.

        The preview is a zero-argument function returning the element, keyword arguments (a mapping) or
        positional ones (a sequence). A component without one is called with no arguments; one that needs
        arguments then has no preview.

        Parameters
        ----------
        name : str
            The saved name.

        Returns
        -------
        Element or None
            A new element.

        Examples
        --------
        >>> import svgwriter as svg
        >>> type(svg.registry.component.preview("star")).__name__
        'Star'
        """
        from ..model.elements.core import Element

        item = self.get(name)
        preview = item.preview if isinstance(item, FunctionComponent) else item.__dict__.get(_PREVIEW)
        if preview is None:
            try:
                made = item()
            except TypeError:
                return None
        elif callable(preview):
            made = preview()
        elif isinstance(preview, Mapping):
            made = item(**{key: _fresh(value) for key, value in preview.items()})
        else:
            made = item(*(_fresh(value) for value in preview))
        return made if isinstance(made, Element) else None

    def lineage(self, cls: Maker) -> builtins.list[str]:
        """The saved names of *cls* and its saved ancestors, nearest first (registered or by import path).

        Parameters
        ----------
        cls : type or FunctionComponent
            An element class or a function component (whose lineage is its own name).

        Returns
        -------
        list of str
            The names; empty for one that is not saved as itself.

        Examples
        --------
        >>> import svgwriter as svg
        >>> @svg.component("doc-column")
        ... class Column(svg.VStack):
        ...     pass
        >>> svg.registry.component.lineage(Column)
        ['doc-column', 'vstack']
        >>> _ = svg.registry.component.unregister("doc-column")
        """
        if isinstance(cls, FunctionComponent):
            return [cls.name] if self.find(cls.name, plugins=False) is cls else []
        return [name for klass in cls.__mro__ if (name := saved_name(klass)) is not None]

    def native(self, cls: type, format: str, writer: Callable[..., Any] | None = None) -> Any:  # noqa: A002
        """Attach a native writer for one output format to a component class (or return a decorator that does).

        Exporters that support native objects (PowerPoint shapes, DXF blocks, TikZ nodes) look the writer
        up with :meth:`native_for`; formats without one draw the plain SVG.

        Parameters
        ----------
        cls : type
            The component class; its subclasses inherit the writer.
        format : str
            The format name (``"pptx"``).
        writer : callable, optional
            Called by the exporter with the element and its own context. Defaults to None, which returns a
            decorator.

        Returns
        -------
        callable
            The writer, or a decorator that attaches one.

        Examples
        --------
        >>> import svgwriter as svg
        >>> @svg.component("doc-chip")
        ... class Chip(svg.Group):
        ...     pass
        >>> @svg.registry.component.native(Chip, "pptx")
        ... def chip_shape(element, context):
        ...     return "roundRect"
        >>> svg.registry.component.native_for(Chip(), "pptx") is chip_shape
        True
        >>> _ = svg.registry.component.unregister("doc-chip")
        """

        def attach(function: Callable[..., Any]) -> Callable[..., Any]:
            self.natives.setdefault(cls, {})[format.lower()] = function
            return function

        return attach if writer is None else attach(writer)

    def native_for(self, element: object, format: str) -> Callable[..., Any] | None:  # noqa: A002
        """The native writer of *element* (or a class) for *format*, from its class or nearest ancestor.

        Parameters
        ----------
        element : Element or type
            A component or its class.
        format : str
            The format name.

        Returns
        -------
        callable or None
            The writer, or None when the object has no native form in that format.
        """
        cls = element if isinstance(element, type) else type(element)
        for klass in cls.__mro__:
            found = self.natives.get(klass, {}).get(format.lower())
            if found is not None:
                return found
        return None

    def describe(self, name: str) -> str:
        """One line about the component class saved as *name*: its class, parameters and first doc line.

        Parameters
        ----------
        name : str
            The saved name.

        Returns
        -------
        str
            The description.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.registry.component.describe("star").startswith("star: svgwriter.library.paths.Star(")
        True
        """
        cls = self.get(name)
        if isinstance(cls, FunctionComponent):
            cls = cls.function
        try:
            found = inspect.signature(cls) if not isinstance(cls, type) else constructor_signature(cls)
            signature = f"({', '.join(str(p.replace(annotation=p.empty)) for p in found.parameters.values())})"
        except (TypeError, ValueError):
            signature = "(...)"
        lines = (cls.__doc__ or "").strip().splitlines()
        summary = f" - {lines[0]}" if lines else ""
        parts = cls.__module__.split(".")
        while len(parts) > 1 and parts[-1].startswith("_"):
            parts.pop()
        return f"{name}: {'.'.join(parts)}.{cls.__qualname__}{signature}{summary}"


COMPONENTS = ComponentRegistry()


def _fresh(value: Any) -> Any:
    """A copy of an element in a preview call (previews are called again for every sheet)."""
    clone = getattr(value, "clone", None)
    return clone() if callable(clone) and not isinstance(value, type) else value


def describe_component(item: Maker, *, category: str | None, preview: Preview, tags: Iterable[str] = ()) -> None:
    """Set the category, tags and preview of a component class or function component."""
    kept = tuple(str(tag) for tag in tags)
    if isinstance(item, FunctionComponent):
        item.category, item.preview, item.tags = category, preview, kept
        return
    type.__setattr__(item, _CATEGORY, category)
    type.__setattr__(item, _PREVIEW, preview)
    type.__setattr__(item, _TAGS, kept)


def saved_name(cls: type) -> str | None:
    """The name *cls* itself is saved under: its registered name, else its import path when indexed, else None."""
    name = cls.__dict__.get(_NAME)
    if isinstance(name, str) and COMPONENTS.find(name, plugins=False) is cls:
        return name
    path = _qualified(cls)
    return path if _SAVED.get(path) is cls else None
