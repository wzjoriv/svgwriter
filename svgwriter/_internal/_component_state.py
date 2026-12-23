"""
What every part of the component machinery shares: the instance fields, the class index, function components.
"""

from __future__ import annotations

import functools
import importlib
import inspect
import weakref
from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING, Any, Final, Generic, TypeAlias, TypeVar, cast

from ._component_behavior import mark_inherited
from ._pictured import Pictured
from ._typing import P

if TYPE_CHECKING:
    from typing_extensions import dataclass_transform

    from ..model.elements.core import Element
else:

    def dataclass_transform(**_: Any) -> Any:
        return lambda function: function

__all__ = ["CALL", "CHILD_STATES", "MADE_BY", "RENAMED_PARAMETERS", "Preview", "FunctionComponent", "Maker",
           "guard_renamed", "record_calls", "renamed_keyword", "renamed_parameters"]

R = TypeVar("R", bound="Element")
C = TypeVar("C", bound=type)

CALL = "_component_call"
"""The instance field holding the constructor call (positional and keyword arguments) of a component."""
MADE_BY = "_component_made_by"
"""The instance field of an element a function component returned: the component and its call."""
_NAME = "_component_name"
_CATEGORY = "_component_category"
_PREVIEW = "_component_preview"
_TAGS = "_component_tags"
_RECORDS = "_component_records"
_BUILTIN_MODULES = ("svgwriter.library.paths", "svgwriter.library.charts", "svgwriter.library.mockups",
                    "svgwriter.library.code", "svgwriter.library.fonts._emoji", "svgwriter.library.icons",
                    "svgwriter.library.ui", "svgwriter.model.layout",
                    "svgwriter.formats.export._office._pptx_text", "svgwriter.library.scene3d.view")
CHILD_STATES: dict[str, tuple[Callable[[Any], Any], Callable[[Any, Any], None]]] = {}
"""Python-side state of an element that a component's parameters carry with it, by name: a reader returning
the state (or None when there is none) and a writer applying it. Layout item options register here."""
_CLASSES: dict[type, type | None] = {}
"""Each element class's component class (itself, a component ancestor, or None), filled on demand."""
_SAVED: weakref.WeakValueDictionary[str, type] = weakref.WeakValueDictionary()
"""Every element subclass defined outside svgwriter, by import path: saved and reopened as itself, unlisted."""


def _internal(cls: type) -> bool:
    return cls.__module__ == "svgwriter" or cls.__module__.startswith("svgwriter.")



def _log_scale(log: Any) -> str:
    return "log" if log else "linear"


def _dark_scheme(dark: Any) -> str:
    return "dark" if dark else "light"


def _camera_shape(notch: Any) -> str | None:
    return "island" if notch else None


Rename: TypeAlias = "str | tuple[str, Callable[[Any], Any]]"
"""A parameter's current name, or the name and a function converting a value given under the old one."""

RENAMED_PARAMETERS: Final[dict[str, dict[str, Rename]]] = {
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
    "CodeBlock": {"dark": ("color_scheme", _dark_scheme)},
    "Mockup": {"screen": "size", "radius": "corner_radius", "dark": ("color_scheme", _dark_scheme)},
    "Phone": {"notch": ("shape", _camera_shape)},
    "Browser": {"url": "address"},
}
"""Parameter names of earlier versions, per class or function name in svgwriter (subclasses included), with
their current names. Saved files read them as the current ones; a call with one raises a TypeError naming it.

A ``(name, convert)`` pair also converts the value."""
_GUARDS = "_component_renamed_guards"


def renamed_parameters(maker: Any) -> dict[str, Rename]:
    """The parameter names of earlier versions *maker* (a class or function component) knows, old to new."""
    target = getattr(maker, "function", maker)
    renames: dict[str, Rename] = {}
    for item in getattr(target, "__mro__", (target,)):
        if _internal(item):
            renames.update(RENAMED_PARAMETERS.get(item.__qualname__, {}))
    return renames


def renamed_keyword(owner: str, renames: Mapping[str, Rename], keywords: Mapping[str, Any]) -> TypeError:
    """The error for a call of *owner* with a parameter name of an earlier version, naming the current one."""
    old = next(name for name in keywords if name in renames)
    rename = renames[old]
    if not isinstance(rename, tuple):
        return TypeError(f"{owner}({old}=) is now {rename}=")
    new, convert = rename
    try:
        now = f"{new}={convert(keywords[old])!r}"
    except Exception:  # noqa: BLE001 - a value the converter can't read still gets the new name
        now = f"{new}="
    return TypeError(f"{owner}({old}={keywords[old]!r}) is now {now}")


def guard_renamed(cls: type) -> None:
    """Make *cls* reject the parameter names of earlier versions it knows with an error naming the current ones.

    The check runs only when the call has keywords, and only for classes with renamed parameters.
    """
    renames = renamed_parameters(cls)
    if not renames:
        return
    olds = frozenset(renames)
    init = cls.__dict__.get("__init__") or cls.__init__
    if olds <= getattr(init, _GUARDS, frozenset()):
        return

    @functools.wraps(init)
    def __init__(self: Any, *args: Any, **kwargs: Any) -> None:
        if kwargs and not olds.isdisjoint(kwargs):
            raise renamed_keyword(type(self).__name__, renames, kwargs)
        init(self, *args, **kwargs)

    setattr(__init__, _GUARDS, olds)
    type.__setattr__(cls, "__init__", __init__ if "__init__" in cls.__dict__ else mark_inherited(__init__))

def _load_builtins() -> None:
    for module in _BUILTIN_MODULES:
        importlib.import_module(module)


class FunctionComponent(Generic[P, R], Pictured):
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
        self.tags: tuple[str, ...] = ()
        self.preview: Any = None
        self._renamed = renamed_parameters(function)

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R:
        from ..model.elements.core import Element

        if self._renamed and kwargs and not self._renamed.keys().isdisjoint(kwargs):
            raise renamed_keyword(self.__name__, self._renamed, kwargs)
        made = self.function(*args, **kwargs)
        if isinstance(made, Mapping):
            from ._parts import assembled

            made = assembled(made)
        if not isinstance(made, Element):
            raise TypeError(f"component {self.name!r} returned {type(made).__name__}, not an element")
        made.__dict__[MADE_BY] = (self, args, dict(kwargs))
        if made.children:
            from ._parts import remember

            remember(made)
        return cast("R", made)

    def __svgwriter__(self) -> Any:
        """Its swatch: the name over its preview (``doc.add(badge)``, notebook display)."""
        from ._component_registry import COMPONENTS
        from ._previews import registry_picture

        return registry_picture(COMPONENTS, names=[self.name], title=self.name)

    def __repr__(self) -> str:
        return f"<component {self.name!r}: {self.__module__}.{self.__qualname__}>"


Maker: TypeAlias = "type | FunctionComponent[..., Any]"
"""What a component name stands for: an element class or a function component."""
Preview: TypeAlias = "Callable[[], Any] | Mapping[str, Any] | Sequence[Any] | None"
"""A component's preview for the swatch sheet: a function returning it, or keyword or positional arguments."""


def _qualified(item: Any) -> str:
    return f"{item.__module__}.{item.__qualname__}"


def _top(name: str) -> str:
    return name.partition(".")[0]


def constructor_signature(cls: type) -> inspect.Signature:
    """The parameters *cls* is called with, read from its ``__init__`` (without ``self``).

    ``inspect.signature(cls)`` reads an inherited ``__new__(*args, **kwargs)`` instead on some Python
    versions (3.10 does for layouts), which would hide the real parameters.

    Examples
    --------
    >>> import svgwriter as svg
    >>> list(constructor_signature(svg.VStack).parameters)[:2]
    ['children', 'gap']
    """
    signature = inspect.signature(cls.__init__)
    return signature.replace(parameters=list(signature.parameters.values())[1:],
                             return_annotation=inspect.Signature.empty)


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
