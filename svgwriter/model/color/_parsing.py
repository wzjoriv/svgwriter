"""
CSS Color 4 functional notations behind ``parse_color``: channels, angles, ``none`` and ``/ alpha``.
"""

from __future__ import annotations

import colorsys
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any

from ._constants import (
    CHANNEL_MAX,
    COLOR_SPACES,
    CSS_FUNCTIONS,
    CSS_SPACE_NAMES,
    DEGREES,
    ICC_FUNCTION,
    ICC_RE,
    PERCENT_MAX,
    PERCENT_REFERENCE,
    POLAR_SPACES,
)
from ._space import CMYK, css_space, space_of
from ._spaces import (
    RGB_SPACES,
    Triple,
    hsv_to_srgb,
    hwb_to_srgb,
    lab_to_srgb,
    lch_to_lab,
    oklab_to_srgb,
)

if TYPE_CHECKING:
    from .color import Color

__all__ = ["color_function", "icc_parts", "profiled_color"]

NONE = "none"
LEGACY_UNIFORM = frozenset({"rgb", "rgba"})
"""Functions whose comma syntax needs all-number or all-percent channels."""


def _number(token: str, percent: float, text: str) -> float:
    """A channel: ``none`` is 0, ``n%`` is that share of *percent*, a plain number is itself."""
    try:
        if token == NONE:
            return 0.0
        if token.endswith("%"):
            return float(token[:-1]) / PERCENT_MAX * percent
        return float(token)
    except ValueError:
        raise ValueError(f"invalid channel {token!r} in {text!r}") from None


def _hue(token: str, text: str) -> float:
    if token == NONE or not token[-1:].isalpha():
        return _number(token, 1.0, text)
    from ..units.angles import Angle

    try:
        return Angle.from_string(token).degrees
    except ValueError:
        raise ValueError(f"invalid hue {token!r} in {text!r}; use a number of degrees or deg, rad, grad or turn") from None


def _alpha(token: str | None, text: str) -> float:
    return 1.0 if token is None else min(max(_number(token, 1.0, text), 0.0), 1.0)


def _split(body: str, text: str, size: int) -> tuple[list[str], str | None]:
    """Channel tokens and the alpha token, from modern ``a b c / d`` or legacy ``a, b, c, d`` syntax."""
    main, slash, alpha = body.partition("/")
    tokens = main.replace(",", " ").split()
    if slash:
        if len(tokens) != size or not alpha.strip():
            raise ValueError(f"expected {size} channels before '/': {text!r}")
        return tokens, alpha.strip()
    if len(tokens) not in (size, size + 1):
        raise ValueError(f"expected {size} channels and an optional alpha: {text!r}")
    return tokens[:size], tokens[size] if len(tokens) > size else None


def _rgb(t: list[str], text: str) -> Triple:
    r, g, b = (_number(c, CHANNEL_MAX, text) / CHANNEL_MAX for c in t)
    return (r, g, b)


def _cylinder(convert: Callable[[float, float, float], Triple]) -> Callable[[list[str], str], Triple]:
    return lambda t, text: convert(_hue(t[0], text), _number(t[1], PERCENT_MAX, text) / PERCENT_MAX,
                                   _number(t[2], PERCENT_MAX, text) / PERCENT_MAX)


def _hsl(hue: float, saturation: float, lightness: float) -> Triple:
    return colorsys.hls_to_rgb((hue % DEGREES) / DEGREES, min(max(lightness, 0.0), 1.0), min(max(saturation, 0.0), 1.0))


def _lab_values(kind: str, t: list[str], text: str) -> Triple:
    """The channels of a lab-like function: percentages scaled per channel, a hue for the polar ones."""
    scale = PERCENT_REFERENCE[kind]
    lightness, second = _number(t[0], scale[0], text), _number(t[1], scale[1], text)
    third = _hue(t[2], text) if kind in POLAR_SPACES else _number(t[2], scale[2], text)
    return (lightness, second, third)


def _lab_like(kind: str, convert: Callable[[Triple], Triple]) -> Callable[[list[str], str], Triple]:
    def build(t: list[str], text: str) -> Triple:
        values = _lab_values(kind, t, text)
        return convert(lch_to_lab(values) if kind in POLAR_SPACES else values)

    return build


FUNCTIONS: dict[str, tuple[int, Callable[[list[str], str], Triple]]] = {
    "rgb": (3, _rgb), "rgba": (3, _rgb),
    "hsl": (3, _cylinder(_hsl)), "hsla": (3, _cylinder(_hsl)),
    "hsv": (3, _cylinder(hsv_to_srgb)), "hsva": (3, _cylinder(hsv_to_srgb)),
    "hwb": (3, _cylinder(hwb_to_srgb)),
    "lab": (3, _lab_like("lab", lab_to_srgb)), "lch": (3, _lab_like("lch", lab_to_srgb)),
    "oklab": (3, _lab_like("oklab", oklab_to_srgb)), "oklch": (3, _lab_like("oklch", oklab_to_srgb)),
}


def color_function(kind: str, body: str, text: str) -> Color:
    """Build a color from the body of a CSS color function, clipped to the sRGB gamut.

    Parameters
    ----------
    kind : str
        The function name: ``rgb``, ``rgba``, ``hsl``, ``hsla``, ``hsv``, ``hsva``, ``hwb``, ``lab``,
        ``lch``, ``oklab``, ``oklch``, ``color`` or ``device-cmyk``.
    body : str
        The text between the parentheses, lower-cased.
    text : str
        The whole color text, for error messages.

    Returns
    -------
    Color
        The color in sRGB, channels outside the gamut clipped to ``0..1``; lab-like functions and
        ``color()`` instead keep their own space and exact channels, and ``device-cmyk()`` its ink amounts.

    Raises
    ------
    ValueError
        For a wrong number of channels, an unknown ``color()`` space or a malformed number.
    """
    from .color import Color

    if kind == "device-cmyk":
        tokens, alpha = _split(body, text, len(CMYK.channels))
        return Color._single([_number(token, 1.0, text) for token in tokens], _alpha(alpha, text), CMYK)
    if kind == "color":
        space, _, rest = body.strip().partition(" ")
        if space not in COLOR_SPACES:
            raise ValueError(f"unknown color space {space!r} in {text!r}; expected one of {sorted(COLOR_SPACES)}")
        tokens, alpha = _split(rest, text, 3)
        a, b, c = (_number(token, 1.0, text) for token in tokens)
        rgb = RGB_SPACES[space]((a, b, c))
        source: tuple[str, Triple] | None = (CSS_SPACE_NAMES.get(space, space), (a, b, c))
    else:
        size, convert = FUNCTIONS[kind]
        tokens, alpha = _split(body, text, size)
        if kind in LEGACY_UNIFORM and "," in body and len({t.endswith("%") for t in tokens}) != 1:
            raise ValueError(f"mixed number and percent channels: {text!r}")
        rgb = convert(tokens, text)
        source = (kind, _lab_values(kind, tokens, text)) if kind in CSS_FUNCTIONS else None
    if source is not None:
        return Color._single(source[1], _alpha(alpha, text), css_space(source[0]))
    r, g, b = (min(max(c, 0.0), 1.0) for c in rgb)
    return Color(r, g, b, _alpha(alpha, text))


def icc_parts(spec: str) -> tuple[str, list[float]]:
    """The profile name and values of ``icc-color(name, v1, v2, ...)``."""
    inner = spec[spec.index("(") + 1:spec.rindex(")")]
    name, *values = inner.replace(",", " ").split()
    try:
        return name, [float(value) for value in values]
    except ValueError:
        raise ValueError(f"invalid icc-color values in {spec!r}") from None


def profiled_color(text: str, profiles: Mapping[str, Any]) -> Color:
    """*text* as a colour, its ``icc-color(name, ...)`` read as device values of ``profiles[name]`` when given."""
    from .color import Color, parse_color

    source = text.strip()
    match = ICC_RE.search(source)
    spec = match.group(1) if match else source if source.lower().startswith(ICC_FUNCTION) else None
    if spec is not None:
        name, values = icc_parts(spec)
        if name in profiles:
            space = space_of(None, profiles[name])
            if len(values) != space.size:
                raise ValueError(f"profile {str(space)!r} has {space.size} channels ({', '.join(space.channels)}), "
                                 f"got {len(values)}")
            return Color._single(values, None, space)
    return parse_color(text)
