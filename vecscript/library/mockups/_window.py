"""
The desktop window mockup, and the window parts the editor and the terminal share: the title bar with its
buttons, the rounded body and its outline.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, ClassVar, Literal

from ..._internal._component import component
from ...model.elements import Circle, Element, Group, Rect, Text
from ...model.pathdata.data import BBox
from ..icons import icon
from ._constants import (
    CHROMES,
    ICON_GRID,
    WINDOW_BUTTONS,
    WINDOW_MINIMUM,
    WINDOW_RADIUS,
    WINDOW_TEXT,
    WINDOW_TITLE,
)
from ._mockup import FitMode, Mockup, Option, content_size, role, sample

if TYPE_CHECKING:
    from ...model.units.sizes import PageSize
    from ...types import RoleLike

__all__ = ["Chrome", "Window", "Windowed", "title_bar"]

Chrome = Literal["mac", "windows", "plain"]
"""The styles of a window's buttons (see :attr:`Window.chrome`)."""


def _check_chrome(window: Mockup, value: Any) -> Chrome:
    if value not in CHROMES:
        raise ValueError(f"unknown window chrome {value!r}: use {', '.join(map(repr, CHROMES))}")
    return value  # type: ignore[no-any-return]


def _check_title(window: Mockup, value: Any) -> str | None:
    return None if value is None else str(value)


def _buttons(chrome: str, width: float, middle: float) -> Group:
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


def title_bar(title: str | None, chrome: str, width: float, *, height: float = WINDOW_TITLE) -> dict[str, Element]:
    """The title bar's parts: the bar holding the buttons and the title, centered beside round buttons or none,
    at the left beside glyphs."""
    middle = height / 2
    buttons = _buttons(chrome, width, middle)
    bar = Group(buttons)
    parts: dict[str, Element] = {"title_bar": bar, "buttons": buttons}
    if title:
        start = chrome == "windows"
        parts["title"] = bar.add(Text(str(title), x=WINDOW_BUTTONS["start"] - WINDOW_BUTTONS["radius"] if start
                                      else width / 2, y=middle + WINDOW_TEXT * 0.35, font_size=WINDOW_TEXT,
                                      text_anchor=None if start else "middle").as_role(role("text")))
    return parts


class Windowed(Mockup):
    """A desktop window: a rounded body clipped to its corners, a title bar and an outline (Window, Editor, Terminal).

    Subclasses give :meth:`insets` and :meth:`draw_inside`, which adds the window's own parts to its body.
    """

    _parameters: ClassVar[dict[str, tuple[str, Any]]] = {
        "size": ("size", None), "title": ("title", None), "chrome": ("chrome", "mac"),
        "corner_radius": ("corner_radius", WINDOW_RADIUS)}
    _window_name: ClassVar[str] = "a window's"

    title = Option(_check_title, "The title in the title bar, or None.")
    chrome = Option(_check_chrome, "The window buttons: ``\"mac\"``, ``\"windows\"`` or ``\"plain\"``.")

    def window_size(self, box: BBox) -> tuple[float, float]:
        """The whole window's width and height around the screen *box*."""
        top, right, bottom, left = self.insets()
        return left + box.width + right, top + box.height + bottom

    def draw_inside(self, body: Group, box: BBox, width: float, height: float) -> dict[str, Element]:
        """Add the window's own parts to its *body* after the screen, before the title bar, and name them.

        *box* is the screen's box, *width* and *height* the whole window's size. A plain window adds none.
        """
        return {}

    def decorate(self, box: BBox) -> dict[str, Element | None]:
        """The background, the body with the screen, the window's parts and the title bar, and the outline."""
        width, height = self.window_size(box)
        radius = self.radius_or(WINDOW_RADIUS)
        if not 0 <= radius <= min(width, height) / 2:
            raise ValueError(f"{self._window_name} radius is between 0 and half its shorter side, got {radius!r}")
        chrome = Rect(0, 0, width, height, rx=radius).as_role(role("chrome"))
        parts: dict[str, Element | None] = {"shadow": self.lift(chrome), "chrome": chrome}
        body = parts["body"] = Group()
        body.clip(Rect(0, 0, width, height, rx=radius))
        parts["view"] = body.add(self.view(box))
        parts.update(self.draw_inside(body, box, width, height))
        parts["divider"] = body.add(Rect(0, WINDOW_TITLE - 1, width, 1).as_role(role("control")))
        bar = title_bar(self.title, str(self.chrome), width)
        body.add(bar["title_bar"])
        parts.update(bar)
        parts["edge"] = Rect(0, 0, width, height, rx=radius).as_role(role("edge"))
        return parts


@component("mockups.window", category="mockups", tags=("window",),
           preview=lambda: Window(sample(480, 300), title="Preview", shadow=1))
class Window(Windowed):
    """A desktop app window around *content*: a title bar with the window buttons and the title.

    The window's top left corner is at the origin, and the content area is under the title bar. Without a `size`
    the area is the content's own size, so the content shows as it is. See :class:`Mockup` for what every
    mockup shares.

    Parameters
    ----------
    content : Element, optional
        What the window shows. Defaults to None, an empty window.
    size : str, PageSize or (float, float), optional
        The content area's size: a name from ``vs.sizes`` (``"desktop"``, ``"slide-16:9"``, ...), a
        :class:`~vecscript.PageSize` or a width and height. Defaults to None: the content's size, or 640 by 400
        for no content.
    title : str, optional
        The title in the title bar. Defaults to None, no title.
    chrome : {"mac", "windows", "plain"}, optional
        The window buttons (:attr:`chrome`): three round ones at the left (the title centered), minimize,
        maximize and close glyphs at the right (the title at the left), or none (the title centered). Defaults
        to ``"mac"``.
    fit : {"contain", "cover", "fill", "none"}, optional
        How the content is scaled to the area; ``"none"`` keeps its size at the top left. Defaults to
        ``"contain"``.
    corner_radius : float, optional
        Corner radius of the window. Defaults to 10.
    shadow : str, Role or float, optional
        A theme elevation token or an elevation level. Defaults to None.
    **kwargs
        Attributes of the window's group; ``color_scheme="dark"`` draws a dark window, and the content's roles and
        unstyled text take the dark theme too.

    Raises
    ------
    ValueError
        If the area has no width or height, `chrome` is unknown, or `corner_radius` or `shadow` is out of range.

    See Also
    --------
    Editor : A code editor window.
    Terminal : A terminal window.
    Browser : A browser window.

    Notes
    -----
    The window is a component (``mockups.window``). Its parts are ``shadow`` (with a token shadow), ``chrome``
    (the background), ``body`` (everything clipped to the corners), ``view``, ``screen``, ``divider``,
    ``title_bar``, ``buttons``, ``title`` and ``edge`` (the outline). Its colors are the theme's
    ``mockup.chrome``, ``mockup.screen``, ``mockup.text``, ``mockup.control`` (the round buttons), ``mockup.icon``
    (the glyphs) and ``mockup.edge`` roles. The buttons are drawn for a mockup and stand for no particular system.

    Examples
    --------
    >>> import vecscript as vs
    >>> app = vs.VStack(vs.text("Settings", font_size=22), padding=24, width=480, height=300)
    >>> window = vs.mockups.Window(app, title="Preferences")
    >>> window.bbox.width, window.bbox.height
    (480.0, 338.0)
    >>> vs.mockups.Window(size=(320, 200), chrome="windows", shadow=2).screen.y
    38.0
    >>> window.title = "Settings"
    >>> window.parts.title.text_content
    'Settings'
    """

    _screen_name: ClassVar[str] = "a window's content area"

    def __init__(self, content: Element | None = None, size: str | PageSize | tuple[float, float] | None = None, *,
                 title: str | None = None, chrome: Chrome = "mac", fit: FitMode = "contain",
                 corner_radius: float = WINDOW_RADIUS, shadow: RoleLike | float | None = None,
                 parts: Mapping[str, Mapping[str, Any]] | None = None, **kwargs: Any) -> None:
        self._preset(title=title, chrome=chrome)
        super().__init__(content, size, fit=fit, corner_radius=corner_radius, shadow=shadow, parts=parts, **kwargs)

    def insets(self) -> tuple[float, float, float, float]:
        """The title bar above the content area (see :meth:`Mockup.insets`)."""
        return (WINDOW_TITLE, 0.0, 0.0, 0.0)

    def screen_size(self, shown: Element | None) -> tuple[float, float]:
        """:attr:`size`, or the content's own size (640 by 400 without content)."""
        return content_size(self.size, shown, (0.0, 0.0), empty=WINDOW_MINIMUM)
