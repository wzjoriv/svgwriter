"""
The browser mockup: a window with a strip of tabs, a toolbar with the navigation buttons and the address,
and the page.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, ClassVar

from ..._internal._component import component
from ...model.elements import Circle, Element, Group, Path, Rect, Text, TSpan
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
    SECURE,
)
from ._mockup import FitMode, Mockup, Option, role, sample

if TYPE_CHECKING:
    from ...model.units.sizes import PageSize
    from ...types import RoleLike

__all__ = ["Browser", "shortened"]


def _tinted(drawn: Element) -> Group:
    """*drawn* in a group taking the ``mockup.icon`` role, so the icon keeps its own fill and takes the color."""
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


def shortened(title: str, room: float) -> str:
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
        words = shortened(title, wide - 2 * padding - close - 6)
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


def _toolbar(url: str | None, width: float, top: float, *, offset: float) -> dict[str, Element]:
    """The toolbar's parts: the back, forward and reload buttons, the address field (``address``) with the address
    (``url``) and the menu button, from height *top*, in one group (``address_bar``)."""
    middle = top + BROWSER_TOOLBAR / 2
    size, line = BROWSER_ICON, BROWSER_STROKE * ICON_GRID / BROWSER_ICON
    bar = Group()
    for index, name in enumerate(("arrows.left", "arrows.right", "arrows.refresh")):
        bar.add(_tinted(icon(name, size, stroke_width=line).translate(offset + 18 + 32 * index, middle - size / 2)))
    left = offset + BROWSER_FIELD["start"]
    tall = BROWSER_FIELD["height"]
    parts: dict[str, Element] = {"address_bar": bar}
    parts["address"] = bar.add(Rect(left, middle - tall / 2, width - BROWSER_FIELD["end"] - left, tall, rx=tall / 2)
                               .as_role(role("field")))
    text_x = left + 16
    if url is not None and url.startswith(SECURE):
        lock = BROWSER_FIELD["lock"]
        bar.add(_tinted(icon("ui.lock", lock, stroke_width=BROWSER_STROKE * ICON_GRID / lock)
                        .translate(left + 14, middle - lock / 2)))
        text_x = left + 14 + lock + 8
    if url:
        parts["url"] = bar.add(_address(url, text_x, middle))
    bar.add(_tinted(icon("ui.more", size).translate(width - 18 - size, middle - size / 2)))
    return parts


def _check_address(browser: Mockup, value: Any) -> str | None:
    return None if value is None else str(value)


def _check_tabs(browser: Mockup, value: Any) -> tuple[str, ...] | None:
    if value is None:
        return None
    if isinstance(value, str):
        raise TypeError(f"tabs is a sequence of titles (tabs=[{value!r}]), got the string {value!r}")
    return tuple(str(title) for title in value) or None


@component("mockups.browser", category="mockups", tags=("window",),
           preview=lambda: Browser(sample(640, 400), (640, 400), address="https://example.org", tabs=["Home"]))
class Browser(Mockup):
    """A browser window around *content*: a strip of tabs, a toolbar with the address, and the page.

    The content is fitted to the page area (see :meth:`~vecscript.Element.fit`), lined up with its top, and
    clipped to the window's rounded bottom corners. The window's top left corner is at the origin. See
    :class:`Mockup` for what every mockup shares.

    Parameters
    ----------
    content : Element, optional
        The page, drawn at any size. Defaults to None, an empty page.
    size : str, PageSize or (float, float), optional
        The page area's size, with the tabs and toolbar added above it: a name from ``vs.sizes``
        (``"desktop"``, ``"slide-16:9"``, ...), a :class:`~vecscript.PageSize`, or a width and height in user
        units. Defaults to ``"desktop"``, 1280 by 800.
    address : str, optional
        The address in the address field (:attr:`address`). One starting with ``https://`` shows a lock and drops
        the scheme; the host is drawn darker than the rest. Defaults to None, an empty field.
    tabs : sequence of str, optional
        Titles of the open tabs, the first one active; long titles are shortened to fit. Defaults to None: no
        strip of tabs, and the window buttons sit in the toolbar.
    fit : {"contain", "cover", "fill", "none"}, optional
        How the content is scaled to the page area. Defaults to ``"contain"``.
    corner_radius : float, optional
        Corner radius of the window. Defaults to 12.
    shadow : str, Role or float, optional
        A theme elevation token or an elevation level. Defaults to None.
    **kwargs
        Attributes of the window's group; ``color_scheme="dark"`` draws a dark window, and the page's roles and
        unstyled text take the dark theme too.

    Raises
    ------
    ValueError
        If the page area has no width or height or is narrower than the toolbar (248, or 164 with `tabs`), `corner_radius` is negative or more than half the window's
        shorter side, or `shadow` is out of range.
    TypeError
        For ``url=``: `address` replaced it.

    See Also
    --------
    Phone : A phone around a screen.
    Window : A desktop app window.

    Notes
    -----
    The browser is a component (``mockups.browser``). Its parts are ``shadow`` (with a token shadow),
    ``chrome`` (the tab strip), ``toolbar``, ``tabs``, ``buttons`` (the window buttons), ``address_bar``,
    ``address`` (the field), ``url`` (its text), ``view``, ``screen`` (the page), ``divider`` and ``edge`` (the
    outline). Its colors are the theme's ``mockup.chrome``, ``mockup.toolbar``, ``mockup.field``, ``mockup.text``,
    ``mockup.icon``, ``mockup.control``, ``mockup.screen`` and ``mockup.edge`` roles.

    Examples
    --------
    >>> import vecscript as vs
    >>> page = vs.rect(0, 0, 1280, 800, fill="#eef2ff")
    >>> window = vs.mockups.Browser(page, address="https://example.org/docs", tabs=["Docs", "Blog"])
    >>> window.bbox.width, window.bbox.height
    (1280.0, 894.0)
    >>> window.screen.y
    94.0
    >>> vs.mockups.Browser(size="slide-4:3").screen.width
    960.0
    >>> vs.mockups.Browser(size=(640, 400), color_scheme="dark").screen.y
    52.0
    >>> window.address = "https://example.org/blog"
    >>> [span.text_content for span in window.parts.url.find_all("tspan")]
    ['example.org', '/blog']
    """

    _parameters: ClassVar[dict[str, tuple[str, Any]]] = {
        "size": ("size", "desktop"), "address": ("address", None), "tabs": ("tabs", None),
        "corner_radius": ("corner_radius", BROWSER_RADIUS)}
    _screen_name: ClassVar[str] = "a browser's page area"

    address = Option(_check_address, "The address in the address field, or None for an empty field.")
    tabs = Option(_check_tabs, "The titles of the open tabs, the first one active, or None for no strip of tabs.")

    def __init__(self, content: Element | None = None, size: str | PageSize | tuple[float, float] = "desktop", *,
                 address: str | None = None, tabs: Sequence[str] | None = None, fit: FitMode = "contain",
                 corner_radius: float = BROWSER_RADIUS, shadow: RoleLike | float | None = None,
                 parts: Mapping[str, Mapping[str, Any]] | None = None, **kwargs: Any) -> None:
        self._preset(address=address, tabs=tabs)
        super().__init__(content, size, fit=fit, corner_radius=corner_radius, shadow=shadow, parts=parts, **kwargs)

    def insets(self) -> tuple[float, float, float, float]:
        """The strip of tabs and the toolbar above the page (see :meth:`Mockup.insets`)."""
        return ((BROWSER_TABS if self.tabs else 0.0) + BROWSER_TOOLBAR, 0.0, 0.0, 0.0)

    def decorate(self, box: BBox) -> dict[str, Element | None]:
        """The window, the tabs, the toolbar, the page and the outline (see :meth:`Mockup.decorate`)."""
        width, height, top = box.width, box.height, box.y
        titles = list(self.tabs or ())
        strip = top - BROWSER_TOOLBAR
        narrowest = BROWSER_FIELD["start"] + BROWSER_FIELD["end"] + (0.0 if titles else BROWSER_TAB["start"])
        if width < narrowest:
            raise ValueError(f"a browser's page area is at least {narrowest:g} wide to fit its toolbar "
                             f"{'with' if titles else 'without'} tabs, got {width:g}")
        corner = self.radius_or(BROWSER_RADIUS)
        if not 0 <= corner <= min(width, top + height) / 2:
            raise ValueError(f"a browser window's radius is between 0 and half its shorter side, got {corner!r}")
        chrome = Rect(0, 0, width, top + height, rx=corner).as_role(role("chrome"))
        parts: dict[str, Element | None] = {"shadow": self.lift(chrome), "chrome": chrome}
        if titles:
            parts["toolbar"] = Rect(0, strip, width, BROWSER_TOOLBAR).as_role(role("toolbar"))
            parts["tabs"] = _tabs(titles, width)
        else:
            parts["toolbar"] = Rect(0, 0, width, BROWSER_TOOLBAR + corner, rx=corner).as_role(role("toolbar"))
        parts["buttons"] = _controls(strip / 2 if titles else BROWSER_TOOLBAR / 2)
        parts.update(_toolbar(self.address, width, strip, offset=0.0 if titles else BROWSER_TAB["start"]))
        parts["view"] = self.view(box, clip=Rect(0, top - corner, width, height + corner, rx=corner))
        parts["divider"] = Rect(0, top - 1, width, 1).as_role(role("control"))
        parts["edge"] = Rect(0, 0, width, top + height, rx=corner).as_role(role("edge"))
        return parts
