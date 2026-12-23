"""
The browser frame: a window with a strip of tabs, a toolbar with the navigation buttons and the address,
and the page.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from ...model.elements import Circle, Group, Path, Rect, Text, TSpan
from ...model.pathdata.data import BBox
from ..icons import icon
from ._constants import (
    BROWSER_FIELD,
    BROWSER_ICON,
    BROWSER_RADIUS,
    BROWSER_STROKE,
    BROWSER_TAB,
    BROWSER_TABS,
    BROWSER_TEXT,
    BROWSER_TOOLBAR,
    CHARACTER_WIDTH,
    ELLIPSIS,
    ICON_GRID,
    SCREEN,
    SECURE,
)
from ._frame import DeviceFrame, FitMode, device_size, fitted, frame_group, lifted, marked, role

if TYPE_CHECKING:
    from ...model.elements import Element
    from ...model.units.sizes import PageSize

__all__ = ["browser"]


def browser(content: Element | None, size: str | PageSize | tuple[float, float] = "desktop", *, url: str | None = None,
            tabs: Sequence[str] | None = None, radius: float = BROWSER_RADIUS, shadow: float = 0,
            color_scheme: str = "auto", fit: FitMode = "contain", **properties: Any) -> DeviceFrame:
    """Draw a browser window around *content*: a strip of tabs, a toolbar with the address, and the page.

    The content is fitted to the page area (see :meth:`~svgwriter.Element.fit`), lined up with its top, and
    clipped to the window's rounded bottom corners. The window's top left corner is at the origin.

    Parameters
    ----------
    content : Element or None
        The page, drawn at any size; None leaves the page empty.
    size : str, PageSize or (float, float), optional
        The page area's size, with the tabs and toolbar added above it: a name from ``svg.sizes``
        (``"desktop"``, ``"slide-16:9"``, ...), a :class:`~svgwriter.PageSize`, or a width and height in user
        units. Defaults to ``"desktop"``, 1280 by 800.
    url : str, optional
        The address in the address field. One starting with ``https://`` shows a lock and drops the scheme;
        the host is drawn darker than the rest. Defaults to None, an empty field.
    tabs : sequence of str, optional
        Titles of the open tabs, the first one active; long titles are shortened to fit. Defaults to None:
        no strip of tabs, and the window buttons sit in the toolbar.
    radius : float, optional
        Corner radius of the window. Defaults to 12.
    shadow : float, optional
        How high the window floats over the page: an elevation level (1 for a card, 3 for an overlay), 0 for
        no shadow. Defaults to 0.
    color_scheme : {"auto", "light", "dark"}, optional
        The side of the theme the window and the page show (see :attr:`svgwriter.Element.color_scheme`):
        ``"dark"`` draws a dark window, and the page's roles and unstyled text take the dark theme too. Defaults
        to ``"auto"``, the theme around the frame.
    fit : {"contain", "cover", "fill"}, optional
        How the content is scaled to the page area: whole inside it, covering it (cropped), or stretched.
        Defaults to ``"contain"``.
    **properties
        Attributes of the frame's group (``id=``, ``opacity=``, ``transform=``).

    Returns
    -------
    DeviceFrame
        The window; ``frame.screen`` is the page area, a placement target.

    Raises
    ------
    ValueError
        If the page area has no width or height, `radius` is negative or more than half the window's shorter
        side, or `shadow` is negative.
    TypeError
        For ``dark=``: ``color_scheme="dark"`` replaced it.

    See Also
    --------
    phone : A phone around a screen.

    Notes
    -----
    The frame is a component (``frames.browser``): a saved file keeps the arguments and opens as the window.
    Its colors are the theme's ``frame.*`` roles: ``frame.chrome`` (the tab strip), ``frame.toolbar`` (the
    active tab and the toolbar), ``frame.field`` (the address field), ``frame.text``, ``frame.icon``,
    ``frame.control`` (the window buttons), ``frame.screen`` (the page) and ``frame.edge`` (the outline);
    ``color_scheme="dark"`` takes them from the dark side of the theme.

    Examples
    --------
    >>> import svgwriter as svg
    >>> page = svg.rect(0, 0, 1280, 800, fill="#eef2ff")
    >>> window = svg.frames.browser(page, url="https://example.org/docs", tabs=["Docs", "Blog"])
    >>> window.bbox.width, window.bbox.height
    (1280.0, 894.0)
    >>> window.screen.y
    94.0
    >>> svg.frames.browser(None, "slide-4:3").screen.width
    960.0
    >>> svg.frames.browser(None, (640, 400), color_scheme="dark").screen.y
    52.0
    >>> svg.frames.browser(None, (640, 400), radius=0, shadow=1).bbox.width
    640.0
    """
    width, height = device_size(size)
    if width <= 0 or height <= 0:
        raise ValueError(f"a browser's page area needs a positive width and height, got {size!r}")
    titles = [str(title) for title in tabs] if tabs else []
    strip = BROWSER_TABS if titles else 0.0
    top = strip + BROWSER_TOOLBAR
    corner = float(radius)
    if not 0 <= corner <= min(width, top + height) / 2:
        raise ValueError(f"a browser window's radius is between 0 and half its shorter side, got {radius!r}")
    frame = frame_group("browser", color_scheme, properties)
    frame.add(lifted(Rect(0, 0, width, top + height, rx=corner).as_role(role("chrome")), shadow))
    if titles:
        frame.add(Rect(0, strip, width, BROWSER_TOOLBAR).as_role(role("toolbar")))
        frame.add(_tabs(titles, width))
    else:
        frame.add(Rect(0, 0, width, BROWSER_TOOLBAR + corner, rx=corner).as_role(role("toolbar")))
    frame.add(_controls(strip / 2 if titles else BROWSER_TOOLBAR / 2))
    frame.add(_toolbar(url, width, strip, offset=0.0 if titles else BROWSER_TAB["start"]))
    page = marked(Rect(0, top, width, height).as_role(role("screen")), SCREEN)
    display = Group(page, fitted(content, BBox(0, top, width, height), fit))
    display.clip(Rect(0, top - corner, width, height + corner, rx=corner))
    frame.add(display)
    frame.add(Rect(0, top - 1, width, 1).as_role(role("control")))
    frame.add(Rect(0, 0, width, top + height, rx=corner).as_role(role("edge")))
    return frame


def _tinted(drawn: Element) -> Group:
    """*drawn* in a group taking the ``frame.icon`` role, so the icon keeps its own fill and takes the color."""
    return Group(drawn).as_role(role("icon"))


def _controls(middle: float) -> Group:
    """The three round window buttons at the left, centered on height *middle*."""
    return Group(*(Circle(22 + 20 * index, middle, 6) for index in range(3))).as_role(role("control"))


def _tab_outline(left: float, right: float, bottom: float) -> str:
    """A tab from *left* to *right* with rounded top corners, flaring out where it meets the toolbar."""
    top, radius = BROWSER_TAB["top"], BROWSER_TAB["radius"]
    return (f"M{left - radius} {bottom}Q{left} {bottom} {left} {bottom - radius}V{top + radius}"
            f"Q{left} {top} {left + radius} {top}H{right - radius}Q{right} {top} {right} {top + radius}"
            f"V{bottom - radius}Q{right} {bottom} {right + radius} {bottom}Z")


def _shortened(title: str, room: float) -> str:
    """*title*, cut with an ellipsis to about *room* units of text."""
    fits = max(1, int(room / (BROWSER_TEXT * CHARACTER_WIDTH)))
    return title if len(title) <= fits else title[:max(1, fits - 1)].rstrip() + ELLIPSIS


def _tabs(titles: list[str], width: float) -> Group:
    """The strip of tabs: the first one active and joined to the toolbar, the others as titles with dividers."""
    start, padding, close = BROWSER_TAB["start"], BROWSER_TAB["padding"], BROWSER_TAB["close"]
    plus_room = BROWSER_TABS
    wide = min(BROWSER_TAB["width"], (width - start - plus_room) / len(titles))
    middle = (BROWSER_TAB["top"] + BROWSER_TABS) / 2
    baseline = middle + BROWSER_TEXT * 0.35
    strip = Group()
    line = BROWSER_STROKE * ICON_GRID / close
    for index, title in enumerate(titles):
        left = start + index * wide
        words = _shortened(title, wide - 2 * padding - close - 6)
        if index == 0:
            strip.add(Path(_tab_outline(left, left + wide, BROWSER_TABS)).as_role(role("toolbar")))
            strip.add(Text(words, x=left + padding, y=baseline, font_size=BROWSER_TEXT).as_role(role("text")))
        else:
            strip.add(Text(words, x=left + padding, y=baseline, font_size=BROWSER_TEXT).as_role(role("icon")))
            if index > 1:
                strip.add(Rect(left - 0.5, middle - 8, 1, 16).as_role(role("control")))
        strip.add(_tinted(icon("ui.close", close, stroke_width=line)
                          .translate(left + wide - padding - close, middle - close / 2)))
    plus = BROWSER_ICON * 0.8
    strip.add(_tinted(icon("ui.plus", plus, stroke_width=BROWSER_STROKE * ICON_GRID / plus)
                      .translate(start + len(titles) * wide + (plus_room - plus) / 2, middle - plus / 2)))
    return strip


def _address(url: str, x: float, middle: float) -> Text:
    """The address at *x*: the host in the text color and the rest of it muted."""
    shown = url[len(SECURE):] if url.startswith(SECURE) else url
    cut = shown.find("/", shown.find("//") + 2 if "//" in shown else 0)
    host, rest = (shown, "") if cut < 0 else (shown[:cut], shown[cut:])
    address = Text(x=x, y=middle + BROWSER_TEXT * 0.35, font_size=BROWSER_TEXT)
    address.add(TSpan(host).as_role(role("text")))
    if rest:
        address.add(TSpan(rest).as_role(role("icon")))
    return address


def _toolbar(url: str | None, width: float, top: float, *, offset: float) -> Group:
    """The back, forward and reload buttons, the address field and the menu button, from height *top*."""
    middle = top + BROWSER_TOOLBAR / 2
    size, line = BROWSER_ICON, BROWSER_STROKE * ICON_GRID / BROWSER_ICON
    bar = Group()
    for index, name in enumerate(("arrows.left", "arrows.right", "arrows.refresh")):
        bar.add(_tinted(icon(name, size, stroke_width=line).translate(offset + 18 + 32 * index, middle - size / 2)))
    left = offset + BROWSER_FIELD["start"]
    tall = BROWSER_FIELD["height"]
    bar.add(Rect(left, middle - tall / 2, width - BROWSER_FIELD["end"] - left, tall, rx=tall / 2)
            .as_role(role("field")))
    text_x = left + 16
    if url is not None and url.startswith(SECURE):
        lock = BROWSER_FIELD["lock"]
        bar.add(_tinted(icon("ui.lock", lock, stroke_width=BROWSER_STROKE * ICON_GRID / lock)
                        .translate(left + 14, middle - lock / 2)))
        text_x = left + 14 + lock + 8
    if url:
        bar.add(_address(url, text_x, middle))
    bar.add(_tinted(icon("ui.more", size).translate(width - 18 - size, middle - size / 2)))
    return bar
