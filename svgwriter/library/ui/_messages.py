"""
Messages and dividers: ``Alert``, a tinted banner with an icon, and ``Divider``, a rule with optional text.
"""

from __future__ import annotations

from typing import Any, Literal

from ..._internal._component import component
from ...model.elements import Element, Group, Line, Path, Rect
from ..icons import icon as place_icon
from ._constants import ALERT, ALERT_ICONS, DIVIDER, LINE_BOX
from ._style import Tone, check, check_tone, font_of, label, measure, tinted, tone_role, ui_role, wrap

__all__ = ["Alert", "Divider"]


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
        >>> list(svg.ui.Alert("Hi", icon=False).draw())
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
    >>> svg.ui.Divider("Details", text_align="start").parts.text.get("x")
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
        >>> list(svg.ui.Divider("or").draw())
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
