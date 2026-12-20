"""Every CSS named color as a :class:`~svgwriter.Color`: ``svg.colors.tomato``, ``svg.colors.rebeccapurple``.

The names are the CSS color keywords (the 147 of SVG 1.1 and ``rebeccapurple``), in lower case. Each answers with
the same immutable color the string form gives, so ``fill=svg.colors.tomato`` and ``fill="tomato"`` write the same
file; the catalog is for completion, previews and arithmetic (``svg.colors.tomato.lighten(0.2)``).

Two catalogs browse the color registries: ``svg.colors.spaces``, the color spaces every ``space=`` takes, and
``svg.colors.profiles``, the ICC profiles every ``profile=`` and ``icc=`` takes by name. Add to them through
``svg.registry.color_space`` and ``svg.registry.profile``.

A :class:`Ramp` places colors along a line of values (``svg.colors.Ramp(["navy", "gold"], stops=[-10, 30])``);
``ramp.at(values)`` reads it, ``ramp.gradient()`` draws it, and ``svg.colors.ramps`` browses the registered ones,
the built-in colormaps (``svg.colors.ramps.viridis``) among them. Add to them through ``svg.registry.ramp``.

Examples
--------
>>> import svgwriter as svg
>>> svg.colors.tomato.hex, svg.colors.rebeccapurple.hex
('#ff6347', '#663399')
>>> svg.colors.list()[:3]
['aliceblue', 'antiquewhite', 'aqua']
>>> svg.colors.tomato is svg.colors.get("tomato")
True
"""

from __future__ import annotations

import builtins
import difflib
from typing import TYPE_CHECKING, Any

from ..._internal._errors import UnknownNameError
from ..._internal._registry import Catalog
from ...model.color import NAMED_COLORS, PROFILES, SPACES, Color, as_color, convert_array, parse_color
from ...model.color.ramp import RAMP_REGISTRY, Ramp

__all__ = ["Ramp", "as_color", "convert_array", "get", "list", "profiles", "ramps", "spaces", "swatches"]

spaces: Catalog[Any] = Catalog(SPACES)
"""Every color space by name, built-in and registered (``svg.colors.spaces.oklch``); add one with
``svg.registry.color_space``."""
profiles: Catalog[Any] = Catalog(PROFILES)
"""Every ICC profile by name, each answered as a loaded ``lcms2.Profile``; add one with ``svg.registry.profile``."""
ramps: Catalog[Ramp] = Catalog(RAMP_REGISTRY)
"""Every ramp by name, the built-in colormaps among them (``svg.colors.ramps.viridis``); add one with
``svg.registry.ramp``."""

if TYPE_CHECKING:
    aliceblue: Color
    antiquewhite: Color
    aqua: Color
    aquamarine: Color
    azure: Color
    beige: Color
    bisque: Color
    black: Color
    blanchedalmond: Color
    blue: Color
    blueviolet: Color
    brown: Color
    burlywood: Color
    cadetblue: Color
    chartreuse: Color
    chocolate: Color
    coral: Color
    cornflowerblue: Color
    cornsilk: Color
    crimson: Color
    cyan: Color
    darkblue: Color
    darkcyan: Color
    darkgoldenrod: Color
    darkgray: Color
    darkgreen: Color
    darkgrey: Color
    darkkhaki: Color
    darkmagenta: Color
    darkolivegreen: Color
    darkorange: Color
    darkorchid: Color
    darkred: Color
    darksalmon: Color
    darkseagreen: Color
    darkslateblue: Color
    darkslategray: Color
    darkslategrey: Color
    darkturquoise: Color
    darkviolet: Color
    deeppink: Color
    deepskyblue: Color
    dimgray: Color
    dimgrey: Color
    dodgerblue: Color
    firebrick: Color
    floralwhite: Color
    forestgreen: Color
    fuchsia: Color
    gainsboro: Color
    ghostwhite: Color
    gold: Color
    goldenrod: Color
    gray: Color
    green: Color
    greenyellow: Color
    grey: Color
    honeydew: Color
    hotpink: Color
    indianred: Color
    indigo: Color
    ivory: Color
    khaki: Color
    lavender: Color
    lavenderblush: Color
    lawngreen: Color
    lemonchiffon: Color
    lightblue: Color
    lightcoral: Color
    lightcyan: Color
    lightgoldenrodyellow: Color
    lightgray: Color
    lightgreen: Color
    lightgrey: Color
    lightpink: Color
    lightsalmon: Color
    lightseagreen: Color
    lightskyblue: Color
    lightslategray: Color
    lightslategrey: Color
    lightsteelblue: Color
    lightyellow: Color
    lime: Color
    limegreen: Color
    linen: Color
    magenta: Color
    maroon: Color
    mediumaquamarine: Color
    mediumblue: Color
    mediumorchid: Color
    mediumpurple: Color
    mediumseagreen: Color
    mediumslateblue: Color
    mediumspringgreen: Color
    mediumturquoise: Color
    mediumvioletred: Color
    midnightblue: Color
    mintcream: Color
    mistyrose: Color
    moccasin: Color
    navajowhite: Color
    navy: Color
    oldlace: Color
    olive: Color
    olivedrab: Color
    orange: Color
    orangered: Color
    orchid: Color
    palegoldenrod: Color
    palegreen: Color
    paleturquoise: Color
    palevioletred: Color
    papayawhip: Color
    peachpuff: Color
    peru: Color
    pink: Color
    plum: Color
    powderblue: Color
    purple: Color
    rebeccapurple: Color
    red: Color
    rosybrown: Color
    royalblue: Color
    saddlebrown: Color
    salmon: Color
    sandybrown: Color
    seagreen: Color
    seashell: Color
    sienna: Color
    silver: Color
    skyblue: Color
    slateblue: Color
    slategray: Color
    slategrey: Color
    snow: Color
    springgreen: Color
    steelblue: Color
    tan: Color
    teal: Color
    thistle: Color
    tomato: Color
    turquoise: Color
    violet: Color
    wheat: Color
    white: Color
    whitesmoke: Color
    yellow: Color
    yellowgreen: Color

_cache: dict[str, Color] = {}


def _names() -> builtins.list[str]:
    return sorted(NAMED_COLORS)


def list() -> builtins.list[str]:
    """Every color name, alphabetically.

    Returns
    -------
    list of str
        The names.

    Examples
    --------
    >>> import svgwriter as svg
    >>> len(svg.colors.list()), "rebeccapurple" in svg.colors.list()
    (148, True)
    """
    return _names()


def get(name: str) -> Color:
    """The color called *name*; the lookup behind ``svg.colors.<name>``, for names held in a variable.

    Parameters
    ----------
    name : str
        A CSS color keyword, any case.

    Returns
    -------
    Color
        The color, carrying its name.

    Raises
    ------
    UnknownNameError
        If there is no such color; the message suggests the closest names.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.colors.get("Tomato").name
    'tomato'
    """
    key = name.lower()
    found = _cache.get(key)
    if found is None:
        if key not in NAMED_COLORS:
            close = difflib.get_close_matches(key, NAMED_COLORS, n=3)
            hint = f"; did you mean {' or '.join(map(repr, close))}?" if close else ""
            raise UnknownNameError(f"unknown color {name!r}{hint}")
        found = _cache[key] = parse_color(key)
    return found


def swatches(columns: int = 6) -> Any:
    """A sheet of every named color with its name, as a document (``doc.add(svg.colors.swatches())``).

    Parameters
    ----------
    columns : int, optional
        Swatches per row. Defaults to 6.

    Returns
    -------
    Document
        The sheet.

    Examples
    --------
    >>> import svgwriter as svg
    >>> sheet = svg.colors.swatches()
    >>> sheet.to_string().count("<rect")
    148
    """
    from ...document import Document

    names = _names()
    cell_width, cell_height, gap = 120, 34, 8
    rows = -(-len(names) // columns)
    doc = Document(columns * (cell_width + gap) + gap, rows * (cell_height + gap) + gap)
    for index, name in enumerate(names):
        row, column = divmod(index, columns)
        x, y = gap + column * (cell_width + gap), gap + row * (cell_height + gap)
        doc.rect(x, y, cell_width, 20, fill=get(name), stroke="#00000022")
        doc.text(name, x=x, y=y + 31, font_size=10).as_role("text")
    return doc


def __getattr__(name: str) -> Color:
    if name.startswith("_"):
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    return get(name)


def __dir__() -> builtins.list[str]:
    return sorted({*__all__, *_names()})
