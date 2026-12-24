"""
The behavior ``@svg.component`` gives an element class: typed parameters, ``draw()`` and a redraw on set.

The parameters are the class's annotated attributes (a default makes one optional). A class without its own
``__init__`` gets a constructor taking them, in order or by name, plus the element's attributes by name.
Setting a parameter (``gauge.value = 70``) calls ``redraw()``, which puts what ``draw()`` returns in place of
the content (a container's children; other elements set their own attributes in ``draw()``).
"""

from __future__ import annotations

import functools
import inspect
import sys
import warnings
from collections.abc import Sequence
from typing import Any, ClassVar, Protocol, cast

from ._parts import EDITS, Parts, capture, edited, fill, remember, saved_edits
from ._theme_frames import in_theme

__all__ = ["GENERATED", "OWNER", "READY", "Drawn", "give_parameters", "has_parameters", "mark_inherited", "parts",
           "redraw", "to_params", "unwrapped"]

OWNER = "_component_parameters_owner"
"""Class field marking the class whose ``__setattr__`` watches the parameters (the first decorated one)."""
GENERATED = "_component_generated"
"""Function field marking a constructor made from the parameters."""
READY = "_component_ready"
"""Instance field set once the constructor has stored every parameter; redraws on set start after it."""
_INHERITED = "_component_inherited"
_FINISHING = "_component_finishing"
_DEPTH = "_component_init_depth"
"""Instance field: how many of a component's own constructors are running (it draws when the last returns)."""


class Drawn(Protocol):
    """What the added methods use on an element whose class has component parameters."""

    parameters: ClassVar[tuple[str, ...]]
    defaults: ClassVar[dict[str, Any]]
    tag: ClassVar[str]

    def redraw(self) -> None: ...
    def clear(self) -> None: ...
    def add(self, child: Any, /) -> Any: ...


def unwrapped(function: Any) -> Any:
    """*function* without the wrappers that record constructor calls."""
    while hasattr(function, "__wrapped__"):
        function = function.__wrapped__
    return function


def _own_init(cls: type) -> bool:
    found = cls.__dict__.get("__init__")
    return found is not None and not getattr(found, _INHERITED, False) and not getattr(unwrapped(found), GENERATED,
                                                                                          False)


def _annotations(cls: type) -> dict[str, Any]:
    """The class's own annotations, without evaluating them."""
    if sys.version_info >= (3, 14):
        import annotationlib

        return annotationlib.get_annotations(cls, format=annotationlib.Format.FORWARDREF)
    return dict(cls.__dict__.get("__annotations__", {}))


def _class_var(annotation: Any) -> bool:
    if isinstance(annotation, str):
        return annotation.replace("typing.", "").startswith("ClassVar")
    return annotation is ClassVar or getattr(annotation, "__origin__", None) is ClassVar


def has_parameters(cls: type) -> bool:
    """Whether *cls* or an ancestor took parameters from ``@svg.component``."""
    return any(OWNER in klass.__dict__ for klass in cls.__mro__)


def _base_init(owner: type) -> Any:
    """The first constructor after *owner* in its order that was not made from parameters."""
    order = owner.__mro__
    for klass in order[order.index(owner) + 1:]:
        found = klass.__dict__.get("__init__")
        if found is not None and not getattr(unwrapped(found), GENERATED, False):
            return found
    return object.__init__


def _constructor(owner: type) -> Any:
    def __init__(self: Drawn, *args: Any, **kwargs: Any) -> None:
        cls = type(self)
        names: tuple[str, ...] = cls.parameters
        if len(args) > len(names):
            raise TypeError(f"{cls.__name__} takes {len(names)} parameters, got {len(args)}")
        values = dict(zip(names, args, strict=False))
        for name in names:
            if name in kwargs:
                if name in values:
                    raise TypeError(f"{cls.__name__} got {name!r} twice")
                values[name] = kwargs.pop(name)
        defaults = cls.defaults
        missing = [name for name in names if name not in values and name not in defaults]
        if missing:
            raise TypeError(f"{cls.__name__} needs {', '.join(map(repr, missing))}")
        edits = kwargs.pop("parts", None)
        base = _base_init(owner)
        if edits and "parts" in inspect.signature(base).parameters:
            kwargs["parts"] = edits
        base(self, **kwargs)
        if edits:
            self.__dict__[EDITS] = {name: dict(change) for name, change in edits.items()}
        for name in names:
            object.__setattr__(self, name, values[name] if name in values else defaults[name])
        if not self.__dict__.get(_DEPTH):
            self.__dict__[READY] = True
            self.redraw()

    setattr(__init__, GENERATED, True)
    __init__.__qualname__ = f"{owner.__qualname__}.__init__"
    return __init__


def _finishing(init: Any) -> Any:
    """Wrap a component's own constructor: once the outermost one returns, redraws on set start and it draws.

    Saved part edits (``parts=``) are taken here when the constructor has no ``parts`` argument of its own.
    """
    try:
        takes_parts = "parts" in inspect.signature(init).parameters
    except (TypeError, ValueError):
        takes_parts = False

    @functools.wraps(init)
    def __init__(self: Drawn, *args: Any, **kwargs: Any) -> None:
        fields = self.__dict__
        edits = None if takes_parts else kwargs.pop("parts", None)
        fields[_DEPTH] = fields.get(_DEPTH, 0) + 1
        try:
            init(self, *args, **kwargs)
        finally:
            fields[_DEPTH] -= 1
        if edits:
            fields[EDITS] = {name: dict(change) for name, change in edits.items()}
        if not fields[_DEPTH]:
            del fields[_DEPTH]
            fields[READY] = True
            self.redraw()

    setattr(__init__, _FINISHING, True)
    return __init__


def _takes(init: Any, names: Sequence[str]) -> bool:
    """Whether a constructor accepts every parameter by name (so saving can call it with them)."""
    try:
        signature = inspect.signature(init)
    except (TypeError, ValueError):
        return False
    accepted = signature.parameters
    keywords = any(p.kind is inspect.Parameter.VAR_KEYWORD for p in accepted.values())
    return all(keywords or (name in accepted and accepted[name].kind is not inspect.Parameter.POSITIONAL_ONLY)
               for name in names)


def _watcher(owner: type) -> Any:
    def __setattr__(self: Drawn, name: str, value: Any) -> None:
        if name in type(self).parameters:
            object.__setattr__(self, name, value)
            if self.__dict__.get(READY):
                self.redraw()
            return
        super(owner, self).__setattr__(name, value)

    return __setattr__


def to_params(self: Drawn) -> dict[str, Any]:
    """The current parameters (saved in files), after a layout's own options that differ from their defaults.

    Returns
    -------
    dict
        Parameter names and values.

    Examples
    --------
    >>> import svgwriter as svg
    >>> @svg.component("doc.dot")
    ... class Dot(svg.Group):
    ...     r: float = 4
    ...
    ...     def draw(self):
    ...         return svg.circle(0, 0, self.r)
    >>> Dot(9).to_params()
    {'r': 9}
    >>> _ = svg.registry.component.unregister("doc.dot")
    """
    options = getattr(self, "_component_options", None)
    params: dict[str, Any] = dict(cast("dict[str, Any]", options())) if callable(options) else {}
    params.update({name: self.__dict__[name] for name in type(self).parameters})
    edits = {**params.get("parts", {}), **saved_edits(self)}
    if edits:
        params["parts"] = edits
    return params


def redraw(self: Drawn) -> None:
    """Put what ``draw()`` returns now in place of the content.

    A container's children are replaced (a layout keeps its box); on other elements ``draw()`` sets the
    element's own attributes and returns None.

    Raises
    ------
    TypeError
        If ``draw()`` of an element that holds no children returns elements.

    Warns
    -----
    ComponentWarning
        If the drawn children were edited since the last draw other than through ``parts``: those edits are
        replaced.

    Examples
    --------
    >>> import svgwriter as svg
    >>> @svg.component("doc.dot")
    ... class Dot(svg.Group):
    ...     r: float = 4
    ...
    ...     def draw(self):
    ...         return svg.circle(0, 0, self.r)
    >>> dot = Dot()
    >>> dot.clear()
    >>> dot.redraw()
    >>> len(dot)
    1
    >>> _ = svg.registry.component.unregister("doc.dot")
    """
    draw = getattr(type(self), "draw", None)
    if draw is None:
        return
    from ..model.elements.core import Container

    holds = isinstance(self, Container)
    if holds:
        if self.children and edited(self):
            from ._errors import ComponentWarning
            from ._losses import outside_stacklevel

            warnings.warn(f"{type(self).__name__} was edited after it was drawn (a drawn child changed); drawing "
                          "it again replaces those edits. Edit its named parts through .parts to keep changes "
                          "across redraws, or keep the drawing as plain SVG with .plain().", ComponentWarning,
                          stacklevel=outside_stacklevel())
        capture(self)
        self.clear()
    with in_theme(self):
        drawn = draw(self)
    if drawn is not None:
        if not holds:
            raise TypeError(f"{type(self).__name__}.draw() returned content, but <{self.tag}> holds no children; "
                            "set the element's own attributes in draw() and return None")
        naming = getattr(type(self), "_name_parts", None)
        fill(self, naming(self, drawn) if callable(naming) else drawn)
    if holds:
        remember(self)


def parts(self: Any) -> Parts:
    """The named parts ``draw()`` returned (a layout's ``box`` too): edits to them survive redraws.

    Examples
    --------
    >>> import svgwriter as svg
    >>> @svg.component("doc.tag")
    ... class Tag(svg.Group):
    ...     text: str = "New"
    ...
    ...     def draw(self):
    ...         plate = svg.rect(0, 0, 40, 16, rx=8, fill="teal")
    ...         label = svg.text(self.text, fill="white")
    ...         label.center = plate.center
    ...         return {"plate": plate, "label": label}
    >>> tag = Tag()
    >>> tag.parts.plate.fill = "tomato"
    >>> tag.text = "Sale"
    >>> str(tag.parts.plate.fill)
    'tomato'
    >>> _ = svg.registry.component.unregister("doc.tag")
    """
    return Parts(self)


def give_parameters(cls: type) -> None:
    """Collect the parameters of *cls* (inherited ones first, then its own annotations) and wire them up.

    A class without its own ``__init__`` gets a constructor taking them; a class with one draws once its
    outermost constructor returns, and saves its current parameters when that constructor takes them by
    name. The first such class watches assignments to redraw; ``to_params`` and ``redraw`` are added where
    the class has none.
    """
    names = [*getattr(cls, "parameters", ())] if has_parameters(cls) else []
    for name, annotation in _annotations(cls).items():
        if not name.startswith("_") and not _class_var(annotation) and name not in names:
            names.append(name)
    drawing = callable(getattr(cls, "draw", None))
    if not names and not drawing and not has_parameters(cls):
        return
    defaults = dict(getattr(cls, "defaults", {})) if has_parameters(cls) else {}
    defaults.update({name: cls.__dict__[name] for name in names if name in cls.__dict__})
    fields = []
    for name in names:
        default = defaults.get(name, inspect.Parameter.empty)
        if fields and fields[-1].default is not inspect.Parameter.empty and default is inspect.Parameter.empty:
            raise TypeError(f"{cls.__name__}: parameter {name!r} without a default follows one with a default")
        fields.append(inspect.Parameter(name, inspect.Parameter.POSITIONAL_OR_KEYWORD, default=default))
    fields.append(inspect.Parameter("kwargs", inspect.Parameter.VAR_KEYWORD))
    type.__setattr__(cls, "parameters", tuple(names))
    type.__setattr__(cls, "defaults", defaults)
    if not has_parameters(cls):
        type.__setattr__(cls, OWNER, True)
        type.__setattr__(cls, "__setattr__", _watcher(cls))
    if not _own_init(cls):
        type.__setattr__(cls, "__init__", _constructor(cls))
        type.__setattr__(cls, "__signature__", inspect.Signature(fields))
        if "to_params" not in cls.__dict__:
            type.__setattr__(cls, "to_params", to_params)
    else:
        init = cls.__dict__["__init__"]
        if not getattr(init, _FINISHING, False):
            type.__setattr__(cls, "__init__", _finishing(init))
        if "to_params" not in cls.__dict__ and _takes(init, names):
            type.__setattr__(cls, "to_params", to_params)
    if not hasattr(cls, "redraw"):
        type.__setattr__(cls, "redraw", redraw)
    if not hasattr(cls, "parts"):
        type.__setattr__(cls, "parts", property(parts, doc=parts.__doc__))


def mark_inherited(function: Any) -> Any:
    """Mark a call-recording wrapper around an inherited constructor (the class has no ``__init__`` of its own)."""
    setattr(function, _INHERITED, True)
    return function
