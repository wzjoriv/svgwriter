"""
Looks that combine several things at once: glass, embossed_metal, sticker, retro_print and spotlight_sweep.

Each sets the element's paint (a gradient or a pattern) and stroke, a filter built from the filter presets,
and a small SMIL loop, sized to the element; colors default to the theme's roles, those of the document that writes the element.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..._internal._presets import FILTERS, PATTERNS
from ...model.color.color import as_color
from ...model.elements import FeDistantLight, FeOffset, FeSpotLight, FeTurbulence, Filter
from ...model.elements.core import Element
from ..gradients import blend, metallic
from ..registry import effect
from ._constants import (
    EMBOSS_DEPTH,
    EMBOSS_DURATION,
    EMBOSS_EDGE,
    EMBOSS_GRAIN,
    EMBOSS_SWEEP,
    GLASS_DURATION,
    GLASS_RIM,
    GLASS_SHADOW,
    GLASS_TINT,
    GRAIN_FREQUENCY,
    RETRO_DOTS,
    RETRO_DURATION,
    RETRO_EDGE,
    RETRO_GRAIN,
    RETRO_LEVELS,
    RETRO_PAPER,
    RETRO_SEEDS,
    SPOTLIGHT_AMBIENT,
    SPOTLIGHT_BEAM,
    SPOTLIGHT_DURATION,
    SPOTLIGHT_SWEEP,
    SPOTLIGHT_TINT,
    STICKER_BORDER,
    STICKER_BORDER_WIDTH,
    STICKER_DURATION,
    STICKER_LIFT,
    STICKER_SHADOW,
)
from ._parts import fit, loop

if TYPE_CHECKING:
    from ...types import ColorLike

__all__ = ["embossed_metal", "glass", "retro_print", "spotlight_sweep", "sticker"]


def _first(filter_: Filter, kind: type[Element]) -> Element:
    """The first element of type *kind* anywhere in *filter_*."""
    return next(element for element in filter_.iter() if isinstance(element, kind))


@effect
def glass(element: Element, *, tint: ColorLike | None = None, animate: bool = True) -> None:
    """A glass card: a see-through sheen of *tint*, a bright rim and a soft shadow, with a light that glides over.

    Parameters
    ----------
    element : Element
        The element, or a range of a text.
    tint : Color or str, optional
        Color of the glass. Defaults to None, the current theme's surface color.
    animate : bool, optional
        Let the sheen glide across. Defaults to True.

    Examples
    --------
    >>> import svgwriter as svg
    >>> card = svg.rect(10, 10, 160, 90, rx=14).effect.glass(tint="white", animate=False)
    >>> card.fill.element.tag, card.get("filter").element.children[0].tag
    ('linearGradient', 'feGaussianBlur')

    Notes
    -----
    SVG cannot blur what lies behind an element, so the glass is a translucent sheen rather than frosted
    backdrop; it reads best over a colorful background.
    """
    from ...model.theme import Theme

    size = fit(element)
    glass_tint = as_color(tint if tint is not None else Theme.current().palette.surface)
    clear, sheen = GLASS_TINT
    sheet = blend(glass_tint.with_alpha(sheen), glass_tint.with_alpha(clear), glass_tint.with_alpha(sheen),
                  angle=-35)
    middle = sheet.children[len(sheet.children) // 2]
    if animate and isinstance(middle, Element):
        loop(middle, "offset", ["0.1", "0.9", "0.1"], GLASS_DURATION)
    element.fill = sheet
    opacity, width = GLASS_RIM
    element.stroke = glass_tint.mix("white", 0.5).with_alpha(opacity)
    element.stroke_width = size(width)
    drop, blur, shade = GLASS_SHADOW
    element.filter = FILTERS.get("drop_shadow")(0, size(drop), blur=size(blur), opacity=shade, **size.area)


@effect
def embossed_metal(element: Element, *, base: ColorLike | None = None, animate: bool = True) -> None:
    """Embossed metal: a metallic gradient pressed up by a bevel, with fine grain and a light that swings.

    Parameters
    ----------
    element : Element
        The element, or a range of a text.
    base : Color or str, optional
        Metal color. Defaults to None, the current theme's muted color (a steel gray in the default theme).
    animate : bool, optional
        Swing the light so the raised edges catch it in turn. Defaults to True.

    Examples
    --------
    >>> import svgwriter as svg
    >>> badge = svg.circle(40, 40, 30).effect.embossed_metal(base="gold", animate=False)
    >>> badge.fill.element.tag, "feTurbulence" in [child.tag for child in badge.get("filter").element]
    ('linearGradient', True)
    """
    from ...model.theme import Theme

    size = fit(element)
    metal = as_color(base if base is not None else Theme.current().palette.muted)
    element.fill = metallic(metal)
    shade, width = EMBOSS_EDGE
    element.stroke = metal.darken(shade)
    element.stroke_width = size(width)
    raised = FILTERS.get("bevel")(size(EMBOSS_DEPTH), azimuth=EMBOSS_SWEEP[0], **size.area)
    surface = raised >> FILTERS.get("grain")(EMBOSS_GRAIN, frequency=round(GRAIN_FREQUENCY / size.scale, 4))
    if animate:
        loop(_first(surface, FeDistantLight), "azimuth", [f"{angle:g}" for angle in EMBOSS_SWEEP],
             EMBOSS_DURATION)
    element.filter = surface


@effect
def sticker(element: Element, *, border: ColorLike = STICKER_BORDER, color: ColorLike | None = None,
            animate: bool = True) -> None:
    """A sticker: a thick *border* round the shape, a drop shadow under it, and a gentle lift now and then.

    Parameters
    ----------
    element : Element
        The element, or a range of a text.
    border : Color or str, optional
        Border color. Defaults to white.
    color : Color or str, optional
        Fill color. Defaults to None, which keeps the element's own fill (the theme's primary color when it
        has none).
    animate : bool, optional
        Lift the sticker off the page and set it back down. Defaults to True.

    Examples
    --------
    >>> import svgwriter as svg
    >>> label = svg.text("NEW", x=0, y=30, font_size=30).effect.sticker(animate=False)
    >>> label.get("paint-order"), label.stroke.hex
    ('stroke', '#ffffff')
    """
    from ...model.theme import Theme

    size = fit(element)
    if color is not None:
        element.fill = color
    elif element.get("fill") is None:
        element.fill = Theme.current().palette.primary
    element.stroke = border
    element.stroke_width = size(STICKER_BORDER_WIDTH)
    element.set("stroke-linejoin", "round")
    element.set("paint-order", "stroke")
    distance, blur, opacity = STICKER_SHADOW
    shadow = FILTERS.get("drop_shadow")(size(distance), size(distance), blur=size(blur), opacity=opacity,
                                        **size.area)
    if animate:
        offset = _first(shadow, FeOffset)
        lifted = [f"{size(value):g}" for value in STICKER_LIFT]
        for attribute in ("dx", "dy"):
            loop(offset, attribute, lifted, STICKER_DURATION)
    element.filter = shadow



@effect
def retro_print(element: Element, *, ink: ColorLike | None = None, paper: ColorLike = RETRO_PAPER, seed: int = 0,
                animate: bool = True) -> None:
    """A retro print: halftone dots of *ink* on *paper*, flattened to a few tones, with flickering film grain.

    Parameters
    ----------
    element : Element
        The element, or a range of a text.
    ink : Color or str, optional
        Ink color of the dots and outline. Defaults to None, the current theme's primary color.
    paper : Color or str, optional
        Paper color between the dots. Defaults to a warm cream.
    seed : int, optional
        Seed of the grain. Defaults to 0.
    animate : bool, optional
        Let the grain flicker like old film. Defaults to True.

    Examples
    --------
    >>> import svgwriter as svg
    >>> poster = svg.text("RETRO", x=0, y=40, font_size=40).effect.retro_print(ink="crimson", animate=False)
    >>> poster.fill.element.tag, poster.stroke.hex
    ('pattern', '#dc143c')
    """
    from ...model.theme import Theme

    size = fit(element)
    color = as_color(ink if ink is not None else Theme.current().palette.primary)
    gap, radius = RETRO_DOTS
    element.fill = PATTERNS.get("dots")(gap=size(gap), radius=size(radius), color=color, background=paper)
    element.stroke = color
    element.stroke_width = size(RETRO_EDGE)
    print_ = FILTERS.get("posterize")(RETRO_LEVELS, **size.area) >> FILTERS.get("grain")(
        RETRO_GRAIN, frequency=round(GRAIN_FREQUENCY / size.scale, 4), seed=seed)
    if animate:
        loop(_first(print_, FeTurbulence), "seed", [str(seed + step) for step in RETRO_SEEDS], RETRO_DURATION,
             discrete=True)
    element.filter = print_


@effect
def spotlight_sweep(element: Element, *, color: ColorLike | None = None, animate: bool = True) -> None:
    """A spotlight reveal: the element waits in the dark while a warm spot sweeps across it and back.

    Parameters
    ----------
    element : Element
        The element, or a range of a text.
    color : Color or str, optional
        Light color. Defaults to None, a pale tint of the current theme's accent color.
    animate : bool, optional
        Sweep the spot across. Defaults to True; without it the spot rests on the middle.

    Examples
    --------
    >>> import svgwriter as svg
    >>> stage = svg.text("Tonight", x=0, y=40, font_size=40).effect.spotlight_sweep(animate=False)
    >>> stage.get("filter").element.children[0].children[0].tag
    'feSpotLight'
    """
    from ...model.theme import Theme

    light = as_color(color if color is not None else Theme.current().palette.accent).mix("white", SPOTLIGHT_TINT)
    start, middle, _ = SPOTLIGHT_SWEEP
    y, height, focus, cone = SPOTLIGHT_BEAM
    lit = FILTERS.get("spot_light")(middle, y, height=height, focus=focus, cone=cone, color=light,
                                    ambient=SPOTLIGHT_AMBIENT)
    lamp = _first(lit, FeSpotLight)
    lamp.set("pointsAtX", middle)
    if animate:
        from ...model.elements.animation import Animate

        values = ";".join(f"{value:g}" for value in SPOTLIGHT_SWEEP)
        for attribute in ("x", "pointsAtX"):
            lamp.append(Animate(attribute_name=attribute, values=values, dur=SPOTLIGHT_DURATION,
                                repeat_count="indefinite"))
        lamp.set("x", start)
        lamp.set("pointsAtX", start)
    element.filter = lit
