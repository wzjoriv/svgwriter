"""Pattern, filter, gradient and marker presets: functions building a reusable definition."""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeVar, overload

from .._registry import Registry
from .._typing import P

if TYPE_CHECKING:
    from ...model.elements.core import Element


D = TypeVar("D", bound="Element")
E = TypeVar("E", bound="Element")


class DefinitionPresets(Registry[Callable[..., D]]):
    """Pattern, filter, gradient or marker presets: functions building a reusable definition.

    Each registered function joins its catalog (``svg.patterns``, ``svg.filters``, ``svg.gradients``,
    ``svg.markers``) behind a wrapper that checks it returns the right element: a
    :class:`~svgwriter.Pattern`; a :class:`~svgwriter.Filter`; a :class:`~svgwriter.LinearGradient`,
    :class:`~svgwriter.RadialGradient` or a pattern of blends; a :class:`~svgwriter.Marker`. Use bare, or with
    ``name=`` and ``replace=``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> @svg.registry.pattern
    ... def tiles(size: float = 8, color: str = "firebrick") -> svg.Pattern:
    ...     return svg.Pattern(svg.rect(0, 0, size, size / 2, fill=color), width=size, height=size,
    ...                        pattern_units="userSpaceOnUse")
    >>> svg.patterns.tiles(4).tag
    'pattern'
    >>> @svg.registry.filter(name="soften")
    ... def blur(amount: float = 1.5) -> svg.Filter:
    ...     return svg.Filter(svg.elements.FeGaussianBlur(amount))
    >>> svg.filters.soften().children[0].tag
    'feGaussianBlur'
    >>> _ = svg.registry.pattern.unregister("tiles"), svg.registry.filter.unregister("soften")
    """

    def __init__(self, kind: str, types: Callable[[], tuple[type, ...]],
                 builtins: Callable[[], object] | None = None) -> None:
        super().__init__(kind, builtins)
        self._types = types

    @overload
    def register(self, item: Callable[P, E], /, *, name: str | None = None,
                 replace: bool = False) -> Callable[P, E]: ...

    @overload
    def register(self, /, *, name: str | None = None,
                 replace: bool = False) -> Callable[[Callable[P, E]], Callable[P, E]]: ...

    def register(self, item: Callable[P, E] | None = None, /, *, name: str | None = None,
                 replace: bool = False) -> Any:
        return super().register(item, name=name, replace=replace)  # type: ignore[arg-type]

    __call__ = register

    def _prepare(self, name: str, item: Callable[..., D]) -> Callable[..., D]:
        kind, types = self.kind, self._types

        @functools.wraps(item)
        def wrapper(*args: Any, **kwargs: Any) -> D:
            from ...model.theme.theme import remember_definition, theme_probe

            with theme_probe() as themed:
                result = item(*args, **kwargs)
            expected = types()
            if not isinstance(result, expected):
                names = " or ".join(cls.__name__ for cls in expected)
                raise TypeError(f"{kind} {name!r} returned {type(result).__name__}, not {names}")
            if themed[0]:
                remember_definition(result, item, args, kwargs)
            return result

        wrapper.__signature__ = with_keywords(item, types()[0])  # type: ignore[attr-defined]
        return wrapper


@functools.cache
def _keywords(cls: type) -> tuple[inspect.Parameter, ...]:
    return tuple(p for p in inspect.signature(cls).parameters.values() if p.kind is inspect.Parameter.KEYWORD_ONLY)


def with_keywords(function: Callable[..., Any], cls: type) -> inspect.Signature:
    """*function*'s signature with the keyword-only parameters of *cls* its ``**kwargs`` passes on spelled out.

    Notebooks and editors without stubs (Jupyter's Shift-Tab, jedi) then list ``stroke_width=``, ``filter_units=``
    and the rest, as the stubs do.

    Examples
    --------
    >>> from svgwriter.model.elements import Marker
    >>> def tip(size: float = 4, **kwargs): ...
    >>> signature = with_keywords(tip, Marker)
    >>> list(signature.parameters)[:2], "marker_width" in signature.parameters, list(signature.parameters)[-1]
    (['size', 'ref_x'], True, 'kwargs')
    """
    own = inspect.signature(function)
    params = list(own.parameters.values())
    if not params or params[-1].kind is not inspect.Parameter.VAR_KEYWORD:
        return own
    names = {p.name for p in params}
    extra = [p for p in _keywords(cls) if p.name not in names]
    return own.replace(parameters=[*params[:-1], *extra, params[-1]])


def _types(*names: str) -> Callable[[], tuple[type, ...]]:
    def types() -> tuple[type, ...]:
        from ...model import elements

        return tuple(getattr(elements, name) for name in names)

    return types
