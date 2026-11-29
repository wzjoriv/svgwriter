"""
Preset registries, one per kind: animations and behaviors (``element.animate``), shapes, sizes, patterns,
filters, gradients, markers,
effects, interactions, path effects, interpolators and fonts.
"""

from __future__ import annotations

import functools
import importlib
import inspect
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Concatenate, Final, TypeAlias, TypeVar, overload

from ._constants import FILTER_LIBRARY, INTERPOLATOR_LIBRARY, MOTION_HELPERS
from ._registry import Registry
from ._roles import with_role
from ._typing import P

if TYPE_CHECKING:
    from .._document.sizes import PageSize
    from ..model.elements import Motion
    from ..model.elements.core import Element
    from ..model.elements.text import Character, CharacterRange
    from ..model.pathdata.data import PathData
    from ..ops.typeface import Typeface
    from ..types import LengthLike

__all__ = [
    "ANIMATIONS",
    "BEHAVIORS",
    "EFFECTS",
    "FILTERS",
    "FONTS",
    "GRADIENTS",
    "INTERACTIONS",
    "INTERPOLATORS",
    "InterpolatorPresets",
    "KINDS",
    "PATH_EFFECTS",
    "PathEffectPresets",
    "InteractionPresets",
    "MARKERS",
    "PATTERNS",
    "SHAPES",
    "SIZES",
    "AnimationPresets",
    "BehaviorPresets",
    "DefinitionPresets",
    "EffectPresets",
    "FontPresets",
    "ShapePresets",
    "SizePresets",
    "catalogue",
]

F = TypeVar("F", bound=Callable[..., Any])
E = TypeVar("E", bound="Element")
Target: TypeAlias = "Element | CharacterRange | Character"
Styler: TypeAlias = Callable[Concatenate["Element", P], object]
Effect: TypeAlias = Callable[Concatenate[Target, P], "Element"]

_POSITIONAL = (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)


def _check_motion(kind: str, other: Registry[Any], name: str, function: Callable[..., object],
                  leading: int, shape: str) -> None:
    """Raise unless *name* is usable on ``element.animate`` and *function* takes *leading* positionals, then options."""
    if not name.isidentifier() or name.startswith("_") or name in MOTION_HELPERS:
        raise ValueError(f"{kind} names are Python identifiers, without a leading underscore and other than "
                         f"{', '.join(sorted(MOTION_HELPERS))}; not {name!r}")
    if other.find(name, plugins=False) is not None:
        clash = ("is a behavior; animations and behaviors" if other.kind == "behavior"
                 else "is an animation preset; behaviors and animations")
        raise ValueError(f"{name!r} {clash} share element.animate, so pick another name")
    parameters = list(inspect.signature(function).parameters.values())
    if len(parameters) < leading or any(parameter.kind not in _POSITIONAL for parameter in parameters[:leading]):
        lead = "the Motion as its first positional parameter" if leading == 1 else \
            "the element and the time in seconds as its first two positional parameters"
        raise TypeError(f"{kind} {name!r} takes {lead}: {shape.format(name=name)}")
    for parameter in parameters[leading:]:
        keyword = parameter.kind is inspect.Parameter.KEYWORD_ONLY and parameter.default is not inspect.Parameter.empty
        if not keyword and parameter.kind is not inspect.Parameter.VAR_KEYWORD:
            raise TypeError(f"{kind} {name!r}: option {parameter.name!r} must be keyword-only with a default: "
                            f"{shape.format(name=name)}")


class AnimationPresets(Registry[Callable[..., "Motion | None"]]):
    """Animation presets: a typed function becomes ``element.animate.<name>(...)``.

    Decorate ``function(motion, *, option=default, ...) -> Motion``: the first positional parameter is the
    element's :class:`~svgwriter.Motion`, every option is keyword-only with a default, and it returns the motion
    for chaining (None is accepted). The function stays an ordinary typed function, so
    :meth:`Motion.apply <svgwriter.Motion.apply>` calls it with full completion; the name works wherever
    presets are looked up (``element.animate.bob(...)``, :meth:`Motion.stagger <svgwriter.Motion.stagger>`).
    Use bare, or with ``name=`` and ``replace=``; a replaced built-in stays reachable as a class attribute
    (``svg.Motion.spin(motion, ...)``), so a replacement can wrap it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> @svg.registry.animation
    ... def bob(motion: svg.Motion, *, height: float = 8, dur: float = 1, begin: float = 0) -> svg.Motion:
    ...     return motion.move_by(0, -height, dur / 2, begin=begin).move_by(0, height, dur / 2, begin=begin + dur / 2)
    >>> dot = svg.circle(10, 10, 4)
    >>> _ = dot.animate.apply(bob, height=4).fade_out(begin=1)
    >>> _ = dot.animate.bob(begin=2)
    >>> [child.tag for child in dot.children]
    ['animateTransform', 'animateTransform', 'animate', 'animateTransform', 'animateTransform']
    >>> svg.registry.animation(bob)  # doctest: +ELLIPSIS
    Traceback (most recent call last):
    ...
    ValueError: animation 'bob' is already registered by ...bob; pass replace=True to replace it
    >>> _ = svg.registry.animation.unregister("bob")
    """

    @overload
    def register(self, item: F, /, *, name: str | None = None, replace: bool = False) -> F: ...

    @overload
    def register(self, *, name: str | None = None, replace: bool = False) -> Callable[[F], F]: ...

    def register(self, item: F | None = None, /, *, name: str | None = None,
                 replace: bool = False) -> F | Callable[[F], F]:
        return super().register(item, name=name, replace=replace)  # type: ignore[arg-type,return-value]

    __call__ = register

    def prepare(self, name: str, item: Callable[..., Motion | None]) -> Callable[..., Motion | None]:
        _check_motion(self.kind, BEHAVIORS, name, item, 1,
                      "def {name}(motion: svg.Motion, *, option: float = 1.0) -> svg.Motion")
        return item


class BehaviorPresets(Registry[Callable[..., None]]):
    """Behaviors: Python motion that a :class:`~svgwriter.Scene` runs before every frame.

    Decorate ``function(element, seconds, *, option=default, ...) -> None``. Attach it with
    :meth:`Scene.attach <svgwriter.Scene.attach>` or ``element.animate.<name>(...)`` once the element is in a
    scene's document. Saving the scene as SVG or PowerPoint bakes the motion into keyframes. Use bare, or with
    ``name=`` and ``replace=``.

    Examples
    --------
    >>> import math
    >>> import svgwriter as svg
    >>> @svg.registry.behavior
    ... def sway(element: svg.Element, seconds: float, *, angle: float = 10, period: float = 2) -> None:
    ...     element.matrix = element.home.matrix
    ...     element.rotate(angle * math.sin(2 * math.pi * seconds / period))
    >>> class Flag(svg.Scene):
    ...     width, height, duration = 40, 40, 2.0
    ...     def build(self, doc):
    ...         doc.rect(15, 5, 10, 30).animate.sway(angle=20)
    >>> Flag().render(0.5)[:4]
    b'\\x89PNG'
    >>> _ = svg.registry.behavior.unregister("sway")
    """

    @overload
    def register(self, item: F, /, *, name: str | None = None, replace: bool = False) -> F: ...

    @overload
    def register(self, *, name: str | None = None, replace: bool = False) -> Callable[[F], F]: ...

    def register(self, item: F | None = None, /, *, name: str | None = None,
                 replace: bool = False) -> F | Callable[[F], F]:
        return super().register(item, name=name, replace=replace)  # type: ignore[arg-type,return-value]

    __call__ = register

    def prepare(self, name: str, item: Callable[..., None]) -> Callable[..., None]:
        _check_motion(self.kind, ANIMATIONS, name, item, 2,
                      "def {name}(element: svg.Element, seconds: float, *, option: float = 1.0) -> None")
        return item


class ShapePresets(Registry[Callable[..., "Element"]]):
    """Shape presets: a function returning an element, listed by ``svgwriter shapes``.

    The registered wrapper checks the return type, so plugins fail loudly, and marks the element with a theme
    role (``role=``, default ``"shape"``; None leaves it unthemed); presentation keywords the caller passes
    move into the inline style so they keep priority over the role. Use bare, or with ``name=``, ``role=``
    and ``replace=``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> @svg.registry.shape
    ... def disc(cx, cy, r, **kwargs):
    ...     return svg.Circle(cx, cy, r, **kwargs)
    >>> str(disc(0, 0, 2, stroke="red"))
    '<circle cx="0" cy="0" r="2" style="stroke:red" class="role-shape"/>'
    >>> svg.registry.shape(name="star")(disc)  # doctest: +ELLIPSIS
    Traceback (most recent call last):
    ...
    ValueError: shape 'star' is already registered by svgwriter.library.paths._shapes.star (built in); pass replace=True ...
    >>> _ = svg.registry.shape.unregister("disc")
    """

    @overload
    def register(self, item: Callable[P, E], /, *, name: str | None = None, role: str | None = "shape",
                 replace: bool = False) -> Callable[P, E]: ...

    @overload
    def register(self, *, name: str | None = None, role: str | None = "shape",
                 replace: bool = False) -> Callable[[Callable[P, E]], Callable[P, E]]: ...

    def register(self, item: Callable[P, E] | None = None, /, *, name: str | None = None,
                 role: str | None = "shape", replace: bool = False) -> Any:
        def decorate(function: Callable[P, E]) -> Callable[P, E]:
            from ..model.elements.core import Element

            label = name or self.name_of(function)

            @functools.wraps(function)
            def wrapper(*args: P.args, **kwargs: P.kwargs) -> E:
                result = function(*args, **kwargs)
                if not isinstance(result, Element):
                    raise TypeError(f"shape {label!r} returned {type(result).__name__}")
                return with_role(result, role, kwargs)

            return self.add(label, wrapper, replace=replace)  # type: ignore[return-value]

        return decorate if item is None else decorate(item)

    __call__ = register


class DefinitionPresets(Registry[Callable[..., "Element"]]):
    """Pattern, filter, gradient or marker presets: functions building a reusable definition.

    Each registered function joins its catalogue (``svg.patterns``, ``svg.filters``, ``svg.gradients``,
    ``svg.markers``) behind a wrapper that checks it returns the right element: a
    :class:`~svgwriter.Pattern`; a :class:`~svgwriter.Filter`; a :class:`~svgwriter.LinearGradient`,
    :class:`~svgwriter.RadialGradient` or a pattern of blends; a :class:`~svgwriter.Marker`. Use bare, or with
    ``name=`` and ``replace=``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> @svg.registry.pattern
    ... def bricks(size: float = 8, color: str = "firebrick") -> svg.Pattern:
    ...     return svg.Pattern(svg.rect(0, 0, size, size / 2, fill=color), width=size, height=size,
    ...                        pattern_units="userSpaceOnUse")
    >>> svg.patterns.bricks(4).tag
    'pattern'
    >>> @svg.registry.filter(name="soften")
    ... def blur(amount: float = 1.5) -> svg.Filter:
    ...     return svg.Filter(svg.FeGaussianBlur(amount))
    >>> svg.filters.soften().children[0].tag
    'feGaussianBlur'
    >>> _ = svg.registry.pattern.unregister("bricks"), svg.registry.filter.unregister("soften")
    """

    def __init__(self, kind: str, types: Callable[[], tuple[type, ...]]) -> None:
        super().__init__(kind)
        self._types = types

    @overload
    def register(self, item: Callable[P, E], /, *, name: str | None = None,
                 replace: bool = False) -> Callable[P, E]: ...

    @overload
    def register(self, *, name: str | None = None,
                 replace: bool = False) -> Callable[[Callable[P, E]], Callable[P, E]]: ...

    def register(self, item: Callable[P, E] | None = None, /, *, name: str | None = None,
                 replace: bool = False) -> Any:
        return super().register(item, name=name, replace=replace)  # type: ignore[arg-type]

    __call__ = register

    def prepare(self, name: str, item: Callable[..., Element]) -> Callable[..., Element]:
        kind, types = self.kind, self._types

        @functools.wraps(item)
        def wrapper(*args: Any, **kwargs: Any) -> Element:
            result = item(*args, **kwargs)
            expected = types()
            if not isinstance(result, expected):
                names = " or ".join(cls.__name__ for cls in expected)
                raise TypeError(f"{kind} {name!r} returned {type(result).__name__}, not {names}")
            return result

        return wrapper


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

    def __init__(self, kind: str, filters: Registry[Callable[..., Element]]) -> None:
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
        effect = self.prepare(name, styler)
        self._from_filters[name] = (preset, effect)
        return effect

    @overload
    def register(self, item: Styler[P], /, *, name: str | None = None, replace: bool = False) -> Effect[P]: ...

    @overload
    def register(self, *, name: str | None = None,
                 replace: bool = False) -> Callable[[Styler[P]], Effect[P]]: ...

    def register(self, item: Styler[P] | None = None, /, *, name: str | None = None,
                 replace: bool = False) -> Any:
        return super().register(item, name=name, replace=replace)  # type: ignore[arg-type]

    __call__ = register

    def prepare(self, name: str, item: Callable[..., Any]) -> Callable[..., Element]:
        @functools.wraps(item)
        def effect(target: Target, /, *args: Any, **kwargs: Any) -> Element:
            from ..model.elements.core import Element

            if isinstance(target, Element):
                element = target
            elif hasattr(target, "isolate"):
                element = target.isolate()
            else:
                raise TypeError(f"effects apply to an element or a range of a text (text[a:b]), "
                                f"not {type(target).__name__}")
            item(element, *args, **kwargs)
            if element.classes:
                element.inline_style()
            return element

        return effect


class SizePresets(Registry["PageSize"]):
    """Named canvas sizes for ``Document(size=name)``, ``Scene.size`` and project files.

    Register with a call, ``svg.registry.size(name, width, height, replace=False)``. Sizes with a physical unit
    (``"210mm"``, ``svg.inch(11)``) make documents whose ``viewBox`` counts in that unit; plain numbers are
    pixels. Every name also works with ``-landscape`` and ``-portrait`` appended, and appears as an attribute
    of :data:`svgwriter.size` with the name turned into an identifier.

    Examples
    --------
    >>> import svgwriter as svg
    >>> _ = svg.registry.size("poster-50x70", "50cm", "70cm")
    >>> svg.size.poster_50x70.landscape.width
    70.0
    >>> svg.Document(size="poster-50x70-landscape").root.get("viewBox").width
    70.0
    >>> _ = svg.registry.size.unregister("poster-50x70")
    """

    def __call__(self, name: str, width: LengthLike, height: LengthLike, *, replace: bool = False) -> PageSize:
        """Register the size *width* by *height* as *name*; a taken name raises ValueError naming its owner."""
        from .._document.sizes import PageSize

        return self.register(PageSize.of(width, height), name=name, replace=replace)

    def name_of(self, item: object) -> str:
        raise TypeError("sizes register with a name: svg.registry.size(name, width, height)")


def _types(*names: str) -> Callable[[], tuple[type, ...]]:
    def types() -> tuple[type, ...]:
        from ..model import elements

        return tuple(getattr(elements, name) for name in names)

    return types


def catalogue(registry: Registry[Any], module: str) -> tuple[Callable[[str], Any], Callable[[], list[str]]]:
    """``__getattr__`` and ``__dir__`` for a catalogue module answering with *registry*'s presets by name.

    Looking presets up at access time keeps replacements (``replace=True``) and user presets visible.
    """

    def lookup(name: str) -> Any:
        found = None if name.startswith("__") else registry.find(name)
        if found is None:
            if name.startswith("__"):
                raise AttributeError(f"module {module!r} has no attribute {name!r}")
            raise registry.missing(name)
        return found

    def names() -> list[str]:
        return sorted(registry.list())

    return lookup, names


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
    def register(self, *, name: str | None = None, replace: bool = False) -> Callable[[F], F]: ...

    def register(self, item: F | None = None, /, *, name: str | None = None,
                 replace: bool = False) -> F | Callable[[F], F]:
        return super().register(item, name=name, replace=replace)  # type: ignore[arg-type,return-value]

    __call__ = register

    def prepare(self, name: str, item: Callable[..., None]) -> Callable[..., None]:
        if not callable(item):
            raise TypeError(f"interaction {name!r} must be a function taking the element first")
        return item


class PathEffectPresets(Registry[Callable[..., "PathData"]]):
    """Path effects: a function turning path data into new path data, applied as ``el.path_effect(name, ...)``.

    Decorate ``function(data, *, option=default, ...) -> PathData``. With ``fills=True`` the result is an outline to
    fill (like a tapered stroke): the element's stroke paint becomes the fill. Use bare, or with ``name=``,
    ``replace=`` and ``fills=``.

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
    def register(self, item: F, /, *, name: str | None = None, replace: bool = False, fills: bool = False) -> F: ...

    @overload
    def register(self, *, name: str | None = None, replace: bool = False,
                 fills: bool = False) -> Callable[[F], F]: ...

    def register(self, item: Any = None, /, *, name: str | None = None, replace: bool = False,
                 fills: bool = False) -> Any:
        def decorate(function: Any) -> Any:
            function.__svgwriter_fills__ = fills
            return Registry.register(self, function, name=name, replace=replace)

        return decorate if item is None else decorate(item)

    __call__ = register

    def prepare(self, name: str, item: Callable[..., Any]) -> Callable[..., Any]:
        if not callable(item):
            raise TypeError(f"path effect {name!r} must be a function taking path data first")
        return item


Interpolator: TypeAlias = Callable[[Any, Any, float], Any]
Rule: TypeAlias = "tuple[Callable[[object], bool] | None, frozenset[str], Interpolator]"


def _matcher(kind: type | tuple[type, ...] | Callable[[object], bool]) -> Callable[[object], bool]:
    if isinstance(kind, (type, tuple)):
        return lambda value: isinstance(value, kind)
    return kind


class InterpolatorPresets(Registry[Interpolator]):
    """Interpolators: how :func:`svgwriter.interpolate`, tweens, morphs and batch blends mix two values.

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
    >>> svg.interpolate(svg.line(0, 0, 9, 0, stroke_width=1), svg.line(0, 0, 9, 0, stroke_width=4), 0.4).get("stroke-width")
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
        from ..model.attributes.names import svg_name

        names = frozenset(svg_name(label) for label in ((attribute,) if isinstance(attribute, str) else attribute or ()))
        matches = None if kind is None else _matcher(kind)

        def decorate(function: Any) -> Any:
            function.__svgwriter_interpolates__ = (matches, names)
            return Registry.register(self, function, name=name, replace=replace)

        return decorate if item is None else decorate(item)

    __call__ = register

    def prepare(self, name: str, item: Interpolator) -> Interpolator:
        if not callable(item):
            raise TypeError(f"interpolator {name!r} must be a function (a, b, t) -> value")
        return item

    def add(self, name: str, item: Interpolator, *, replace: bool = False) -> Interpolator:
        self._rules = None
        return super().add(name, item, replace=replace)

    def unregister(self, name: str) -> Interpolator:
        self._rules = None
        return super().unregister(name)

    def restore(self, state: dict[str, Interpolator]) -> None:
        self._rules = None
        super().restore(state)

    def seal(self) -> None:
        self._rules = None
        super().seal()

    def match(self, a: object, b: object, attribute: str | None = None) -> Interpolator | None:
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


class FontPresets(Registry["Typeface"]):
    """Font families by name, found by every text measurement, outline, render and export.

    Register with a call, ``svg.registry.font(*sources, name=None, replace=False)``: font files (``.ttf``,
    ``.otf``, ``.ttc``, ``.otc``), folders of them, their contents, mappings of ``(weight, style)`` to a
    file, or :class:`~svgwriter.Typeface` instances. Faces group into families by the name stored in each
    file unless *name* is given; the call returns the family names. A registered family wins over an
    installed one of the same name, and text picks among its faces with CSS font matching. Packages add
    fonts through the ``svgwriter.font`` entry-point group, whose object is a source, a list of sources or
    a function returning them, registered under the entry point's name. Register all of a family's files in
    one call, ``svg.registry.font("Brand-Regular.ttf", "Brand-Bold.ttf")``: a later call that names a family
    already registered raises unless ``replace=True``. Every
    :class:`~svgwriter.Typeface` made from files registers itself here.

    Examples
    --------
    >>> import svgwriter as svg
    >>> # families = svg.registry.font("assets/fonts")   # every family in the folder
    >>> # svg.text("Hi", x=0, y=20, font_family=families[0])
    >>> "sans-serif" in svg.registry.font
    False
    """

    def __init__(self, kind: str, builtins: Callable[[], object] | None = None) -> None:
        super().__init__(kind, builtins)
        self._index: dict[str, list[tuple[Any, Any]]] | None = None
        self._listeners: list[Callable[[], object]] = []

    def __call__(self, *sources: Any, name: str | None = None, replace: bool = False) -> list[str]:
        """Register the families in *sources* and return their names.

        Parameters
        ----------
        *sources : path, bytes, mapping, Typeface or iterable of these
            Font files, folders of font files, their contents, mappings of ``(weight, style)`` to a file
            (descriptors that override the file's own), or typefaces.
        name : str, optional
            One family name for every face. Defaults to None, which uses the family stored in each file
            (typographic family first).
        replace : bool, optional
            Replace a family registered under the same name. Defaults to False.

        Returns
        -------
        list of str
            The family names, for ``font_family``.

        Raises
        ------
        ValueError
            If a family name is taken and *replace* is False (register a family's files together in one
            call), or a source is not a font.
        """
        from ..ops.typeface import font_families

        families = font_families(sources, name)
        if not replace:
            for typeface in families:
                if self.find(typeface.name, plugins=False) is not None:
                    raise ValueError(
                        f"font family {typeface.name!r} is already registered; register all of a family's files in "
                        f"one call, e.g. svg.registry.font('Brand-Regular.ttf', 'Brand-Bold.ttf'), or pass replace=True")
        for typeface in families:
            self.add(typeface.name, typeface, replace=True)
        return [typeface.name for typeface in families]

    def register(self, item: Any = None, /, *, name: str | None = None, replace: bool = False) -> Any:
        if item is None:
            raise TypeError("fonts register with a call: svg.registry.font(*sources, name=None)")
        return self(item() if callable(item) and not hasattr(item, "faces") else item, name=name, replace=replace)

    def on_change(self, clear: Callable[[], object]) -> None:
        """Call *clear* whenever a family is registered or removed (cache invalidation)."""
        self._listeners.append(clear)

    def faces(self, family: str) -> list[tuple[Any, Any]]:
        """The ``(skia typeface, CSS descriptors)`` of every face registered for *family*, any case."""
        if self._index is None:
            from ._typography._font_match import FaceStyle

            names = self._names(plugins=True)
            index: dict[str, list[tuple[Any, Any]]] = {}
            for label in names:
                index[label.lower()] = [(face.typeface, FaceStyle(face.weight, face.style, face.stretch, face.axes)) for face in self.get(label).faces]
            self._index = index
        return self._index.get(family.lower(), [])

    def add(self, name: str, item: Typeface, *, replace: bool = False) -> Typeface:
        added = super().add(name, item, replace=replace)
        self._changed()
        return added

    def unregister(self, name: str) -> Typeface:
        removed = super().unregister(name)
        self._changed()
        return removed

    def restore(self, state: dict[str, Typeface]) -> None:
        super().restore(state)
        self._changed()

    def _changed(self) -> None:
        self._index = None
        for clear in self._listeners:
            clear()


ANIMATIONS: Final = AnimationPresets("animation")
BEHAVIORS: Final = BehaviorPresets("behavior")
SHAPES: Final = ShapePresets("shape")
SIZES: Final = SizePresets("size")
PATTERNS: Final = DefinitionPresets("pattern", _types("Pattern"))
FILTERS: Final = DefinitionPresets("filter", _types("Filter"))
GRADIENTS: Final = DefinitionPresets("gradient", _types("LinearGradient", "RadialGradient", "Pattern"))
MARKERS: Final = DefinitionPresets("marker", _types("Marker"))
EFFECTS: Final = EffectPresets("effect", FILTERS)
INTERACTIONS: Final = InteractionPresets("interaction")
PATH_EFFECTS: Final = PathEffectPresets("path_effect")
INTERPOLATORS: Final = InterpolatorPresets("interpolator", lambda: importlib.import_module(INTERPOLATOR_LIBRARY))
FONTS: Final = FontPresets("font")
KINDS: Final[dict[str, Registry[Any]]] = {
    "animation": ANIMATIONS, "behavior": BEHAVIORS, "shape": SHAPES, "size": SIZES, "pattern": PATTERNS,
    "filter": FILTERS, "gradient": GRADIENTS, "marker": MARKERS, "effect": EFFECTS,
    "interaction": INTERACTIONS, "path_effect": PATH_EFFECTS, "interpolator": INTERPOLATORS,
    "font": FONTS}
