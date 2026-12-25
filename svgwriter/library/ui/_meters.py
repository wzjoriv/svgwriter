"""
Meters: ``ProgressBar``, ``ProgressRing`` and ``Rating``, a value drawn as a filled bar, ring or row of stars.
"""

from __future__ import annotations

import math
from typing import Any

from ..._internal._component import component
from ...model.elements import Circle, Element, Group, Path, Polygon, Rect
from ._constants import PROGRESS_BAR, PROGRESS_RING, RATING
from ._style import Tone, check_tone, font_of, label, tone_role, ui_role

__all__ = ["ProgressBar", "ProgressRing", "Rating", "fraction", "shown_value", "star_points"]


def fraction(owner: str, value: Any) -> float:
    """*value* as a number clamped to 0..1; a TypeError naming *owner* when it is not a number."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise TypeError(f"a {owner}'s value is a number from 0 to 1, got {value!r}") from None
    return 0.0 if math.isnan(number) else min(max(number, 0.0), 1.0)


def shown_value(text: str | None, value: float) -> str | None:
    """*text* with the value filled in when it holds a format field (``"{:.0%}"``), else *text* as given."""
    if text is None:
        return None
    return text.format(value) if "{" in text else text


def _ring_stroke(element: Element, width: float, role: str) -> Element:
    element.update(fill="none", stroke="currentColor", stroke_width=width, stroke_linecap="round")
    return element.as_role(role)


@component("ui.progress_bar", category="ui", tags=("meter",), preview={"value": 0.62, "text": "{:.0%}"})
class ProgressBar(Group):
    """A progress bar: a rounded track filled from the left as far as its value, with an optional label after it.

    The bar's top left corner is at the origin. Setting :attr:`value` draws it again, and
    ``bar.animate.value(1.0, 2)`` fills it over two seconds.

    Parameters
    ----------
    value : float, optional
        How far it is filled, from 0 to 1; values outside are clamped. Defaults to 0.5.
    width : float, optional
        Width of the track. Defaults to 160.
    height : float, optional
        Height of the track; its ends are round. Defaults to 8.
    tone : {"primary", "neutral", "info", "success", "warning", "error"}, optional
        The fill's color. Defaults to ``"primary"``.
    text : str, optional
        A label after the bar: a format field takes the value (``"{:.0%}"`` reads ``62%``), other text shows
        as is. Defaults to None, no label.
    **attributes
        Attributes of the bar's group (``font_size=`` for the label, ``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    TypeError
        If `value` is not a number.
    ValueError
        If `width` or `height` is not positive, or `tone` is unknown.

    See Also
    --------
    ProgressRing : The same value as a ring.
    Slider : A track with a knob at a value.

    Notes
    -----
    The bar is a component (``ui.progress_bar``) whose parts are ``track``, ``bar`` and ``text``, in the
    ``ui.track``, ``ui.<tone>`` and ``ui.text`` roles.

    Examples
    --------
    >>> import svgwriter as svg
    >>> bar = svg.ui.ProgressBar(0.25, text="{:.0%}")
    >>> bar.parts.bar.get("width"), bar.parts.text.text_content
    (40.0, '25%')
    >>> bar.value = 0.75
    >>> bar.parts.bar.get("width")
    120.0
    """

    value: float
    width: float
    height: float
    tone: Tone
    text: str | None

    def __init__(self, value: float = 0.5, *, width: float = PROGRESS_BAR["width"],
                 height: float = PROGRESS_BAR["height"], tone: Tone = "primary", text: str | None = None,
                 **attributes: Any) -> None:
        super().__init__(**attributes)
        self.value, self.width, self.height, self.tone, self.text = value, width, height, tone, text

    def draw(self) -> dict[str, Element]:
        """The track, the filled bar and the label.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> progress_bar = svg.ui.ProgressBar(0.4)
        >>> list(progress_bar.draw())
        ['track', 'bar']
        """
        width, height = float(self.width), float(self.height)
        if width <= 0 or height <= 0:
            raise ValueError(f"a progress bar's width and height are positive, got {self.width!r} and {self.height!r}")
        done, tone = fraction("progress bar", self.value), check_tone("progress bar", self.tone)
        parts: dict[str, Element] = {
            "track": Rect(0, 0, width, height, rx=height / 2).as_role(ui_role("track")),
            "bar": Rect(0, 0, width * done, height, rx=height / 2).as_role(tone_role(tone))}
        words = shown_value(self.text, done)
        if words:
            size = font_of(self, "label")
            parts["text"] = label(words, width + PROGRESS_BAR["gap"], height / 2, size, ui_role("text"))
        return parts


@component("ui.progress_ring", category="ui", tags=("meter",), preview={"value": 0.72})
class ProgressRing(Group):
    """A progress ring: a circular track filled clockwise from the top as far as its value, the value inside.

    The ring's top left corner is at the origin. Setting :attr:`value` draws it again, and
    ``ring.animate.value(1.0, 2)`` fills it over two seconds.

    Parameters
    ----------
    value : float, optional
        How far it is filled, from 0 to 1; values outside are clamped. Defaults to 0.5.
    size : float, optional
        The ring's outer diameter. Defaults to 48.
    thickness : float, optional
        Width of the ring. Defaults to None, 0.12 times the size.
    tone : {"primary", "neutral", "info", "success", "warning", "error"}, optional
        The fill's color. Defaults to ``"primary"``.
    text : str, optional
        The label in the middle: a format field takes the value, other text shows as is; None leaves the middle
        empty. Defaults to ``"{:.0%}"``, the value as a percentage.
    **attributes
        Attributes of the ring's group (``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    TypeError
        If `value` is not a number.
    ValueError
        If `size` is not positive, the ring is thicker than its radius, or `tone` is unknown.

    Notes
    -----
    The ring is a component (``ui.progress_ring``) whose parts are ``track``, ``bar`` and ``text``, in the
    ``ui.track``, ``ui.<tone>`` and ``ui.text`` roles. The label's font size is 0.26 times the size.

    Examples
    --------
    >>> import svgwriter as svg
    >>> ring = svg.ui.ProgressRing(0.3, size=64)
    >>> ring.parts.text.text_content, round(ring.visual_bbox.width)
    ('30%', 64)
    >>> svg.ui.ProgressRing(1).parts.bar.tag
    'circle'
    """

    value: float
    size: float
    thickness: float | None
    tone: Tone
    text: str | None

    def __init__(self, value: float = 0.5, *, size: float = PROGRESS_RING["size"], thickness: float | None = None,
                 tone: Tone = "primary", text: str | None = "{:.0%}", **attributes: Any) -> None:
        super().__init__(**attributes)
        self.value, self.size, self.thickness, self.tone, self.text = value, size, thickness, tone, text

    def draw(self) -> dict[str, Element]:
        """The track, the filled arc and the label.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> progress_ring = svg.ui.ProgressRing(0.5, text=None)
        >>> list(progress_ring.draw())
        ['track', 'bar']
        """
        size = float(self.size)
        if size <= 0:
            raise ValueError(f"a progress ring's size is positive, got {self.size!r}")
        thick = size * PROGRESS_RING["thickness"] if self.thickness is None else float(self.thickness)
        if not 0 < thick <= size / 2:
            raise ValueError(f"a progress ring's thickness is from 0 to half its size, got {self.thickness!r}")
        done, tone = fraction("progress ring", self.value), check_tone("progress ring", self.tone)
        middle, radius = size / 2, (size - thick) / 2
        track = _ring_stroke(Circle(middle, middle, radius), thick, ui_role("track"))
        if done >= 1:
            bar: Element = Circle(middle, middle, radius)
        else:
            angle = 2 * math.pi * done - math.pi / 2
            end_x, end_y = middle + radius * math.cos(angle), middle + radius * math.sin(angle)
            large = 1 if done > 0.5 else 0
            bar = Path(f"M{middle:g} {middle - radius:g}" + (
                f" A{radius:g} {radius:g} 0 {large} 1 {end_x:.3f} {end_y:.3f}" if done > 0 else ""))
        parts: dict[str, Element] = {"track": track, "bar": _ring_stroke(bar, thick, tone_role(tone))}
        words = shown_value(self.text, done)
        if words:
            parts["text"] = label(words, middle, middle, size * PROGRESS_RING["font"], ui_role("text"),
                                  anchor="middle", bold=True)
        return parts


def star_points(left: float, size: float, inner: float) -> list[tuple[float, float]]:
    """The ten corners of a five-pointed star *size* wide with its left edge at *left*, its top tip at y 0."""
    outer = size / 2 / math.cos(math.radians(18))
    middle_x, middle_y = left + size / 2, outer
    corners = []
    for index in range(10):
        reach = outer if index % 2 == 0 else outer * inner
        angle = math.radians(-90 + 36 * index)
        corners.append((middle_x + reach * math.cos(angle), middle_y + reach * math.sin(angle)))
    return corners


def _left_of(points: list[tuple[float, float]], cut: float) -> list[tuple[float, float]]:
    """The polygon *points* cut at x = *cut*, keeping the part left of it."""
    kept: list[tuple[float, float]] = []
    for index, (x, y) in enumerate(points):
        next_x, next_y = points[(index + 1) % len(points)]
        if x <= cut:
            kept.append((x, y))
        if (x <= cut) != (next_x <= cut):
            share = (cut - x) / (next_x - x)
            kept.append((cut, y + share * (next_y - y)))
    return kept


@component("ui.rating", category="ui", tags=("meter",), preview={"value": 3.5})
class Rating(Group):
    """A star rating: a row of stars, filled up to the value, a fraction of a star filled in part.

    The row's top left corner is at the origin. Setting :attr:`value` draws it again.

    Parameters
    ----------
    value : float, optional
        How many stars are filled, from 0 to `out_of`; 3.5 fills three and a half. Defaults to 0.
    out_of : int, optional
        How many stars there are. Defaults to 5.
    size : float, optional
        Width of a star. Defaults to 16.
    **attributes
        Attributes of the row's group (``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    TypeError
        If `value` is not a number.
    ValueError
        If `out_of` is less than 1 or `size` is not positive.

    Notes
    -----
    The rating is a component (``ui.rating``) whose parts are ``stars`` (every star, empty) and ``filled`` (the
    filled ones over them), in the ``ui.star.empty`` and ``ui.star`` roles; ``ui.star`` is the palette's accent.

    Examples
    --------
    >>> import svgwriter as svg
    >>> stars = svg.ui.Rating(3.5)
    >>> len(stars.parts.stars), len(stars.parts.filled)
    (5, 4)
    >>> stars.value = 5
    >>> len(stars.parts.filled)
    5
    """

    value: float
    out_of: int
    size: float

    def __init__(self, value: float = 0, *, out_of: int = 5, size: float = RATING["size"], **attributes: Any) -> None:
        super().__init__(**attributes)
        self.value, self.out_of, self.size = value, out_of, size

    def draw(self) -> dict[str, Element]:
        """The empty stars and the filled ones over them.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> rating = svg.ui.Rating(0)
        >>> len(rating.draw()["filled"])
        0
        """
        count, size = int(self.out_of), float(self.size)
        if count < 1 or size <= 0:
            raise ValueError(f"a rating has at least one star of positive size, got out_of={self.out_of!r}, "
                             f"size={self.size!r}")
        try:
            filled = fraction("rating", float(self.value) / count) * count
        except (TypeError, ValueError):
            raise TypeError(f"a rating's value is a number of stars, got {self.value!r}") from None
        empty, full = Group().as_role(ui_role("star.empty")), Group().as_role(ui_role("star"))
        for index in range(count):
            left = index * size * (1 + RATING["gap"])
            corners = star_points(left, size, RATING["inner"])
            empty.add(Polygon(corners))
            share = filled - index
            if share >= 1:
                full.add(Polygon(corners))
            elif share > 0:
                full.add(Polygon(_left_of(corners, left + size * share)))
        return {"stars": empty, "filled": full}
