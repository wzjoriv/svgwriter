"""Interpolator presets: how values of a kind blend between two states."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeAlias

from .._registry import Registry

if TYPE_CHECKING:
    from ...types import InterpolatorFunction




Rule: TypeAlias = "tuple[Callable[[object], bool] | None, frozenset[str], InterpolatorFunction]"


def _matcher(kind: type | tuple[type, ...] | Callable[[object], bool]) -> Callable[[object], bool]:
    if isinstance(kind, (type, tuple)):
        return lambda value: isinstance(value, kind)
    return kind


class InterpolatorPresets(Registry["InterpolatorFunction"]):
    """Interpolators: how :func:`svgwriter.ops.interpolate`, tweens, morphs and batch blends mix two values.

    Decorate ``function(a, b, t) -> value`` with ``kind=`` (a class, whose instances and subclasses match, or a
    predicate ``kind(value) -> bool``; it applies when both values match), ``attribute=`` (an attribute name or
    names, for values of that attribute when two elements blend), or both. Yours are tried before the built-in
    ones, newest first; registering under a built-in's name with ``replace=True`` changes how that kind blends.
    A batch whose columns include an attribute with an interpolator of its own blends item by item.

    Examples
    --------
    >>> import svgwriter as svg
    >>> @svg.registry.interpolator(attribute="stroke-width")
    ... def stepped(a: float, b: float, t: float) -> float:
    ...     return round(a + (b - a) * t)
    >>> svg.ops.interpolate(svg.line(0, 0, 9, 0, stroke_width=1), svg.line(0, 0, 9, 0, stroke_width=4), 0.4).get("stroke-width")
    2
    >>> _ = svg.registry.interpolator.unregister("stepped")
    """

    def __init__(self, kind: str, builtins: Callable[[], object] | None = None) -> None:
        super().__init__(kind, builtins)
        self._rules: list[Rule] | None = None
        self._attributes: frozenset[str] = frozenset()

    def register(self, item: Any = None, /, *, name: str | None = None, replace: bool = False,
                 kind: type | tuple[type, ...] | Callable[[object], bool] | None = None,
                 attribute: str | tuple[str, ...] | None = None) -> Any:
        if kind is None and attribute is None:
            raise TypeError("an interpolator needs kind= (a class or predicate), attribute= (names), or both")
        from ...model.attributes.names import svg_name

        names = frozenset(svg_name(label) for label in ((attribute,) if isinstance(attribute, str) else attribute or ()))
        matches = None if kind is None else _matcher(kind)

        def decorate(function: Any) -> Any:
            function.__svgwriter_interpolates__ = (matches, names)
            return Registry.register(self, function, name=name, replace=replace)

        return decorate if item is None else decorate(item)

    __call__ = register

    def _prepare(self, name: str, item: InterpolatorFunction) -> InterpolatorFunction:
        if not callable(item):
            raise TypeError(f"interpolator {name!r} must be a function (a, b, t) -> value")
        return item

    def _add(self, name: str, item: InterpolatorFunction, *, replace: bool = False) -> InterpolatorFunction:
        self._rules = None
        return super()._add(name, item, replace=replace)

    def unregister(self, name: str) -> InterpolatorFunction:
        self._rules = None
        return super().unregister(name)

    def restore(self, state: dict[str, InterpolatorFunction]) -> None:
        self._rules = None
        super().restore(state)

    def seal(self) -> None:
        self._rules = None
        super().seal()

    def match(self, a: object, b: object, attribute: str | None = None) -> InterpolatorFunction | None:
        """The interpolator that blends *a* with *b* (values of *attribute*, when given), or None."""
        for matches, names, function in self._rules or self._order():
            if (not names or attribute in names) and (matches is None or matches(a) and matches(b)):
                return function
        return None

    def attributes(self) -> frozenset[str]:
        """Every attribute name an interpolator is registered for."""
        if self._rules is None:
            self._order()
        return self._attributes

    def _order(self) -> list[Rule]:
        """Yours newest first, then the built-in ones in order (a replacement where one was registered)."""
        names = self._names(plugins=True)
        ordered = [*reversed([name for name in names if name not in self.builtins]),
                   *(name for name in names if name in self.builtins)]
        rules = []
        for name in ordered:
            function = self.user.get(name, self.builtins.get(name))
            matches, attributes = getattr(function, "__svgwriter_interpolates__", (None, frozenset()))
            rules.append((matches, attributes, function))
        self._attributes = frozenset().union(*(names for _, names, _ in rules))
        self._rules = rules
        return rules
