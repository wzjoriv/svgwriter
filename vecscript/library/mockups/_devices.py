"""
The tablet and laptop mockups: a tablet with an even bezel, a camera and a status bar, and a laptop's open lid
over its base.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, ClassVar

from ..._internal._component import component
from ...model.elements import Element, Group, Path, Rect
from ...model.pathdata.data import BBox
from ._constants import (
    LAPTOP_BASE,
    LAPTOP_BEZEL,
    PHONE_RIM,
    PHONE_STATUS,
    PHONE_TIME,
    TABLET_BEZEL,
    TABLET_HOME,
    TABLET_LENS,
    TABLET_RADIUS,
)
from ._mockup import FitMode, Mockup, Option, role, sample
from ._phone import _check_status, home_indicator, lens, status_bar

if TYPE_CHECKING:
    from ...model.units.sizes import PageSize
    from ...types import RoleLike

__all__ = ["Laptop", "Tablet"]


@component("mockups.tablet", category="mockups", tags=("device",),
           preview=lambda: Tablet(sample(410, 590), (410, 590)))
class Tablet(Mockup):
    """A tablet around *content*: an even bezel with a camera, a status bar and a home indicator.

    The content is fitted to the screen and clipped to its rounded corners, as on a :class:`Phone`; the status
    bar takes the top 34 units and the home indicator the bottom 20. The body's top left corner is at the
    origin. See :class:`Mockup` for what every mockup shares.

    Parameters
    ----------
    content : Element, optional
        What the screen shows, drawn at any size. Defaults to None, an empty screen.
    size : str, PageSize or (float, float), optional
        The screen's size: a size name (``"tablet"``, ``"tablet-landscape"``, ...), a
        :class:`~vecscript.PageSize` or a width and height. Defaults to ``"tablet"``, 820 by 1180.
    status : bool or str, optional
        Draw the status bar and the home indicator; a string is the time it shows. Defaults to True.
    fit : {"contain", "cover", "fill", "none"}, optional
        How the content is scaled to the screen. Defaults to ``"contain"``.
    corner_radius : float, optional
        Corner radius of the screen. Defaults to None, 3% of the screen's shorter side.
    shadow : str, Role or float, optional
        A theme elevation token or an elevation level. Defaults to None.
    **kwargs
        Attributes of the tablet's group; ``color_scheme="dark"`` draws a dark body and light status text, and
        the content's roles and unstyled text take the dark theme too.

    Raises
    ------
    ValueError
        If the screen has no area, `corner_radius` does not fit it, or `shadow` is out of range.

    See Also
    --------
    Phone : A phone around a screen.
    Laptop : A laptop around a screen.

    Notes
    -----
    The tablet is a component (``mockups.tablet``). Its parts are ``shadow`` (with a token shadow), ``bezel``,
    ``glass``, ``camera``, ``view``, ``screen``, ``status_bar`` and ``home_indicator``, colored like a
    :class:`Phone`'s.

    Examples
    --------
    >>> import vecscript as vs
    >>> tablet = vs.mockups.Tablet(vs.rect(0, 0, 820, 1180, fill="#e0f2fe"))
    >>> tablet.bbox.width, tablet.bbox.height
    (864.0, 1224.0)
    >>> vs.mockups.Tablet(size="tablet-landscape", status=False).screen.width
    1180.0
    """

    _parameters: ClassVar[dict[str, tuple[str, Any]]] = {"size": ("size", "tablet"), "status": ("status", True)}
    _screen_name: ClassVar[str] = "a tablet screen"

    status = Option(_check_status, "Whether the status bar shows, or the time it shows.")

    def __init__(self, content: Element | None = None, size: str | PageSize | tuple[float, float] = "tablet", *,
                 status: bool | str = True, fit: FitMode = "contain", corner_radius: float | None = None,
                 shadow: RoleLike | float | None = None, parts: Mapping[str, Mapping[str, Any]] | None = None,
                 **kwargs: Any) -> None:
        self._preset(status=status)
        super().__init__(content, size, fit=fit, corner_radius=corner_radius, shadow=shadow, parts=parts, **kwargs)

    def insets(self) -> tuple[float, float, float, float]:
        """The even bezel (see :meth:`Mockup.insets`)."""
        return (TABLET_BEZEL, TABLET_BEZEL, TABLET_BEZEL, TABLET_BEZEL)

    def decorate(self, box: BBox) -> dict[str, Element | None]:
        """The body, the glass, the camera and the screen with the status bar (see :meth:`Mockup.decorate`)."""
        width, height, bezel = box.width, box.height, TABLET_BEZEL
        corner = self.radius_or(TABLET_RADIUS * min(width, height))
        if not 0 <= corner <= min(width, height) / 2:
            raise ValueError(f"a tablet screen's radius is between 0 and half its shorter side, got {corner!r}")
        outer_width, outer_height = width + 2 * bezel, height + 2 * bezel
        body = Rect(0, 0, outer_width, outer_height, rx=corner + bezel).as_role(role("bezel"))
        parts: dict[str, Element | None] = {"shadow": self.lift(body), "bezel": body}
        parts["glass"] = Rect(PHONE_RIM, PHONE_RIM, outer_width - 2 * PHONE_RIM, outer_height - 2 * PHONE_RIM,
                              rx=corner + bezel - PHONE_RIM).as_role(role("camera"))
        parts["camera"] = (lens(bezel / 2, outer_height / 2, TABLET_LENS) if width > height
                           else lens(outer_width / 2, bezel / 2, TABLET_LENS))
        view = parts["view"] = self.view(box, radius=corner)
        if self.status:
            time = PHONE_TIME if self.status is True else str(self.status)
            parts["status_bar"] = view.add(status_bar(width, bezel, time, box.y + PHONE_STATUS["flat"] / 2, None))
            parts["home_indicator"] = view.add(home_indicator(box, TABLET_HOME * width))
        return parts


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


@component("mockups.laptop", category="mockups", tags=("device",),
           preview=lambda: Laptop(sample(640, 400), (640, 400)))
class Laptop(Mockup):
    """A laptop around *content*: the open lid's bezel with a camera over a flat base.

    The content is fitted to the screen and clipped to it. The lid's top left corner is at the origin; the base
    reaches a little past the lid on both sides. See :class:`Mockup` for what every mockup shares.

    Parameters
    ----------
    content : Element, optional
        What the screen shows, drawn at any size. Defaults to None, an empty screen.
    size : str, PageSize or (float, float), optional
        The screen's size: a size name, a :class:`~vecscript.PageSize` or a width and height. Defaults to
        ``"laptop"``, 1440 by 900.
    fit : {"contain", "cover", "fill", "none"}, optional
        How the content is scaled to the screen. Defaults to ``"contain"``.
    corner_radius : float, optional
        Corner radius of the screen. Defaults to 0, square corners.
    shadow : str, Role or float, optional
        A theme elevation token or an elevation level. Defaults to None.
    **kwargs
        Attributes of the laptop's group; ``color_scheme="dark"`` draws a dark body, and the content's roles and
        unstyled text take the dark theme too.

    Raises
    ------
    ValueError
        If the screen has no area, `corner_radius` does not fit it, or `shadow` is out of range.

    See Also
    --------
    Tablet : A tablet around a screen.
    Browser : A browser window, to put on the screen.

    Notes
    -----
    The laptop is a component (``mockups.laptop``). Its parts are ``shadow`` (with a token shadow), ``body``
    (the lid and the base), ``lid``, ``base``, ``glass``, ``camera``, ``view`` and ``screen``; its colors are
    ``mockup.bezel`` (the lid's rim and the base), ``mockup.camera`` (the bezel's glass), ``mockup.screen`` and
    ``mockup.control`` (the notch).

    Examples
    --------
    >>> import vecscript as vs
    >>> laptop = vs.mockups.Laptop()
    >>> laptop.screen.bbox
    BBox(x=16.0, y=22.0, width=1440.0, height=900.0)
    >>> page = vs.mockups.Browser(size=(1440, 806), address="https://example.org")
    >>> vs.mockups.Laptop(page, fit="fill").content is page
    True
    """

    _parameters: ClassVar[dict[str, tuple[str, Any]]] = {"size": ("size", "laptop"), "corner_radius": ("corner_radius", 0.0)}
    _screen_name: ClassVar[str] = "a laptop screen"

    def __init__(self, content: Element | None = None, size: str | PageSize | tuple[float, float] = "laptop", *,
                 fit: FitMode = "contain", corner_radius: float = 0, shadow: RoleLike | float | None = None,
                 parts: Mapping[str, Mapping[str, Any]] | None = None, **kwargs: Any) -> None:
        super().__init__(content, size, fit=fit, corner_radius=corner_radius, shadow=shadow, parts=parts, **kwargs)

    def insets(self) -> tuple[float, float, float, float]:
        """The lid's bezel (see :meth:`Mockup.insets`); the base hangs below it."""
        return (LAPTOP_BEZEL["top"], LAPTOP_BEZEL["side"], LAPTOP_BEZEL["bottom"], LAPTOP_BEZEL["side"])

    def decorate(self, box: BBox) -> dict[str, Element | None]:
        """The lid over the base, the glass, the camera and the screen (see :meth:`Mockup.decorate`)."""
        width, height = box.width, box.height
        corner = self.radius_or(0.0)
        if not 0 <= corner <= min(width, height) / 2:
            raise ValueError(f"a laptop screen's radius is between 0 and half its shorter side, got {corner!r}")
        side, top, rim = LAPTOP_BEZEL["side"], LAPTOP_BEZEL["top"], LAPTOP_BEZEL["rim"]
        lid_width, lid_height = width + 2 * side, height + top + LAPTOP_BEZEL["bottom"]
        radius = LAPTOP_BEZEL["radius"]
        lid = Rect(0, 0, lid_width, lid_height, rx=radius).as_role(role("bezel"))
        base = _base(lid_width, lid_height)
        body = Group(lid, base)
        return {"shadow": self.lift(body), "body": body, "lid": lid, "base": base,
                "glass": Rect(rim, rim, lid_width - 2 * rim, lid_height - 2 * rim, rx=radius - rim)
                .as_role(role("camera")),
                "camera": lens(lid_width / 2, top / 2, LAPTOP_BEZEL["lens"]),
                "view": self.view(box, radius=corner or None)}
