"""
Preset accessors: ``el.effect``, ``el.path_effect`` and ``el.interact`` answer both ``el.effect.neon(...)`` and
``el.effect("neon", ...)``.
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, ClassVar, Concatenate, Generic, TypeVar

from ..._internal._presets import EFFECTS, INTERACTIONS, PATH_EFFECTS
from ..._internal._typing import P

if TYPE_CHECKING:
    from ..._internal._registry import Registry
    from ...library import effects as _effects
    from ...library import filters as _filters
    from ...library import interactions as _interactions
    from ...library import path_effects as _path_effects
    from .shapes import Path  # noqa: F401 (named in a base class below)
    from .text import CharacterSelection, Text  # noqa: F401 (named in base classes below)

__all__ = ["Effects", "Interactions", "PathEffects", "PresetAccessor", "SelectionEffects", "SelectionInteractions",
           "TextEffects"]

R = TypeVar("R")
R_co = TypeVar("R_co", covariant=True)


class _Preset(Generic[P]):
    """Type-checking stand-in for one registered preset: the function's signature without its first parameter."""

    def __init__(self, function: Callable[Concatenate[Any, P], object]) -> None:
        self.function = function

    def __get__(self, accessor: PresetAccessor[R], owner: type | None = None) -> Callable[P, R]:
        raise NotImplementedError  # pragma: no cover


class _FilterPreset(Generic[P]):
    """Type-checking stand-in for a filter preset reached as an effect: the filter's own signature."""

    def __init__(self, function: Callable[P, object]) -> None:
        self.function = function

    def __get__(self, accessor: PresetAccessor[R], owner: type | None = None) -> Callable[P, R]:
        raise NotImplementedError  # pragma: no cover


class PresetAccessor(Generic[R_co]):
    """The presets of one registry, bound to a target: ``accessor.name(**options)`` or ``accessor(name, **options)``.

    Attributes list every registered preset (built-in, from plugins and your own), each with the preset's own
    signature minus the target; a call with the name reaches the same preset, for names chosen at run time.

    Parameters
    ----------
    target : object
        What the presets apply to.

    Examples
    --------
    >>> import svgwriter as svg
    >>> dot = svg.circle(10, 10, 5)
    >>> dot.effect.neon(color="deeppink") is dot.effect("neon", color="deeppink") is dot
    True
    >>> "neon" in dir(dot.effect)
    True
    """

    __slots__ = ("target",)

    registry: ClassVar[Registry[Any]]

    def __init__(self, target: Any) -> None:
        self.target = target

    def apply(self, function: Callable[..., Any], /, *args: Any, **options: Any) -> Any:
        """Run one preset *function* on the target; subclasses shape the result."""
        function(self.target, *args, **options)
        return self.target

    def __call__(self, name: str, /, *args: Any, **options: Any) -> R_co:
        """Apply the preset registered as *name*.

        Parameters
        ----------
        name : str
            A registered preset name.
        *args, **options
            The preset's arguments.

        Returns
        -------
        object
            What the preset gives back (see the accessor).

        Raises
        ------
        svgwriter.errors.UnknownNameError
            If no preset has that name; the message suggests the closest names.
        """
        return self.apply(self.registry.get(name), *args, **options)  # type: ignore[no-any-return]

    def __getattr__(self, name: str) -> Callable[..., R_co]:
        if name.startswith("_"):
            raise AttributeError(name)
        function = self.registry.find(name)
        if function is None:
            raise self.registry.missing(name)

        @functools.wraps(function)
        def bound(*args: Any, **options: Any) -> Any:
            return self.apply(function, *args, **options)

        try:
            signature = inspect.signature(function)
            parameters = list(signature.parameters.values())[1:]
            bound.__signature__ = signature.replace(  # type: ignore[attr-defined]
                parameters=parameters, return_annotation=inspect.Signature.empty)
        except (TypeError, ValueError):  # pragma: no cover - builtins without signatures
            pass
        return bound

    def __dir__(self) -> list[str]:
        hidden = {"registry", "target"}  # plumbing: completion lists the presets and apply
        return sorted({*(name for name in super().__dir__() if name not in hidden), *self.registry.list()})

    def __repr__(self) -> str:
        return f"<{self.registry.kind} presets: {', '.join(self.registry.list())}>"


class _EffectNames(PresetAccessor[R_co]):
    """The built-in effects, and the built-in filters reached as effects, typed for editors."""

    __slots__ = ()
    registry = EFFECTS

    if TYPE_CHECKING:
        fire = _Preset(_effects.fire)
        glitch = _Preset(_effects.glitch)
        ice = _Preset(_effects.ice)
        metal = _Preset(_effects.metal)
        neon = _Preset(_effects.neon)
        smoke = _Preset(_effects.smoke)
        snow = _Preset(_effects.snow)
        wind = _Preset(_effects.wind)
        bevel = _FilterPreset(_filters.bevel)
        blur = _FilterPreset(_filters.blur)
        brightness = _FilterPreset(_filters.brightness)
        chromatic_aberration = _FilterPreset(_filters.chromatic_aberration)
        contrast = _FilterPreset(_filters.contrast)
        cool = _FilterPreset(_filters.cool)
        dilate = _FilterPreset(_filters.dilate)
        displace = _FilterPreset(_filters.displace)
        drop_shadow = _FilterPreset(_filters.drop_shadow)
        duotone = _FilterPreset(_filters.duotone)
        emboss = _FilterPreset(_filters.emboss)
        erode = _FilterPreset(_filters.erode)
        faded = _FilterPreset(_filters.faded)
        frosted = _FilterPreset(_filters.frosted)
        glow = _FilterPreset(_filters.glow)
        goo = _FilterPreset(_filters.goo)
        grain = _FilterPreset(_filters.grain)
        grayscale = _FilterPreset(_filters.grayscale)
        hue_rotate = _FilterPreset(_filters.hue_rotate)
        inner_shadow = _FilterPreset(_filters.inner_shadow)
        invert = _FilterPreset(_filters.invert)
        long_shadow = _FilterPreset(_filters.long_shadow)
        mosaic = _FilterPreset(_filters.mosaic)
        noir = _FilterPreset(_filters.noir)
        noise = _FilterPreset(_filters.noise)
        opacity = _FilterPreset(_filters.opacity)
        outline = _FilterPreset(_filters.outline)
        point_light = _FilterPreset(_filters.point_light)
        posterize = _FilterPreset(_filters.posterize)
        relief = _FilterPreset(_filters.relief)
        ripple = _FilterPreset(_filters.ripple)
        saturate = _FilterPreset(_filters.saturate)
        sepia = _FilterPreset(_filters.sepia)
        sharpen = _FilterPreset(_filters.sharpen)
        sketch = _FilterPreset(_filters.sketch)
        solarize = _FilterPreset(_filters.solarize)
        spot_light = _FilterPreset(_filters.spot_light)
        threshold = _FilterPreset(_filters.threshold)
        vignette = _FilterPreset(_filters.vignette)
        warm = _FilterPreset(_filters.warm)
        watercolor = _FilterPreset(_filters.watercolor)
        wave = _FilterPreset(_filters.wave)


class Effects(_EffectNames[R_co]):
    """``element.effect``: paint, a filter and a small animation sized to the element; each returns the element.

    ``el.effect.neon(color="deeppink")`` and ``el.effect("neon", color="deeppink")`` are the same call. Effects
    registered with :data:`svgwriter.registry.effect` appear here too, and so does every filter preset:
    ``el.effect.glow(4)`` sets ``el.filter = svg.filters.glow(4)`` (an effect of the same name wins).

    Parameters
    ----------
    target : Element
        The element to style.

    Examples
    --------
    >>> import svgwriter as svg
    >>> title = svg.text("Neon", x=0, y=30, font_size=28)
    >>> title.effect.neon(color="deeppink") is title
    True
    >>> svg.rect(0, 0, 40, 20).effect("metal", animate=False).fill.element.tag
    'linearGradient'
    """

    __slots__ = ()

    def apply(self, function: Callable[..., Any], /, *args: Any, **options: Any) -> Any:
        return function(self.target, *args, **options)


class TextEffects(_EffectNames["Text"]):
    """``text[a:b].effect``: an effect on these characters only; each returns the layer holding them.

    Parameters
    ----------
    target : CharacterRange
        The characters to style.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(200, 40)
    >>> line = doc.text("Hello world", x=0, y=30)
    >>> layer = line[6:11].effect.neon(animate=False)
    >>> layer.tag, line[0:5].effect("ice", animate=False).tag
    ('text', 'text')
    """

    __slots__ = ()

    def apply(self, function: Callable[..., Any], /, *args: Any, **options: Any) -> Any:
        return function(self.target, *args, **options)


class SelectionEffects(_EffectNames["CharacterSelection"]):
    """``text.chars("o").effect``: an effect on every run of the selection; each returns the selection.

    Parameters
    ----------
    target : CharacterSelection
        The runs to style.
    """

    __slots__ = ()

    def apply(self, function: Callable[..., Any], /, *args: Any, **options: Any) -> Any:
        for run in self.target.ranges:
            function(run, *args, **options)
        return self.target


class PathEffects(PresetAccessor["Path"]):
    """``element.path_effect``: a new ``<path>`` made by a path effect from this element's outline.

    ``el.path_effect.roughen(seed=1)`` and ``el.path_effect("roughen", seed=1)`` are the same call. Effects
    registered with ``fills=True`` return an outline to fill, so the stroke paint becomes the fill. Path
    effects registered with :data:`svgwriter.registry.path_effect` appear here too.

    Lengths such as ``svg.mm(1)`` resolve against the document holding the element; given before the element
    is on a physically sized page (and for the CSS-pixel defaults), the effect is redone in page units when
    the result joins one.

    Parameters
    ----------
    target : Element
        The element whose outline is reshaped; it is not changed.

    Examples
    --------
    >>> import svgwriter as svg
    >>> ring = svg.circle(20, 20, 15, fill="none", stroke="black")
    >>> ring.path_effect.roughen(seed=1).tag, ring.path_effect("dash", 4, 2).tag
    ('path', 'path')
    """

    __slots__ = ()
    registry = PATH_EFFECTS

    if TYPE_CHECKING:
        dash = _Preset(_path_effects.dash)
        roughen = _Preset(_path_effects.roughen)
        stamp = _Preset(_path_effects.stamp)
        taper = _Preset(_path_effects.taper)

    def apply(self, function: Callable[..., Any], /, *args: Any, **options: Any) -> Any:
        from ..._internal._page import on_page, page_unit

        element = self.target
        data = element.outline()
        with on_page(element):
            result = element._result(function(data, *args, **options))
        if page_unit(element) is None:  # redone in page units if the result joins a physically sized page
            result.__dict__["_page_effect"] = (function, data, args, options)
        if getattr(function, "__svgwriter_fills__", False):
            paint = result.get("stroke")
            if paint is not None and str(paint) != "none":
                result.set("fill", paint)
            result.set("stroke", "none")
        return result


class Interactions(PresetAccessor[R_co]):
    """``element.interact``: make the element respond to the pointer; each preset returns the element.

    ``el.interact.button()`` and ``el.interact("button")`` are the same call. Interactions registered with
    ``@svg.registry.interaction`` appear here too.

    Parameters
    ----------
    target : Element
        The element to make interactive.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(width=60, height=30)
    >>> key = doc.rect(5, 5, 50, 20, id="key").interact.button()
    >>> "#key:hover" in doc.to_string() and "key.mousedown" in doc.to_string()
    True
    >>> doc.rect(5, 5, 50, 20).interact("highlight", color="crimson").tag
    'rect'
    """

    __slots__ = ()
    registry = INTERACTIONS

    if TYPE_CHECKING:
        button = _Preset(_interactions.button)
        highlight = _Preset(_interactions.highlight)
        hover = _Preset(_interactions.hover)


class SelectionInteractions(Interactions["CharacterSelection"]):
    """``text.chars("o").interact``: an interaction on every run of the selection; each returns the selection.

    Each run moves onto a layer of its own (:meth:`CharacterRange.isolate <svgwriter.CharacterRange.isolate>`),
    which the preset makes interactive.

    Parameters
    ----------
    target : CharacterSelection
        The runs to make interactive.
    """

    __slots__ = ()

    def apply(self, function: Callable[..., Any], /, *args: Any, **options: Any) -> Any:
        for run in self.target.ranges:
            function(run.isolate(), *args, **options)
        return self.target
