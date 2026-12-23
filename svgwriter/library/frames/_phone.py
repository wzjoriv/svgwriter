"""
The phone frame: a rounded body with side buttons, black front glass, a camera pill, a status bar and a home
indicator around a screen.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...model.elements import Circle, Group, Rect, Text
from ...model.pathdata.data import BBox
from ..icons import icon
from ._constants import (
    ICON_GRID,
    LENS,
    PHONE_BEZEL,
    PHONE_BUTTONS,
    PHONE_HOME,
    PHONE_ISLAND,
    PHONE_RADIUS,
    PHONE_RIM,
    PHONE_STATUS,
    PHONE_TIME,
    SCREEN,
)
from ._frame import DeviceFrame, FitMode, device_size, fitted, frame_group, lifted, marked, role

if TYPE_CHECKING:
    from ...model.elements import Element
    from ...model.units.sizes import PageSize

__all__ = ["phone"]


def phone(content: Element | None, screen: str | PageSize | tuple[float, float] = "phone", *, status: bool | str = True,
          notch: bool = True, radius: float | None = None, shadow: float = 0, color_scheme: str = "auto",
          fit: FitMode = "contain", **properties: Any) -> DeviceFrame:
    """Draw a phone around *content*: a rounded body, a camera pill, a status bar and a home indicator.

    The content is fitted to the screen (see :meth:`~svgwriter.Element.fit`), lined up with its top, and
    clipped to the screen's rounded corners. The status bar and the home indicator draw over it, so leave
    the top 52 units (34 with ``notch=False``) and the bottom 20 for them, or turn them off. The body's top
    left corner is at the origin; the side buttons stand out a little to its left and right.

    Parameters
    ----------
    content : Element or None
        What the screen shows, drawn at any size; None leaves the screen empty.
    screen : str, PageSize or (float, float), optional
        The screen's size: a name from ``svg.sizes`` (``"phone"``, ``"instagram-story"``, any with a
        ``-landscape`` suffix), a :class:`~svgwriter.PageSize`, or a width and height in user units. Defaults
        to ``"phone"``, 360 by 760, the same size as ``svg.Document(size="phone")``.
    status : bool or str, optional
        Draw the status bar: the time on the left, the signal, network and battery icons on the right, and
        the home indicator at the bottom. A string is the time it shows. Defaults to True, showing ``"9:41"``.
    notch : bool, optional
        Draw the camera pill at the top center, the status bar parting around it. Defaults to True.
    radius : float, optional
        Corner radius of the screen; the body's is this plus the bezel. Defaults to None, 13% of the screen's
        shorter side.
    shadow : float, optional
        How high the phone floats over the page: an elevation level (1 for a card, 3 for an overlay), 0 for
        no shadow. Defaults to 0.
    color_scheme : {"auto", "light", "dark"}, optional
        The side of the theme the phone and its screen show (see :attr:`svgwriter.Element.color_scheme`):
        ``"dark"`` draws a dark body and light status bar text, and the content's roles and unstyled text take
        the dark theme too. Defaults to ``"auto"``, the theme around the frame.
    fit : {"contain", "cover", "fill"}, optional
        How the content is scaled to the screen: whole inside it, covering it (cropped by the screen's
        corners), or stretched. Defaults to ``"contain"``.
    **properties
        Attributes of the frame's group (``id=``, ``opacity=``, ``transform=``).

    Returns
    -------
    DeviceFrame
        The phone; ``frame.screen`` is the screen, a placement target.

    Raises
    ------
    ValueError
        If the screen has no area, `radius` is negative or more than half its shorter side, or `shadow` is
        negative.
    TypeError
        For ``dark=``: ``color_scheme="dark"`` replaced it.

    See Also
    --------
    browser : A browser window around a page.
    svgwriter.icon : The status bar's icons.

    Notes
    -----
    The frame is a component (``frames.phone``): a saved file keeps the arguments and opens as the phone. Its
    colors are the theme's ``frame.*`` roles: ``frame.bezel`` (the body, from ``surface``), ``frame.screen``,
    ``frame.status`` (the status bar text and icons) and ``frame.camera``; ``color_scheme="dark"`` takes them
    from the dark side of the theme.

    Examples
    --------
    >>> import svgwriter as svg
    >>> app = svg.VStack(svg.text("Hello", font_size=28), padding=(64, 24), width=360, height=760)
    >>> frame = svg.frames.phone(app)
    >>> frame.bbox.width, frame.bbox.height
    (395.0, 788.0)
    >>> frame.screen.width, frame.screen.height
    (360.0, 760.0)
    >>> svg.frames.phone(None, "phone-landscape").screen.width
    760.0
    >>> svg.frames.phone(None, (300, 600), status="12:30", notch=False, color_scheme="dark").screen.rx
    39.0
    >>> sum(rect.get("filter") is not None for rect in svg.frames.phone(None, shadow=2).find_all("rect"))
    1
    """
    width, height = device_size(screen)
    if width <= 0 or height <= 0:
        raise ValueError(f"a phone screen needs a positive width and height, got {screen!r}")
    corner = PHONE_RADIUS * min(width, height) if radius is None else float(radius)
    if not 0 <= corner <= min(width, height) / 2:
        raise ValueError(f"a phone screen's radius is between 0 and half its shorter side, got {radius!r}")
    bezel = PHONE_BEZEL
    outer_width, outer_height = width + 2 * bezel, height + 2 * bezel
    frame = frame_group("phone", color_scheme, properties)
    for side, start, length in PHONE_BUTTONS:
        x = -PHONE_RIM if side == "left" else outer_width - PHONE_RIM
        frame.add(Rect(x, bezel + start * height, 2 * PHONE_RIM, length * height, rx=PHONE_RIM * 0.6)
                  .as_role(role("bezel")))
    frame.add(lifted(Rect(0, 0, outer_width, outer_height, rx=corner + bezel).as_role(role("bezel")), shadow))
    glass = corner + bezel - PHONE_RIM
    frame.add(Rect(PHONE_RIM, PHONE_RIM, outer_width - 2 * PHONE_RIM, outer_height - 2 * PHONE_RIM, rx=glass)
              .as_role("frame.camera"))
    face = marked(Rect(bezel, bezel, width, height, rx=corner).as_role(role("screen")), SCREEN)
    display = Group(face, fitted(content, BBox(bezel, bezel, width, height), fit))
    if notch:
        display.add(_island(width, bezel))
    if status:
        display.add(_status_bar(width, bezel, PHONE_TIME if status is True else str(status), notch))
        home = PHONE_HOME["width"] * width
        display.add(Rect(bezel + (width - home) / 2, bezel + height - PHONE_HOME["bottom"] - PHONE_HOME["height"],
                         home, PHONE_HOME["height"], rx=PHONE_HOME["height"] / 2).as_role(role("status")))
    display.clip(Rect(bezel, bezel, width, height, rx=corner))
    frame.add(display)
    return frame


def _island(width: float, bezel: float) -> Group:
    """The camera pill centered at the top of a screen *width* wide, with its lens near the right end."""
    wide, tall = PHONE_ISLAND["width"] * width, PHONE_ISLAND["height"]
    left, top = bezel + (width - wide) / 2, bezel + PHONE_ISLAND["top"]
    lens = PHONE_ISLAND["lens"]
    center = (left + wide - tall / 2, top + tall / 2)
    return Group(Rect(left, top, wide, tall, rx=tall / 2).as_role("frame.camera"),
                 Circle(*center, lens, fill=LENS[0]), Circle(*center, lens * 0.45, fill=LENS[1]))


def _status_bar(width: float, bezel: float, time: str, notch: bool) -> Group:
    """The time on the left and the signal, network and battery icons on the right of a screen *width* wide.

    Beside a camera pill each side is centered in the room left of it; without one they sit at the edges.
    """
    bar = PHONE_STATUS["height"] if notch else PHONE_STATUS["flat"]
    middle = bezel + (bar / 2 + PHONE_ISLAND["top"] / 2 if notch else bar / 2)
    small, battery, gap, inset = PHONE_STATUS["icon"], PHONE_STATUS["battery"], PHONE_STATUS["gap"], PHONE_STATUS["inset"]
    icons_width = 2 * small + battery + 2 * gap
    if notch:
        pill = PHONE_ISLAND["width"] * width
        ear = (width - pill) / 2
        clock_x, anchor = bezel + (inset + ear) / 2, "middle"
        icons_x = bezel + width - (inset + ear) / 2 - icons_width / 2
    else:
        clock_x, anchor = bezel + inset, "start"
        icons_x = bezel + width - inset - icons_width
    size = PHONE_STATUS["font_size"]
    clock = Text(time, x=clock_x, y=middle + size * 0.35, font_size=size, text_anchor=anchor)
    line = PHONE_STATUS["stroke"] * ICON_GRID
    signal = icon("devices.signal", small, stroke_width=line / small).translate(icons_x, middle - small / 2)
    network = icon("devices.wifi", small, stroke_width=line / small).translate(icons_x + small + gap, middle - small / 2 - 0.5)
    charge = icon("devices.battery", battery, filled=True, stroke_width=line / battery).translate(
        icons_x + 2 * (small + gap), middle - battery / 2)
    return Group(clock, signal, network, charge).as_role(role("status"))
