"""Effect presets: functions styling an element or a range of a text, with filters as effects."""

from __future__ import annotations

import functools
import importlib
import inspect
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, overload

from .._constants import (
    FILTER_LIBRARY,
)
from .._registry import Registry
from .._typing import P

if TYPE_CHECKING:
    from ...model.elements import Filter
    from ...model.elements.core import Element
    from ...model.elements.text import Character, CharacterRange
    from ...types import EffectFunction, StylerFunction




class EffectPresets(Registry[Callable[..., "Element"]]):
    """Effects: a function styling an element becomes an effect for any element and for ranges of a text.

    Decorate ``function(element, *, option=default, ...)``, which sets the paint, filter and animations of the
    element in place; a text stays text. The registered effect also takes a range of a text (``text[4:9]``): its
    characters move to a copy placed just above, where only they show, and the function styles that copy, so
    filters reach exactly those characters. Effects answer as ``svg.effects.<name>(target)``,
    ``element.effect(name)`` and ``text[a:b].effect(name)``. Use bare, or with ``name=`` and ``replace=``; an
    effect that only suits some elements raises TypeError for the others.

    Every filter preset (built in, from a plugin or registered later) is also an effect of the same name that
    sets it as the element's filter: ``el.effect.glow(4)`` is ``el.filter = svg.filters.glow(4)``. Filters are
    looked up when asked for, not copied, and an effect registered under a filter's name wins.

    A preset that reads :meth:`Theme.current <svgwriter.Theme.current>` while it builds (a color left to the
    theme) is rebuilt from the document's theme whenever a document with another palette writes it; values
    changed on the element afterwards are kept.

    Examples
    --------
    >>> import svgwriter as svg
    >>> @svg.registry.effect
    ... def ink(element: svg.Element, *, color: str = "navy") -> None:
    ...     element.fill = color
    >>> doc = svg.Document(200, 40)
    >>> str(doc.text("Hello world", x=0, y=30).effect("ink"))
    '<text x="0" y="30" fill="navy">Hello world</text>'
    >>> str(doc.circle(5, 5, 4).effect("ink", color="red"))
    '<circle cx="5" cy="5" r="4" fill="red"/>'
    >>> layer = ink(doc.text("Hello world", x=0, y=30)[6:11], color="red")
    >>> layer.get("fill"), layer.children[0].get("visibility")
    ('red', 'hidden')
    >>> _ = svg.registry.effect.unregister("ink")
    >>> svg.circle(5, 5, 4).effect.blur(2).get("filter").element.children[0].tag
    'feGaussianBlur'
    """

    def __init__(self, kind: str, filters: Registry[Callable[..., Filter]]) -> None:
        super().__init__(kind)
        self._filters = filters
        self._from_filters: dict[str, tuple[Callable[..., Element], Callable[..., Element]]] = {}

    def find(self, name: str, *, plugins: bool = True) -> Callable[..., Element] | None:
        """The effect registered as *name*, else the filter preset *name* applied as an effect, or None."""
        found = super().find(name, plugins=plugins)
        if found is not None or name.startswith("_"):
            return found
        importlib.import_module(FILTER_LIBRARY)
        preset = self._filters.find(name, plugins=plugins)
        return None if preset is None else self._filter_effect(name, preset)

    def filter_of(self, name: str) -> Callable[..., Element] | None:
        """The filter preset *name* when the effect of that name is the filter applied as an effect, else None."""
        if super().find(name) is not None or name.startswith("_"):
            return None
        importlib.import_module(FILTER_LIBRARY)
        return self._filters.find(name)

    def _names(self, *, plugins: bool) -> list[str]:
        """The effects' names, then the names of the filter presets that are not also effects."""
        own = super()._names(plugins=plugins)
        importlib.import_module(FILTER_LIBRARY)
        return [*own, *(name for name in self._filters._names(plugins=plugins) if name not in own)]

    def _filter_effect(self, name: str, preset: Callable[..., Element]) -> Callable[..., Element]:
        """The effect setting the filter *preset* (cached until the filter is replaced)."""
        cached = self._from_filters.get(name)
        if cached is not None and cached[0] is preset:
            return cached[1]

        def styler(element: Element, /, *args: Any, **kwargs: Any) -> None:
            element.filter = preset(*args, **kwargs)

        functools.update_wrapper(styler, preset)
        del styler.__wrapped__
        signature = inspect.signature(preset)
        target = inspect.Parameter("element", inspect.Parameter.POSITIONAL_ONLY, annotation="Element")
        styler.__signature__ = signature.replace(  # type: ignore[attr-defined]
            parameters=[target, *signature.parameters.values()], return_annotation="Element")
        effect = self._prepare(name, styler)
        self._from_filters[name] = (preset, effect)
        return effect

    @overload
    def register(self, item: StylerFunction[P], /, *, name: str | None = None, replace: bool = False) -> EffectFunction[P]: ...

    @overload
    def register(self, /, *, name: str | None = None,
                 replace: bool = False) -> Callable[[StylerFunction[P]], EffectFunction[P]]: ...

    def register(self, item: StylerFunction[P] | None = None, /, *, name: str | None = None,
                 replace: bool = False) -> Any:
        return super().register(item, name=name, replace=replace)  # type: ignore[arg-type]

    __call__ = register

    def _prepare(self, name: str, item: Callable[..., Any]) -> Callable[..., Element]:
        @functools.wraps(item)
        def effect(target: Element | CharacterRange | Character, /, *args: Any, **kwargs: Any) -> Element:
            from ...model.elements.core import Element

            if isinstance(target, Element):
                element = target
            elif hasattr(target, "isolate"):
                element = target.isolate()
            else:
                raise TypeError(f"effects apply to an element or a range of a text (text[a:b]), "
                                f"not {type(target).__name__}")
            def apply(element: Element) -> None:
                item(element, *args, **kwargs)
                if element.classes:
                    element.inline_style()

            from ...model.theme.theme import remember_effect, theme_probe

            before = dict(element.attributes)
            with theme_probe() as themed:
                apply(element)
            if themed[0]:
                remember_effect(element, apply, before)
            return element

        return effect
