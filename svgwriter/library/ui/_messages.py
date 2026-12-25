"""
Messages and dividers: ``Alert``, a tinted banner with an icon, ``ChatBubble``, one message of a chat thread, and
``Divider``, a rule with optional text.
"""

from __future__ import annotations

from typing import Any, Literal

from ..._internal._component import component
from ...model.elements import Element, Group, Line, Path, Rect
from ...ops.boolean import union
from ..icons import icon as place_icon
from ._constants import ALERT, ALERT_ICONS, BUTTON_VARIANTS, CHAT_BUBBLE, CHAT_SIDES, DIVIDER, LINE_BOX
from ._style import (
    ButtonVariant,
    Tone,
    check,
    check_tone,
    font_of,
    label,
    measure,
    tinted,
    tone_role,
    ui_role,
    wrap,
)

__all__ = ["Alert", "ChatBubble", "Divider"]


@component("ui.alert", category="ui", tags=("message",),
           preview={"text": "Your trial ends in 3 days.", "title": "Heads up", "tone": "warning"})
class Alert(Group):
    """An alert: a message on a tinted panel with a stripe of its tone down the left, an icon and a bold title.

    The message wraps to the panel's `width`; ``"\\n"`` starts a line. The panel grows down to fit it, its top
    left corner at the origin. ``font_size=`` sets the size (the theme's text size by default).

    Parameters
    ----------
    text : str
        The message.
    title : str, optional
        A bold first line in the tone. Defaults to None.
    tone : {"info", "success", "warning", "error", "primary", "neutral"}, optional
        The panel's color. Defaults to ``"info"``.
    icon : str or bool, optional
        True for the tone's icon (``ui.info``, ``ui.check`` or ``ui.warning``), an icon name for another, or
        False for none. Defaults to True.
    width : float, optional
        The panel's width. Defaults to 360.
    **attributes
        Attributes of the alert's group (``font_size=``, ``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    ValueError
        If `width` leaves no room for the text or `tone` is unknown.

    See Also
    --------
    svgwriter.Callout : A speech bubble pointing at something.
    Badge : A status in a word.

    Notes
    -----
    The alert is a component (``ui.alert``) whose parts are ``accent`` (the stripe), ``plate``, ``icon``,
    ``title`` and ``text`` (a group of lines). The stripe takes ``ui.<tone>``, the panel ``ui.<tone>.soft``, the
    icon and title ``ui.<tone>.ink`` and the message ``ui.text``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> saved = svg.ui.Alert("Your changes were saved.", title="Saved", tone="success")
    >>> list(saved.parts), saved.parts.plate.classes
    (['accent', 'plate', 'icon', 'title', 'text'], ['role-ui-success-soft'])
    >>> long = svg.ui.Alert("word " * 40, icon=False, width=240)
    >>> len(long.parts.text) > 3, long.bbox.width
    (True, 240.0)
    """

    text: str
    title: str | None
    tone: Tone
    icon: str | bool
    width: float

    def __init__(self, text: str, *, title: str | None = None, tone: Tone = "info", icon: str | bool = True,
                 width: float = ALERT["width"], **attributes: Any) -> None:
        super().__init__(**attributes)
        self.text, self.title, self.tone, self.icon, self.width = text, title, tone, icon, width

    def draw(self) -> dict[str, Element]:
        """The stripe, the panel, the icon, the title and the message.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> alert = svg.ui.Alert("Hi", icon=False)
        >>> list(alert.draw())
        ['accent', 'plate', 'text']
        """
        tone = check_tone("alert", self.tone)
        size = font_of(self, "text")
        pad, stripe, step = size * ALERT["padding"], ALERT["stripe"], size * ALERT["line_height"]
        name = ALERT_ICONS[tone] if self.icon is True else (str(self.icon) if self.icon else None)
        icon_size = size * ALERT["icon"]
        left = stripe + pad + (icon_size + size * ALERT["gap"] if name else 0.0)
        width = float(self.width)
        room = width - left - pad
        if room <= size:
            raise ValueError(f"an alert {width:g} wide leaves no room for its text")
        lines = wrap(str(self.text), size, room)
        rows = len(lines) + (1 if self.title else 0)
        height = pad * 2 + step * rows
        radius = min(ALERT["radius"], height / 2)
        panel = (f"M{stripe:g} 0 H{width - radius:g} A{radius:g} {radius:g} 0 0 1 {width:g} {radius:g} "
                 f"V{height - radius:g} A{radius:g} {radius:g} 0 0 1 {width - radius:g} {height:g} H{stripe:g} Z")
        parts: dict[str, Element] = {
            "accent": Rect(0, 0, width, height, rx=radius).as_role(tone_role(tone)),
            "plate": Path(panel).as_role(tone_role(tone, "soft"))}
        if name:
            drawn = place_icon(name, icon_size).translate(stripe + pad, pad + (step - icon_size) / 2)
            parts["icon"] = tinted(drawn, tone_role(tone, "ink"))
        y = pad
        if self.title:
            parts["title"] = label(str(self.title), left, y + step / 2, size, tone_role(tone, "ink"), bold=True)
            y += step
        body = Group()
        for line in lines:
            body.add(label(line, left, y + step / 2, size, ui_role("text")))
            y += step
        parts["text"] = body
        return parts


@component("ui.chat_bubble", category="ui", tags=("message",),
           preview={"content": "See you at six!", "side": "end", "time": "18:02"})
class ChatBubble(Group):
    """One message of a chat thread: words or a picture in a rounded bubble with a tail, at one side of the thread.

    The message is a row `width` wide with its top left corner at the origin, so a :class:`~svgwriter.VStack` of
    messages is a thread: a message received sits at the start of its row, one sent at the end. Words wrap to
    the share of the row a bubble and its tail may take (78%); ``"\\n"`` starts a line. Any element works as content too,
    such as a sticker or a photo, drawn at its own size; the ``"ghost"`` variant draws it with no bubble, as
    chat apps show stickers. ``font_size=`` sets the size (the theme's text size by default).

    Parameters
    ----------
    content : str or Element
        The message: words, or an element drawn inside the bubble.
    side : {"start", "end"}, optional
        ``"start"`` for a message received, at the left of a left-to-right thread; ``"end"`` for one sent.
        Defaults to ``"start"``.
    tone : {"neutral", "primary", "info", "success", "warning", "error"}, optional
        The bubble's color. Defaults to None: ``"neutral"`` at the start, ``"primary"`` at the end.
    variant : {"soft", "solid", "outline", "ghost"}, optional
        A tinted bubble with text in the tone, a full one with text on it, an outline, or no bubble. Defaults to
        None: ``"soft"`` at the start, ``"solid"`` at the end.
    time : str, optional
        A muted line under the bubble, such as the time it was sent. Defaults to None.
    tail : bool, optional
        Draw the bubble's tail at its lower corner on its side. Defaults to True.
    width : float, optional
        The row's width, the thread's. Defaults to 320.
    **attributes
        Attributes of the message's group (``font_size=``, ``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    ValueError
        If `side`, `tone` or `variant` is unknown, or `width` leaves no room for the words.

    See Also
    --------
    svgwriter.Callout : A speech bubble pointing at something.
    Avatar : A picture or initials beside a message.

    Notes
    -----
    The message is a component (``ui.chat_bubble``) whose parts are ``row`` (an unpainted rectangle as wide as
    the thread), ``bubble``, ``content`` (a group of lines, or the element) and ``time``. The bubble takes
    ``ui.<tone>.soft``, ``ui.<tone>`` or ``ui.<tone>.edge`` and the words ``ui.<tone>.ink`` or ``ui.<tone>.on``, as
    a :class:`Badge` does; the time takes ``ui.muted``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> thread = svg.VStack(svg.ui.ChatBubble("Are you coming tonight?", time="18:01"),
    ...                     svg.ui.ChatBubble("On my way!", side="end"), gap=8)
    >>> asked, answered = thread.children
    >>> list(answered.parts), answered.parts.bubble.classes
    (['row', 'bubble', 'content'], ['role-ui-primary'])
    >>> asked.bbox.width, answered.parts.bubble.bbox.x + answered.parts.bubble.bbox.width
    (320.0, 320.0)
    >>> sticker = svg.ui.ChatBubble(svg.circle(0, 0, 40, fill="gold"), side="end", variant="ghost")
    >>> "bubble" in sticker.parts, sticker.parts.content.bbox.width
    (False, 80.0)
    """

    content: str | Element
    side: str
    tone: Tone | None
    variant: ButtonVariant | None
    time: str | None
    tail: bool
    width: float

    def __init__(self, content: str | Element, *, side: str = "start", tone: Tone | None = None,
                 variant: ButtonVariant | None = None, time: str | None = None, tail: bool = True,
                 width: float = CHAT_BUBBLE["width"], **attributes: Any) -> None:
        super().__init__(**attributes)
        self.content, self.side, self.tone, self.variant = content, side, tone, variant
        self.time, self.tail, self.width = time, tail, width

    def draw(self) -> dict[str, Element]:
        """The row, the bubble, the words or the element in it, and the time under it.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> chat_bubble = svg.ui.ChatBubble("Hi", time="9:41")
        >>> list(chat_bubble.draw())
        ['row', 'bubble', 'content', 'time']
        """
        side = check("chat_bubble", "side", self.side, CHAT_SIDES)
        sent = side == "end"
        tone = check_tone("chat_bubble", self.tone or ("primary" if sent else "neutral"))
        variant = check("chat_bubble", "variant", self.variant or ("solid" if sent else "soft"), BUTTON_VARIANTS)
        size = font_of(self, "text")
        width = float(self.width)
        pad_x, pad_y = size * CHAT_BUBBLE["padding"], size * CHAT_BUBBLE["padding_y"]
        ghost = variant == "ghost"
        if ghost:
            pad_x = pad_y = 0.0
        ink = tone_role(tone, "on" if variant == "solid" else "ink")
        reach = size * CHAT_BUBBLE["tail"] if self.tail and not ghost else 0.0
        content, inner_width, inner_height = self._content(size, width * CHAT_BUBBLE["share"] - 2 * pad_x - reach,
                                                           ink)
        bubble_width, bubble_height = inner_width + 2 * pad_x, inner_height + 2 * pad_y
        left = width - reach - bubble_width if sent else reach
        content.translate(left + pad_x, pad_y)
        parts: dict[str, Element] = {}
        if not ghost:
            parts["bubble"] = self._bubble(left, bubble_width, bubble_height, size, reach, sent, tone, variant)
        parts["content"] = content
        bottom = bubble_height
        if self.time:
            middle = bottom + size * CHAT_BUBBLE["gap"] + size * CHAT_BUBBLE["time"] * LINE_BOX / 2
            parts["time"] = label(str(self.time), left + bubble_width if sent else left, middle, size * CHAT_BUBBLE["time"],
                                  ui_role("muted"), anchor="end" if sent else "start")
            bottom = middle + size * CHAT_BUBBLE["time"] * LINE_BOX / 2
        return {"row": Rect(0, 0, width, bottom, fill="none"), **parts}

    def _content(self, size: float, room: float, ink: str) -> tuple[Element, float, float]:
        """The words as lines (or a copy of the element) with its top left at the origin, and its size."""
        if isinstance(self.content, Element):
            shown = self.content.copy()
            box = shown.bbox
            if box.empty:
                return Group(shown), 0.0, 0.0
            return Group(shown.translate(-box.x, -box.y)), box.width, box.height
        if room <= size:
            raise ValueError(f"a chat thread {float(self.width):g} wide leaves no room for the words")
        step = size * CHAT_BUBBLE["line_height"]
        lines = wrap(str(self.content), size, room)
        words = Group(*(label(line, 0.0, step * (row + 0.5), size, ink) for row, line in enumerate(lines)))
        widest = max((measure(line, size) for line in lines), default=0.0)
        return words, widest, step * len(lines)

    def _bubble(self, left: float, width: float, height: float, size: float, reach: float, sent: bool, tone: str,
                variant: str) -> Path:
        """The rounded bubble, its tail curling out of the lower corner on its side."""
        corner = min(size * CHAT_BUBBLE["radius"], height / 2, width / 2)
        if variant == "outline":
            half = CHAT_BUBBLE["stroke"] / 2
            body = Rect(left + half, half, width - 2 * half, height - 2 * half, rx=max(corner - half, 0.0))
        else:
            body = Rect(left, 0, width, height, rx=corner)
        outline = body.outline()
        if reach:
            edge, out, step = (left + width, 1.0, -1.0) if sent else (left, -1.0, 1.0)
            tip = (edge + out * reach, height)
            tail = (f"M{edge + step * corner:g} {height - corner:g} L{edge:g} {height - corner:g} "
                    f"Q{edge:g} {height:g} {tip[0]:g} {tip[1]:g} Q{edge + step * reach:g} {height:g} "
                    f"{edge + step * corner:g} {height - reach * 0.6:g} Z")
            outline = union(outline, tail)
        bubble = Path(outline)
        return bubble.as_role({"soft": tone_role(tone, "soft"), "solid": tone_role(tone),
                               "outline": tone_role(tone, "edge")}[variant])


@component("ui.divider", category="ui", tags=("message",), preview={"text": "or"})
class Divider(Group):
    """A divider: a thin horizontal rule, with optional muted text in a gap in it.

    The rule runs `width` long from the origin; with text, its middle line is half a line down so the text's top
    is at the origin. ``font_size=`` sets the text's size (the theme's caption size by default).

    Parameters
    ----------
    text : str, optional
        Text in the rule (``"or"``, a section's name). Defaults to ``""``, a plain rule.
    width : float, optional
        Length of the rule. Defaults to 240.
    text_align : {"center", "start", "end"}, optional
        Where the text sits along the rule. Defaults to ``"center"``.
    **attributes
        Attributes of the divider's group (``font_size=``, ``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    ValueError
        If `text_align` is unknown.

    Notes
    -----
    The divider is a component (``ui.divider``) whose parts are ``lines`` and ``text``, in the ``ui.line`` and
    ``ui.muted`` roles.

    Examples
    --------
    >>> import svgwriter as svg
    >>> len(svg.ui.Divider().parts.lines), len(svg.ui.Divider("or").parts.lines)
    (1, 2)
    >>> divider = svg.ui.Divider("Details", text_align="start")
    >>> divider.parts.text.get("x")
    0.0
    """

    text: str
    width: float
    text_align: Literal["center", "start", "end"]

    def __init__(self, text: str = "", *, width: float = DIVIDER["width"],
                 text_align: Literal["center", "start", "end"] = "center", **attributes: Any) -> None:
        super().__init__(**attributes)
        self.text, self.width, self.text_align = text, width, text_align

    def draw(self) -> dict[str, Element]:
        """The rule, in one or two pieces, and the text.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> divider = svg.ui.Divider("or")
        >>> list(divider.draw())
        ['lines', 'text']
        """
        align = check("divider", "text_align", self.text_align, ("center", "start", "end"))
        width, words = float(self.width), str(self.text)
        lines = Group().as_role(ui_role("line"))
        if not words:
            lines.add(Line(0, 0, width, 0))
            return {"lines": lines}
        size = font_of(self, "label")
        middle, gap = size * LINE_BOX / 2, size * DIVIDER["gap"]
        wide = measure(words, size)
        start = {"start": 0.0, "center": (width - wide) / 2, "end": width - wide}[align]
        if start - gap > 0:
            lines.add(Line(0, middle, start - gap, middle))
        if start + wide + gap < width:
            lines.add(Line(start + wide + gap, middle, width, middle))
        return {"lines": lines, "text": label(words, start, middle, size, ui_role("muted"))}
