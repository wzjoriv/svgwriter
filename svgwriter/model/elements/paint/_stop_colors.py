"""
Gradient stops from a 1-D colour array, and sampling a gradient's colour at positions along it.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, cast

import numpy as np

if TYPE_CHECKING:
    from ....types import ArrayLike
    from ...color import Color
    from ._servers import Stop

__all__ = ["sample_stops", "stops_from_colors"]

LINEAR_RGB = "linearRGB"
"""The ``color-interpolation`` value that blends gradient stops in linear light."""


def _stop_list(colors: Color) -> Color:
    if not colors.shape:
        raise ValueError("a gradient needs at least two stops; pass a 1-D Color of two or more colors")
    if len(colors.shape) > 1:
        raise ValueError(f"gradient stops need a 1-D Color, got shape {colors.shape}")
    if colors.channels.shape[0] < 2:
        raise ValueError("a gradient needs at least two stops")
    return colors


def stops_from_colors(colors: Color, offsets: ArrayLike | None = None) -> list[Stop]:
    """One :class:`Stop` per colour of a 1-D colour array, evenly spaced unless *offsets* are given.

    Alpha becomes ``stop-opacity`` on each stop.
    """
    from ._servers import Stop

    count = _stop_list(colors).channels.shape[0]
    places = np.linspace(0.0, 1.0, count) if offsets is None else np.asarray(offsets, dtype=float)
    if places.shape != (count,):
        raise ValueError(f"offsets needs one value per stop ({count}), got shape {places.shape}")
    stops = []
    for place, color in zip(places.tolist(), cast("list[Color]", list(colors)), strict=True):
        opacity = color.a if colors.has_alpha else None
        stops.append(Stop(place, color.opaque, opacity))
    return stops


def evenly(colors: Sequence[Any], offsets: ArrayLike | None) -> list[float]:
    """Offsets for a list of colours: evenly spaced, or *offsets* checked against their count."""
    count = len(colors)
    if offsets is None:
        last = max(count - 1, 1)
        return [index / last for index in range(count)]
    places = np.asarray(offsets, dtype=float)
    if places.shape != (count,):
        raise ValueError(f"offsets needs one value per stop ({count}), got shape {places.shape}")
    return places.tolist()


def sample_stops(stops: Sequence[Stop], t: ArrayLike, interpolation: str | None) -> Color:
    """The colour of a gradient with *stops* at fractions *t*, padded beyond the ends as ``spreadMethod="pad"``.

    Offsets are clamped into ``0..1`` and made non-decreasing as SVG specifies; channels and opacity are
    blended straight (not premultiplied) in sRGB, or in linear light when *interpolation* is ``linearRGB``.
    Stops all in one ink or profile space blend their inks linearly, as a press shading does, and stay there.
    """
    from ...color import Color, as_color

    if len(stops) < 1:
        raise ValueError("the gradient has no stops to sample")
    colors = [as_color(stop.get("stop-color", "black")) for stop in stops]
    device = colors[0].space if colors[0].space.device and all(c.space == colors[0].space for c in colors) else None
    space: Any = device or ("srgb-linear" if interpolation == LINEAR_RGB else "srgb")
    offsets = np.maximum.accumulate(np.clip([float(stop.get("offset", 0)) for stop in stops], 0.0, 1.0))
    opacity = np.array([color.a * float(stop.get("stop-opacity", 1.0)) for color, stop in zip(colors, stops,
                                                                                                strict=True)])
    channels = np.array([color.to(space).channels for color in colors])
    where = np.clip(np.asarray(t, dtype=float), 0.0, 1.0)
    index = np.clip(np.searchsorted(offsets, where, side="right") - 1, 0, max(len(stops) - 2, 0))
    following = np.minimum(index + 1, len(stops) - 1)
    width = offsets[following] - offsets[index]
    safe = np.where(width > 0, width, 1.0)
    weight = np.where(width > 0, (where - offsets[index]) / safe, (where >= offsets[following]).astype(float))
    weight = np.clip(weight, 0.0, 1.0)
    mixed = channels[index] + (channels[following] - channels[index]) * weight[..., None]
    alpha = opacity[index] + (opacity[following] - opacity[index]) * weight
    found = Color(mixed, space, alpha=float(alpha) if np.ndim(where) == 0 else alpha if (alpha != 1).any() else None)
    return found if device else found.to("srgb")
