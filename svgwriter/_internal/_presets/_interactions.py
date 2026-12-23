"""Interaction presets (``el.interact.<name>``) and path effect presets."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any, TypeVar, overload

from .._registry import Registry
from ._samples import mark_sample

if TYPE_CHECKING:
    from ...model.pathdata.data import PathData


F = TypeVar("F", bound=Callable[..., Any])


class InteractionPresets(Registry[Callable[..., None]]):
    """Interactions: a function that makes an element respond to the pointer, reused as ``el.interact.<name>()``.

    Decorate ``function(element, *, option=default, ...)``; it adds hover styles (``element.interact.hover``) and
    event-started animations (``element.animate.on``) in place. Use bare, or with ``name=`` and ``replace=``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> @svg.registry.interaction
    ... def glow(element: svg.Element, *, color: str = "gold") -> None:
    ...     element.interact.hover(stroke=color, stroke_width=3)
    >>> doc = svg.Document(width=40, height=20)
    >>> button = doc.rect(5, 5, 30, 10, id="b").interact.glow(color="orange")
    >>> "#b:hover { stroke:orange !important;stroke-width:3 !important }" in doc.to_string()
    True
    >>> _ = svg.registry.interaction.unregister("glow")
    """

    @overload
    def register(self, item: F, /, *, name: str | None = None, replace: bool = False) -> F: ...

    @overload
    def register(self, /, *, name: str | None = None, replace: bool = False) -> Callable[[F], F]: ...

    def register(self, item: F | None = None, /, *, name: str | None = None,
                 replace: bool = False) -> F | Callable[[F], F]:
        return super().register(item, name=name, replace=replace)  # type: ignore[arg-type,return-value]

    __call__ = register

    def _prepare(self, name: str, item: Callable[..., None]) -> Callable[..., None]:
        if not callable(item):
            raise TypeError(f"interaction {name!r} must be a function taking the element first")
        return item


class PathEffectPresets(Registry[Callable[..., "PathData"]]):
    """Path effects: a function turning path data into new path data, applied as ``el.path_effect(name, ...)``.

    Decorate ``function(data, *, option=default, ...) -> PathData``. With ``fills=True`` the result is an outline to
    fill (like a tapered stroke): the element's stroke paint becomes the fill. ``sample={...}`` gives the keyword
    arguments its preview applies it with (``{"radius": 8}`` for an effect that needs one). Use bare, or with
    ``name=``, ``replace=``, ``fills=`` and ``sample=``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> @svg.registry.path_effect
    ... def shifted(data: svg.PathData, *, dx: float = 5) -> svg.PathData:
    ...     return data.transformed(svg.Matrix.translate(dx, 0))
    >>> svg.line(0, 0, 10, 0, stroke="black").path_effect("shifted", dx=3).bbox.x
    3.0
    >>> _ = svg.registry.path_effect.unregister("shifted")
    """

    @overload
    def register(self, item: F, /, *, name: str | None = None, replace: bool = False, fills: bool = False,
                 sample: Mapping[str, Any] | None = None) -> F: ...

    @overload
    def register(self, /, *, name: str | None = None, replace: bool = False, fills: bool = False,
                 sample: Mapping[str, Any] | None = None) -> Callable[[F], F]: ...

    def register(self, item: Any = None, /, *, name: str | None = None, replace: bool = False,
                 fills: bool = False, sample: Mapping[str, Any] | None = None) -> Any:
        def decorate(function: Any) -> Any:
            function.__svgwriter_fills__ = fills
            return Registry.register(self, mark_sample(function, sample), name=name, replace=replace)

        return decorate if item is None else decorate(item)

    __call__ = register

    def _prepare(self, name: str, item: Callable[..., Any]) -> Callable[..., Any]:
        if not callable(item):
            raise TypeError(f"path effect {name!r} must be a function taking path data first")
        return item
