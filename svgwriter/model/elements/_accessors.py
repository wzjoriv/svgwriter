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


def _preset(function: Callable[Concatenate[Any, P], object]) -> _Preset[P]:
    """Type a registered preset for editors (a function, so stub generators leave these typing-only names out)."""
    return _Preset(function)


def _filter_preset(function: Callable[P, object]) -> _FilterPreset[P]:
    """Type a filter preset reached as an effect for editors (see ``_preset``)."""
    return _FilterPreset(function)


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
            raise self.registry._missing(name, attribute=True)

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
        crt = _preset(_effects.crt)
        embossed_metal = _preset(_effects.embossed_metal)
        fire = _preset(_effects.fire)
        glass = _preset(_effects.glass)
        hologram = _preset(_effects.hologram)
        ice = _preset(_effects.ice)
        metal = _preset(_effects.metal)
        neon = _preset(_effects.neon)
        paper_cutout = _preset(_effects.paper_cutout)
        rainbow = _preset(_effects.rainbow)
        retro_print = _preset(_effects.retro_print)
        smoke = _preset(_effects.smoke)
        snow = _preset(_effects.snow)
        spotlight_sweep = _preset(_effects.spotlight_sweep)
        sticker = _preset(_effects.sticker)
        wind = _preset(_effects.wind)
        bevel = _filter_preset(_filters.bevel)
        bloom = _filter_preset(_filters.bloom)
        blur = _filter_preset(_filters.blur)
        brightness = _filter_preset(_filters.brightness)
        cartoon = _filter_preset(_filters.cartoon)
        chromatic_aberration = _filter_preset(_filters.chromatic_aberration)
        contrast = _filter_preset(_filters.contrast)
        cool = _filter_preset(_filters.cool)
        dilate = _filter_preset(_filters.dilate)
        displace = _filter_preset(_filters.displace)
        drop_shadow = _filter_preset(_filters.drop_shadow)
        duotone = _filter_preset(_filters.duotone)
        elevation = _filter_preset(_filters.elevation)
        emboss = _filter_preset(_filters.emboss)
        engrave = _filter_preset(_filters.engrave)
        erode = _filter_preset(_filters.erode)
        faded = _filter_preset(_filters.faded)
        frosted = _filter_preset(_filters.frosted)
        glitch = _filter_preset(_filters.glitch)
        glow = _filter_preset(_filters.glow)
        goo = _filter_preset(_filters.goo)
        grain = _filter_preset(_filters.grain)
        grayscale = _filter_preset(_filters.grayscale)
        halftone = _filter_preset(_filters.halftone)
        hue_rotate = _filter_preset(_filters.hue_rotate)
        inner_glow = _filter_preset(_filters.inner_glow)
        inner_shadow = _filter_preset(_filters.inner_shadow)
        invert = _filter_preset(_filters.invert)
        long_shadow = _filter_preset(_filters.long_shadow)
        mosaic = _filter_preset(_filters.mosaic)
        night_vision = _filter_preset(_filters.night_vision)
        noir = _filter_preset(_filters.noir)
        noise = _filter_preset(_filters.noise)
        opacity = _filter_preset(_filters.opacity)
        outline = _filter_preset(_filters.outline)
        paper = _filter_preset(_filters.paper)
        point_light = _filter_preset(_filters.point_light)
        posterize = _filter_preset(_filters.posterize)
        relief = _filter_preset(_filters.relief)
        ripple = _filter_preset(_filters.ripple)
        saturate = _filter_preset(_filters.saturate)
        scanlines = _filter_preset(_filters.scanlines)
        sepia = _filter_preset(_filters.sepia)
        sharpen = _filter_preset(_filters.sharpen)
        sketch = _filter_preset(_filters.sketch)
        soft_focus = _filter_preset(_filters.soft_focus)
        solarize = _filter_preset(_filters.solarize)
        spot_light = _filter_preset(_filters.spot_light)
        thermal = _filter_preset(_filters.thermal)
        threshold = _filter_preset(_filters.threshold)
        tint = _filter_preset(_filters.tint)
        vignette = _filter_preset(_filters.vignette)
        vintage = _filter_preset(_filters.vintage)
        warm = _filter_preset(_filters.warm)
        watercolor = _filter_preset(_filters.watercolor)
        wave = _filter_preset(_filters.wave)
        xray = _filter_preset(_filters.xray)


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
        dash = _preset(_path_effects.dash)
        dotted = _preset(_path_effects.dotted)
        roughen = _preset(_path_effects.roughen)
        round_corners = _preset(_path_effects.round_corners)
        scallop = _preset(_path_effects.scallop)
        sketch = _preset(_path_effects.sketch)
        smooth = _preset(_path_effects.smooth)
        stamp = _preset(_path_effects.stamp)
        taper = _preset(_path_effects.taper)
        wiggle = _preset(_path_effects.wiggle)
        zigzag = _preset(_path_effects.zigzag)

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
    >>> doc.rect(5, 5, 50, 20).interact("highlight", stroke="crimson").tag
    'rect'
    """

    __slots__ = ()
    registry = INTERACTIONS

    if TYPE_CHECKING:
        brighten = _preset(_interactions.brighten)
        button = _preset(_interactions.button)
        elevate = _preset(_interactions.elevate)
        halo = _preset(_interactions.halo)
        highlight = _preset(_interactions.highlight)
        hover = _preset(_interactions.hover)
        lift = _preset(_interactions.lift)
        reveal = _preset(_interactions.reveal)
        scrub = _preset(_interactions.scrub)
        tilt = _preset(_interactions.tilt)
        underline = _preset(_interactions.underline)
        zoom = _preset(_interactions.zoom)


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
