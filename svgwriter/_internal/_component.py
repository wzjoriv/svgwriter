"""
Components: element subclasses saved with their parameters and rebuilt when a file is opened.

Two levels: every element subclass defined outside svgwriter is saved under its import path and reopens as
itself while its module is loaded, unlisted; ``@svg.component`` classes and functions also join the registry
(``svg.registry.component``), which lists and browses them. This module holds the decorator, the class index
filled by ``Element.__init_subclass__`` and plain copies; the shared fields are in ``_component_state`` and the
registry in ``_component_registry``. Writing and reading the data is in ``svgwriter.formats.io``.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Mapping
from typing import Any, Final, Protocol, TypeVar, cast, overload

from ._component_behavior import give_parameters, has_parameters, unwrapped
from ._component_registry import COMPONENTS, ComponentRegistry, describe_component, saved_name
from ._component_state import (
    _CLASSES,
    _NAME,
    _SAVED,
    CALL,
    CHILD_STATES,
    MADE_BY,
    C,
    FunctionComponent,
    Maker,
    Preview,
    R,
    _internal,
    _qualified,
    constructor_signature,
    record_calls,
)
from ._typing import P, dataclass_transform

__all__ = ["CALL", "CHILD_STATES", "COMPONENTS", "MADE_BY", "ComponentRegistry", "Preview", "FunctionComponent",
           "constructor_signature",
           "Maker", "component", "component_class", "declare", "describe_component", "find_maker", "keeps_constructor",
           "listed", "maker_of", "recorded", "record_calls", "saved_name", "to_plain"]


class _Decorator(Protocol):
    @overload
    def __call__(self, target: C, /) -> C: ...
    @overload
    def __call__(self, target: Callable[P, R], /) -> FunctionComponent[P, R]: ...


@overload
@dataclass_transform()
def component(target: C, /) -> C: ...
@overload
def component(target: Callable[P, R], /) -> FunctionComponent[P, R]: ...
@overload
def component(name: str | None = None, /, *, category: str | None = None,
              preview: Preview = None) -> _Decorator: ...
def component(target: type | Callable[..., Any] | str | None = None, /, *, category: str | None = None,
              preview: Preview = None) -> Any:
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
    preview : callable or mapping or sequence, optional
        A small preview for the swatch sheet: a function returning it (``lambda: badge("New")``), or keyword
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

    >>> @svg.component("doc.badge", category="labels", preview={"text": "New"})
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
            label = name or COMPONENTS._name_of(item)
            old = item.__dict__.get(_NAME)
            if isinstance(old, str) and old != label and COMPONENTS.find(old, plugins=False) is item:
                COMPONENTS.unregister(old)
            made = COMPONENTS.claim(item, label)
        elif callable(item):
            made = COMPONENTS.claim(FunctionComponent(item, name or _qualified(item)), name or _qualified(item))
        else:
            raise TypeError(f"@svg.component decorates a function or an element class, got {item!r}")
        describe_component(made, category=category, preview=preview)
        return made

    if target is None or name is not None:
        return apply
    return apply(target)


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


RENAMED: Final[dict[str, str]] = {"box": "overlay", "pptx_text": "formats.pptx_text"}
"""Component names saved by earlier versions, read as their current names."""

def _log_scale(log: Any) -> str:
    return "log" if log else "linear"


RENAMED_PARAMETERS: Final[dict[str, dict[str, str | tuple[str, Callable[[Any], Any]]]]] = {
    "Layout": {"radius": "corner_radius", "measure": "sizing"},
    "Star": {"sides": "points"},
    "RegularPolygon": {"r": "radius"},
    "RoundedRect": {"radius": "corner_radius"},
    "Bar": {"horizontal": ("direction", lambda on: "horizontal" if on else "vertical"),
            "log": ("value_scale", _log_scale)},
    "Line": {"log": ("value_scale", _log_scale)},
    "Plot": {"log_x": ("x_scale", _log_scale), "log_y": ("y_scale", _log_scale)},
    "Scatter": {"log_x": ("x_scale", _log_scale), "log_y": ("y_scale", _log_scale)},
    "Axis": {"log": ("scale", _log_scale)},
    "ColorBar": {"ramp": "colormap"},
}
"""Parameter names saved by earlier versions, per class name (its subclasses included), read as their current names.

A ``(name, convert)`` pair also converts the saved value."""


def current_parameters(cls: Any, params: dict[str, Any]) -> dict[str, Any]:
    """*params* saved for *cls* with parameter names of earlier versions renamed to the current ones."""
    renames: dict[str, str | tuple[str, Callable[[Any], Any]]] = {}
    for klass in getattr(cls, "__mro__", ()):
        if klass.__module__.startswith("svgwriter."):
            renames.update(RENAMED_PARAMETERS.get(klass.__qualname__, {}))
    if not renames or not any(old in params for old in renames):
        return params
    current: dict[str, Any] = {}
    for key, value in params.items():
        rename = renames.get(key)
        if rename is not None:
            new, convert = rename if isinstance(rename, tuple) else (rename, None)
            if new not in params:
                key, value = new, (convert(value) if convert else value)
        current[key] = value
    return current


def find_maker(name: str) -> Maker | None:
    """What a saved name stands for: a registered component (entry points included), else an indexed class."""
    name = RENAMED.get(name, name)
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


F = TypeVar("F", bound=Callable[..., Any])


def recorded(name: str, *, category: str, preview: Preview,
             saved: Callable[[tuple[Any, ...], dict[str, Any]], tuple[tuple[Any, ...], dict[str, Any]]] | None = None,
             ) -> Callable[[F], F]:
    """Register a built-in shape function as a function component, keeping the function itself.

    The function stays what it was (its overloads and broadcasting too); each call's element remembers the
    call, so a saved file opens it by calling the function again. *saved* rewrites the arguments remembered
    (a short name saved as the full one). ``svg.components.get(name)`` returns the
    :class:`FunctionComponent` it is registered as.
    """
    def apply(function: F) -> F:
        maker: FunctionComponent[..., Any] = FunctionComponent(function, name)
        COMPONENTS.register(maker, name=name)
        describe_component(maker, category=category, preview=preview)

        @functools.wraps(function)
        def call(*args: Any, **kwargs: Any) -> Any:
            made = function(*args, **kwargs)
            kept = (args, dict(kwargs)) if saved is None else saved(args, dict(kwargs))
            made.__dict__[MADE_BY] = (maker, *kept)
            return made

        return cast("F", call)

    return apply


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
