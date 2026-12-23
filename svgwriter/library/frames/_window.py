"""
The desktop window frame, and the window parts the editor and the terminal share: the title bar with its
buttons, the rounded body and its outline.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal

from ...model.elements import Circle, Element, Group, Rect, Text
from ...model.pathdata.data import BBox
from ..icons import icon
from ._constants import (
    CHROMES,
    ICON_GRID,
    SCREEN,
    WINDOW_BUTTONS,
    WINDOW_MINIMUM,
    WINDOW_RADIUS,
    WINDOW_TEXT,
    WINDOW_TITLE,
)
from ._frame import DeviceFrame, FitMode, content_size, fitted, frame_group, lifted, marked, role

if TYPE_CHECKING:
    from ...model.units.sizes import PageSize

__all__ = ["Chrome", "WindowShell", "window"]

Chrome = Literal["mac", "windows", "plain"]


def check_chrome(chrome: str) -> str:
    """*chrome* when it is one of the styles, else a ValueError naming them."""
    if chrome not in CHROMES:
        raise ValueError(f"unknown window chrome {chrome!r}: use {', '.join(map(repr, CHROMES))}")
    return chrome


def check_radius(radius: float, width: float, height: float) -> float:
    """*radius* as a float, or a ValueError when it is negative or more than half the window's shorter side."""
    corner = float(radius)
    if not 0 <= corner <= min(width, height) / 2:
        raise ValueError(f"a window's radius is between 0 and half its shorter side, got {radius!r}")
    return corner


def buttons(chrome: str, width: float, middle: float) -> Group:
    """The window buttons centered on height *middle*: round ones at the left, glyphs at the right, or none."""
    if chrome == "mac":
        start, step, radius = WINDOW_BUTTONS["start"], WINDOW_BUTTONS["step"], WINDOW_BUTTONS["radius"]
        return Group(*(Circle(start + step * index, middle, radius) for index in range(3))).as_role(
            role("control"))
    drawn = Group()
    if chrome == "windows":
        wide, size = WINDOW_BUTTONS["width"], WINDOW_BUTTONS["icon"]
        line = WINDOW_BUTTONS["stroke"] * ICON_GRID / size
        for index, name in enumerate(("ui.minus", "layout.maximize", "ui.close")):
            left = width - wide * (3 - index)
            drawn.add(icon(name, size, stroke_width=line).translate(left + (wide - size) / 2, middle - size / 2))
        drawn.as_role(role("icon"))
    return drawn


def title_bar(title: str | None, chrome: str, width: float, *, height: float = WINDOW_TITLE) -> Group:
    """The window buttons and the title: centered beside round buttons or none, at the left beside glyphs."""
    middle = height / 2
    bar = Group(buttons(chrome, width, middle))
    if title:
        start = chrome == "windows"
        bar.add(Text(str(title), x=WINDOW_BUTTONS["start"] - WINDOW_BUTTONS["radius"] if start else width / 2,
                     y=middle + WINDOW_TEXT * 0.35, font_size=WINDOW_TEXT, text_anchor=None if start else "middle")
                .as_role(role("text")))
    return bar


class WindowShell:
    """The body of a window *width* by *height*: its rounded fill, the area its content is clipped to, and
    its outline, with the parts in between added by the caller."""

    def __init__(self, width: float, height: float, radius: float, shadow: float, maker: str, color_scheme: str,
                 properties: dict[str, Any]) -> None:
        self.width, self.height, self.radius = width, height, radius
        self.frame = frame_group(maker, color_scheme, properties)
        self.frame.add(lifted(Rect(0, 0, width, height, rx=radius).as_role(role("chrome")), shadow))
        self.body = Group()
        self.body.clip(Rect(0, 0, width, height, rx=radius))
        self.frame.add(self.body)

    def add(self, *parts: Element) -> None:
        """Draw *parts* inside the window, clipped to its corners."""
        for part in parts:
            self.body.add(part)

    def screen(self, box: BBox, content: Element | None, fit: FitMode | None) -> None:
        """The screen at *box* (the ``frame.screen`` part) with *content* placed on it by *fit*."""
        face = marked(Rect(box.x, box.y, box.width, box.height).as_role(role("screen")), SCREEN)
        display = Group(face, fitted(content, box, fit))
        display.clip(Rect(box.x, box.y, box.width, box.height))
        self.add(display)

    def done(self) -> DeviceFrame:
        """The frame, with its outline drawn over everything."""
        self.frame.add(Rect(0, 0, self.width, self.height, rx=self.radius).as_role(role("edge")))
        return self.frame


def window(content: Element | None, size: str | PageSize | tuple[float, float] | None = None, *,
           title: str | None = None, chrome: Chrome = "mac", radius: float = WINDOW_RADIUS, shadow: float = 0,
           color_scheme: str = "auto", fit: FitMode | None = "contain", **properties: Any) -> DeviceFrame:
    """Draw a desktop app window around *content*: a title bar with the window buttons and the title.

    The window's top left corner is at the origin, and the content area is under the title bar. Without a
    `size` the area is the content's own size, so the content shows as it is.

    Parameters
    ----------
    content : Element or None
        What the window shows; None leaves it empty.
    size : str, PageSize or (float, float), optional
        The content area's size: a name from ``svg.sizes`` (``"desktop"``, ``"slide-16:9"``, ...), a
        :class:`~svgwriter.PageSize` or a width and height. Defaults to None: the content's size, or 640 by
        400 for no content.
    title : str, optional
        The title in the title bar. Defaults to None, no title.
    chrome : {"mac", "windows", "plain"}, optional
        The window buttons: three round ones at the left (the title centered), minimize, maximize and close
        glyphs at the right (the title at the left), or none (the title centered). Defaults to ``"mac"``.
    radius : float, optional
        Corner radius of the window. Defaults to 10.
    shadow : float, optional
        How high the window floats over the page: an elevation level (1 for a card, 3 for an overlay), 0 for
        no shadow. Defaults to 0.
    color_scheme : {"auto", "light", "dark"}, optional
        The side of the theme the window and its content show (see :attr:`svgwriter.Element.color_scheme`):
        ``"dark"`` draws a dark window, and the content's roles and unstyled text take the dark theme too.
        Defaults to ``"auto"``, the theme around the frame.
    fit : {"contain", "cover", "fill"} or None, optional
        How the content is scaled to the area (see :meth:`~svgwriter.Element.fit`); None keeps its size at
        the top left. Defaults to ``"contain"``.
    **properties
        Attributes of the frame's group (``id=``, ``opacity=``, ``transform=``).

    Returns
    -------
    DeviceFrame
        The window; ``frame.screen`` is the content area, a placement target.

    Raises
    ------
    ValueError
        If the area has no width or height, `chrome` is unknown, or `radius` or `shadow` is out of range.
    TypeError
        For ``dark=``: ``color_scheme="dark"`` replaced it.

    See Also
    --------
    editor : A code editor window.
    terminal : A terminal window.
    browser : A browser window.

    Notes
    -----
    The frame is a component (``frames.window``). Its colors are the theme's ``frame.chrome`` (the title
    bar), ``frame.screen``, ``frame.text`` (the title), ``frame.control`` (the round buttons), ``frame.icon``
    (the glyphs) and ``frame.edge`` roles; ``color_scheme="dark"`` takes them from the dark side of the
    theme. The buttons are drawn for a mockup and stand for no particular system.

    Examples
    --------
    >>> import svgwriter as svg
    >>> app = svg.VStack(svg.text("Settings", font_size=22), padding=24, width=480, height=300)
    >>> frame = svg.frames.window(app, title="Preferences")
    >>> frame.bbox.width, frame.bbox.height
    (480.0, 338.0)
    >>> svg.frames.window(None, (320, 200), chrome="windows", shadow=2).screen.y
    38.0
    """
    chrome = check_chrome(chrome)  # type: ignore[assignment]
    width, height = content_size(size, content, (0.0, 0.0), empty=WINDOW_MINIMUM)
    if width <= 0 or height <= 0:
        raise ValueError(f"a window's content area needs a positive width and height, got {size!r}")
    total = WINDOW_TITLE + height
    shell = WindowShell(width, total, check_radius(radius, width, total), shadow, "window", color_scheme,
                        properties)
    shell.screen(BBox(0, WINDOW_TITLE, width, height), content, fit)
    shell.add(Rect(0, WINDOW_TITLE - 1, width, 1).as_role(role("control")))
    shell.add(title_bar(title, chrome, width))
    return shell.done()
