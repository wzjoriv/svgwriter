"""
Components: element subclasses saved with their parameters and rebuilt when a file is opened.

This module holds the registry (``svg.registry.component``), the class declaration run by
``Element.__init_subclass__`` and the constructor recording. Writing and reading the data is in
``svgwriter.formats.io``.
"""

from __future__ import annotations

import builtins
import functools
import importlib
import inspect
from collections.abc import Callable, Mapping
from typing import Any

from ._registry import Registry

__all__ = ["CALL", "CHILD_STATES", "COMPONENTS", "ComponentRegistry", "component_class", "declare", "keeps_constructor",
           "record_calls", "to_plain"]

CALL = "_component_call"
"""The instance field holding the constructor call (positional and keyword arguments) of a component."""
_NAME = "_component_name"
_OFF = "_component_off"
_RECORDS = "_component_records"
_BUILTIN_MODULES = ("svgwriter.library.paths", "svgwriter.model.layout", "svgwriter.formats.export._office._pptx_text")
CHILD_STATES: dict[str, tuple[Callable[[Any], Any], Callable[[Any, Any], None]]] = {}
"""Python-side state of an element that a component's parameters carry with it, by name: a reader returning
the state (or None when there is none) and a writer applying it. Layout item options register here."""
_CLASSES: dict[type, type | None] = {}
"""Each element class's component class (itself, a component ancestor, or None), filled on demand."""


def _internal(cls: type) -> bool:
    return cls.__module__ == "svgwriter" or cls.__module__.startswith("svgwriter.")


def _load_builtins() -> None:
    for module in _BUILTIN_MODULES:
        importlib.import_module(module)


class ComponentRegistry(Registry[type]):
    """The registry of component classes (``svg.registry.component``), by the name saved in files.

    Every subclass of an SVG element class joins it when the class is defined, under its module path
    (``"mypkg.widgets.Badge"``) or the short name it sets with ``component="badge"`` on the class line;
    ``component=False`` keeps a class out. Packages whose classes must be known before anything imports them
    add an entry point in the ``svgwriter.component`` group. Opening a file only ever looks names up here: it
    never imports a module named in the file.

    Examples
    --------
    >>> import svgwriter as svg
    >>> "star" in svg.registry.component.list(), svg.registry.component.get("vstack") is svg.VStack
    (True, True)
    """

    def __init__(self) -> None:
        super().__init__("component", _load_builtins)
        self.natives: dict[type, dict[str, Callable[..., Any]]] = {}

    def name_of(self, item: object) -> str:
        """The name *item* is saved under: the one it was registered with, else its module path."""
        if not isinstance(item, type):
            raise TypeError(f"a component is an element class, got {item!r}")
        own = item.__dict__.get(_NAME)
        return own if isinstance(own, str) else f"{item.__module__}.{item.__qualname__}"

    def prepare(self, name: str, item: type) -> type:
        """Check that *item* is an element class and make it record its constructor calls."""
        from ..model.elements.core import Element

        if not isinstance(item, type) or not issubclass(item, Element):
            raise TypeError(f"a component is a subclass of an SVG element class, got {item!r}")
        if not isinstance(item.__dict__.get(_NAME), str):
            type.__setattr__(item, _NAME, name)
        if _OFF in item.__dict__:
            type.__delattr__(item, _OFF)
        record_calls(item)
        _CLASSES.clear()
        return item

    def unregister(self, name: str) -> type:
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
        >>> class Tag(svg.Group, component="doc-tag"):
        ...     pass
        >>> svg.registry.component.unregister("doc-tag") is Tag
        True
        """
        item = super().unregister(name)
        if item.__dict__.get(_NAME) == name:
            type.__delattr__(item, _NAME)
        _CLASSES.clear()
        return item

    def claim(self, cls: type, name: str) -> None:
        """Register *cls* as it is defined; defining the same class again (a re-run cell) replaces it."""
        type.__setattr__(cls, _NAME, name)
        if _internal(cls) and self._load_builtins is not None:
            self.user[name] = self.prepare(name, cls)  # a library class, sealed as built in with its package
            return
        current = self.find(name, plugins=False)
        same = current is not None and (current.__module__, current.__qualname__) == (cls.__module__, cls.__qualname__)
        self.add(name, self.prepare(name, cls), replace=current is None or same)

    def lineage(self, cls: type) -> builtins.list[str]:
        """The saved names of *cls* and its component ancestors, nearest first.

        Parameters
        ----------
        cls : type
            An element class.

        Returns
        -------
        list of str
            The names; empty for a class that is not a component.

        Examples
        --------
        >>> import svgwriter as svg
        >>> class Column(svg.VStack, component="doc-column"):
        ...     pass
        >>> svg.registry.component.lineage(Column)
        ['doc-column', 'vstack']
        >>> _ = svg.registry.component.unregister("doc-column")
        """
        names: builtins.list[str] = []
        for klass in cls.__mro__:
            if _OFF in klass.__dict__:
                break
            name = klass.__dict__.get(_NAME)
            if isinstance(name, str) and self.find(name, plugins=False) is klass:
                names.append(name)
        return names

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
        >>> class Chip(svg.Group, component="doc-chip"):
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
        try:
            found = inspect.signature(cls)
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


def record_calls(cls: type) -> None:
    """Make *cls* remember the arguments each instance was constructed with (the outermost call)."""
    init = cls.__dict__.get("__init__") or cls.__init__
    if getattr(init, _RECORDS, False):
        return

    @functools.wraps(init)
    def __init__(self: Any, *args: Any, **kwargs: Any) -> None:
        fields = self.__dict__
        if CALL not in fields:
            fields[CALL] = (args, dict(kwargs))
        init(self, *args, **kwargs)

    setattr(__init__, _RECORDS, True)
    type.__setattr__(cls, "__init__", __init__)


def declare(cls: type, component: str | bool | None, native: Mapping[str, Callable[..., Any]] | None, *,
            tag: str | None) -> None:
    """Run for every element subclass: register it as a component unless it is a core or opted-out class.

    Classes defined outside svgwriter join under their module path unless they define an SVG tag or pass
    ``component=False``; classes inside svgwriter join only with an explicit ``component="name"``.
    """
    _CLASSES.clear()
    if component is False:
        type.__setattr__(cls, _OFF, True)
        return
    if isinstance(component, str):
        if not component:
            raise ValueError("component= is a non-empty name, or False to keep the class out")
        COMPONENTS.claim(cls, component)
    elif component is None and tag is None and not _internal(cls):
        COMPONENTS.claim(cls, f"{cls.__module__}.{cls.__qualname__}")
    elif component is not None:
        raise TypeError(f"component= is a name or False, got {component!r}")
    if native:
        for format, writer in native.items():  # noqa: A001
            COMPONENTS.native(cls, format, writer)


def component_class(cls: type) -> type | None:
    """The component class instances of *cls* are saved as: itself or its nearest registered ancestor, else None."""
    try:
        return _CLASSES[cls]
    except KeyError:
        pass
    found: type | None = None
    for klass in cls.__mro__:
        if _OFF in klass.__dict__:
            break
        name = klass.__dict__.get(_NAME)
        if isinstance(name, str):
            if COMPONENTS.find(name, plugins=False) is klass:
                found = klass
            break
    _CLASSES[cls] = found
    return found


def keeps_constructor(element: object) -> bool:
    """Whether *element*'s class still uses the constructor of its nearest component class defined in svgwriter.

    A library ``to_params()`` describes that constructor; a subclass with its own ``__init__`` is saved by
    its own constructor arguments instead (``to_params()`` returns None for it).
    """
    for klass in type(element).__mro__:
        if _internal(klass) and isinstance(klass.__dict__.get(_NAME), str):
            return type(element).__init__ is klass.__init__  # type: ignore[misc]
    return False


def _core(cls: type) -> type:
    """The SVG element class *cls* builds on (``Group`` for a layout, ``Path`` for a star)."""
    from ..model.elements.core import Element

    for klass in cls.__mro__:
        tag = klass.__dict__.get("tag")
        if tag and Element.lookup(tag) is klass:
            return klass
    return cls


def to_plain(element: Any) -> Any:
    """A copy of *element* made of SVG element classes only, layouts arranged first."""
    from ..model.layout import settled

    with settled(element):
        copy = element.clone()
    for node in list(copy.iter()):
        core = _core(type(node))
        if core is type(node):
            continue
        fields = {key: value for key, value in node.__dict__.items() if key != CALL}
        try:
            object.__setattr__(node, "__class__", core)
        except TypeError:  # a subclass with its own slots: move the fields into a new core instance
            stand_in = object.__new__(core)
            object.__setattr__(stand_in, "__dict__", fields)
            for child in node.children:
                if not isinstance(child, str):
                    object.__setattr__(child, "parent", stand_in)
            parent = node.parent
            if parent is None:
                copy = stand_in
            else:
                parent.children[next(i for i, c in enumerate(parent.children) if c is node)] = stand_in
            continue
        node.__dict__.pop(CALL, None)
    return copy
