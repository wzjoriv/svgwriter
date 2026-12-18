"""Shape presets: functions returning an element, also drawing methods of ``svg.path()``."""

from __future__ import annotations

import functools
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Any, TypeVar, overload

from .._broadcast import broadcast_shape
from .._points import centered as centered_shape
from .._points import ended
from .._registry import Registry
from .._roles import with_role
from .._typing import P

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
    as points.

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
                 ends: bool = False) -> Callable[P, E]: ...

    @overload
    def register(self, /, *, name: str | None = None, role: str | None = "shape", replace: bool = False,
                 centered: Sequence[str] | None = None, ends: bool = False) -> Callable[[Callable[P, E]], Callable[P, E]]: ...

    def register(self, item: Callable[P, E] | None = None, /, *, name: str | None = None,
                 role: str | None = "shape", replace: bool = False, centered: Sequence[str] | None = None,
                 ends: bool = False) -> Any:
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
            return self._add(label, built if centered is None else centered_shape(centered)(built),  # type: ignore[return-value]
                            replace=replace)

        return decorate if item is None else decorate(item)

    __call__ = register
