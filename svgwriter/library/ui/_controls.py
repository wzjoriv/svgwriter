"""
Form controls: ``Toggle``, ``Checkbox``, ``Radio`` and ``Slider``, drawn on or off (or at a value), with their text.
"""

from __future__ import annotations

from typing import Any

from ..._internal._component import component
from ...model.elements import Circle, Element, Group, Line, Rect
from ._constants import CHECKBOX, SLIDER, TOGGLE
from ._meters import fraction
from ._style import Tone, check_mark, check_tone, font_of, label, tone_role, ui_role

__all__ = ["Checkbox", "Radio", "Slider", "Toggle"]


def _text_after(parts: dict[str, Element], words: str, x: float, middle: float, size: float) -> dict[str, Element]:
    if words:
        parts["text"] = label(words, x, middle, size, ui_role("text"))
    return parts


@component("ui.toggle", category="ui", tags=("control",), preview={"text": "Wi-Fi", "checked": True})
class Toggle(Group):
    """A switch: a pill-shaped track with a round knob at its left when off and at its right, tinted, when on.

    The switch's top left corner is at the origin, its text after it. ``font_size=`` sets the size (the theme's
    text size by default): the track is 1.45 times the font size tall and 2.6 times wide.

    Parameters
    ----------
    text : str, optional
        The text after the switch. Defaults to ``""``, none.
    checked : bool, optional
        Whether it is on. Defaults to False.
    tone : {"primary", "neutral", "info", "success", "warning", "error"}, optional
        The track's color when on. Defaults to ``"primary"``.
    **attributes
        Attributes of the switch's group (``font_size=``, ``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    ValueError
        If `tone` is unknown.

    See Also
    --------
    Checkbox : A box with a check mark.

    Notes
    -----
    The switch is a component (``ui.toggle``) whose parts are ``track``, ``knob`` and ``text``. The track takes
    ``ui.<tone>`` when on and ``ui.control`` when off, the knob ``ui.knob``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> wifi = svg.ui.Toggle("Wi-Fi", checked=True)
    >>> wifi.parts.track.classes, wifi.parts.text.text_content
    (['role-ui-primary'], 'Wi-Fi')
    >>> left = wifi.parts.knob.get("cx")
    >>> wifi.checked = False
    >>> wifi.parts.knob.get("cx") < left, wifi.parts.track.classes
    (True, ['role-ui-control'])
    """

    text: str
    checked: bool
    tone: Tone

    def __init__(self, text: str = "", *, checked: bool = False, tone: Tone = "primary", **attributes: Any) -> None:
        super().__init__(**attributes)
        self.text, self.checked, self.tone = text, checked, tone

    def draw(self) -> dict[str, Element]:
        """The track, the knob and the text.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> toggle = svg.ui.Toggle()
        >>> list(toggle.draw())
        ['track', 'knob']
        """
        tone = check_tone("toggle", self.tone)
        size = font_of(self, "control")
        height, width = size * TOGGLE["height"], size * TOGGLE["width"]
        radius = height / 2 - size * TOGGLE["inset"]
        on = bool(self.checked)
        parts: dict[str, Element] = {
            "track": Rect(0, 0, width, height, rx=height / 2).as_role(tone_role(tone) if on else ui_role("control")),
            "knob": Circle(width - height / 2 if on else height / 2, height / 2, radius).as_role(ui_role("knob"))}
        return _text_after(parts, str(self.text), width + size * TOGGLE["gap"], height / 2, size)


@component("ui.checkbox", category="ui", tags=("control",), preview={"text": "Remember me", "checked": True})
class Checkbox(Group):
    """A checkbox: a small rounded box, empty, checked (tinted, with a check mark) or mixed (with a dash).

    The box's top left corner is at the origin, its text after it. ``font_size=`` sets the size (the theme's
    text size by default): the box is 1.15 times the font size across.

    Parameters
    ----------
    text : str, optional
        The text after the box. Defaults to ``""``, none.
    checked : bool or None, optional
        Checked, empty, or None for mixed (some of a group checked). Defaults to False.
    tone : {"primary", "neutral", "info", "success", "warning", "error"}, optional
        The box's color when checked or mixed. Defaults to ``"primary"``.
    **attributes
        Attributes of the checkbox's group (``font_size=``, ``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    ValueError
        If `tone` is unknown.

    See Also
    --------
    Radio : A round button for one choice among several.
    Toggle : A switch.

    Notes
    -----
    The checkbox is a component (``ui.checkbox``) whose parts are ``box``, ``mark`` and ``text``. The box takes
    ``ui.<tone>`` when checked or mixed and ``ui.field`` when empty, the mark ``ui.<tone>.on``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> box = svg.ui.Checkbox("Remember me", checked=True)
    >>> list(box.parts), box.parts.box.classes
    (['box', 'mark', 'text'], ['role-ui-primary'])
    >>> box.checked = False
    >>> list(box.parts), box.parts.box.classes
    (['box', 'text'], ['role-ui-field'])
    >>> svg.ui.Checkbox(checked=None).parts.mark.tag
    'line'
    """

    text: str
    checked: bool | None
    tone: Tone

    def __init__(self, text: str = "", *, checked: bool | None = False, tone: Tone = "primary",
                 **attributes: Any) -> None:
        super().__init__(**attributes)
        self.text, self.checked, self.tone = text, checked, tone

    def draw(self) -> dict[str, Element]:
        """The box, the check mark or dash, and the text.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> checkbox = svg.ui.Checkbox(checked=True)
        >>> list(checkbox.draw())
        ['box', 'mark']
        """
        tone = check_tone("checkbox", self.tone)
        size = font_of(self, "control")
        box, radius, line = size * CHECKBOX["size"], size * CHECKBOX["radius"], size * CHECKBOX["check"]
        parts: dict[str, Element]
        if self.checked is False:
            half = CHECKBOX["stroke"] / 2
            parts = {"box": Rect(half, half, box - 2 * half, box - 2 * half, rx=radius).as_role(ui_role("field"))}
        else:
            parts = {"box": Rect(0, 0, box, box, rx=radius).as_role(tone_role(tone))}
            if self.checked is None:
                inset = box * CHECKBOX["dash"]
                dash = Line(inset, box / 2, box - inset, box / 2, stroke="currentColor", stroke_width=line,
                            stroke_linecap="round")
                parts["mark"] = dash.as_role(tone_role(tone, "on"))
            else:
                parts["mark"] = check_mark(0, 0, box, line, tone_role(tone, "on"))
        return _text_after(parts, str(self.text), box + size * CHECKBOX["gap"], box / 2, size)


@component("ui.radio", category="ui", tags=("control",), preview={"text": "Monthly", "checked": True})
class Radio(Group):
    """A radio button: a small circle, empty, or tinted with a dot when it is the choice made.

    The circle's top left corner is at the origin, its text after it. ``font_size=`` sets the size (the theme's
    text size by default): the circle is 1.15 times the font size across.

    Parameters
    ----------
    text : str, optional
        The text after the circle. Defaults to ``""``, none.
    checked : bool, optional
        Whether it is the choice made. Defaults to False.
    tone : {"primary", "neutral", "info", "success", "warning", "error"}, optional
        The circle's color when checked. Defaults to ``"primary"``.
    **attributes
        Attributes of the button's group (``font_size=``, ``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    ValueError
        If `tone` is unknown.

    Notes
    -----
    The radio button is a component (``ui.radio``) whose parts are ``circle``, ``dot`` and ``text``. The circle
    takes ``ui.<tone>`` when checked and ``ui.field`` when not, the dot ``ui.<tone>.on``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> plans = svg.VStack(svg.ui.Radio("Monthly", checked=True), svg.ui.Radio("Yearly"), gap=8)
    >>> [list(choice.parts) for choice in plans.slots]
    [['circle', 'dot', 'text'], ['circle', 'text']]
    """

    text: str
    checked: bool
    tone: Tone

    def __init__(self, text: str = "", *, checked: bool = False, tone: Tone = "primary", **attributes: Any) -> None:
        super().__init__(**attributes)
        self.text, self.checked, self.tone = text, checked, tone

    def draw(self) -> dict[str, Element]:
        """The circle, the dot and the text.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> radio = svg.ui.Radio()
        >>> list(radio.draw())
        ['circle']
        """
        tone = check_tone("radio button", self.tone)
        size = font_of(self, "control")
        box = size * CHECKBOX["size"]
        middle = box / 2
        parts: dict[str, Element]
        if self.checked:
            parts = {"circle": Circle(middle, middle, middle).as_role(tone_role(tone)),
                     "dot": Circle(middle, middle, size * CHECKBOX["dot"]).as_role(tone_role(tone, "on"))}
        else:
            parts = {"circle": Circle(middle, middle, middle - CHECKBOX["stroke"] / 2).as_role(ui_role("field"))}
        return _text_after(parts, str(self.text), box + size * CHECKBOX["gap"], middle, size)


@component("ui.slider", category="ui", tags=("control",), preview={"value": 0.6})
class Slider(Group):
    """A slider: a thin track, tinted up to its value, with a round knob at the value.

    The knob's center runs `width` long, from 0 at the left to 1 at the right, and the track reaches past it by the
    knob's radius at each end, so the slider is `width` plus the knob's diameter wide whatever its value; its top
    left corner is at the origin. Setting :attr:`value` draws it again, and
    ``slider.animate.value(0.9, 1)`` slides it.

    Parameters
    ----------
    value : float, optional
        Where the knob sits, from 0 at the left to 1 at the right; values outside are clamped. Defaults to 0.5.
    width : float, optional
        How far the knob travels from 0 to 1. Defaults to 160.
    tone : {"primary", "neutral", "info", "success", "warning", "error"}, optional
        The color of the track up to the knob and of the knob's ring. Defaults to ``"primary"``.
    **attributes
        Attributes of the slider's group (``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    TypeError
        If `value` is not a number.
    ValueError
        If `width` is not positive or `tone` is unknown.

    See Also
    --------
    ProgressBar : A filled bar without a knob.

    Notes
    -----
    The slider is a component (``ui.slider``) whose parts are ``track``, ``bar`` and ``knob``, in the
    ``ui.track``, ``ui.<tone>`` and ``ui.knob`` roles (the knob's ring is ``ui.<tone>``).

    Examples
    --------
    >>> import svgwriter as svg
    >>> volume = svg.ui.Slider(0.25, width=200)
    >>> volume.parts.knob[0].get("cx"), volume.bbox.width
    (58.0, 216.0)
    """

    value: float
    width: float
    tone: Tone

    def __init__(self, value: float = 0.5, *, width: float = SLIDER["width"], tone: Tone = "primary",
                 **attributes: Any) -> None:
        super().__init__(**attributes)
        self.value, self.width, self.tone = value, width, tone

    def draw(self) -> dict[str, Element]:
        """The track, the tinted part of it and the knob.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> slider = svg.ui.Slider()
        >>> list(slider.draw())
        ['track', 'bar', 'knob']
        """
        width = float(self.width)
        if width <= 0:
            raise ValueError(f"a slider's width is positive, got {self.width!r}")
        at, tone = fraction("slider", self.value), check_tone("slider", self.tone)
        knob, height, ring = SLIDER["knob"], SLIDER["height"], SLIDER["stroke"]
        top = knob - height / 2
        middle_x = knob + width * at
        return {
            "track": Rect(0, top, width + 2 * knob, height, rx=height / 2).as_role(ui_role("track")),
            "bar": Rect(0, top, knob + width * at, height, rx=height / 2).as_role(tone_role(tone)),
            "knob": Group(Circle(middle_x, knob, knob).as_role(tone_role(tone)),
                          Circle(middle_x, knob, knob - ring).as_role(ui_role("knob")))}
