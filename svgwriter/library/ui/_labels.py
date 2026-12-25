"""
Labels: ``Badge``, ``Button``, ``Kbd`` and ``Avatar``, small plates of text or a picture in a tone.
"""

from __future__ import annotations

import math
import zlib
from collections.abc import Sequence
from typing import Any

from ..._internal._component import component
from ...model.elements import Circle, Element, Group, Image, Rect
from ..icons import icon as place_icon
from ._constants import (
    AVATAR,
    AVATAR_TONES,
    BADGE,
    BUTTON,
    BUTTON_VARIANTS,
    KEY,
    KEY_JOIN,
    STATUS_TONES,
    VARIANTS,
)
from ._style import (
    ButtonVariant,
    Status,
    Tone,
    Variant,
    check,
    check_tone,
    font_of,
    label,
    measure,
    tinted,
    tone_role,
    ui_role,
)

__all__ = ["Avatar", "Badge", "Button", "Kbd", "key_names", "plate"]



def plate(owner: str, tone: str, variant: str, words: str, icon: str | None, size: float, measures: dict[str, float],
          *, radius: float, width: float | None = None) -> dict[str, Element]:
    """The parts of a badge or button: the plate, then the icon and the text centered on it."""
    variant = check(owner, "variant", variant, BUTTON_VARIANTS if owner == "button" else VARIANTS)
    tone = check_tone(owner, tone)
    height, pad = size * measures["height"], size * measures["padding"]
    icon_size = size * measures["icon"] if icon else 0.0
    gap = size * measures["gap"] if icon and words else 0.0
    text_width = measure(words, size, bold=True) if words else 0.0
    inner = icon_size + gap + text_width
    wide = max(height, pad * 2 + inner) if width is None else float(width)
    corner = min(radius, height / 2)
    if variant == "outline":
        half = measures["stroke"] / 2
        back = Rect(half, half, wide - 2 * half, height - 2 * half, rx=max(corner - half, 0.0))
    else:
        back = Rect(0, 0, wide, height, rx=corner)
    if variant == "ghost":
        back.set("fill", "none")
    else:
        back.as_role({"soft": tone_role(tone, "soft"), "solid": tone_role(tone),
                      "outline": tone_role(tone, "edge")}[variant])
    ink = tone_role(tone, "on" if variant == "solid" else "ink")
    parts: dict[str, Element] = {"plate": back}
    x = (wide - inner) / 2
    if icon:
        parts["icon"] = tinted(place_icon(icon, icon_size).translate(x, (height - icon_size) / 2), ink)
        x += icon_size + gap
    if words:
        parts["text"] = label(words, x, height / 2, size, ink, bold=True)
    return parts


@component("ui.badge", category="ui", tags=("label",), preview={"text": "New", "tone": "success"})
class Badge(Group):
    """A small pill of text in a tone: a status, a tag, a count or a category.

    The badge is a pill as tall as 1.8 times its font size, the text bold and centered, an optional icon before
    it. Its top left corner is at the origin. ``font_size=`` sets the size (the theme's caption size by default)
    and every measure follows it.

    Parameters
    ----------
    text : str, optional
        The words. Defaults to ``""``, an icon alone.
    tone : {"neutral", "primary", "info", "success", "warning", "error"}, optional
        The palette color it takes. Defaults to ``"neutral"``.
    variant : {"soft", "solid", "outline"}, optional
        A tinted fill with text in the tone, a full fill with text on it, or an outline. Defaults to ``"soft"``.
    icon : str, optional
        An icon before the text, by name (``"ui.check"``, see ``svg.icons.list()``). Defaults to None.
    **attributes
        Attributes of the badge's group (``font_size=``, ``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    ValueError
        If `tone` or `variant` is unknown.

    See Also
    --------
    Button : A larger plate that reads as something to press.

    Notes
    -----
    The badge is a component (``ui.badge``) whose parts are ``plate``, ``text`` and ``icon``. Its colors are the
    roles of its tone: ``ui.<tone>.soft``, ``ui.<tone>`` or ``ui.<tone>.edge`` for the plate, ``ui.<tone>.ink`` or
    ``ui.<tone>.on`` for the text.

    Examples
    --------
    >>> import svgwriter as svg
    >>> badge = svg.ui.Badge("Beta", tone="info")
    >>> list(badge.parts), badge.parts.text.text_content
    (['plate', 'text'], 'Beta')
    >>> badge.parts.plate.classes
    ['role-ui-info-soft']
    >>> badge.variant = "solid"
    >>> badge.parts.text.classes
    ['role-ui-info-on']
    """

    text: str
    tone: Tone
    variant: Variant
    icon: str | None

    def __init__(self, text: str = "", *, tone: Tone = "neutral", variant: Variant = "soft", icon: str | None = None,
                 **attributes: Any) -> None:
        super().__init__(**attributes)
        self.text, self.tone, self.variant, self.icon = text, tone, variant, icon

    def draw(self) -> dict[str, Element]:
        """The plate, the icon and the text.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> badge = svg.ui.Badge("3", icon="communication.mail")
        >>> list(badge.draw())
        ['plate', 'icon', 'text']
        """
        size = font_of(self, "badge")
        return plate("badge", self.tone, self.variant, str(self.text), self.icon, size, BADGE,
                     radius=size * BADGE["height"] / 2)


@component("ui.button", category="ui", tags=("control",), preview={"text": "Continue"})
class Button(Group):
    """A button: a rounded plate with a label and an optional icon, in a tone.

    The button is 2.5 times its font size tall, as wide as its content plus room at each end unless given a
    `width`. Its top left corner is at the origin. ``font_size=`` sets the size (the theme's text size by default)
    and every measure follows it.

    Parameters
    ----------
    text : str, optional
        The label. Defaults to ``""``, an icon alone, square.
    tone : {"primary", "neutral", "info", "success", "warning", "error"}, optional
        The palette color it takes. Defaults to ``"primary"``.
    variant : {"solid", "soft", "outline", "ghost"}, optional
        A full fill with the label on it, a tinted fill, an outline, or the label alone. Defaults to ``"solid"``.
    icon : str, optional
        An icon before the label, by name (``"ui.download"``). Defaults to None.
    width : float, optional
        The button's width, the content centered in it. Defaults to None, the content's width.
    corner_radius : float, optional
        Corner radius; half the height or more makes a pill. Defaults to None, 0.45 times the font size.
    **attributes
        Attributes of the button's group (``font_size=``, ``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    ValueError
        If `tone` or `variant` is unknown.

    See Also
    --------
    Badge : A smaller pill for a status or a tag.

    Notes
    -----
    The button is a component (``ui.button``) whose parts are ``plate``, ``text`` and ``icon``. Its colors are the
    roles of its tone (``ui.primary``, ``ui.primary.on``, ...), as for :class:`Badge`. ``element.link(href)`` makes
    it a link in a browser.

    Examples
    --------
    >>> import svgwriter as svg
    >>> save = svg.ui.Button("Save", icon="ui.download")
    >>> list(save.parts), save.parts.plate.classes
    (['plate', 'icon', 'text'], ['role-ui-primary'])
    >>> svg.ui.Button("Cancel", variant="ghost").parts.text.classes
    ['role-ui-primary-ink']
    >>> svg.ui.Button("Wide", width=200).bbox.width
    200.0
    """

    text: str
    tone: Tone
    variant: ButtonVariant
    icon: str | None
    width: float | None
    corner_radius: float | None

    def __init__(self, text: str = "", *, tone: Tone = "primary", variant: ButtonVariant = "solid",
                 icon: str | None = None, width: float | None = None, corner_radius: float | None = None,
                 **attributes: Any) -> None:
        super().__init__(**attributes)
        self.text, self.tone, self.variant, self.icon = text, tone, variant, icon
        self.width, self.corner_radius = width, corner_radius

    def draw(self) -> dict[str, Element]:
        """The plate, the icon and the label.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> button = svg.ui.Button(icon="ui.plus")
        >>> list(button.draw())
        ['plate', 'icon']
        """
        size = font_of(self, "button")
        radius = size * BUTTON["radius"] if self.corner_radius is None else float(self.corner_radius)
        return plate("button", self.tone, self.variant, str(self.text), self.icon, size, BUTTON, radius=radius,
                     width=self.width)


def key_names(keys: str | Sequence[str]) -> list[str]:
    """The keys of a shortcut: ``"Ctrl+Shift+P"`` split at ``+`` (``"Ctrl++"`` ends with the ``+`` key), or a list."""
    if not isinstance(keys, str):
        return [str(key) for key in keys]
    if keys == KEY_JOIN or KEY_JOIN not in keys:
        return [keys]
    if keys.endswith(KEY_JOIN * 2):
        return [*(key for key in keys[:-2].split(KEY_JOIN) if key), KEY_JOIN]
    return [key for key in keys.split(KEY_JOIN) if key]


@component("ui.kbd", category="ui", tags=("label",), preview={"keys": "Ctrl+K"})
class Kbd(Group):
    """Keyboard keys: each key a raised cap with its name, a ``+`` between the keys of a shortcut.

    Each cap is 1.9 times the font size tall and at least as wide, with a darker edge along its bottom.
    The top left corner is at the origin. ``font_size=`` sets the size (the theme's caption size by default).

    Parameters
    ----------
    keys : str or sequence of str
        One key (``"Esc"``), a shortcut written with ``+`` (``"Ctrl+Shift+P"``; ``"Ctrl++"`` for the plus key) or
        the keys as a list (``["⌘", "K"]``).
    **attributes
        Attributes of the group (``font_size=``, ``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    ValueError
        If there are no keys.

    Notes
    -----
    The keys are a component (``ui.kbd``) whose parts are ``keys`` (a group of caps) and ``joins`` (the ``+``
    signs). The caps take the ``ui.key`` and ``ui.key.edge`` roles, their names ``ui.text`` and the signs
    ``ui.muted``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> shortcut = svg.ui.Kbd("Ctrl+Shift+P")
    >>> [word.text_content for word in shortcut.parts.keys.find_all("text")], len(shortcut.parts.joins)
    (['Ctrl', 'Shift', 'P'], 2)
    >>> [word.text_content for word in svg.ui.Kbd("Ctrl++").parts.keys.find_all("text")]
    ['Ctrl', '+']
    """

    keys: str | Sequence[str]

    def __init__(self, keys: str | Sequence[str], **attributes: Any) -> None:
        super().__init__(**attributes)
        self.keys = keys

    def draw(self) -> dict[str, Element]:
        """The caps and the signs between them.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> kbd = svg.ui.Kbd("Esc")
        >>> len(kbd.draw()["keys"])
        1
        """
        names = key_names(self.keys)
        if not names:
            raise ValueError("Kbd has no keys: pass a key name, a shortcut such as 'Ctrl+K' or a list of keys")
        size = font_of(self, "key")
        height, pad, edge, gap = (size * KEY[name] for name in ("height", "padding", "edge", "gap"))
        radius = size * KEY["radius"]
        caps, joins, x = Group(), Group(), 0.0
        for index, name in enumerate(names):
            if index:
                join_width = measure(KEY_JOIN, size)
                joins.add(label(KEY_JOIN, x + gap, (height - edge) / 2, size, ui_role("muted")))
                x += join_width + 2 * gap
            wide = max(height, measure(name, size) + 2 * pad)
            cap = Group(Rect(x, 0, wide, height, rx=radius).as_role(ui_role("key.edge")),
                        Rect(x, 0, wide, height - edge, rx=radius).as_role(ui_role("key")),
                        label(name, x + wide / 2, (height - edge) / 2, size, ui_role("text"), anchor="middle"))
            caps.add(cap)
            x += wide
        return {"keys": caps, "joins": joins}


@component("ui.avatar", category="ui", tags=("label",), preview={"name": "Ada Lovelace", "status": "online"})
class Avatar(Group):
    """A person's avatar: their picture, or their initials on a tinted disc, with an optional status dot.

    The avatar is a circle `size` across (a rounded square with `corner_radius`), its top left corner at the
    origin. Without an `image` it shows the initials of `name` (the first letters of its first and last words)
    in a tone picked from the name, so one name always gets the same color.

    Parameters
    ----------
    name : str, optional
        The person's name. Defaults to ``""``.
    image : str, optional
        A picture to show instead of the initials: a URL, a file path or a data URI, cropped to the shape.
        Defaults to None.
    size : float, optional
        Width and height. Defaults to 40.
    tone : {"primary", "info", "success", "warning", "error", "neutral"}, optional
        The color behind the initials. Defaults to None, one picked from the name.
    corner_radius : float, optional
        Corner radius of a square avatar. Defaults to None, a circle.
    status : {"online", "away", "busy", "offline"}, optional
        A dot at the bottom right in the success, warning, error or neutral tone. Defaults to None.
    **attributes
        Attributes of the avatar's group (``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    ValueError
        If `size` is not positive, or `tone` or `status` is unknown.

    Notes
    -----
    The avatar is a component (``ui.avatar``) whose parts are ``plate``, ``initials`` or ``image``, and
    ``status``. The plate takes ``ui.<tone>.soft``, the initials ``ui.<tone>.ink``, the dot ``ui.<tone>`` and
    its ring ``ui.knob`` (the background color, so the dot stands clear of the plate).

    Examples
    --------
    >>> import svgwriter as svg
    >>> ada = svg.ui.Avatar("Ada Lovelace", status="online")
    >>> ada.parts.initials.text_content, list(ada.parts)
    ('AL', ['plate', 'initials', 'status'])
    >>> ada.parts.status[-1].classes
    ['role-ui-success']
    >>> svg.ui.Avatar("Grace", image="grace.png", size=64).parts.image.href
    'grace.png'
    """

    name: str
    image: str | None
    size: float
    tone: Tone | None
    corner_radius: float | None
    status: Status | None

    def __init__(self, name: str = "", *, image: str | None = None, size: float = AVATAR["size"],
                 tone: Tone | None = None, corner_radius: float | None = None, status: Status | None = None,
                 **attributes: Any) -> None:
        super().__init__(**attributes)
        self.name, self.image, self.size, self.tone = name, image, size, tone
        self.corner_radius, self.status = corner_radius, status

    @property
    def initials(self) -> str:
        """The initials shown without a picture: the first letters of the name's first and last words.

        Examples
        --------
        >>> import svgwriter as svg
        >>> avatar = svg.ui.Avatar("grace brewster hopper")
        >>> avatar.initials, svg.ui.Avatar("Linus").initials
        ('GH', 'L')
        """
        words = str(self.name).split()
        if not words:
            return ""
        return (words[0][0] + (words[-1][0] if len(words) > 1 else "")).upper()

    def _shape(self, size: float) -> Element:
        if self.corner_radius is None:
            return Circle(size / 2, size / 2, size / 2)
        return Rect(0, 0, size, size, rx=min(float(self.corner_radius), size / 2))

    def draw(self) -> dict[str, Element]:
        """The plate, the picture or the initials, and the status dot.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> avatar = svg.ui.Avatar("Ada")
        >>> list(avatar.draw())
        ['plate', 'initials']
        """
        size = float(self.size)
        if size <= 0:
            raise ValueError(f"an avatar's size is positive, got {self.size!r}")
        name = str(self.name)
        tone = AVATAR_TONES[zlib.crc32(name.encode()) % len(AVATAR_TONES)] if self.tone is None else self.tone
        tone = check_tone("avatar", tone)
        parts: dict[str, Element] = {"plate": self._shape(size).as_role(tone_role(tone, "soft"))}
        if self.image is not None:
            picture = Image(str(self.image), 0, 0, size, size,
                            preserve_aspect_ratio="xMidYMid slice")
            parts["image"] = picture.clip(self._shape(size))
        elif self.initials:
            parts["initials"] = label(self.initials, size / 2, size / 2, size * AVATAR["font"],
                                      tone_role(tone, "ink"), anchor="middle", bold=True)
        if self.status is not None:
            state = STATUS_TONES[check("avatar", "status", self.status, tuple(STATUS_TONES))]
            radius, ring = size * AVATAR["status"], size * AVATAR["ring"]
            middle = size / 2 * (1 + math.sqrt(0.5)) if self.corner_radius is None else size - radius
            ring_disc = Circle(middle, middle, radius + ring).as_role(ui_role("knob"))
            dot = Group(ring_disc, Circle(middle, middle, radius).as_role(tone_role(state)))
            parts["status"] = dot
        return parts
