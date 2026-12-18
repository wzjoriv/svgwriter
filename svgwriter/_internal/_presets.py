"""
Preset registries, one per kind: animations, keyframe and per-frame (``element.animate``), shapes, sizes, patterns,
filters, gradients, markers, effects, interactions, path effects, interpolators, fonts, events
(``element.animate.on``) and converters (Python objects in and out of documents).
"""

from __future__ import annotations

import builtins
import functools
import importlib
import inspect
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, TypeAlias, TypeVar, overload

from ._broadcast import broadcast_shape
from ._constants import (
    BUILTIN_EVENT_BACKS,
    BUILTIN_EVENTS,
    CONVERTER_LIBRARY,
    FILTER_LIBRARY,
    INTERPOLATOR_LIBRARY,
    MATERIAL_LIBRARY,
    MOTION_HELPERS,
    PATH_EFFECT_LIBRARY,
    SHAPE_3D_LIBRARY,
)
from ._points import centered as centered_shape
from ._points import ended
from ._registry import Registry
from ._roles import with_role
from ._typing import P

if TYPE_CHECKING:
    from .._document.sizes import PageSize
    from ..document import Document
    from ..model.elements import Filter, LinearGradient, Marker, Motion, Pattern, RadialGradient
    from ..model.elements.core import Element
    from ..model.elements.text import Character, CharacterRange
    from ..model.pathdata.data import PathData
    from ..ops.typeface import Typeface
    from ..types import EffectFunction, InterpolatorFunction, LengthLike, StylerFunction

__all__ = [
    "BROWSING",
    "ANIMATIONS",
    "CONVERTERS",
    "EVENTS",
    "Converter",
    "ConverterPresets",
    "Event",
    "EventPresets",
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
    "MATERIALS",
    "PATTERNS",
    "SHAPES",
    "SHAPES_3D",
    "SIZES",
    "AnimationPresets",
    "DefinitionPresets",
    "EffectPresets",
    "FontPresets",
    "ShapePresets",
    "SizePresets",
    "browsing",
    "is_per_frame",
    "catalogue",
    "catalogue_sheet",
]

F = TypeVar("F", bound=Callable[..., Any])
E = TypeVar("E", bound="Element")
D = TypeVar("D", bound="Element")
K = TypeVar("K", bound="type[Converter] | Converter")

_POSITIONAL = (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)


def is_per_frame(function: object) -> bool:
    """Whether *function* is a per-frame animation: its ``per_frame`` attribute is True.

    ``@svg.registry.animation(per_frame=True)`` sets the attribute; a function shipped through the
    ``svgwriter.animation`` entry-point group sets it itself (``function.per_frame = True``).

    Examples
    --------
    >>> from svgwriter._internal._presets import is_per_frame
    >>> def drift(element, seconds): ...
    >>> drift.per_frame = True
    >>> is_per_frame(drift), is_per_frame(print)
    (True, False)
    """
    return getattr(function, "per_frame", False) is True


def _check_motion(name: str, function: Callable[..., object]) -> None:
    """Raise unless *name* is usable on ``element.animate`` and *function* has the shape its kind needs."""
    if not name.isidentifier() or name.startswith("_") or name in MOTION_HELPERS:
        raise ValueError(f"animation names are Python identifiers, without a leading underscore and other than "
                         f"{', '.join(sorted(MOTION_HELPERS))}; not {name!r}")
    if is_per_frame(function):
        leading, lead = 2, "the element and the time in seconds as its first two positional parameters"
        shape = f"def {name}(element: svg.Element, seconds: float, *, option: float = 1.0) -> None"
    else:
        leading, lead = 1, "the Motion as its first positional parameter"
        shape = f"def {name}(motion: svg.Motion, *, option: float = 1.0) -> svg.Motion"
    parameters = list(inspect.signature(function).parameters.values())
    if len(parameters) < leading or any(parameter.kind not in _POSITIONAL for parameter in parameters[:leading]):
        raise TypeError(f"animation {name!r} takes {lead}: {shape}")
    for parameter in parameters[leading:]:
        keyword = parameter.kind is inspect.Parameter.KEYWORD_ONLY and parameter.default is not inspect.Parameter.empty
        if not keyword and parameter.kind is not inspect.Parameter.VAR_KEYWORD:
            raise TypeError(f"animation {name!r}: option {parameter.name!r} must be keyword-only with a default: "
                            f"{shape}")


class AnimationPresets(Registry[Callable[..., "Motion | None"]]):
    """Animations: a typed function becomes ``element.animate.<name>(...)``.

    Two kinds share the registry, the names and ``element.animate``:

    - A keyframe animation, ``function(motion, *, option=default, ...) -> Motion``: the first positional
      parameter is the element's :class:`~svgwriter.Motion`, every option is keyword-only with a default, and
      it returns the motion for chaining (None is accepted). It writes SMIL, so it plays in browsers. The
      function stays an ordinary typed function, so :meth:`Motion.apply <svgwriter.Motion.apply>` calls it
      with full completion, and :meth:`Motion.stagger <svgwriter.Motion.stagger>` takes its name.
    - A per-frame animation (``per_frame=True``), ``function(element, seconds, *, option=default, ...)``:
      Python that a :class:`~svgwriter.Scene` runs before every frame. ``element.animate.<name>(...)``
      attaches it to the scene owning the element (:meth:`Scene.attach <svgwriter.Scene.attach>` does it
      typed); saving the scene as SVG or PowerPoint bakes the motion into keyframes.

    Use bare, or with ``name=``, ``replace=`` and ``per_frame=``; a replaced built-in stays reachable as a
    class attribute (``svg.Motion.spin(motion, ...)``), so a replacement can wrap it. A package declares a
    per-frame entry of the ``svgwriter.animation`` group through the function's ``per_frame`` attribute,
    which the decorator sets.

    Examples
    --------
    >>> import math
    >>> import svgwriter as svg
    >>> @svg.registry.animation
    ... def rise(motion: svg.Motion, *, height: float = 8, duration: float = 1, begin: float = 0) -> svg.Motion:
    ...     return motion.move_by(0, -height, duration / 2, begin=begin).move_by(0, height, duration / 2, begin=begin + duration / 2)
    >>> dot = svg.circle(10, 10, 4)
    >>> _ = dot.animate.apply(rise, height=4).fade_out(begin=1)
    >>> _ = dot.animate.rise(begin=2)
    >>> [child.tag for child in dot.children]
    ['animateTransform', 'animateTransform', 'animate', 'animateTransform', 'animateTransform']
    >>> svg.registry.animation(rise)  # doctest: +ELLIPSIS
    Traceback (most recent call last):
    ...
    ValueError: animation 'rise' is already registered by ...rise; pass replace=True to replace it
    >>> _ = svg.registry.animation.unregister("rise")

    A per-frame animation:

    >>> @svg.registry.animation(per_frame=True)
    ... def sway(element: svg.Element, seconds: float, *, angle: float = 10, period: float = 2) -> None:
    ...     element.matrix = element.home.matrix
    ...     element.rotate(angle * math.sin(2 * math.pi * seconds / period))
    >>> class Flag(svg.Scene):
    ...     width, height, duration = 40, 40, 2.0
    ...     def build(self, doc):
    ...         doc.rect(15, 5, 10, 30).animate.sway(angle=20)
    >>> Flag().render_png(0.5)[:4]
    b'\\x89PNG'
    >>> _ = svg.registry.animation.unregister("sway")
    """

    @overload
    def register(self, item: F, /, *, name: str | None = None, replace: bool = False,
                 per_frame: bool = False) -> F: ...

    @overload
    def register(self, /, *, name: str | None = None, replace: bool = False,
                 per_frame: bool = False) -> Callable[[F], F]: ...

    def register(self, item: F | None = None, /, *, name: str | None = None, replace: bool = False,
                 per_frame: bool = False) -> F | Callable[[F], F]:
        """Register an animation, or return a decorator that does.

        Parameters
        ----------
        item : callable, optional
            The function. Given when used as a bare decorator or a call.
        name : str, optional
            The name on ``element.animate``. Defaults to None, which takes the function's ``__name__``.
        replace : bool, optional
            Replace an animation already registered under the name, a built-in one included. Defaults to False.
        per_frame : bool, optional
            Register a per-frame animation, ``function(element, seconds, *, ...)``, run by a scene before
            every frame; sets ``function.per_frame = True``. Defaults to False, a keyframe animation
            ``function(motion, *, ...) -> Motion``.

        Returns
        -------
        callable
            The registered function, or a decorator that registers and returns it.

        Raises
        ------
        ValueError
            If the name is taken and `replace` is False, or is not a usable method name.
        TypeError
            If the function's parameters do not fit its kind.
        """

        def decorate(function: F) -> F:
            if per_frame:
                function.per_frame = True  # type: ignore[attr-defined]
            return super(AnimationPresets, self).register(function, name=name, replace=replace)  # type: ignore[arg-type,return-value]

        return decorate if item is None else decorate(item)

    __call__ = register

    def prepare(self, name: str, item: Callable[..., Motion | None]) -> Callable[..., Motion | None]:
        _check_motion(name, item)
        return item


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
            from ..model.elements.core import Element

            label = name or self.name_of(function)

            @functools.wraps(function)
            def wrapper(*args: P.args, **kwargs: P.kwargs) -> E:
                result = function(*args, **kwargs)
                if not isinstance(result, Element):
                    raise TypeError(f"shape {label!r} returned {type(result).__name__}")
                return with_role(result, role, kwargs)

            built = broadcast_shape(wrapper)
            if ends:
                built = ended(built)
            return self.add(label, built if centered is None else centered_shape(centered)(built),  # type: ignore[return-value]
                            replace=replace)

        return decorate if item is None else decorate(item)

    __call__ = register


class DefinitionPresets(Registry[Callable[..., D]]):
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
    def register(self, /, *, name: str | None = None,
                 replace: bool = False) -> Callable[[Callable[P, E]], Callable[P, E]]: ...

    def register(self, item: Callable[P, E] | None = None, /, *, name: str | None = None,
                 replace: bool = False) -> Any:
        return super().register(item, name=name, replace=replace)  # type: ignore[arg-type]

    __call__ = register

    def prepare(self, name: str, item: Callable[..., D]) -> Callable[..., D]:
        kind, types = self.kind, self._types

        @functools.wraps(item)
        def wrapper(*args: Any, **kwargs: Any) -> D:
            from ..model.theme.theme import remember_definition, theme_probe

            with theme_probe() as themed:
                result = item(*args, **kwargs)
            expected = types()
            if not isinstance(result, expected):
                names = " or ".join(cls.__name__ for cls in expected)
                raise TypeError(f"{kind} {name!r} returned {type(result).__name__}, not {names}")
            if themed[0]:
                remember_definition(result, item, args, kwargs)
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
        effect = self.prepare(name, styler)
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

    def prepare(self, name: str, item: Callable[..., Any]) -> Callable[..., Element]:
        @functools.wraps(item)
        def effect(target: Element | CharacterRange | Character, /, *args: Any, **kwargs: Any) -> Element:
            from ..model.elements.core import Element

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

            from ..model.theme.theme import remember_effect, theme_probe

            before = dict(element.attributes)
            with theme_probe() as themed:
                apply(element)
            if themed[0]:
                remember_effect(element, apply, before)
            return element

        return effect


class SizePresets(Registry["PageSize"]):
    """Named canvas sizes for ``Document(size=name)``, ``Scene.size`` and project files.

    Register with a call, ``svg.registry.size(name, width, height, replace=False)``. Sizes with a physical unit
    (``"210mm"``, ``svg.inch(11)``) make documents whose ``viewBox`` counts in that unit; plain numbers are
    pixels. Every name also works with ``-landscape`` and ``-portrait`` appended, and appears as an attribute
    of :data:`svgwriter.sizes` with the name turned into an identifier.

    Examples
    --------
    >>> import svgwriter as svg
    >>> _ = svg.registry.size("poster-50x70", "50cm", "70cm")
    >>> svg.sizes.poster_50x70.landscape.width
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
        return sorted({*registry.list(), *BROWSING})

    return lookup, names


BROWSING: Final = ("get", "list", "swatches")
"""The browsing functions every catalogue module has: ``list()``, ``get(name)`` and ``swatches()``."""


def catalogue_sheet(registry: Registry[Any]) -> Document:
    """A document showing each entry of *registry* under its name, sized to fit."""
    from ..document import Document
    from ._previews import registry_picture

    picture = registry_picture(registry)
    box = picture.visual_bbox
    margin = 8
    doc = Document(box.width + 2 * margin, box.height + 2 * margin)
    doc.add(picture)
    picture.translate(margin - box.x, margin - box.y)
    return doc


def browsing(registry: Registry[Any], module: str) -> tuple[
        Callable[[], list[str]], Callable[[str], Any], Callable[[], Document]]:
    """``list``, ``get`` and ``swatches`` for the catalogue module *module* over *registry*.

    Every catalogue module (``svg.patterns``, ``svg.filters``, ``svg.paths``, ...) browses the same way as
    ``svg.colors`` and ``svg.themes``: ``list()`` names the entries, ``get(name)`` looks one up from a variable
    and ``swatches()`` is a sheet of them all.
    """
    short = module.rsplit(".", 1)[-1]
    kind = registry.kind.replace("_", " ")

    def list_() -> builtins.list[str]:
        return sorted(registry.list())

    def get(name: str) -> Any:
        return registry.get(name)

    def swatches() -> Document:
        return catalogue_sheet(registry)

    list_.__doc__ = f"""Every {kind} name, built-in and registered, alphabetically.

    Returns
    -------
    list of str
        The names.

    Examples
    --------
    >>> import svgwriter as svg
    >>> names = svg.{short}.list()
    >>> names == sorted(names)
    True
    """
    get.__doc__ = f"""The {kind} called *name*; the lookup behind ``svg.{short}.<name>``, for names held in a variable.

    Parameters
    ----------
    name : str
        A {kind} name, as ``list()`` gives it.

    Returns
    -------
    object
        The entry, as ``svg.{short}.<name>`` gives it.

    Raises
    ------
    UnknownNameError
        If there is no such {kind}; the message suggests the closest names.

    Examples
    --------
    >>> import svgwriter as svg
    >>> first = svg.{short}.list()[0]
    >>> svg.{short}.get(first) is getattr(svg.{short}, first)
    True
    """
    swatches.__doc__ = f"""A sheet of every {kind} with its name, as a document (``doc.add(svg.{short}.swatches())``).

    Returns
    -------
    Document
        The sheet; a notebook shows it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> sheet = svg.{short}.swatches()
    >>> sheet.width > 0
    True
    """
    for function, name in ((list_, "list"), (get, "get"), (swatches, "swatches")):
        function.__name__ = function.__qualname__ = name
        function.__module__ = module
    return list_, get, swatches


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
    def register(self, /, *, name: str | None = None, replace: bool = False,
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
        from ..model.attributes.names import svg_name

        names = frozenset(svg_name(label) for label in ((attribute,) if isinstance(attribute, str) else attribute or ()))
        matches = None if kind is None else _matcher(kind)

        def decorate(function: Any) -> Any:
            function.__svgwriter_interpolates__ = (matches, names)
            return Registry.register(self, function, name=name, replace=replace)

        return decorate if item is None else decorate(item)

    __call__ = register

    def prepare(self, name: str, item: InterpolatorFunction) -> InterpolatorFunction:
        if not callable(item):
            raise TypeError(f"interpolator {name!r} must be a function (a, b, t) -> value")
        return item

    def add(self, name: str, item: InterpolatorFunction, *, replace: bool = False) -> InterpolatorFunction:
        self._rules = None
        return super().add(name, item, replace=replace)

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


@dataclass(frozen=True)
class Event:
    """An event that starts animations: ``el.animate.on(name)``, registered in ``svg.registry.event``.

    Parameters
    ----------
    name : str
        The name ``el.animate.on`` takes (``"click"``, ``"longpress"``).
    svg : str, optional
        The SVG 1.1 event it starts on in SVG and HTML, the token of a SMIL ``begin`` (``"mousedown"``).
        Defaults to None: SVG can't express the event, so SVG and HTML keep the resting state and say so in
        the export's loss warning, while a format of your own can still read the name from the model.
    back : str, optional
        The SVG 1.1 event that plays the animations back to where they started (``"mouseout"`` for
        ``"hover"``). Defaults to None: the animations play once and stay.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.registry.event.get("hover")
    Event(name='hover', svg='mouseover', back='mouseout')
    >>> svg.registry.event.get("enter")
    Event(name='enter', svg='mouseover', back=None)
    """

    name: str
    svg: str | None = None
    back: str | None = None


class EventPresets(Registry[Event]):
    """Events that start animations, by name: ``el.animate.on(name)`` takes any registered one.

    The built-in ones are ``click``, ``hover`` (plays back when the pointer leaves), ``enter`` (plays once
    when the pointer arrives), ``leave``, ``press``, ``release``, ``focus`` and ``blur``,
    and the SVG 1.1 event names as written (``mousemove``, ``activate``, ``load``, ...). Register one with
    a call, ``svg.registry.event(name, svg=None, replace=False)``, where *svg* is the SVG 1.1 event it
    starts on in SVG and HTML (the SMIL ``begin`` token). Each format maps the events it supports: SVG and
    HTML write the token, PowerPoint turns events starting on ``click``, ``mousedown`` or ``mouseup`` into
    click triggers; an event a format can't express leaves the animation at rest and joins the export's
    single loss warning. The animation's ``begin`` keeps the event name (``begin.event``), so a format of
    your own can map it. Packages add events through the ``svgwriter.event`` entry-point group, whose object
    is an :class:`~svgwriter.registry.Event`.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.registry.event("longpress", svg="mousedown")
    Event(name='longpress', svg='mousedown', back=None)
    >>> key = svg.Document(20, 20).rect(0, 0, 20, 20, id="key")
    >>> _ = key.animate.on("longpress").pulse(0.5)
    >>> begin = key.children[-1].get("begin")
    >>> str(begin), begin.event
    ('key.mousedown', 'longpress')
    >>> key.animate.on("longpres")  # doctest: +ELLIPSIS
    Traceback (most recent call last):
    ...
    svgwriter.errors.UnknownNameError: unknown event 'longpres'; did you mean 'longpress' or 'press'? ...
    >>> _ = svg.registry.event.unregister("longpress")
    """

    def __call__(self, name: str, *, svg: str | None = None, back: str | None = None,  # type: ignore[override]
                 replace: bool = False) -> Event:
        """Register the event *name*, started by the SVG 1.1 event *svg*, and return it.

        Parameters
        ----------
        name : str
            The name ``el.animate.on`` takes.
        svg : str, optional
            The SVG 1.1 event (SMIL ``begin`` token) it starts on in SVG and HTML. Defaults to None, for
            events SVG can't express.
        back : str, optional
            The SVG 1.1 event that plays the animations back (``"mouseout"``). Defaults to None.
        replace : bool, optional
            Replace an event registered under the name, a built-in one included. Defaults to False.

        Returns
        -------
        Event
            The registered event.

        Raises
        ------
        ValueError
            If the name is taken and *replace* is False, or a name is not a single word.
        """
        return self.register(Event(name, svg, back), replace=replace)

    def prepare(self, name: str, item: Event) -> Event:
        if not isinstance(item, Event):
            raise TypeError(f"event {name!r} must be an svg.registry.Event; register one with "
                            f"svg.registry.event({name!r}, svg='mousedown')")
        if not name or any(character.isspace() or character in ".+;" for character in name):
            raise ValueError(f"event names are single words without '.', '+' or ';', not {name!r}")
        if item.svg is not None and not item.svg.isidentifier():
            raise ValueError(f"event {name!r}: svg= takes an SVG event name such as 'mousedown', not {item.svg!r}")
        if item.back is not None and not item.back.isidentifier():
            raise ValueError(f"event {name!r}: back= takes an SVG event name such as 'mouseout', not {item.back!r}")
        return item if item.name == name else Event(name, item.svg, item.back)


class Converter:
    """Python objects in and out of documents, registered in ``svg.registry.converter``.

    Subclass it and override what the converter supports: :meth:`to` makes an object from a document
    (``doc.to(name, **options)``); :meth:`reads` says whether :meth:`read` takes an object, which
    ``doc.add(obj)``, ``group.add(obj)`` and ``svg.Document.from_object(obj)`` then turn into an element or
    document; :meth:`draws_on` says whether :meth:`draw_on` paints onto a target (a canvas, axes, ...),
    which ``doc.draw_on(target, **options)`` then does. File formats stay :class:`~svgwriter.Format` subclasses (files and bytes); converters deal in
    live objects such as images, canvases and figures.

    Attributes
    ----------
    name : str
        The registered name (set by the registry; a class attribute gives the default).

    Examples
    --------
    >>> import svgwriter as svg
    >>> class Box:
    ...     def __init__(self, width):
    ...         self.width = width
    >>> @svg.registry.converter(name="box")
    ... class BoxConverter(svg.Converter):
    ...     def reads(self, item):
    ...         return isinstance(item, Box)
    ...     def read(self, item):
    ...         return svg.rect(0, 0, item.width, 10)
    ...     def to(self, document):
    ...         return Box(document.root.width)
    >>> doc = svg.Document(40, 20)
    >>> doc.add(Box(30)).tag, doc.to("box").width
    ('rect', 40.0)
    >>> _ = svg.registry.converter.unregister("box")
    """

    name: str = ""

    def to(self, document: Document, **options: Any) -> Any:
        """The object made from *document* (``doc.to(name, **options)``).

        Raises
        ------
        TypeError
            If the converter only reads objects.
        """
        raise TypeError(f"the {self.name!r} converter only reads objects; "
                        f"converters that make objects: {', '.join(CONVERTERS.writers())}")

    def reads(self, item: object) -> bool:
        """Whether :meth:`read` takes *item*. Defaults to False (the converter only makes objects)."""
        return False

    def draws_on(self, target: object) -> bool:
        """Whether :meth:`draw_on` paints onto *target*. Defaults to False (the converter draws on nothing)."""
        return False

    def draw_on(self, document: Document, target: Any, **options: Any) -> Any:
        """Paint *document* onto *target* (``doc.draw_on(target, **options)``) and return what was drawn.

        Raises
        ------
        TypeError
            If the converter draws on nothing.
        """
        raise TypeError(f"the {self.name!r} converter draws on nothing")

    def read(self, item: Any) -> Element | Document:
        """*item* as an element (added as is) or a document (added as a ``<g>`` holding its ``<svg>``)."""
        raise TypeError(f"the {self.name!r} converter does not read objects")

    @property
    def writable(self) -> bool:
        """Whether the converter makes objects from documents (overrides :meth:`to`)."""
        return type(self).to is not Converter.to

    @property
    def readable(self) -> bool:
        """Whether the converter reads objects (overrides :meth:`read`)."""
        return type(self).read is not Converter.read

    @property
    def drawing(self) -> bool:
        """Whether the converter draws onto targets (overrides :meth:`draw_on`)."""
        return type(self).draw_on is not Converter.draw_on

    def __repr__(self) -> str:
        return f"<{self.name} converter>"


class ConverterPresets(Registry[Converter]):
    """Converters: Python objects in and out of documents, by name.

    Decorate a :class:`~svgwriter.Converter` subclass (bare, or with ``name=`` and ``replace=``; the name
    defaults to its ``name`` attribute, else the class name in lower case); the registry keeps one instance
    and the decorator returns the class. ``doc.to(name, **options)`` calls its
    :meth:`~svgwriter.Converter.to`; ``doc.add(obj)`` and ``svg.Document.from_object(obj)`` ask each
    converter whether it :meth:`~svgwriter.Converter.reads` the object, and ``doc.draw_on(target)`` whether
    it :meth:`~svgwriter.Converter.draws_on` the target, yours first (newest first), then the built-in ones
    in order. Built in: ``graph`` (networkx, igraph and rustworkx graphs in), ``numpy`` (RGBA array out,
    pixel arrays in), ``matplotlib`` (draws onto axes and figures as artists; figures in), ``pil``
    (``PIL.Image`` out and in), ``skia`` (``skia.Picture`` out; draws onto a ``skia.Canvas``;
    ``skia.Picture`` and ``skia.Path`` in) and ``ipython``
    (objects with ``_repr_svg_``, ``_repr_png_`` or ``_repr_jpeg_`` in). Packages add converters through
    the ``svgwriter.converter`` entry-point group.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.registry.converter.list()
    ['graph', 'numpy', 'matplotlib', 'pil', 'skia', 'shapely', 'ipython']
    >>> svg.Document(4, 2).to("numpy").shape
    (2, 4, 4)
    """

    @overload
    def register(self, item: K, /, *, name: str | None = None, replace: bool = False) -> K: ...

    @overload
    def register(self, /, *, name: str | None = None, replace: bool = False) -> Callable[[K], K]: ...

    def register(self, item: Any = None, /, *, name: str | None = None, replace: bool = False) -> Any:
        def decorate(entry: Any) -> Any:
            Registry.register(self, entry, name=name, replace=replace)
            return entry

        return decorate if item is None else decorate(item)

    __call__ = register

    def name_of(self, item: object) -> str:
        label = getattr(item, "name", None)
        if isinstance(label, str) and label:
            return label
        if isinstance(item, type):
            return item.__name__.lower()
        raise TypeError(f"converter {item!r} has no name; pass name=")

    def prepare(self, name: str, item: Any) -> Converter:
        converter = item() if isinstance(item, type) and issubclass(item, Converter) else item
        if not isinstance(converter, Converter):
            raise TypeError(f"converter {name!r} must be an svg.Converter subclass or instance")
        converter.name = name
        return converter

    def writers(self) -> builtins.list[str]:
        """The names of the converters that make objects (``doc.to(name)``)."""
        return [name for name in self.list() if self.get(name).writable]

    def drawers(self) -> builtins.list[str]:
        """The names of the converters that draw onto targets (``doc.draw_on(target)``)."""
        return [name for name in self.list() if self.get(name).drawing]

    def _ordered(self) -> Iterator[Converter]:
        """Every converter, yours newest first, then the built-in ones in order."""
        names = self._names(plugins=True)
        ordered = [*reversed([label for label in names if label not in self.builtins]),
                   *(label for label in names if label in self.builtins)]
        for label in ordered:
            converter = self.user.get(label, self.builtins.get(label))
            if converter is not None:
                yield converter

    def reader(self, item: object) -> Converter | None:
        """The first converter that reads *item*: yours newest first, then the built-in ones in order."""
        return next((c for c in self._ordered() if c.readable and c.reads(item)), None)

    def drawer(self, target: object) -> Converter | None:
        """The first converter that draws onto *target*: yours newest first, then the built-in ones in order."""
        return next((c for c in self._ordered() if c.drawing and c.draws_on(target)), None)


ANIMATIONS: Final = AnimationPresets("animation")
SHAPES: Final = ShapePresets("shape")
SIZES: Final = SizePresets("size")
PATTERNS: Final[DefinitionPresets[Pattern]] = DefinitionPresets("pattern", _types("Pattern"))
FILTERS: Final[DefinitionPresets[Filter]] = DefinitionPresets("filter", _types("Filter"))
GRADIENTS: Final[DefinitionPresets[LinearGradient | RadialGradient | Pattern]] = DefinitionPresets(
    "gradient", _types("LinearGradient", "RadialGradient", "Pattern"))
MARKERS: Final[DefinitionPresets[Marker]] = DefinitionPresets("marker", _types("Marker"))
EFFECTS: Final = EffectPresets("effect", FILTERS)
INTERACTIONS: Final = InteractionPresets("interaction")
PATH_EFFECTS: Final = PathEffectPresets("path_effect", lambda: importlib.import_module(PATH_EFFECT_LIBRARY))
INTERPOLATORS: Final = InterpolatorPresets("interpolator", lambda: importlib.import_module(INTERPOLATOR_LIBRARY))
FONTS: Final = FontPresets("font")
EVENTS: Final = EventPresets(
    "event", lambda: [EVENTS.add(name, Event(name, token, BUILTIN_EVENT_BACKS.get(name)))
                       for name, token in BUILTIN_EVENTS.items()])
CONVERTERS: Final = ConverterPresets("converter", lambda: importlib.import_module(CONVERTER_LIBRARY))
SHAPES_3D: Final[Registry[Callable[..., Any]]] = Registry("shape_3d", lambda: importlib.import_module(SHAPE_3D_LIBRARY))
"""Mesh primitives by name (``box``, ``sphere``, ``plane``): functions returning a 3D mesh."""
MATERIALS: Final[Registry[Callable[..., Any]]] = Registry("material", lambda: importlib.import_module(MATERIAL_LIBRARY))
"""3D materials by name (``flat``, ``lambert``): classes, or functions, returning a material."""
KINDS: Final[dict[str, Registry[Any]]] = {
    "animation": ANIMATIONS, "shape": SHAPES, "size": SIZES, "pattern": PATTERNS,
    "filter": FILTERS, "gradient": GRADIENTS, "marker": MARKERS, "effect": EFFECTS,
    "interaction": INTERACTIONS, "path_effect": PATH_EFFECTS, "interpolator": INTERPOLATORS,
    "font": FONTS, "event": EVENTS, "converter": CONVERTERS, "shape_3d": SHAPES_3D, "material": MATERIALS}
