"""
Stop building for gradients: ``add_stop``, ``from_colors`` and ``from_stops``.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import TYPE_CHECKING, Any

from ...._internal._typing import Opacity, Self
from ...pathdata.data import BBox

if TYPE_CHECKING:
    from ....types import ArrayLike, ColorLike, StopSpec
    from ...color import Color
    from ._servers import Stop

__all__ = ["GradientStops"]


if TYPE_CHECKING:
    from ..core import Container

    _Host = Container[Stop]
else:
    _Host = object


class GradientStops(_Host):
    """Adding stops and building gradients from colors; mixed into :class:`~svgwriter.model.elements.Gradient`."""

    __slots__ = ()

    def _units_bbox(self, units_attribute: str) -> BBox | None:
        if str(self.get(units_attribute, "objectBoundingBox")) == "objectBoundingBox":
            return BBox(0.0, 0.0, 1.0, 1.0)
        return None

    def add_stop(self, offset: float, color: ColorLike, opacity: Opacity | None = None, **kwargs: Any) -> Stop:
        """Append a color stop and return it.

        Parameters
        ----------
        offset : float
            Position along the gradient vector, 0 to 1.
        color : Color or str
            The stop color.
        opacity : float, optional
            The stop opacity. Defaults to None.
        **kwargs
            Further attributes of the :class:`Stop`.

        Returns
        -------
        Stop
            The new stop, already a child of the gradient.

        Examples
        --------
        >>> from svgwriter.model.elements.paint import LinearGradient
        >>> g = LinearGradient()
        >>> _ = g.add_stop(0, "red")
        >>> str(g)
        '<linearGradient><stop offset="0" stop-color="red"/></linearGradient>'
        """
        from ._servers import Stop

        return self.add(Stop(offset, color, opacity, **kwargs))

    def at(self, t: ArrayLike) -> Color:
        """The gradient's color at fractions along it, such as to use the gradient as a color map.

        Parameters
        ----------
        t : float or array-like
            Positions from 0 (first stop) to 1 (last stop); values outside are padded with the end
            colors, as ``spreadMethod="pad"`` does.

        Returns
        -------
        Color
            One color shaped like `t` (``()`` for a number), in sRGB. Stop offsets are clamped and
            ordered as SVG specifies, ``stop-opacity`` becomes alpha, and colors blend straight
            (not premultiplied) in sRGB, or in linear light when ``color-interpolation`` is
            ``linearRGB``. Stops all in one CMYK or profile space blend their inks linearly, as a
            press shading does, and the result stays in that space.

        Raises
        ------
        ValueError
            If the gradient has no stops.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> heat = svg.LinearGradient.from_colors(svg.Color(["black", "red", "yellow"]))
        >>> heat.at(0.25).hex, heat.at([0.0, 1.0]).hex.tolist()
        ('#800000', ['#000000', '#ffff00'])
        >>> svg.Image(heat.at(np.random.default_rng(0).random((4, 6)))).pixels.shape
        (4, 6)
        """
        from ._stop_colors import sample_stops

        return sample_stops(list(self), t, self.get("color-interpolation"))  # type: ignore[arg-type]

    @classmethod
    def from_colors(cls, colors: Sequence[ColorLike] | Color, offsets: ArrayLike | None = None,
                    **kwargs: Any) -> Self:
        """Create a gradient with one stop per color.

        Parameters
        ----------
        colors : sequence of Color or str, or Color
            One color per stop, or a 1-D :class:`~svgwriter.Color` of two or more colors whose
            alpha becomes ``stop-opacity``.
        offsets : array-like, optional
            One offset per color, from 0 to 1. Defaults to None: evenly spaced from 0 to 1.
        **kwargs
            Attributes of the gradient.

        Returns
        -------
        Gradient
            A new gradient of the calling class.

        Examples
        --------
        >>> from svgwriter.model.elements.paint import LinearGradient
        >>> g = LinearGradient.from_colors(["red", "blue"])
        >>> [s.get("offset") for s in g]
        [0.0, 1.0]
        >>> import svgwriter as svg
        >>> g = LinearGradient.from_colors(svg.Color(["red", "blue"], alpha=[1, 0.5]), offsets=[0.2, 0.8])
        >>> [(s.get("offset"), s.get("stop-opacity")) for s in g]
        [(0.2, 1.0), (0.8, 0.5)]
        """
        from ...color import Color
        from ._stop_colors import evenly, stops_from_colors

        if isinstance(colors, tuple) and len(colors) == 1 and isinstance(colors[0], Color) and colors[0].shape:
            colors = colors[0]
        if isinstance(colors, Color):
            return cls(*stops_from_colors(colors, offsets), **kwargs)
        gradient = cls(**kwargs)
        for place, color in zip(evenly(colors, offsets), colors, strict=True):
            gradient.add_stop(place, color)
        return gradient

    @classmethod
    def from_stops(cls, stops: Iterable[StopSpec], **kwargs: Any) -> Self:
        """Create a gradient from ``(offset, color)`` or ``(offset, color, opacity)`` tuples.

        Parameters
        ----------
        stops : iterable of tuple
            Stop specifications.
        **kwargs
            Attributes of the gradient.

        Returns
        -------
        Gradient
            A new gradient of the calling class.

        Examples
        --------
        >>> from svgwriter.model.elements.paint import LinearGradient
        >>> g = LinearGradient.from_stops([(0, "red"), (1, "blue", 0.5)])
        >>> len(g), g[1].get("stop-opacity")
        (2, 0.5)
        """
        gradient = cls(**kwargs)
        for spec in stops:
            if len(spec) == 3:
                gradient.add_stop(spec[0], spec[1], spec[2])
            else:
                gradient.add_stop(spec[0], spec[1])
        return gradient
