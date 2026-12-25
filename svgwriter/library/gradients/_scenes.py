"""
The built-in gradients of skies, nature and finishes: sunrise, sky, aurora, fire, forest, neon, pastel, glass and
radial (loaded on the first lookup).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...model.color.color import Color, as_color
from ...model.color.colormap import Colormap
from ...model.elements import LinearGradient, RadialGradient, Stop
from ..registry import gradient
from ._constants import (
    AURORA,
    FIRE,
    FOREST,
    GLASS_BANDS,
    NEON,
    PASTEL_CHROMA,
    PASTEL_LIGHTNESS,
    SKY,
    SPACE,
    SUNRISE,
)
from ._stops import linear

if TYPE_CHECKING:
    from ...types import ColorLike

__all__ = ["aurora", "fire", "forest", "glass", "neon", "pastel", "radial", "sky", "sunrise"]


def _theme_colors() -> tuple[Color, Color, Color]:
    from ...model.theme import Theme

    palette = Theme.current().palette
    return palette.primary, palette.secondary, palette.accent


@gradient
def sunrise(*, angle: float = 90.0, **kwargs: Any) -> LinearGradient:
    """Morning blue through peach to a warm gold horizon.

    Parameters
    ----------
    angle : float, optional
        Direction in degrees. Defaults to 90 (top to bottom).
    **kwargs
        Forwarded to :class:`~svgwriter.LinearGradient`.

    Returns
    -------
    LinearGradient
        The sunrise gradient.

    See Also
    --------
    sunset : Dusk violet to gold.

    Examples
    --------
    >>> import svgwriter as svg
    >>> sunrise = svg.gradients.sunrise()
    >>> sunrise.children[0].get("stop-color").hex
    '#3a5c9e'
    """
    return Colormap(SUNRISE).gradient(angle=angle, **kwargs)


@gradient
def sky(*, angle: float = 90.0, **kwargs: Any) -> LinearGradient:
    """A clear day: deep blue overhead paling to a hazy horizon.

    Parameters
    ----------
    angle : float, optional
        Direction in degrees. Defaults to 90 (top to bottom).
    **kwargs
        Forwarded to :class:`~svgwriter.LinearGradient`.

    Returns
    -------
    LinearGradient
        The sky gradient.

    Examples
    --------
    >>> import svgwriter as svg
    >>> sky = svg.gradients.sky()
    >>> sky.children[-1].get("stop-color").hex
    '#e6f2fb'
    """
    return Colormap(SKY).gradient(angle=angle, **kwargs)


@gradient
def aurora(*, angle: float = 90.0, **kwargs: Any) -> LinearGradient:
    """Northern lights: a night sky lit by violet and green curtains over a dark horizon.

    Parameters
    ----------
    angle : float, optional
        Direction in degrees. Defaults to 90 (top to bottom).
    **kwargs
        Forwarded to :class:`~svgwriter.LinearGradient`.

    Returns
    -------
    LinearGradient
        The aurora gradient.

    Examples
    --------
    >>> import svgwriter as svg
    >>> aurora = svg.gradients.aurora()
    >>> aurora.children[0].get("stop-color").hex
    '#120b33'
    """
    return Colormap(AURORA).gradient(angle=angle, **kwargs)


@gradient
def fire(*, angle: float = -90.0, **kwargs: Any) -> LinearGradient:
    """Flames: a pale yellow base through orange to dark red tips.

    Parameters
    ----------
    angle : float, optional
        Direction in degrees. Defaults to -90 (bottom to top, the base at the bottom).
    **kwargs
        Forwarded to :class:`~svgwriter.LinearGradient`.

    Returns
    -------
    LinearGradient
        The fire gradient.

    Examples
    --------
    >>> import svgwriter as svg
    >>> fire = svg.gradients.fire()
    >>> fire.get("y1")
    1.0
    """
    return Colormap(FIRE).gradient(angle=angle, **kwargs)


@gradient
def forest(*, angle: float = 90.0, **kwargs: Any) -> LinearGradient:
    """Sunlit leaves down to the shade of the forest floor.

    Parameters
    ----------
    angle : float, optional
        Direction in degrees. Defaults to 90 (top to bottom).
    **kwargs
        Forwarded to :class:`~svgwriter.LinearGradient`.

    Returns
    -------
    LinearGradient
        The forest gradient.

    Examples
    --------
    >>> import svgwriter as svg
    >>> forest = svg.gradients.forest()
    >>> forest.children[-1].get("stop-color").hex
    '#1b3d26'
    """
    return Colormap(FOREST).gradient(angle=angle, **kwargs)


@gradient
def neon(*colors: ColorLike, angle: float = 0.0, **kwargs: Any) -> LinearGradient:
    """Electric colors at full strength: hot pink through violet to cyan, or colors of your own.

    Parameters
    ----------
    *colors : Color or str
        The colors, first to last. Default to hot pink, violet and cyan.
    angle : float, optional
        Direction in degrees: 0 runs left to right. Defaults to 0.
    **kwargs
        Forwarded to :class:`~svgwriter.LinearGradient`.

    Returns
    -------
    LinearGradient
        The neon gradient, blended in OKLCH so it stays vivid.

    See Also
    --------
    svgwriter.library.filters.neon : A glowing tube around any element.

    Examples
    --------
    >>> import svgwriter as svg
    >>> neon = svg.gradients.neon()
    >>> neon.children[0].get("stop-color").hex
    '#ff2bd6'
    """
    chosen = colors or NEON
    return Colormap(list(chosen) * 2 if len(chosen) == 1 else chosen).gradient(angle=angle, **kwargs)


@gradient
def pastel(*colors: ColorLike, angle: float = 0.0, **kwargs: Any) -> LinearGradient:
    """Soft, pale versions of any colors, by default the theme's primary, secondary and accent.

    Each color keeps its hue and takes one light OKLCH lightness with little chroma, so any palette turns
    into a gentle backdrop.

    Parameters
    ----------
    *colors : Color or str
        The colors to soften, first to last. Default to the current theme's primary, secondary and accent.
    angle : float, optional
        Direction in degrees: 0 runs left to right. Defaults to 0.
    **kwargs
        Forwarded to :class:`~svgwriter.LinearGradient`.

    Returns
    -------
    LinearGradient
        The pastel gradient.

    Notes
    -----
    Without colors the gradient follows the theme of the document that writes it, as
    :func:`theme` does.

    Examples
    --------
    >>> import svgwriter as svg
    >>> paint = svg.gradients.pastel("red", "blue")
    >>> all(stop.get("stop-color").is_light for stop in paint.children)
    True
    """
    chosen = [as_color(color) for color in colors] if colors else list(_theme_colors())
    soft = []
    for color in chosen:
        _, chroma, hue = color.to(SPACE).channels.tolist()
        soft.append(Color([PASTEL_LIGHTNESS, min(chroma, PASTEL_CHROMA), hue], space=SPACE))
    return Colormap(soft * 2 if len(soft) == 1 else soft).gradient(angle=angle, **kwargs)


@gradient
def glass(tint: ColorLike = "white", *, angle: float = 90.0, **kwargs: Any) -> LinearGradient:
    """A glossy highlight to lay over a shape: a bright upper half with a sharp edge, clear below.

    Fill a copy of a shape with it, over the shape itself, for a glass button or a glazed tile.

    Parameters
    ----------
    tint : Color or str, optional
        Color of the shine. Defaults to white.
    angle : float, optional
        Direction in degrees. Defaults to 90 (the shine at the top).
    **kwargs
        Forwarded to :class:`~svgwriter.LinearGradient`.

    Returns
    -------
    LinearGradient
        The highlight, translucent throughout.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(80, 40)
    >>> button = doc.rect(0, 0, 80, 40, rx=12, fill="teal")
    >>> shine = doc.rect(0, 0, 80, 40, rx=12, fill=svg.gradients.glass())
    >>> glass = svg.gradients.glass()
    >>> [stop.get("stop-opacity") for stop in glass.children][:2]
    [0.6, 0.25]
    """
    color = as_color(tint)
    return linear([Stop(offset, color, opacity) for offset, opacity in GLASS_BANDS], angle, **kwargs)


@gradient
def radial(*colors: ColorLike, cx: float = 0.5, cy: float = 0.5, r: float = 0.5, **kwargs: Any) -> RadialGradient:
    """Colors in rings from a center outwards, blended in OKLCH: a glow, a vignette, a sun.

    Parameters
    ----------
    *colors : Color or str
        The colors, center to edge; one color fades out to transparent. Default to the current theme's accent
        fading into its primary.
    cx, cy : float, optional
        The center, as a share of the box. Default to 0.5.
    r : float, optional
        Radius of the last ring, as a share of the box. Defaults to 0.5.
    **kwargs
        Forwarded to :class:`~svgwriter.RadialGradient` (``fx=``, ``fy=`` move the focus).

    Returns
    -------
    RadialGradient
        The radial gradient.

    See Also
    --------
    blend : Colors along a line.

    Examples
    --------
    >>> import svgwriter as svg
    >>> paint = svg.gradients.radial("gold")
    >>> paint.tag, [stop.get("stop-opacity") for stop in paint.children]
    ('radialGradient', [None, 0])
    >>> radial = svg.gradients.radial("white", "navy")
    >>> len(radial.children)
    6
    """
    if len(colors) == 1:
        color = as_color(colors[0])
        return RadialGradient(Stop(0, color), Stop(1, color, 0), cx=cx, cy=cy, r=r, **kwargs)
    primary, _, accent = _theme_colors()
    rings = [ring.clone() for ring in Colormap(colors or (accent, primary)).gradient().children if isinstance(ring, Stop)]
    return RadialGradient(*rings, cx=cx, cy=cy, r=r, **kwargs)
