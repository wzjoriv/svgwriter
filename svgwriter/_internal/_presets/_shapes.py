"""Shape presets: functions returning an element, also drawing methods of ``svg.path()``."""

from __future__ import annotations

import functools
from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING, Any, TypeVar, overload

from .._broadcast import broadcast_shape
from .._points import centered as centered_shape
from .._points import ended
from .._registry import Registry
from .._roles import default_role, with_role
from .._typing import P
from ._samples import mark_sample

if TYPE_CHECKING:
    from ...model.elements.core import Element


E = TypeVar("E", bound="Element")


class ShapePresets(Registry[Callable[..., "Element"]]):
    """Shape presets: a function returning an element, listed by ``svgwriter shapes``.

    The registered wrapper checks the return type, so plugins fail loudly, and marks the element with a theme
    role (``role=``, default ``"shape"``; None leaves it unthemed); presentation keywords the caller passes
    move into the inline style so they keep priority over the role. Numeric parameters (annotated ``float``,
    ``int`` or ``NumbersLike``, or not annotated) broadcast: arrays give one ``<path>`` with a subpath per item.
    Every registered shape is also a drawing method of ``svg.path()``. Use bare, or with ``name=``, ``role=``
    and ``replace=``. A shape whose first parameters are ``cx, cy`` also takes the short forms, with
    ``centered=`` naming its required sizes (``("outer",)``): ``star(10)`` sits at the origin, ``star((5, 5), 10)``
    takes a point, and ``star(0, 0, 10)`` is unchanged; ``ends=True`` lets a shape of ``x1, y1, x2, y2`` take its ends
    as points. ``sample={...}`` gives the keyword arguments that draw it inside a 100-unit square at the origin, for
    its preview and ``svgwriter draw``; without one, a shape is drawn as ``shape(50, 50, 40)``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> @svg.registry.shape
    ... def disc(cx, cy, r, **kwargs):
    ...     return svg.Circle(cx, cy, r, **kwargs)
    >>> str(disc(0, 0, 2, stroke="red"))
    '<circle cx="0" cy="0" r="2" style="stroke:red" class="role-shape"/>'
    >>> str(disc([0, 5], 0, 2))
    '<path d="M2 0 A2 2 0 0 1 -2 0 A2 2 0 0 1 2 0 Z M7 0 A2 2 0 0 1 3 0 A2 2 0 0 1 7 0 Z" class="role-shape"/>'
    >>> str(svg.path().disc(0, 0, 1).d)
    'M1 0 A1 1 0 0 1 -1 0 A1 1 0 0 1 1 0 Z'
    >>> svg.registry.shape(name="star")(disc)  # doctest: +ELLIPSIS
    Traceback (most recent call last):
    ...
    ValueError: shape 'star' is already registered by svgwriter.library.paths._shapes.star (built in); pass replace=True ...
    >>> _ = svg.registry.shape.unregister("disc")
    """

    @overload
    def register(self, item: Callable[P, E], /, *, name: str | None = None, role: str | None = "shape",
                 replace: bool = False, centered: Sequence[str] | None = None,
                 ends: bool = False, sample: Mapping[str, Any] | None = None) -> Callable[P, E]: ...

    @overload
    def register(self, /, *, name: str | None = None, role: str | None = "shape", replace: bool = False,
                 centered: Sequence[str] | None = None, ends: bool = False,
                 sample: Mapping[str, Any] | None = None) -> Callable[[Callable[P, E]], Callable[P, E]]: ...

    def register(self, item: Callable[P, E] | None = None, /, *, name: str | None = None,
                 role: str | None = "shape", replace: bool = False, centered: Sequence[str] | None = None,
                 ends: bool = False, sample: Mapping[str, Any] | None = None) -> Any:
        def decorate(function: Callable[P, E]) -> Callable[P, E]:
            from ...model.elements.core import Element

            label = name or self._name_of(function)

            @functools.wraps(function)
            def wrapper(*args: P.args, **kwargs: P.kwargs) -> E:
                result = function(*args, **kwargs)
                if not isinstance(result, Element):
                    raise TypeError(f"shape {label!r} returned {type(result).__name__}")
                return with_role(result, role, kwargs)

            built = broadcast_shape(wrapper)
            if ends:
                built = ended(built)
            built = built if centered is None else centered_shape(centered)(built)
            built = _with_default_role(built, role)
            built.__svgwriter_role__ = role  # type: ignore[attr-defined]
            return self._add(label, mark_sample(built, sample), replace=replace)  # type: ignore[return-value]

        return decorate if item is None else decorate(item)

    __call__ = register


def _with_default_role(function: Callable[..., E], role: str | None) -> Callable[..., E]:
    """*function*, marking what it returns with its default *role* so ``as_role`` replaces it."""
    if role is None:
        return function

    @functools.wraps(function)
    def marked(*args: Any, **kwargs: Any) -> E:
        return default_role(function(*args, **kwargs), role)

    return marked
