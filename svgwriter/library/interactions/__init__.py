"""
Ready-made interactions: ``el.interact.button()``, ``el.interact.elevate()``, ``trigger.interact.reveal(tooltip)``,
``knob.interact.scrub(track=slider)``; add your own with ``@svg.registry.interaction``.

Interactions use hover styles and event-started SMIL only, so files stay plain SVG 1.1 (a scrub adds a page script
in HTML and notebook outputs); still images, PDF and video show the resting state.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal

from ..._internal._hover import add_hover_style as _add_hover_style
from ..._internal._numbers import unit_fraction as _unit_fraction
from ..._internal._presets import FILTERS as _FILTERS
from ..._internal._presets import INTERACTIONS as _INTERACTIONS
from ..._internal._presets import browsing as _browsing
from ._constants import BRIGHTEN_AMOUNT as _BRIGHTEN_AMOUNT
from ._constants import ELEVATE_LEVEL as _ELEVATE_LEVEL
from ._constants import HALO_RADIUS as _HALO_RADIUS
from ._constants import HOVER_OPACITY as _HOVER_OPACITY
from ._constants import HOVER_SECONDS as _HOVER_SECONDS
from ._constants import HOVER_STROKE_WIDTH as _HOVER_STROKE_WIDTH
from ._constants import LIFT_HEIGHT as _LIFT_HEIGHT
from ._constants import LIFT_LEVEL as _LIFT_LEVEL
from ._constants import PRESS_OPACITY as _PRESS_OPACITY
from ._constants import PRESS_SECONDS as _PRESS_SECONDS
from ._constants import REVEAL_SECONDS as _REVEAL_SECONDS
from ._constants import TILT_ANGLE as _TILT_ANGLE
from ._constants import ZOOM_FACTOR as _ZOOM_FACTOR
from ._scrub import add_scrub as _add_scrub

if TYPE_CHECKING:
    from collections.abc import Callable

    from ...model.elements.core import Element
    from ...types import ColorLike, LengthLike

__all__ = ["brighten", "button", "elevate", "get", "halo", "highlight", "hover", "lift", "list", "reveal", "scrub", "tilt",
           "underline", "zoom"]


@_INTERACTIONS
def hover(element: Element, *, fill: ColorLike | None = None, stroke: ColorLike | None = None,
          stroke_width: LengthLike | None = None, opacity: float | None = None, fill_opacity: float | None = None,
          stroke_opacity: float | None = None, filter: str | Element | None = None, **properties: Any) -> None:
    """Style the element while the pointer is over it: ``el.interact.hover(fill="tomato", stroke_width=2)``.

    Written as a CSS ``:hover`` rule (``!important``, so theme roles and inline styles do not hide it); still
    images, PDF, video and office formats show the resting state. Calling it again adds to the hover style.
    Options left at ``None`` keep the resting value.

    Parameters
    ----------
    element : Element
        The element.
    fill, stroke : ColorLike, optional
        Paint under the pointer: a color, a theme palette name (``"foreground"``) or role name (``"outline"``), a
        ``url(#id)`` reference to paint already in the document, or a gradient or
        pattern element, which joins ``<defs>``.
    stroke_width : LengthLike, optional
        Stroke width under the pointer.
    opacity, fill_opacity, stroke_opacity : float, optional
        Opacities under the pointer, from 0 to 1.
    filter : str or Element, optional
        A CSS filter value, such as ``"url(#glow)"`` or ``"none"``, or a filter element (``svg.filters.glow()``),
        which joins ``<defs>`` like any other reference.
    **properties
        Any other presentation property by Python name (``stroke_dasharray``, ``visibility``, ``color``, ...).

    Raises
    ------
    ValueError
        If a name is not a presentation property (geometry cannot change on hover in SVG 1.1).

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(width=40, height=20)
    >>> _ = doc.rect(0, 0, 40, 20, id="b", fill="teal").interact.hover(fill="tomato")
    >>> "#b:hover { fill:tomato !important }" in doc.to_string()
    True
    """
    given = {"fill": fill, "stroke": stroke, "stroke_width": stroke_width, "opacity": opacity,
             "fill_opacity": fill_opacity, "stroke_opacity": stroke_opacity, "filter": filter}
    _add_hover_style(element, **{name: value for name, value in given.items() if value is not None}, **properties)


@_INTERACTIONS
def button(element: Element, *, hover_opacity: float = _HOVER_OPACITY, pressed_opacity: float = _PRESS_OPACITY,
           press_duration: float = _PRESS_SECONDS) -> None:
    """Dim under the pointer and flash when pressed, like a push button.

    Parameters
    ----------
    element : Element
        The button.
    hover_opacity : float, optional
        Opacity while the pointer is over it. Defaults to 0.85.
    pressed_opacity : float, optional
        Opacity at the bottom of the press flash. Defaults to 0.6.
    press_duration : float, optional
        Length of the press flash in seconds. Defaults to 0.15.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(width=60, height=30)
    >>> _ = doc.rect(5, 5, 50, 20, rx=6, fill="teal").interact.button()
    """
    _add_hover_style(element, opacity=hover_opacity)
    element.animate.on("press").tween("opacity", 1, pressed_opacity, duration=press_duration, freeze=False)


@_INTERACTIONS
def highlight(element: Element, *, stroke: ColorLike = "#f59e0b", stroke_width: float = _HOVER_STROKE_WIDTH) -> None:
    """Outline the element in *stroke* while the pointer is over it.

    Parameters
    ----------
    element : Element
        The element to highlight.
    stroke : Color or str, optional
        Outline color. Defaults to amber.
    stroke_width : float, optional
        Outline width in user units. Defaults to 3.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(width=40, height=40)
    >>> _ = doc.circle(20, 20, 12, id="dot").interact.highlight(stroke="crimson")
    >>> "#dot:hover { stroke:crimson !important;stroke-width:3 !important }" in doc.to_string()
    True
    """
    _add_hover_style(element, stroke=stroke, stroke_width=stroke_width)


@_INTERACTIONS
def elevate(element: Element, *, level: float = _ELEVATE_LEVEL) -> None:
    """Float higher under the pointer: a deeper, softer shadow appears beneath the element, like a card raised.

    Parameters
    ----------
    element : Element
        The card, tile or button.
    level : float, optional
        How high it seems to float under the pointer, as for :func:`svgwriter.library.filters.elevation`
        (1 suits cards, 2 raised controls, 3 overlays). Defaults to 2.

    Notes
    -----
    The shadow is the element's filter while the pointer is over it, so it replaces a filter the element
    already has for that time.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(width=80, height=50)
    >>> _ = doc.rect(10, 10, 60, 30, rx=6, id="card", fill="white").interact.elevate()
    >>> "#card:hover { filter:url(#" in doc.to_string()
    True
    """
    _add_hover_style(element, filter=_FILTERS.get("elevation")(level))


@_INTERACTIONS
def brighten(element: Element, *, amount: float = _BRIGHTEN_AMOUNT) -> None:
    """Lighten the element's colors under the pointer, the usual hover of a photo or a tile.

    Parameters
    ----------
    element : Element
        The element.
    amount : float, optional
        Brightness factor under the pointer, as CSS ``brightness()``; below 1 darkens instead. Defaults to 1.15.

    Notes
    -----
    The look is the element's filter while the pointer is over it, so it replaces a filter the element
    already has for that time.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(width=60, height=60)
    >>> _ = doc.rect(10, 10, 40, 40, id="photo", fill="steelblue").interact.brighten(amount=1.3)
    >>> "#photo:hover { filter:url(#" in doc.to_string()
    True
    """
    _add_hover_style(element, filter=_FILTERS.get("brightness")(amount))


@_INTERACTIONS
def underline(element: Element, *, color: ColorLike | None = None) -> None:
    """Underline a text under the pointer, like a link, optionally turning it *color*.

    Parameters
    ----------
    element : Element
        A text (or a group of texts).
    color : Color or str, optional
        Text color under the pointer. Defaults to None, which keeps the color.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(width=80, height=30)
    >>> _ = doc.text("Read more", x=5, y=20, id="more").interact.underline(color="royalblue")
    >>> "#more:hover { text-decoration:underline !important;fill:royalblue !important }" in doc.to_string()
    True
    """
    _add_hover_style(element, text_decoration="underline", **({} if color is None else {"fill": color}))


@_INTERACTIONS
def halo(element: Element, *, color: ColorLike | None = None, radius: float = _HALO_RADIUS) -> None:
    """Glow under the pointer: a soft halo round the element, in its own colors or in *color*.

    Parameters
    ----------
    element : Element
        The element.
    color : Color or str, optional
        Halo color. Defaults to None, the element's own colors.
    radius : float, optional
        Blur radius of the halo. Defaults to 4.

    Notes
    -----
    The halo is the element's filter while the pointer is over it, so it replaces a filter the element
    already has for that time.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(width=60, height=60)
    >>> _ = doc.circle(30, 30, 12, id="dot", fill="gold").interact.halo(color="orange")
    >>> "#dot:hover { filter:url(#" in doc.to_string()
    True
    """
    _add_hover_style(element, filter=_FILTERS.get("glow")(radius, color=color))


@_INTERACTIONS
def reveal(element: Element, target: Element, *, duration: float = _REVEAL_SECONDS) -> None:
    """Show *target* while the pointer is over the element: a tooltip, a label or a detail that fades in and out.

    *target* rests hidden (opacity 0) and lets the pointer through, so it never covers what is under it.

    Parameters
    ----------
    element : Element
        What the pointer goes over.
    target : Element
        What appears, anywhere in the same document.
    duration : float, optional
        Seconds the fade in takes, and the fade out. Defaults to 0.15.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(width=120, height=60)
    >>> tip = doc.text("Saves the file", x=10, y=55, font_size=10)
    >>> _ = doc.rect(10, 10, 40, 20, id="save").interact.reveal(tip)
    >>> tip.get("opacity"), tip.get("pointer-events"), str(tip.children[-2].get("begin"))
    (0, 'none', 'save.mouseover')
    """
    resting = target.get("opacity")
    shown = 1.0 if resting is None else _unit_fraction(resting) or 1.0
    target.set("opacity", 0)
    target.set("pointer-events", "none")
    target.animate.on("hover", element).tween("opacity", 0, shown, duration=duration)



@_INTERACTIONS
def lift(element: Element, *, height: float = _LIFT_HEIGHT, level: float = _LIFT_LEVEL,
         duration: float = _HOVER_SECONDS) -> None:
    """Rise under the pointer onto a deeper shadow, like a card picked up, and settle back when it leaves.

    Parameters
    ----------
    element : Element
        The card, tile or button.
    height : float, optional
        How far it rises, in user units. Defaults to 3.
    level : float, optional
        How high its shadow makes it seem, as for :func:`svgwriter.library.filters.elevation`. Defaults to 2.
    duration : float, optional
        Seconds the rise takes, and the settling back. Defaults to 0.15.

    Notes
    -----
    The shadow is the element's filter while the pointer is over it, so it replaces a filter the element
    already has for that time.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(width=80, height=50)
    >>> card = doc.rect(10, 10, 60, 30, rx=6, id="card", fill="white").interact.lift()
    >>> str(card.children[0].get("begin")), str(card.children[1].get("begin"))
    ('card.mouseover', 'card.mouseout')
    """
    _add_hover_style(element, filter=_FILTERS.get("elevation")(level))
    element.animate.on("hover").translate(0, -height, duration=duration, ease="ease-out")


@_INTERACTIONS
def zoom(element: Element, *, factor: float = _ZOOM_FACTOR, duration: float = _HOVER_SECONDS) -> None:
    """Grow a little about the center under the pointer, and shrink back when it leaves.

    Parameters
    ----------
    element : Element
        The tile, thumbnail or button.
    factor : float, optional
        How much it grows (1.08 is 8 % larger). Defaults to 1.08.
    duration : float, optional
        Seconds the growth takes, and the shrinking back. Defaults to 0.15.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(width=80, height=80)
    >>> tile = doc.rect(20, 20, 40, 40, id="tile").interact.zoom(factor=1.2)
    >>> [node.get("type") for node in tile.children if "mouseover" in str(node.get("begin"))]
    ['translate', 'scale', 'translate']
    """
    element.animate.on("hover").scale(factor, duration=duration, ease="ease-out")


@_INTERACTIONS
def tilt(element: Element, *, angle: float = _TILT_ANGLE, duration: float = _HOVER_SECONDS) -> None:
    """Turn slightly about the center under the pointer, and straighten when it leaves.

    Parameters
    ----------
    element : Element
        The card, sticker or icon.
    angle : float, optional
        Degrees it turns, clockwise; negative turns the other way. Defaults to 4.
    duration : float, optional
        Seconds the turn takes, and the straightening. Defaults to 0.15.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(width=80, height=80)
    >>> card = doc.rect(20, 20, 40, 40, id="card").interact.tilt(angle=-6)
    >>> card.children[0].get("type"), card.children[0].get("values").split(";")[1]
    ('rotate', '-6 40 40')
    """
    element.animate.on("hover").rotate(angle, duration=duration, ease="ease-out")


@_INTERACTIONS
def scrub(element: Element, track: Element, *, axis: Literal["x", "y"] = "x", target: Element | None = None,
          begin: float = 0.0, duration: float | None = None, steps: int | None = None,
          rest: float | None = None) -> None:
    """Drag the element along *track* to move through the animation, like the time slider of a player.

    The element is the knob: it travels along *track* as the document plays, and dragging it (or pressing the
    track) sets the document clock to the matching moment. Each output does what it can:

    - HTML pages (``doc.save("page.html")``) and notebooks: a real drag, a press on the track jumps there, arrow keys
      step while the knob has focus and Space plays or pauses. A fixed script in the page does it, so the drawing
      itself holds no code.
    - Plain SVG: without script, the file plays with the knob moving along; clicking a part of the track jumps to
      that stop and holds there, clicking the knob then steps to the next stop, and while the knob is pressed the
      file plays on its own clock.
    - Still images, PDF and video: the knob rests at *rest* (the start by default).

    Call it once the drawing is laid out: the track is measured where it is, and the knob moves to its resting
    place on it (a knob that a layout places, such as a child of a stack, must already be there).

    Parameters
    ----------
    element : Element
        The knob.
    track : Element
        What the knob slides along, in the same drawing; its box gives the start and the end.
    axis : {"x", "y"}, optional
        The direction the knob travels: across or down. Defaults to "x".
    target : Element, optional
        Limit the plain-SVG stops to the animations of this part of the drawing (they hold a copy of each animated
        value per stop), and take the track's length from them. Defaults to None, the whole document.
    begin : float, optional
        Seconds of the animation at the start of the track. Defaults to 0.
    duration : float, optional
        Seconds the track covers from *begin*. Defaults to None: up to the end of the last animation of *target*
        (or of the document) when the scrub is made.
    steps : int, optional
        Stops the knob snaps to, both ends included (``steps=3`` stops at the start, the middle and the end).
        Defaults to None: it moves freely, and the plain SVG has 9 stops.
    rest : float, optional
        Seconds the knob shows in still pictures, and where HTML pages open, paused. Defaults to None: stills show
        the start and pages play.

    Raises
    ------
    ValueError
        If *axis* is not "x" or "y", *steps* is not a whole number of 2 or more, the knob and track are not in one
        drawing, the track has no length along *axis*, nothing is animated and no *duration* is given, *rest*
        is outside the track's time, the knob is a scrub already, or a layout places the knob away from its rest.
    TypeError
        If *track* is not an element.

    See Also
    --------
    svgwriter.Document.snapshot : The drawing at one moment, as stills show it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(width=200, height=60)
    >>> ball = doc.circle(20, 20, 8, fill="tomato")
    >>> _ = ball.animate.tween("cx", 20, 180, duration=2)
    >>> slider = doc.rect(20, 44, 160, 4, rx=2, fill="lightgray", id="slider")
    >>> knob = doc.circle(20, 46, 6, fill="teal", id="knob").interact.scrub(slider, steps=5)
    >>> knob.get("data-scrub-track"), knob.get("data-scrub-duration"), knob.get("data-scrub-steps")
    ('#slider', '2', '5')
    >>> "setCurrentTime" in doc.export("html")
    True
    >>> doc.snapshot(1, events=[((100, 46), "click", 0.5)])[0].get("cx")  # a click mid-track holds the middle stop
    '100'
    """
    _add_scrub(element, track, axis=axis, target=target, begin=begin, duration=duration, steps=steps, rest=rest)


get: Callable[[str], Callable[..., None]]
list, get = _browsing(_INTERACTIONS, __name__)[:2]  # pointer behavior has no still picture

from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
