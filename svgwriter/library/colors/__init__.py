"""Every CSS named color as a :class:`~svgwriter.Color`: ``svg.colors.tomato``, ``svg.colors.rebeccapurple``.

The names are the CSS color keywords (the 147 of SVG 1.1 and ``rebeccapurple``), in lower case. Each answers with
the same immutable color the string form gives, so ``fill=svg.colors.tomato`` and ``fill="tomato"`` write the same
file; the catalog is for completion, previews and arithmetic (``svg.colors.tomato.lighten(0.2)``).

Two catalogs browse the color registries: ``svg.colors.spaces``, the color spaces every ``space=`` takes, and
``svg.colors.profiles``, the ICC profiles every ``profile=`` and ``icc=`` takes by name. Add to them through
``svg.registry.color_space`` and ``svg.registry.profile``.

A :class:`Colormap` places colors along a line of values (``svg.colors.Colormap(["navy", "gold"], stops=[-10, 30])``);
``colormap.at(values)`` reads it, ``colormap.gradient()`` draws it, and ``svg.colors.colormaps`` browses the registered ones,
the built-in colormaps (``svg.colors.colormaps.viridis``) among them. Add to them through ``svg.registry.colormap``.

:func:`to_cube` writes a color grading look as a ``.cube`` 3D LUT, which ``image.grade`` applies.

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
from collections.abc import Callable
from os import PathLike
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, overload

from ..._internal._color._icc_constants import CUBE_SIZE
from ..._internal._errors import UnknownMemberError, UnknownNameError
from ..._internal._messages import suggest
from ..._internal._registry import Catalog
from ...model.color import NAMED_COLORS, PROFILES, SPACES, Color, as_color, convert_array, parse_color
from ...model.color.colormap import COLORMAP_REGISTRY, Colormap

__all__ = ["Colormap", "as_color", "convert_array", "get", "list", "profiles", "colormaps", "spaces", "swatches", "to_cube"]

spaces: Catalog[Any] = Catalog(SPACES)
"""Every color space by name, built-in and registered (``svg.colors.spaces.oklch``); add one with
``svg.registry.color_space``."""
profiles: Catalog[Any] = Catalog(PROFILES)
"""Every ICC profile by name, each answered as a loaded ``lcms2.Profile``; add one with ``svg.registry.profile``."""
colormaps: Catalog[Colormap] = Catalog(COLORMAP_REGISTRY)
"""Every colormap by name, the built-in colormaps among them (``svg.colors.colormaps.viridis``); add one with
``svg.registry.colormap``."""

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
            raise UnknownNameError(f"unknown color {name!r}{suggest(key, NAMED_COLORS)}")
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


@overload
def to_cube(look: Callable[[Color], Any] | Any, path: None = None, *, size: int = CUBE_SIZE,
            title: str | None = None) -> str: ...
@overload
def to_cube(look: Callable[[Color], Any] | Any, path: str | PathLike[str], *, size: int = CUBE_SIZE,
            title: str | None = None) -> Path: ...
def to_cube(look: Callable[[Color], Any] | Any, path: str | PathLike[str] | None = None, *, size: int = CUBE_SIZE,
            title: str | None = None) -> Path | str:
    """Write a color grading look as a ``.cube`` 3D LUT, for image editors and :meth:`Image.grade`.

    The look is sampled on a ``size`` cubed grid of sRGB colors; results are clipped to ``0..1``.

    Parameters
    ----------
    look : callable, str, os.PathLike, bytes or lcms2.Profile
        A function taking a :class:`~svgwriter.Color` array and returning the graded colors (a
        Color in any space, or sRGB values ``(..., 3)``), or an existing look (a ``.cube`` file,
        an RGB device link or a registered profile name), resampled at *size*.
    path : str or os.PathLike, optional
        The file to write. Defaults to None, which returns the text instead.
    size : int, optional
        Grid points per axis, 2 to 65; 17, 33 and 65 are usual. Defaults to 33.
    title : str, optional
        The ``TITLE`` line, shown by editors as the look's name. Defaults to None, no title.

    Returns
    -------
    pathlib.Path or str
        The path written, or the ``.cube`` text when *path* is None.

    Raises
    ------
    ValueError
        If *size* is outside 2..65, the function does not return one color per color, or the
        look is a profile that is not RGB to RGB.

    See Also
    --------
    svgwriter.Image.grade : Apply a look to an image.

    Examples
    --------
    >>> import svgwriter as svg
    >>> text = svg.colors.to_cube(lambda c: c.mix("orange", 0.15), size=17, title="Warm")
    >>> text.splitlines()[:2]
    ['TITLE "Warm"', 'LUT_3D_SIZE 17']
    >>> len(text.splitlines())
    4915
    """
    from ...model.color import cube_text

    text = cube_text(look, size, title)
    if path is None:
        return text
    target = Path(path)
    target.write_text(text, encoding="utf-8")
    return target


_RENAMED: Final = {"Ramp": "use svg.colors.Colormap", "ramps": "use svg.colors.colormaps"}
"""Former names and what replaced them, for the error naming the new one."""


def __getattr__(name: str) -> Color:
    if name in _RENAMED:
        raise AttributeError(f"svg.colors.{name} is gone; {_RENAMED[name]}", name=name)
    if name.startswith("_"):
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    try:
        return get(name)
    except UnknownNameError as error:
        raise UnknownMemberError(str(error)) from None


def __dir__() -> builtins.list[str]:
    return sorted({*__all__, *_names()})
