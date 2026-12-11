"""
Components: element subclasses saved with their parameters and rebuilt when a file is opened.

Two levels: every element subclass defined outside svgwriter is saved under its import path and reopens as
itself while its module is loaded, unlisted; ``@svg.component`` classes and functions also join the registry
(``svg.registry.component``), which lists and browses them. This module holds the registry, the class index
filled by ``Element.__init_subclass__`` and the constructor recording. Writing and reading the data is in
``svgwriter.formats.io``.
"""

from __future__ import annotations

import builtins
import functools
import importlib
import inspect
import warnings
import weakref
from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING, Any, Generic, Protocol, TypeAlias, TypeVar, cast, overload

from ._component_behavior import give_parameters, has_parameters, mark_inherited, unwrapped
from ._drawable import Drawable
from ._registry import Registry, importing_library
from ._typing import P

if TYPE_CHECKING:
    from typing_extensions import dataclass_transform

    from ..model.elements.core import Element
else:

    def dataclass_transform(**_: Any) -> Any:
        return lambda function: function

__all__ = ["CALL", "CHILD_STATES", "COMPONENTS", "MADE_BY", "ComponentRegistry", "Example", "FunctionComponent", "component", "listed",
           "component_class", "declare", "find_maker", "keeps_constructor", "maker_of", "record_calls", "saved_name",
           "to_plain"]

R = TypeVar("R", bound="Element")
C = TypeVar("C", bound=type)

CALL = "_component_call"
"""The instance field holding the constructor call (positional and keyword arguments) of a component."""
MADE_BY = "_component_made_by"
"""The instance field of an element a function component returned: the component and its call."""
_NAME = "_component_name"
_CATEGORY = "_component_category"
_EXAMPLE = "_component_example"
_RECORDS = "_component_records"
_BUILTIN_MODULES = ("svgwriter.library.paths", "svgwriter.library.charts", "svgwriter.model.layout", "svgwriter.formats.export._office._pptx_text")
CHILD_STATES: dict[str, tuple[Callable[[Any], Any], Callable[[Any, Any], None]]] = {}
"""Python-side state of an element that a component's parameters carry with it, by name: a reader returning
the state (or None when there is none) and a writer applying it. Layout item options register here."""
_CLASSES: dict[type, type | None] = {}
"""Each element class's component class (itself, a component ancestor, or None), filled on demand."""
_SAVED: weakref.WeakValueDictionary[str, type] = weakref.WeakValueDictionary()
"""Every element subclass defined outside svgwriter, by import path: saved and reopened as itself, unlisted."""


def _internal(cls: type) -> bool:
    return cls.__module__ == "svgwriter" or cls.__module__.startswith("svgwriter.")


def _load_builtins() -> None:
    for module in _BUILTIN_MODULES:
        importlib.import_module(module)


class FunctionComponent(Generic[P, R], Drawable):
    """A function registered as a component: calling it returns its element and records the call.

    Made by :func:`component` on a function. Saving the element writes the call's arguments; opening the
    file calls the function again with them.

    Parameters
    ----------
    function : callable
        The function; it returns an element, or a mapping of part names to elements, which come back as one
        group whose ``parts`` are those names (edits to them are saved with the call).
    name : str
        The name saved in files.

    Examples
    --------
    >>> import svgwriter as svg
    >>> @svg.component("doc.dot")
    ... def dot(r: float = 4) -> svg.Circle:
    ...     return svg.circle(0, 0, r)
    >>> dot(6).r, dot.name
    (6.0, 'doc.dot')
    >>> _ = svg.registry.component.unregister("doc.dot")
    """

    __name__: str
    __qualname__: str
    __wrapped__: Callable[P, R]

    def __init__(self, function: Callable[P, R], name: str) -> None:
        functools.update_wrapper(self, function)
        self.function = function
        self.name = name
        self.category: str | None = None
        self.example: Any = None

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R:
        from ..model.elements.core import Element

        made = self.function(*args, **kwargs)
        if isinstance(made, Mapping):
            from ._parts import assembled

            made = assembled(made)
        if not isinstance(made, Element):
            raise TypeError(f"component {self.name!r} returned {type(made).__name__}, not an element")
        made.__dict__[MADE_BY] = (self, args, dict(kwargs))
        return cast("R", made)

    def __svgwriter__(self) -> Any:
        """Its swatch: the name over its example (``doc.add(badge)``, notebook display)."""
        from ._previews import registry_picture

        return registry_picture(COMPONENTS, names=[self.name], title=self.name)

    def __repr__(self) -> str:
        return f"<component {self.name!r}: {self.__module__}.{self.__qualname__}>"


Maker: TypeAlias = "type | FunctionComponent[..., Any]"
"""What a component name stands for: an element class or a function component."""
Example: TypeAlias = "Callable[[], Any] | Mapping[str, Any] | Sequence[Any] | None"
"""A component's example for the swatch sheet: a function returning it, or keyword or positional arguments."""


def _qualified(item: Any) -> str:
    return f"{item.__module__}.{item.__qualname__}"


def _top(name: str) -> str:
    return name.partition(".")[0]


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

    def name_of(self, item: object) -> str:
        """The name *item* is saved under: the one it was registered with, else its module path."""
        if isinstance(item, FunctionComponent):
            return item.name
        if not isinstance(item, type):
            if callable(item) and hasattr(item, "__qualname__"):
                return _qualified(item)
            raise TypeError(f"a component is an element class or a function, got {item!r}")
        own = item.__dict__.get(_NAME)
        return own if isinstance(own, str) else _qualified(item)

    def prepare(self, name: str, item: Maker) -> Maker:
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

    def claim(self, item: Maker, name: str) -> Maker:
        """Register *item* as it is defined; defining the same class or function again (a re-run cell) replaces it."""
        if isinstance(item, type):
            type.__setattr__(item, _NAME, name)
            if importing_library(item) and self._load_builtins is not None:
                self.user[name] = self.prepare(name, item)  # a library class, sealed as built in with its package
                return item
        current = self.find(name, plugins=False)
        same = current is not None and _qualified(current) == _qualified(item)
        return self.add(name, self.prepare(name, item), replace=current is None or same)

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

    def example(self, name: str) -> Element | None:
        """A small example of the component saved as *name*, from its declared example call, or None.

        The example is a zero-argument function returning the element, keyword arguments (a mapping) or
        positional ones (a sequence). A component without one is called with no arguments; one that needs
        arguments then has no example.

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
        >>> type(svg.registry.component.example("star")).__name__
        'Star'
        """
        from ..model.elements.core import Element

        item = self.get(name)
        example = item.example if isinstance(item, FunctionComponent) else item.__dict__.get(_EXAMPLE)
        if example is None:
            try:
                made = item()
            except TypeError:
                return None
        elif callable(example):
            made = example()
        elif isinstance(example, Mapping):
            made = item(**{key: _fresh(value) for key, value in example.items()})
        else:
            made = item(*(_fresh(value) for value in example))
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


def _fresh(value: Any) -> Any:
    """A copy of an element in an example call (examples are called again for every sheet)."""
    clone = getattr(value, "clone", None)
    return clone() if callable(clone) and not isinstance(value, type) else value


def describe_component(item: Maker, *, category: str | None, example: Example) -> None:
    """Set the category and example call of a component class or function component."""
    if isinstance(item, FunctionComponent):
        item.category, item.example = category, example
        return
    type.__setattr__(item, _CATEGORY, category)
    type.__setattr__(item, _EXAMPLE, example)


class _Decorator(Protocol):
    @overload
    def __call__(self, target: C, /) -> C: ...
    @overload
    def __call__(self, target: Callable[P, R], /) -> FunctionComponent[P, R]: ...


@overload
def component(target: C, /) -> C: ...
@overload
def component(target: Callable[P, R], /) -> FunctionComponent[P, R]: ...
@overload
def component(name: str | None = None, /, *, category: str | None = None,
              example: Example = None) -> _Decorator: ...
@dataclass_transform()
def component(target: type | Callable[..., Any] | str | None = None, /, *, category: str | None = None,
              example: Example = None) -> Any:
    """Make an element class or a function a component: listed, browsable, and drawn from typed parameters.

    On a class (any element class: a :class:`~svgwriter.Group`, an :class:`~svgwriter.Image`, a layout...)
    the annotated attributes become its parameters, a default making one optional. A class without its own
    ``__init__`` gets a constructor taking them in order or by name, plus the element's attributes by name;
    it fills itself from ``draw()``, and setting a parameter (``gauge.value = 70``) calls ``redraw()``.
    ``draw()`` returns the content of a container (an element, several, or None after ``self.add``); other
    elements set their own attributes in it. Saved files keep the parameters and open as the class again.

    On a function that returns an element, calling it returns the element and records the call; saving and
    opening the file calls the function again with the same arguments.

    Every element subclass already saves and reopens as itself; the decorator also registers it, so
    ``svg.components.list()``, ``get`` and ``swatches`` show it. Used bare (``@svg.component``) the saved
    name is the module path; ``@svg.component("brand.badge")`` sets one.

    Parameters
    ----------
    target : callable or type or str, optional
        The function or class, when used bare; or the name saved in files. Defaults to None, the module path.
    category : str, optional
        The group it is listed under in ``svg.components.swatches()``. Defaults to None.
    example : callable or mapping or sequence, optional
        A small example for the swatch sheet: a function returning it (``lambda: badge("New")``), or keyword
        (a mapping) or positional (a sequence) arguments to call the component with. Defaults to None, which
        calls it with no arguments.

    Returns
    -------
    FunctionComponent or type or callable
        The function component, the class, or a decorator that makes one.

    Raises
    ------
    ValueError
        If the name is taken by another component; the message names its owner.
    TypeError
        If the target is neither an element class nor a function, or a parameter without a default follows
        one with a default.

    Examples
    --------
    A class drawn from its parameters:

    >>> import svgwriter as svg
    >>> @svg.component("doc.gauge", category="meters")
    ... class Gauge(svg.Group):
    ...     value: float = 50
    ...     width: float = 80
    ...
    ...     def draw(self):
    ...         return [svg.rect(0, 0, self.width, 8, fill="#ddd"),
    ...                 svg.rect(0, 0, self.width * self.value / 100, 8, fill="teal")]
    >>> gauge = Gauge(30)
    >>> gauge.value = 70
    >>> gauge[1].width, gauge.to_params()
    (56.0, {'value': 70, 'width': 80})
    >>> _ = svg.registry.component.unregister("doc.gauge")

    A function:

    >>> @svg.component("doc.badge", category="labels", example={"text": "New"})
    ... def badge(text: str, color: str = "teal") -> svg.Group:
    ...     return svg.group(svg.rect(0, 0, 40, 16, rx=8, fill=color), svg.text(text, x=20, y=12))
    >>> doc = svg.Document(60, 20)
    >>> _ = doc.add(badge("New"))
    >>> reopened = svg.Document.from_string(doc.to_string())
    >>> '"doc.badge"' in reopened.to_string()
    True
    >>> _ = svg.registry.component.unregister("doc.badge")

    Notes
    -----
    Edit a drawn component through its parameters: children added by hand are replaced at the next redraw.
    The arguments are saved as data (see the Components guide). Inside a package, name components
    ``<package>.<name>`` so they load through entry points.
    """
    name = target if isinstance(target, str) else None

    def apply(item: Any) -> Any:
        from ..model.elements.core import Element

        if isinstance(item, type):
            if not issubclass(item, Element):
                raise TypeError(f"@svg.component decorates a function or an element class, got {item!r}")
            give_parameters(item)
            label = name or COMPONENTS.name_of(item)
            old = item.__dict__.get(_NAME)
            if isinstance(old, str) and old != label and COMPONENTS.find(old, plugins=False) is item:
                COMPONENTS.unregister(old)
            made = COMPONENTS.claim(item, label)
        elif callable(item):
            made = COMPONENTS.claim(FunctionComponent(item, name or _qualified(item)), name or _qualified(item))
        else:
            raise TypeError(f"@svg.component decorates a function or an element class, got {item!r}")
        describe_component(made, category=category, example=example)
        return made

    if target is None or name is not None:
        return apply
    return apply(target)


def record_calls(cls: type) -> None:
    """Make *cls* remember the arguments each instance was constructed with (the outermost call)."""
    own = "__init__" in cls.__dict__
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
    type.__setattr__(cls, "__init__", __init__ if own else mark_inherited(__init__))


def declare(cls: type, native: Mapping[str, Callable[..., Any]] | None, *, tag: str | None) -> None:
    """Run for every element subclass: index one defined outside svgwriter under its import path.

    Such a class saves and reopens as itself (unlisted; ``@svg.component`` lists it). A subclass of a class
    with component parameters takes its own annotations as more parameters. A class defining an SVG `tag`
    is an element type, not a component.
    """
    _CLASSES.clear()
    if has_parameters(cls):
        give_parameters(cls)
    if tag is None and not _internal(cls):
        _SAVED[_qualified(cls)] = cls
        record_calls(cls)
    if native:
        for format, writer in native.items():  # noqa: A001
            COMPONENTS.native(cls, format, writer)


def saved_name(cls: type) -> str | None:
    """The name *cls* itself is saved under: its registered name, else its import path when indexed, else None."""
    name = cls.__dict__.get(_NAME)
    if isinstance(name, str) and COMPONENTS.find(name, plugins=False) is cls:
        return name
    path = _qualified(cls)
    return path if _SAVED.get(path) is cls else None


def find_maker(name: str) -> Maker | None:
    """What a saved name stands for: a registered component (entry points included), else an indexed class."""
    found = COMPONENTS.find(name)
    return found if found is not None else _SAVED.get(name)


def maker_of(element: Any) -> Maker | None:
    """What *element* is saved as: the function component that returned it, else its component class, or None."""
    made = element.__dict__.get(MADE_BY)
    if made is not None and COMPONENTS.find(made[0].name, plugins=False) is made[0]:
        return made[0]  # type: ignore[no-any-return]
    return component_class(type(element))


def listed(name: str) -> Callable[[C], C]:
    """:func:`component` for a built-in class that keeps an inherited constructor, without the typed-parameter view.

    Type checkers read ``@component`` as making a constructor from the class's annotations; a class with no
    parameters of its own that inherits its constructor (``VStack``) registers through this instead.
    """
    return cast("Callable[[C], C]", component(name))


def component_class(cls: type) -> type | None:
    """The class instances of *cls* are saved as: itself or its nearest saved ancestor, else None."""
    try:
        return _CLASSES[cls]
    except KeyError:
        pass
    found = next((klass for klass in cls.__mro__ if saved_name(klass) is not None), None)
    _CLASSES[cls] = found
    return found


def keeps_constructor(element: object) -> bool:
    """Whether *element*'s class still uses the constructor of its nearest class defined in svgwriter.

    A library ``to_params()`` describes that constructor; a subclass with its own ``__init__`` is saved by
    its own constructor arguments instead (``to_params()`` returns None for it).
    """
    for klass in type(element).__mro__:
        if _internal(klass):
            return unwrapped(type(element).__init__) is unwrapped(klass.__init__)  # type: ignore[misc]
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
    """A copy of *element* made of SVG element classes only, layouts arranged and batches expanded first."""
    from ..model.layout import settled

    with settled(element):
        copy = element.clone()
    for node in list(copy.iter()):
        node.__dict__.pop(MADE_BY, None)
        if getattr(node, "compact", False) is True and callable(getattr(node, "expand", None)):
            node.expand()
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
