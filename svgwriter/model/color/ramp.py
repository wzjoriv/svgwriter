"""
Color ramps: colors placed along a line of values, read anywhere between them and drawn as gradients.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from ..._internal._lazy import lazy_numpy
from ..._internal._pictured import Pictured
from ..._internal._registry import Registry
from ._constants import RAMP_PREVIEW, RAMP_SAMPLES, RAMP_SPACE, RAMPS, STOP_DECIMALS
from .color import Color, as_color

if TYPE_CHECKING:
    import numpy as np

    from ...types import ArrayLike, ColorLike, ColorSpaceName
    from ..elements import LinearGradient
else:
    np = lazy_numpy(globals())

__all__ = ["RAMP_REGISTRY", "Ramp", "RampLike", "as_ramp", "direction"]

RampLike = Any
"""What takes a ramp: a :class:`Ramp`, the name of a registered one or a sequence of two or more colors."""


class Ramp(Pictured):
    """Colors placed along a line of values, blended in a color space between them.

    A ramp maps numbers to colors: :meth:`at` reads it at any value, :meth:`gradient` draws it as a
    ``<linearGradient>``, ``svg.batch.colormap`` colors data with it and ``svg.charts.ColorBar`` shows its key.
    The built-in colormaps are ramps (``svg.colors.ramps.viridis``); register your own with
    ``svg.registry.ramp``.

    Parameters
    ----------
    colors : sequence of color
        Two or more colors, first to last.
    stops : sequence of float, optional
        Where each color sits, in any units (temperatures, heights), increasing; two equal stops make a hard
        edge. Defaults to None: evenly spaced from 0 to 1.
    space : str, optional
        The color space blended in, by its ``mix`` name. Defaults to ``"oklch"``, which keeps the blend vivid and
        perceptually even.
    name : str, optional
        The name it registers under. Defaults to None.

    Raises
    ------
    ValueError
        If there are fewer than two colors, *stops* does not give one stop per color or decreases.

    See Also
    --------
    svgwriter.batch.colormap : Colors for data from a ramp.
    svgwriter.charts.ColorBar : The key of a ramp beside a chart or map.

    Examples
    --------
    >>> import svgwriter as svg
    >>> heat = svg.colors.Ramp(["navy", "gold", "red"], stops=[-10, 20, 35])
    >>> heat.at(20).hex
    '#ffd700'
    >>> [color.hex for color in heat.at([-10, 35])]
    ['#000080', '#ff0000']
    >>> heat.domain
    (-10.0, 35.0)
    """

    __slots__ = ("_palette", "colors", "name", "space", "stops")

    def __init__(self, colors: Sequence[ColorLike], stops: Sequence[float] | None = None, *,
                 space: ColorSpaceName = RAMP_SPACE, name: str | None = None) -> None:
        points = tuple(as_color(color) for color in colors)
        if len(points) < 2:
            raise ValueError(f"a ramp has at least two colors, got {len(points)}")
        places = tuple(float(stop) for stop in stops) if stops is not None else tuple(
            index / (len(points) - 1) for index in range(len(points)))
        if len(places) != len(points):
            raise ValueError(f"a ramp needs one stop per color: {len(points)} colors, {len(places)} stops")
        if any(later < earlier for earlier, later in zip(places, places[1:], strict=False)) or places[0] == places[-1]:
            raise ValueError(f"ramp stops must increase from first to last, got {list(places)}")
        self.colors = points
        self.stops = places
        self.space = space
        self.name = name
        self._palette = Color(list(points))

    def __repr__(self) -> str:
        label = f"{self.name!r}, " if self.name else ""
        return f"Ramp({label}{len(self.colors)} colors, {self.domain[0]:g}..{self.domain[1]:g}, space={self.space!r})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Ramp):
            return NotImplemented
        return (self.stops, self.space, [c.hex for c in self.colors]) == (other.stops, other.space,
                                                                           [c.hex for c in other.colors])

    def __hash__(self) -> int:
        return hash((self.stops, self.space, tuple(c.hex for c in self.colors)))

    def __svgwriter__(self) -> Any:
        """The ramp as a bar filled with its gradient."""
        from ..elements import Rect

        return Rect(0, 0, RAMP_PREVIEW[0], RAMP_PREVIEW[1], rx=RAMP_PREVIEW[1] / 2, fill=self.gradient())

    @property
    def domain(self) -> tuple[float, float]:
        """The first and last stop: the values the ramp's ends stand for.

        Returns
        -------
        tuple of float
            ``(low, high)``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.colors.Ramp(["white", "black"]).domain
        (0.0, 1.0)
        """
        return self.stops[0], self.stops[-1]

    def at(self, values: ArrayLike) -> Color:
        """The colors at *values*; values beyond the ends take the end colors.

        Parameters
        ----------
        values : float or array_like
            Where to read the ramp, in the units of its stops, any shape.

        Returns
        -------
        Color
            One color for a number, else a color array of the shape of *values* (``.rgb`` gives the
            ``(..., 3)`` channels).

        Examples
        --------
        >>> import svgwriter as svg
        >>> ramp = svg.colors.Ramp(["black", "white"], space="srgb")
        >>> ramp.at(0.5).hex
        '#808080'
        >>> ramp.at([[0, 1]]).shape
        (1, 2)
        """
        data = np.asarray(values, dtype=float)
        stops = np.asarray(self.stops)
        data = np.clip(data, stops[0], stops[-1])
        index = np.clip(np.searchsorted(stops, data, side="right") - 1, 0, len(stops) - 2)
        width = stops[index + 1] - stops[index]
        weight = np.divide(data - stops[index], width, out=np.ones_like(data), where=width > 0)
        if data.ndim == 0:
            start, end = self.colors[int(index)], self.colors[int(index) + 1]
            share = float(weight)
            return start if share == 0 else end if share == 1 else start.mix(end, share, space=self.space)
        mixed = self._palette[index].mix(self._palette[index + 1], weight, space=self.space)
        exact = (weight == 0) | (weight == 1)
        if not exact.any() or mixed.space != "srgb" or self._palette.space != "srgb":
            return mixed
        stops = self._palette.rgba[np.where(weight == 1, index + 1, index)]
        return Color(np.where(exact[..., None], stops, mixed.rgba), space="srgb")

    def rescale(self, low: float, high: float) -> Ramp:
        """The same colors with the stops stretched to run from *low* to *high*.

        Parameters
        ----------
        low, high : float
            The new first and last stop.

        Returns
        -------
        Ramp
            The stretched ramp; the stops keep their relative spacing.

        Raises
        ------
        ValueError
            If *high* is not above *low*.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.colors.ramps.viridis.rescale(0, 100).domain
        (0.0, 100.0)
        """
        first, last = self.domain
        factor = (float(high) - float(low)) / (last - first)
        return Ramp(self.colors, [float(low) + (stop - first) * factor for stop in self.stops], space=self.space)

    def between(self, low: float, high: float) -> Ramp:
        """The part of the ramp from *low* to *high*, with the colors there and every stop in between.

        Parameters
        ----------
        low, high : float
            The ends of the part, in the units of the stops; values beyond the ramp take its end colors.

        Returns
        -------
        Ramp
            The part, its domain ``(low, high)``; its gradient shows just that stretch of colors.

        Raises
        ------
        ValueError
            If *high* is not above *low*.

        Examples
        --------
        >>> import svgwriter as svg
        >>> part = svg.colors.Ramp(["blue", "white", "red"]).between(0.25, 1)
        >>> part.stops
        (0.25, 0.5, 1.0)
        """
        low, high = float(low), float(high)
        inside = [index for index, stop in enumerate(self.stops) if low < stop < high]
        colors = [self.at(low), *(self.colors[index] for index in inside), self.at(high)]
        return Ramp(colors, [low, *(self.stops[index] for index in inside), high], space=self.space)

    def reverse(self) -> Ramp:
        """The ramp run backwards: the last color at the first stop.

        Returns
        -------
        Ramp
            The reversed ramp over the same domain.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.colors.Ramp(["red", "blue"]).reverse().at(0).hex
        '#0000ff'
        """
        first, last = self.domain
        return Ramp(self.colors[::-1], [first + last - stop for stop in self.stops[::-1]], space=self.space)

    def gradient(self, *, angle: float = 0.0, samples: int = RAMP_SAMPLES, **kwargs: Any) -> LinearGradient:
        """The ramp as a linear gradient across an element's box, first color at the start.

        Parameters
        ----------
        angle : float, optional
            Direction in degrees: 0 runs left to right, 90 top to bottom, -90 bottom to top. Defaults to 0.
        samples : int, optional
            Extra stops between each pair of colors, read from the ramp so a renderer's sRGB interpolation follows
            its color space; an sRGB ramp needs none. Defaults to 4.
        **kwargs
            Forwarded to :class:`~svgwriter.LinearGradient`.

        Returns
        -------
        LinearGradient
            The gradient; ``fill=ramp.gradient()`` puts it into ``<defs>``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> paint = svg.colors.Ramp(["navy", "gold"]).gradient(angle=-90)
        >>> len(paint.children), paint.get("y1")
        (6, 1.0)
        >>> len(svg.colors.Ramp(["navy", "gold"], space="srgb").gradient().children)
        2
        """
        from ..elements import LinearGradient, Stop

        count = 0 if self.space == "srgb" else max(int(samples), 0)
        first, last = self.domain
        places = []
        for start, end in zip(self.stops, self.stops[1:], strict=False):
            places.extend(start + (end - start) * step / (count + 1) for step in range(count + 1))
        places.append(last)
        colors = self.at(places)
        offsets = [round((place - first) / (last - first), STOP_DECIMALS) for place in places]
        return LinearGradient(*(Stop(offset, colors[index]) for index, offset in enumerate(offsets)),
                              **{**direction(angle), **kwargs})


def direction(angle: float) -> dict[str, float]:
    """The ``x1 y1 x2 y2`` of a bounding-box linear gradient running at *angle* degrees."""
    dx, dy = math.cos(math.radians(angle)) / 2, math.sin(math.radians(angle)) / 2
    return {"x1": round(0.5 - dx, STOP_DECIMALS), "y1": round(0.5 - dy, STOP_DECIMALS),
            "x2": round(0.5 + dx, STOP_DECIMALS), "y2": round(0.5 + dy, STOP_DECIMALS)}


class RampRegistry(Registry[Ramp]):
    """Ramps by name: the built-in colormaps and your own (``svg.registry.ramp(ramp, name="heat")``).

    Examples
    --------
    >>> import svgwriter as svg
    >>> _ = svg.registry.ramp(svg.colors.Ramp(["#08306b", "#f7fbff"]), name="ice")
    >>> svg.colors.ramps.ice.name
    'ice'
    >>> _ = svg.registry.ramp.unregister("ice")
    """

    def _prepare(self, name: str, item: Ramp) -> Ramp:
        if not isinstance(item, Ramp):
            raise TypeError(f"a ramp registers a svg.colors.Ramp, got {type(item).__name__}")
        return Ramp(item.colors, item.stops, space=item.space, name=name)


def _ramp_builtins() -> None:
    for name, colors in RAMPS.items():
        RAMP_REGISTRY._add_builtin(name, Ramp(colors, space="srgb", name=name))


RAMP_REGISTRY = RampRegistry("ramp", _ramp_builtins)
"""Every ramp by name (``svg.registry.ramp``; browsed as ``svg.colors.ramps``)."""


def as_ramp(value: RampLike) -> Ramp:
    """*value* as a ramp: a ramp itself, a registered ramp by name, or a ramp through a sequence of colors."""
    if isinstance(value, Ramp):
        return value
    if isinstance(value, str):
        return RAMP_REGISTRY.get(value)
    return Ramp(value)


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
