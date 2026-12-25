"""
Map furniture: the scale bar, the north arrow and the legend, as components styled by the theme's map roles.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any, Literal

from ..._internal._component import component
from ..._internal._roles import themed_role
from ...model.elements import Element, Group
from ...model.elements.shapes import Circle, Line, Path, Rect
from ...model.elements.text import Text
from ...model.theme.roles import as_role_name
from ._constants import FURNITURE_LIGHT_ROLE, FURNITURE_ROLE, NICE_STEPS, PANEL_ROLE, TEXT_ROLE

if TYPE_CHECKING:
    from ...types import LegendEntries

__all__ = ["Legend", "NorthArrow", "ScaleBar", "nice_distance"]

Units = Literal["metric", "imperial"]
_BAR = 4.0
_GAP = 3.0
_SWATCH = (14.0, 9.0)
_PAD = 6.0
_UNITS = {"metric": (("m", 1.0), ("km", 1000.0)), "imperial": (("ft", 0.3048), ("mi", 1609.344))}


def nice_distance(meters: float, units: Units = "metric") -> tuple[float, str, float]:
    """The round distance at most *meters* long: 1, 2, 2.5 or 5 times a power of ten, in a fitting unit.

    Parameters
    ----------
    meters : float
        The longest distance wanted, in meters.
    units : {"metric", "imperial"}, optional
        Meters and kilometers, or feet and miles. Defaults to ``"metric"``.

    Returns
    -------
    tuple of (float, str, float)
        The distance in its unit, the unit (``"m"``, ``"km"``, ``"ft"`` or ``"mi"``) and the distance in meters.

    Raises
    ------
    ValueError
        If *meters* is not positive or *units* is unknown.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.geo.nice_distance(730)
    (500.0, 'm', 500.0)
    >>> svg.geo.nice_distance(2600)
    (2.5, 'km', 2500.0)
    """
    if not meters > 0:
        raise ValueError(f"a scale bar needs a positive distance, not {meters!r}")
    if units not in _UNITS:
        raise ValueError(f"units must be 'metric' or 'imperial', not {units!r}")
    (small, small_size), (large, large_size) = _UNITS[units]
    name, size = (large, large_size) if meters >= large_size else (small, small_size)
    value = meters / size
    power = 10.0 ** math.floor(math.log10(value))
    lead = max((step for step in NICE_STEPS if step * power <= value * (1 + 1e-9)), default=1.0)
    rounded = lead * power
    return rounded, name, rounded * size


@component("geo.scale_bar", category="geo", preview={"distance": 500, "unit": "m", "size": 120})
class ScaleBar(Group):
    """A scale bar: a bar of alternating blocks as long as a ground distance, labelled at its ends.

    ``map.scale_bar()`` makes one at a round length and places it on the map; build one directly to place it
    yourself.

    Parameters
    ----------
    distance : float, optional
        The ground distance the bar stands for, in `unit`. Defaults to 1.
    unit : str, optional
        The unit written after the distance (``"m"``, ``"km"``, ``"ft"``, ``"mi"``). Defaults to ``"km"``.
    size : float, optional
        The bar's length in user units. Defaults to 100.
    segments : int, optional
        Alternating blocks along the bar. Defaults to 4.
    **attributes
        Attributes of the scale bar's group.

    Notes
    -----
    A component (``geo.scale_bar``) whose parts are ``bar`` (blocks in the ``map.furniture`` and
    ``map.furniture.light`` roles) and ``labels`` (``map.text``).

    Examples
    --------
    >>> import svgwriter as svg
    >>> bar = svg.geo.ScaleBar(500, "m", size=120)
    >>> [text.text_content for text in bar.parts.labels]
    ['0', '500 m']
    """

    distance: float
    unit: str
    size: float
    segments: int

    def __init__(self, distance: float = 1.0, unit: str = "km", *, size: float = 100.0, segments: int = 4,
                 **attributes: Any) -> None:
        super().__init__(**attributes)
        self.distance, self.unit, self.size, self.segments = distance, unit, size, segments

    def draw(self) -> dict[str, Element]:
        """The blocks and the end labels.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Raises
        ------
        ValueError
            If `segments` is below 1 or `size` is not positive.

        Examples
        --------
        >>> import svgwriter as svg
        >>> scale_bar = svg.geo.ScaleBar()
        >>> list(scale_bar.draw())
        ['bar', 'labels']
        """
        count, size = int(self.segments), float(self.size)
        if count < 1 or not size > 0:
            raise ValueError(f"a scale bar needs segments >= 1 and a positive size, not {count} and {size}")
        step = size / count
        bar = Group(*(themed_role(Rect(index * step, 0, step, _BAR, stroke_width=0.6),
                                  FURNITURE_ROLE if index % 2 == 0 else FURNITURE_LIGHT_ROLE, ("stroke_width",))
                      for index in range(count)))
        labels = Group(_text("0", 0, -_GAP, "middle"),
                       _text(f"{_number(float(self.distance))} {self.unit}", size, -_GAP, "middle"))
        return {"bar": bar, "labels": labels}


@component("geo.north_arrow", category="geo")
class NorthArrow(Group):
    """A north arrow: a split arrowhead with an N above it, turned to point north.

    Parameters
    ----------
    size : float, optional
        Height of the arrowhead in user units. Defaults to 22.
    angle : float, optional
        Degrees clockwise from up to north (a map whose north is not straight up). Defaults to 0.
    **attributes
        Attributes of the arrow's group.

    Notes
    -----
    A component (``geo.north_arrow``) whose parts are ``arrow`` (``map.furniture`` and ``map.furniture.light``)
    and ``letter`` (``map.text``).

    Examples
    --------
    >>> import svgwriter as svg
    >>> north_arrow = svg.geo.NorthArrow()
    >>> north_arrow.parts.letter.text_content
    'N'
    """

    size: float
    angle: float

    def __init__(self, size: float = 22.0, *, angle: float = 0.0, **attributes: Any) -> None:
        super().__init__(**attributes)
        self.size, self.angle = size, angle

    def draw(self) -> dict[str, Element]:
        """The arrowhead and the letter.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> north_arrow = svg.geo.NorthArrow()
        >>> list(north_arrow.draw())
        ['arrow', 'letter']
        """
        size = float(self.size)
        half, notch = size * 0.32, size * 0.72
        left = themed_role(Path(f"M0 0 L{-half} {size} L0 {notch} Z", stroke_width=0.8), FURNITURE_ROLE,
                           ("stroke_width",))
        right = themed_role(Path(f"M0 0 L{half} {size} L0 {notch} Z", stroke_width=0.8), FURNITURE_LIGHT_ROLE,
                            ("stroke_width",))
        arrow = Group(left, right)
        letter = _text("N", 0, -_GAP, "middle")
        if self.angle:
            for part in (arrow, letter):
                part.rotate(float(self.angle), about=(0, size / 2))
        return {"arrow": arrow, "letter": letter}


@component("geo.legend", category="geo", preview={"entries": [("Water", "map.water", "area"),
                                                             ("Park", "map.park", "area"),
                                                             ("Main road", "map.road.major", "line")]})
class Legend(Group):
    """A map's key: a swatch in each role's look and its name, on a light panel.

    ``map.legend()`` lists what the map draws; build one directly for a key of your own.

    Parameters
    ----------
    entries : list of (str, str or Role, str)
        Each entry's name, theme role (by name or as a :class:`~svgwriter.model.theme.Role`) and swatch kind: ``"area"`` (a filled box), ``"line"`` or ``"point"``.
    **attributes
        Attributes of the legend's group.

    Raises
    ------
    ValueError
        If there are no entries or a swatch kind is unknown (raised when drawn).

    Notes
    -----
    A component (``geo.legend``) whose parts are ``panel`` (``map.panel``), ``swatches`` and ``names``
    (``map.text``).

    Examples
    --------
    >>> import svgwriter as svg
    >>> key = svg.geo.Legend([("Water", "map.water", "area"), ("Route", "map.route", "line")])
    >>> [name.text_content for name in key.parts.names]
    ['Water', 'Route']
    """

    entries: list[list[str]]

    def __init__(self, entries: LegendEntries = (), **attributes: Any) -> None:
        super().__init__(**attributes)
        self.entries = [[name, as_role_name(role), swatch] for name, role, swatch in entries]

    def draw(self) -> dict[str, Element]:
        """The panel, the swatches and the names.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Raises
        ------
        ValueError
            If there are no entries or a swatch kind is unknown.

        Examples
        --------
        >>> import svgwriter as svg
        >>> legend = svg.geo.Legend([("Park", "map.park", "area")])
        >>> list(legend.draw())
        ['panel', 'swatches', 'names']
        """
        from ...model.theme.theme import Theme, role_font
        from ...ops._text_ops import text_width

        if not self.entries:
            raise ValueError("a legend needs entries: (name, role, 'area' | 'line' | 'point')")
        size = role_font(Theme.current(), TEXT_ROLE)[1]
        step = size * 1.6
        swatches, names, widest = Group(), Group(), 0.0
        for index, (name, role, kind) in enumerate(self.entries):
            y = _PAD + step * index + step / 2
            swatches.add(_swatch(str(kind), str(role), _PAD, y))
            names.add(_text(str(name), _PAD + _SWATCH[0] + _GAP * 2, y + size * 0.35, "start"))
            widest = max(widest, text_width(str(name), role=TEXT_ROLE))
        width = _PAD * 2 + _SWATCH[0] + _GAP * 2 + widest
        height = _PAD * 2 + step * len(self.entries)
        panel = themed_role(Rect(0, 0, width, height), PANEL_ROLE)
        return {"panel": panel, "swatches": swatches, "names": names}


def _swatch(kind: str, role: str, x: float, y: float) -> Element:
    width, height = _SWATCH
    if kind == "area":
        return themed_role(Rect(x, y - height / 2, width, height), role)
    if kind == "line":
        line = themed_role(Line(x, y, x + width, y), role)
        if not role.startswith("map.road.") or role == "map.road.path":
            return line
        from ...model.theme.theme import Theme

        theme = Theme.current()
        core = float(str(theme.style(role).get("stroke-width", 1.0)).removesuffix("px"))
        edge = core + 2 * theme.dimension("map.road_casing")
        return Group(themed_role(Line(x, y, x + width, y, style={"stroke-width": edge}), "map.road.casing"), line)
    if kind == "point":
        return themed_role(Circle(x + width / 2, y, height / 2.4), role)
    raise ValueError(f"unknown legend swatch {kind!r}: use 'area', 'line' or 'point'")


def _text(content: str, x: float, y: float, anchor: Literal["start", "middle", "end"]) -> Text:
    return themed_role(Text(content, x=x, y=y, text_anchor=None if anchor == "start" else anchor), TEXT_ROLE)


def _number(value: float) -> str:
    return f"{value:g}"
