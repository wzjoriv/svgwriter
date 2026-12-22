"""
The tablet and laptop frames: a tablet with an even bezel, a camera and a status bar, and a laptop's open lid
over its base.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...model.elements import Circle, Group, Path, Rect
from ...model.pathdata.data import BBox
from ._constants import (
    LAPTOP_BASE,
    LAPTOP_BEZEL,
    LENS,
    PHONE_HOME,
    PHONE_RIM,
    PHONE_TIME,
    SCREEN,
    TABLET_BEZEL,
    TABLET_HOME,
    TABLET_LENS,
    TABLET_RADIUS,
)
from ._frame import DeviceFrame, FitMode, device_size, fitted, frame_group, lifted, marked, role
from ._phone import _status_bar

if TYPE_CHECKING:
    from ...model.elements import Element
    from ...model.units.sizes import PageSize

__all__ = ["laptop", "tablet"]


def _lens(x: float, y: float, radius: float) -> Group:
    """A camera lens centered at ``(x, y)``."""
    return Group(Circle(x, y, radius, fill=LENS[0]), Circle(x, y, radius * 0.45, fill=LENS[1]))


def _screen_size(screen: str | PageSize | tuple[float, float], device: str) -> tuple[float, float]:
    width, height = device_size(screen)
    if width <= 0 or height <= 0:
        raise ValueError(f"a {device} screen needs a positive width and height, got {screen!r}")
    return width, height


def tablet(content: Element | None, screen: str | PageSize | tuple[float, float] = "tablet", *,
           status: bool | str = True, radius: float | None = None, shadow: float = 0, color_scheme: str = "auto",
           fit: FitMode = "contain", **properties: Any) -> DeviceFrame:
    """Draw a tablet around *content*: an even bezel with a camera, a status bar and a home indicator.

    The content is fitted to the screen and clipped to its rounded corners, as for :func:`phone`; the status
    bar takes the top 34 units and the home indicator the bottom 20. The body's top left corner is at the
    origin.

    Parameters
    ----------
    content : Element or None
        What the screen shows, drawn at any size; None leaves the screen empty.
    screen : str, PageSize or (float, float), optional
        The screen's size: a size name (``"tablet"``, ``"tablet-landscape"``, ...), a
        :class:`~svgwriter.PageSize` or a width and height. Defaults to ``"tablet"``, 820 by 1180.
    status : bool or str, optional
        Draw the status bar and the home indicator; a string is the time it shows. Defaults to True.
    radius : float, optional
        Corner radius of the screen. Defaults to None, 3% of the screen's shorter side.
    shadow : float, optional
        Elevation level of the tablet's shadow, 0 for none. Defaults to 0.
    color_scheme : {"auto", "light", "dark"}, optional
        The side of the theme the tablet and its screen show (see :attr:`svgwriter.Element.color_scheme`):
        ``"dark"`` draws a dark body and light status text, and the content's roles and unstyled text take the
        dark theme too. Defaults to ``"auto"``, the theme around the frame.
    fit : {"contain", "cover", "fill"}, optional
        How the content is scaled to the screen. Defaults to ``"contain"``.
    **properties
        Attributes of the frame's group (``id=``, ``opacity=``, ``transform=``).

    Returns
    -------
    DeviceFrame
        The tablet; ``frame.screen`` is the screen, a placement target.

    Raises
    ------
    ValueError
        If the screen has no area, `radius` does not fit it, or `shadow` is negative.
    TypeError
        For ``dark=``: ``color_scheme="dark"`` replaced it.

    See Also
    --------
    phone : A phone around a screen.
    laptop : A laptop around a screen.

    Notes
    -----
    The frame is a component (``frames.tablet``) with the colors of :func:`phone`: ``frame.bezel``,
    ``frame.camera``, ``frame.screen`` and ``frame.status``; ``color_scheme="dark"`` takes them from the dark
    side of the theme.

    Examples
    --------
    >>> import svgwriter as svg
    >>> frame = svg.frames.tablet(svg.rect(0, 0, 820, 1180, fill="#e0f2fe"))
    >>> frame.bbox.width, frame.bbox.height
    (864.0, 1224.0)
    >>> svg.frames.tablet(None, "tablet-landscape", status=False).screen.width
    1180.0
    """
    width, height = _screen_size(screen, "tablet")
    corner = TABLET_RADIUS * min(width, height) if radius is None else float(radius)
    if not 0 <= corner <= min(width, height) / 2:
        raise ValueError(f"a tablet screen's radius is between 0 and half its shorter side, got {radius!r}")
    bezel = TABLET_BEZEL
    outer_width, outer_height = width + 2 * bezel, height + 2 * bezel
    frame = frame_group("tablet", color_scheme, properties)
    frame.add(lifted(Rect(0, 0, outer_width, outer_height, rx=corner + bezel).as_role(role("bezel")), shadow))
    frame.add(Rect(PHONE_RIM, PHONE_RIM, outer_width - 2 * PHONE_RIM, outer_height - 2 * PHONE_RIM,
                   rx=corner + bezel - PHONE_RIM).as_role("frame.camera"))
    landscape = width > height
    frame.add(_lens(bezel / 2, outer_height / 2, TABLET_LENS) if landscape
              else _lens(outer_width / 2, bezel / 2, TABLET_LENS))
    face = marked(Rect(bezel, bezel, width, height, rx=corner).as_role(role("screen")), SCREEN)
    display = Group(face, fitted(content, BBox(bezel, bezel, width, height), fit))
    if status:
        display.add(_status_bar(width, bezel, PHONE_TIME if status is True else str(status), False))
        home = TABLET_HOME * width
        display.add(Rect(bezel + (width - home) / 2, bezel + height - PHONE_HOME["bottom"] - PHONE_HOME["height"],
                         home, PHONE_HOME["height"], rx=PHONE_HOME["height"] / 2).as_role(role("status")))
    display.clip(Rect(bezel, bezel, width, height, rx=corner))
    frame.add(display)
    return frame


def _base(width: float, top: float) -> Group:
    """The laptop's base under a lid *width* wide: a flat deck reaching past the lid, a notch at its front."""
    over, tall, corner = LAPTOP_BASE["overhang"] * width, LAPTOP_BASE["height"], LAPTOP_BASE["radius"]
    left, right, bottom = -over, width + over, top + tall
    deck = Path(f"M{left} {top}H{right}V{bottom - corner}Q{right} {bottom} {right - corner} {bottom}"
                f"H{left + corner}Q{left} {bottom} {left} {bottom - corner}Z").as_role(role("bezel"))
    notch, depth = LAPTOP_BASE["notch"] * width, LAPTOP_BASE["depth"]
    start, end = (width - notch) / 2, (width + notch) / 2
    cut = Path(f"M{start} {top}Q{start} {top + depth} {start + depth} {top + depth}H{end - depth}"
               f"Q{end} {top + depth} {end} {top}Z").as_role(role("control"))
    return Group(deck, cut)


def laptop(content: Element | None, screen: str | PageSize | tuple[float, float] = "laptop", *,
           radius: float = 0, shadow: float = 0, color_scheme: str = "auto", fit: FitMode = "contain",
           **properties: Any) -> DeviceFrame:
    """Draw a laptop around *content*: the open lid's bezel with a camera over a flat base.

    The content is fitted to the screen and clipped to it. The lid's top left corner is at the origin; the
    base reaches a little past the lid on both sides.

    Parameters
    ----------
    content : Element or None
        What the screen shows, drawn at any size; None leaves the screen empty.
    screen : str, PageSize or (float, float), optional
        The screen's size: a size name, a :class:`~svgwriter.PageSize` or a width and height. Defaults to
        ``"laptop"``, 1440 by 900.
    radius : float, optional
        Corner radius of the screen. Defaults to 0, square corners.
    shadow : float, optional
        Elevation level of the laptop's shadow, 0 for none. Defaults to 0.
    color_scheme : {"auto", "light", "dark"}, optional
        The side of the theme the laptop and its screen show (see :attr:`svgwriter.Element.color_scheme`):
        ``"dark"`` draws a dark body, and the content's roles and unstyled text take the dark theme too.
        Defaults to ``"auto"``, the theme around the frame.
    fit : {"contain", "cover", "fill"}, optional
        How the content is scaled to the screen. Defaults to ``"contain"``.
    **properties
        Attributes of the frame's group (``id=``, ``opacity=``, ``transform=``).

    Returns
    -------
    DeviceFrame
        The laptop; ``frame.screen`` is the screen, a placement target.

    Raises
    ------
    ValueError
        If the screen has no area, `radius` does not fit it, or `shadow` is negative.
    TypeError
        For ``dark=``: ``color_scheme="dark"`` replaced it.

    See Also
    --------
    tablet : A tablet around a screen.
    browser : A browser window, to put on the screen.

    Notes
    -----
    The frame is a component (``frames.laptop``). Its colors are ``frame.bezel`` (the lid's rim and the
    base), ``frame.camera`` (the bezel's glass), ``frame.screen`` and ``frame.control`` (the notch);
    ``color_scheme="dark"`` takes them from the dark side of the theme.

    Examples
    --------
    >>> import svgwriter as svg
    >>> frame = svg.frames.laptop(None)
    >>> frame.screen.bbox
    BBox(x=16.0, y=22.0, width=1440.0, height=900.0)
    >>> page = svg.frames.browser(None, (1440, 806), url="https://example.org")
    >>> svg.frames.laptop(page, fit="fill").display is page
    True
    """
    width, height = _screen_size(screen, "laptop")
    corner = float(radius)
    if not 0 <= corner <= min(width, height) / 2:
        raise ValueError(f"a laptop screen's radius is between 0 and half its shorter side, got {radius!r}")
    side, top, rim = LAPTOP_BEZEL["side"], LAPTOP_BEZEL["top"], LAPTOP_BEZEL["rim"]
    lid_width, lid_height = width + 2 * side, height + top + LAPTOP_BEZEL["bottom"]
    lid = LAPTOP_BEZEL["radius"]
    frame = frame_group("laptop", color_scheme, properties)
    body = Group(Rect(0, 0, lid_width, lid_height, rx=lid).as_role(role("bezel")),
                 _base(lid_width, lid_height))
    frame.add(lifted(body, shadow))
    frame.add(Rect(rim, rim, lid_width - 2 * rim, lid_height - 2 * rim, rx=lid - rim).as_role("frame.camera"))
    frame.add(_lens(lid_width / 2, top / 2, LAPTOP_BEZEL["lens"]))
    face = marked(Rect(side, top, width, height, rx=corner or None).as_role(role("screen")), SCREEN)
    display = Group(face, fitted(content, BBox(side, top, width, height), fit))
    display.clip(Rect(side, top, width, height, rx=corner or None))
    frame.add(display)
    return frame
