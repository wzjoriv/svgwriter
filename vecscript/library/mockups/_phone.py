"""
The phone mockup: a rounded body with side buttons, black front glass, a camera cutout, a status bar and a home
indicator around a screen, in five shapes.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, ClassVar, Literal

from ..._internal._component import component
from ...model.elements import Circle, Element, Group, Path, Rect, Text
from ...model.pathdata.data import BBox
from ..icons import icon
from ._constants import (
    CREASE,
    ICON_GRID,
    LENS,
    PHONE_BEZEL,
    PHONE_BUTTONS,
    PHONE_HINGE,
    PHONE_HOME,
    PHONE_ISLAND,
    PHONE_NOTCH,
    PHONE_PUNCH_HOLE,
    PHONE_RADIUS,
    PHONE_RIM,
    PHONE_SCREENS,
    PHONE_SHAPES,
    PHONE_STATUS,
    PHONE_TIME,
)
from ._mockup import FitMode, Mockup, Option, device_size, role, sample

if TYPE_CHECKING:
    from ...model.units.sizes import PageSize
    from ...types import RoleLike

__all__ = ["Phone", "PhoneShape", "home_indicator", "lens", "status_bar"]

PhoneShape = Literal["island", "notch", "punch_hole", "foldable", "flip"]
"""The phone shapes (see :attr:`Phone.shape`)."""


def _check_shape(phone: Mockup, value: Any) -> PhoneShape | None:
    if value is not None and value not in PHONE_SHAPES:
        raise ValueError(f"unknown phone shape {value!r}: use {', '.join(map(repr, PHONE_SHAPES))} or None")
    return value  # type: ignore[no-any-return]


def _check_status(phone: Mockup, value: Any) -> bool | str:
    return value if isinstance(value, bool) else str(value)


def lens(x: float, y: float, radius: float) -> Group:
    """A camera lens centered at ``(x, y)``."""
    return Group(Circle(x, y, radius, fill=LENS[0]), Circle(x, y, radius * 0.45, fill=LENS[1]))


def status_bar(width: float, bezel: float, time: str, middle: float, cutout: float | None) -> Group:
    """The time on the left and the signal, network and battery icons on the right of a screen *width* wide.

    Their middle is *middle* down from the mockup's top. Beside a *cutout* that wide at the top center each side
    is centered in the room left of it; without one they sit at the edges.
    """
    small, battery, gap, inset = PHONE_STATUS["icon"], PHONE_STATUS["battery"], PHONE_STATUS["gap"], PHONE_STATUS["inset"]
    icons_width = 2 * small + battery + 2 * gap
    if cutout is not None:
        ear = (width - cutout) / 2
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


def home_indicator(box: BBox, wide: float) -> Rect:
    """The home indicator, *wide* across, centered near the bottom of the screen *box*."""
    return Rect(box.x + (box.width - wide) / 2, box.bottom - PHONE_HOME["bottom"] - PHONE_HOME["height"], wide,
                PHONE_HOME["height"], rx=PHONE_HOME["height"] / 2).as_role(role("status"))


def _island(box: BBox) -> Group:
    """The camera pill centered at the top of the screen, with its lens near the right end."""
    wide, tall = PHONE_ISLAND["width"] * box.width, PHONE_ISLAND["height"]
    left, top = box.x + (box.width - wide) / 2, box.y + PHONE_ISLAND["top"]
    radius = PHONE_ISLAND["lens"]
    center = (left + wide - tall / 2, top + tall / 2)
    return Group(Rect(left, top, wide, tall, rx=tall / 2).as_role(role("camera")),
                 Circle(*center, radius, fill=LENS[0]), Circle(*center, radius * 0.45, fill=LENS[1]))


def _notch_width(box: BBox) -> float:
    return PHONE_NOTCH["width"] * box.width


def _notch(box: BBox) -> Group:
    """The notch cut into the top center of the screen, flaring into the top edge, with a speaker and a lens."""
    wide, tall = _notch_width(box), PHONE_NOTCH["height"]
    corner, flare = PHONE_NOTCH["radius"], PHONE_NOTCH["flare"]
    left, top = box.x + (box.width - wide) / 2, box.y
    right, bottom = left + wide, top + tall
    outline = Path(f"M{left - flare} {top}Q{left} {top} {left} {top + flare}V{bottom - corner}"
                   f"Q{left} {bottom} {left + corner} {bottom}H{right - corner}Q{right} {bottom} {right} "
                   f"{bottom - corner}V{top + flare}Q{right} {top} {right + flare} {top}Z").as_role(role("camera"))
    speaker = PHONE_NOTCH["speaker"] * wide
    middle = top + tall / 2 - 2
    grille = Rect(left + (wide - speaker) / 2, middle - 2.5, speaker, 5, rx=2.5, fill=LENS[0])
    return Group(outline, grille, lens(left + (wide + speaker) / 2 + 16, middle, PHONE_NOTCH["lens"]))


def _punch_hole(x: float, box: BBox) -> Group:
    """The camera hole at *x* across, near the top of the screen *box*."""
    radius = PHONE_PUNCH_HOLE["radius"]
    y = box.y + PHONE_PUNCH_HOLE["top"] + radius
    return Group(Circle(x, y, radius).as_role(role("camera")),
                 Circle(x, y, radius * PHONE_PUNCH_HOLE["lens"], fill=LENS[1]))


@component("mockups.phone", category="mockups", tags=("device",), preview=lambda: Phone(sample(360, 760)))
class Phone(Mockup):
    """A phone around *content*: a rounded body, a camera cutout, a status bar and a home indicator.

    The content is fitted to the screen (see :meth:`~vecscript.Element.fit`), lined up with its top, and
    clipped to the screen's rounded corners. The status bar and the home indicator draw over it, so leave the
    top 52 units (44 beside a notch, 34 for the other shapes) and the bottom 20 for them, or turn them off. The
    body's top left corner is at the origin; the side buttons stand out a little to its left and right. See
    :class:`Mockup` for what every mockup shares.

    Parameters
    ----------
    content : Element, optional
        What the screen shows, drawn at any size. Defaults to None, an empty screen.
    size : str, PageSize or (float, float), optional
        The screen's size: a name from ``vs.sizes`` (``"phone"``, ``"instagram-story"``, any with a
        ``-landscape`` suffix), a :class:`~vecscript.PageSize`, or a width and height in user units. Defaults to
        None: ``"phone"``, 360 by 760, the same size as ``vs.Document(size="phone")``; 680 by 760 for
        ``"foldable"`` and 360 by 860 for ``"flip"``.
    shape : {"island", "notch", "punch_hole", "foldable", "flip"} or None, optional
        The phone (:attr:`shape`): a camera pill at the top center, a notch cut into the top edge, a round
        camera hole, an unfolded foldable with a fold down the middle, an open flip phone with a fold across;
        None draws no camera. Defaults to ``"island"``.
    status : bool or str, optional
        Draw the status bar: the time on the left, the signal, network and battery icons on the right, and the
        home indicator at the bottom. A string is the time it shows. Defaults to True, showing ``"9:41"``.
    fit : {"contain", "cover", "fill", "none"}, optional
        How the content is scaled to the screen. Defaults to ``"contain"``.
    corner_radius : float, optional
        Corner radius of the screen; the body's is this plus the bezel. Defaults to None: 13% of the screen's
        shorter side (11% for a camera hole or a flip phone, 5% for a foldable).
    shadow : str, Role or float, optional
        A theme elevation token (``"card"``, ``"raised"``, ``"overlay"``) or an elevation level. Defaults to None.
    **kwargs
        Attributes of the phone's group; ``color_scheme="dark"`` draws a dark body and light status bar text,
        and the content's roles and unstyled text take the dark theme too.

    Raises
    ------
    ValueError
        If the screen has no area, `corner_radius` is negative or more than half its shorter side, `shape` is
        unknown, or `shadow` is out of range.
    TypeError
        For former keywords: ``screen=`` (now `size`), ``radius=`` (now `corner_radius`), ``notch=`` (now
        `shape`) and ``dark=`` (now ``color_scheme=``).

    See Also
    --------
    Tablet : A tablet around a screen.
    Browser : A browser window around a page.
    vecscript.icon : The status bar's icons.

    Notes
    -----
    The phone is a component (``mockups.phone``). Its parts are ``buttons``, ``hinge`` (a flip phone's),
    ``shadow`` (with a token shadow), ``bezel`` (the body), ``glass``, ``view`` (the clipped screen),
    ``screen``, the camera (``island``, ``notch`` or ``punch_hole``), ``crease`` (a fold), ``status_bar`` and
    ``home_indicator``. Its colors are the theme's ``mockup.bezel``, ``mockup.camera``, ``mockup.screen``,
    ``mockup.status`` and ``mockup.control`` roles.

    Examples
    --------
    >>> import vecscript as vs
    >>> app = vs.VStack(vs.text("Hello", font_size=28), padding=(64, 24), width=360, height=760)
    >>> phone = vs.mockups.Phone(app)
    >>> phone.bbox.width, phone.bbox.height
    (395.0, 788.0)
    >>> phone.screen.width, phone.screen.height
    (360.0, 760.0)
    >>> vs.mockups.Phone(size="phone-landscape").screen.width
    760.0
    >>> vs.mockups.Phone(size=(300, 600), status="12:30", shape=None, color_scheme="dark").screen.rx
    39.0
    >>> fold = vs.mockups.Phone(shape="foldable")
    >>> fold.screen.width, "crease" in fold.parts
    (680.0, True)
    >>> phone.status = "10:10"
    >>> "10:10" in phone.to_string()
    True
    """

    _parameters: ClassVar[dict[str, tuple[str, Any]]] = {"shape": ("shape", "island"), "status": ("status", True)}
    _screen_name: ClassVar[str] = "a phone screen"

    shape = Option(_check_shape, "The phone's shape: ``\"island\"``, ``\"notch\"``, "
                                              "``\"punch_hole\"``, ``\"foldable\"``, ``\"flip\"``, or None for no "
                                              "camera.")
    status = Option(_check_status, "Whether the status bar shows, or the time it shows.")

    def __init__(self, content: Element | None = None, size: str | PageSize | tuple[float, float] | None = None, *,
                 shape: PhoneShape | None = "island", status: bool | str = True, fit: FitMode = "contain",
                 corner_radius: float | None = None, shadow: RoleLike | float | None = None,
                 parts: Mapping[str, Mapping[str, Any]] | None = None, **kwargs: Any) -> None:
        self._preset(shape=shape, status=status)
        super().__init__(content, size, fit=fit, corner_radius=corner_radius, shadow=shadow, parts=parts, **kwargs)

    def insets(self) -> tuple[float, float, float, float]:
        """The bezel all around the screen (see :meth:`Mockup.insets`)."""
        return (PHONE_BEZEL, PHONE_BEZEL, PHONE_BEZEL, PHONE_BEZEL)

    def screen_size(self, shown: Element | None) -> tuple[float, float]:
        """:attr:`size`, or the shape's own screen (see :meth:`Mockup.screen_size`)."""
        if self.size is None:
            return PHONE_SCREENS.get(self.shape or "", None) or device_size("phone")
        return super().screen_size(shown)

    def decorate(self, box: BBox) -> dict[str, Element | None]:
        """The buttons, the body, the glass, the screen with the camera and the status bar (see :meth:`Mockup.decorate`)."""
        width, height, bezel, shape = box.width, box.height, PHONE_BEZEL, self.shape
        corner = self.radius_or(PHONE_RADIUS[shape] * min(width, height))
        if not 0 <= corner <= min(width, height) / 2:
            raise ValueError(f"a phone screen's radius is between 0 and half its shorter side, got {corner!r}")
        outer_width, outer_height = width + 2 * bezel, height + 2 * bezel
        parts: dict[str, Element | None] = {"buttons": self._buttons(outer_width, height)}
        if shape == "flip":
            length = PHONE_HINGE["length"] * height
            parts["hinge"] = Group(*(Rect(x, bezel + (height - length) / 2, 2 * PHONE_RIM, length, rx=PHONE_RIM * 0.6)
                                     .as_role(role("bezel")) for x in (-PHONE_RIM, outer_width - PHONE_RIM)))
        body = Rect(0, 0, outer_width, outer_height, rx=corner + bezel).as_role(role("bezel"))
        parts["shadow"] = self.lift(body)
        parts["bezel"] = body
        glass = corner + bezel - PHONE_RIM
        parts["glass"] = Rect(PHONE_RIM, PHONE_RIM, outer_width - 2 * PHONE_RIM, outer_height - 2 * PHONE_RIM,
                              rx=glass).as_role(role("camera"))
        view = parts["view"] = self.view(box, radius=corner)
        if shape in ("foldable", "flip"):
            across = shape == "foldable"
            line = CREASE["width"]
            crease = (Rect(box.x + width / 2 - line / 2, box.y, line, height) if across
                      else Rect(box.x, box.y + height / 2 - line / 2, width, line))
            parts["crease"] = view.add(crease.as_role(role("control")))
            crease.opacity = CREASE["opacity"]
        camera = self._camera(box)
        if camera is not None:
            parts[str(shape) if shape in ("island", "notch") else "punch_hole"] = view.add(camera)
        if self.status:
            time = PHONE_TIME if self.status is True else str(self.status)
            parts["status_bar"] = view.add(status_bar(width, bezel, time, *self._status_line(box)))
            wide = PHONE_HOME["width"] * (width / 2 if shape == "foldable" else width)
            parts["home_indicator"] = view.add(home_indicator(box, wide))
        return parts

    def _buttons(self, outer_width: float, height: float) -> Group:
        return Group(*(Rect(-PHONE_RIM if side == "left" else outer_width - PHONE_RIM, PHONE_BEZEL + start * height,
                            2 * PHONE_RIM, length * height, rx=PHONE_RIM * 0.6).as_role(role("bezel"))
                       for side, start, length in PHONE_BUTTONS))

    def _camera(self, box: BBox) -> Group | None:
        shape = self.shape
        if shape == "island":
            return _island(box)
        if shape == "notch":
            return _notch(box)
        if shape is None:
            return None
        return _punch_hole(box.x + box.width * (0.75 if shape == "foldable" else 0.5), box)

    def _status_line(self, box: BBox) -> tuple[float, float | None]:
        """The status bar's middle and the width of the cutout it parts around (None for none)."""
        if self.shape == "island":
            return box.y + (PHONE_STATUS["height"] / 2 + PHONE_ISLAND["top"] / 2), PHONE_ISLAND["width"] * box.width
        if self.shape == "notch":
            return box.y + PHONE_NOTCH["middle"], _notch_width(box) + 2 * PHONE_NOTCH["flare"]
        if self.shape is None:
            return box.y + PHONE_STATUS["flat"] / 2, None
        return box.y + PHONE_PUNCH_HOLE["top"] + PHONE_PUNCH_HOLE["radius"], None
