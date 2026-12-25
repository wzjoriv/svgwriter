"""
Navigation: ``Tabs``, ``Breadcrumbs`` and ``Steps``, a row of places with the current one marked.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Literal

from ..._internal._component import component
from ..._internal._messages import count
from ...model.elements import Circle, Element, Group, Line, Rect
from ._constants import BREADCRUMBS, LINE_BOX, STEPS, TAB_VARIANTS, TABS
from ._style import (
    Tone,
    check,
    check_mark,
    check_tone,
    chevron,
    colored_line,
    font_of,
    label,
    measure,
    tone_role,
    ui_role,
)

__all__ = ["Breadcrumbs", "Steps", "Tabs"]


def _index(owner: str, name: str, value: Any, count: int) -> int:
    """*value* as an index into *count* items (negative ones count from the end), else a ValueError."""
    index = int(value)
    if not -count <= index < count:
        raise ValueError(f"{owner} {name} {value!r} is out of range for {count} items")
    return index % count


@component("ui.tabs", category="ui", tags=("navigation",),
           preview={"tabs": ["Overview", "Activity", "Settings"], "selected": 0})
class Tabs(Group):
    """A row of tabs with the selected one marked by a line under it or a tinted pill behind it.

    The selected tab's text is bold, the others muted. The top left corner is at the origin. ``font_size=`` sets
    the size (the theme's text size by default) and the tabs' height and room follow it.

    Parameters
    ----------
    tabs : sequence of str
        The tabs' titles, in order.
    selected : int, optional
        The index of the selected tab; negative counts from the end. Defaults to 0.
    variant : {"underline", "pills"}, optional
        A line under the selected tab on a rule under every tab, or a tinted pill behind it. Defaults to
        ``"underline"``.
    tone : {"primary", "neutral", "info", "success", "warning", "error"}, optional
        The color of the mark. Defaults to ``"primary"``.
    **attributes
        Attributes of the row's group (``font_size=``, ``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    ValueError
        If there are no tabs, `selected` is out of range, or `variant` or `tone` is unknown.

    Notes
    -----
    The tabs are a component (``ui.tabs``) whose parts are ``rule`` (underline only), ``indicator`` and ``titles``.
    The rule takes ``ui.line``, the line ``ui.<tone>`` and the pill ``ui.<tone>.soft``; the selected title takes
    ``ui.text`` (``ui.<tone>.ink`` on a pill) and the others ``ui.muted``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> tabs = svg.ui.Tabs(["Overview", "Activity", "Settings"], selected=1)
    >>> [title.classes for title in tabs.parts.titles]
    [['role-ui-muted'], ['role-ui-text'], ['role-ui-muted']]
    >>> tabs.variant = "pills"
    >>> tabs.parts.indicator.classes, list(tabs.parts)
    (['role-ui-primary-soft'], ['indicator', 'titles'])
    """

    tabs: Sequence[str]
    selected: int
    variant: Literal["underline", "pills"]
    tone: Tone

    def __init__(self, tabs: Sequence[str], *, selected: int = 0, variant: Literal["underline", "pills"] = "underline",
                 tone: Tone = "primary", **attributes: Any) -> None:
        super().__init__(**attributes)
        self.tabs, self.selected, self.variant, self.tone = tabs, selected, variant, tone

    def draw(self) -> dict[str, Element]:
        """The rule, the mark on the selected tab and the titles.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> tabs = svg.ui.Tabs(["One"])
        >>> list(tabs.draw())
        ['rule', 'indicator', 'titles']
        """
        titles = [str(title) for title in self.tabs]
        if not titles:
            raise ValueError("Tabs has no tabs: pass their titles")
        chosen = _index("tabs", "selected", self.selected, len(titles))
        variant = check("tabs", "variant", self.variant, TAB_VARIANTS)
        tone = check_tone("tabs", self.tone)
        size = font_of(self, "text")
        height, pad = size * TABS["height"], size * TABS["padding"]
        lefts, widths, x = [], [], 0.0
        for index, title in enumerate(titles):
            wide = measure(title, size, bold=index == chosen) + 2 * pad
            lefts.append(x)
            widths.append(wide)
            x += wide
        shown = Group()
        for index, title in enumerate(titles):
            if index == chosen:
                role = tone_role(tone, "ink") if variant == "pills" else ui_role("text")
            else:
                role = ui_role("muted")
            shown.add(label(title, lefts[index] + widths[index] / 2, height / 2, size, role, anchor="middle",
                            bold=index == chosen))
        left, wide = lefts[chosen], widths[chosen]
        if variant == "pills":
            pill = Rect(left, 0, wide, height, rx=size * TABS["radius"]).as_role(tone_role(tone, "soft"))
            return {"indicator": pill, "titles": shown}
        line = TABS["line"]
        rule = Line(0, height - 0.5, x, height - 0.5).as_role(ui_role("line"))
        mark = Rect(left, height - line, wide, line).as_role(tone_role(tone))
        return {"rule": rule, "indicator": mark, "titles": shown}


@component("ui.breadcrumbs", category="ui", tags=("navigation",), preview={"items": ["Home", "Docs", "Guides"]})
class Breadcrumbs(Group):
    """Breadcrumbs: the path to the current page, its places muted and the last one, the page, in the text color.

    The places are separated by chevrons or by text (``"/"``). The top left corner is at the origin.
    ``font_size=`` sets the size (the theme's text size by default).

    Parameters
    ----------
    items : sequence of str
        The places, from the top to the current page.
    separator : str, optional
        What goes between places: ``"chevron"`` for a small chevron, or any text (``"/"``, ``"›"``). Defaults to
        ``"chevron"``.
    **attributes
        Attributes of the row's group (``font_size=``, ``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    ValueError
        If there are no places.

    Notes
    -----
    The breadcrumbs are a component (``ui.breadcrumbs``) whose parts are ``items`` and ``separators``. The places
    take ``ui.muted``, the current page ``ui.text`` and the separators ``ui.muted``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> path = svg.ui.Breadcrumbs(["Home", "Docs", "Guides"])
    >>> [place.classes for place in path.parts.items], len(path.parts.separators)
    ([['role-ui-muted'], ['role-ui-muted'], ['role-ui-text']], 2)
    >>> [mark.text_content for mark in svg.ui.Breadcrumbs(["a", "b"], separator="/").parts.separators]
    ['/']
    """

    items: Sequence[str]
    separator: str

    def __init__(self, items: Sequence[str], *, separator: str = "chevron", **attributes: Any) -> None:
        super().__init__(**attributes)
        self.items, self.separator = items, separator

    def draw(self) -> dict[str, Element]:
        """The places and the separators between them.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> breadcrumbs = svg.ui.Breadcrumbs(["Home"])
        >>> list(breadcrumbs.draw())
        ['items', 'separators']
        """
        places = [str(item) for item in self.items]
        if not places:
            raise ValueError("Breadcrumbs has no places: pass the path to the page")
        size = font_of(self, "text")
        middle, gap = size * LINE_BOX / 2, size * BREADCRUMBS["gap"]
        shown, marks, x = Group(), Group(), 0.0
        for index, place in enumerate(places):
            current = index == len(places) - 1
            if index:
                x += gap
                if self.separator == "chevron":
                    half = size * BREADCRUMBS["chevron"]
                    marks.add(chevron(x, middle, half, BREADCRUMBS["stroke"], ui_role("muted")))
                    x += half
                else:
                    marks.add(label(str(self.separator), x, middle, size, ui_role("muted")))
                    x += measure(str(self.separator), size)
                x += gap
            shown.add(label(place, x, middle, size, ui_role("text" if current else "muted"), bold=current))
            x += measure(place, size, bold=current)
        return {"items": shown, "separators": marks}


@component("ui.steps", category="ui", tags=("navigation",),
           preview={"steps": ["Cart", "Shipping", "Payment", "Done"], "current": 2})
class Steps(Group):
    """The steps of a process in a row: numbered circles joined by lines, with each step's name under its circle.

    Steps before `current` are done (filled, with a check mark), the current one is outlined and the rest are
    upcoming. The top left corner is at the origin. ``font_size=`` sets the size (the theme's text size by
    default) and the circles follow it.

    Parameters
    ----------
    steps : sequence of str
        The steps' names, in order.
    current : int, optional
        The index of the step in progress; ``len(steps)`` marks every step done. Defaults to 0.
    spacing : float, optional
        Distance between the circles' centers. Defaults to None: the widest name plus room, at least four
        circles' radii.
    tone : {"primary", "neutral", "info", "success", "warning", "error"}, optional
        The color of the done and current steps. Defaults to ``"primary"``.
    **attributes
        Attributes of the row's group (``font_size=``, ``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    ValueError
        If there are no steps, `current` is out of range, or `tone` is unknown.

    See Also
    --------
    Timeline : Dated events along a line.

    Notes
    -----
    The steps are a component (``ui.steps``) whose parts are ``lines``, ``markers`` and ``names``. Done steps take
    ``ui.<tone>`` and ``ui.<tone>.on``; the current one ``ui.<tone>.soft``, ``ui.<tone>.edge`` and
    ``ui.<tone>.ink``; upcoming ones ``ui.field`` and ``ui.muted``, joined by ``ui.track`` lines.

    Examples
    --------
    >>> import svgwriter as svg
    >>> order = svg.ui.Steps(["Cart", "Shipping", "Payment"], current=1)
    >>> [len(marker) for marker in order.parts.markers]
    [2, 3, 2]
    >>> [name.classes for name in order.parts.names]
    [['role-ui-text'], ['role-ui-text'], ['role-ui-muted']]
    >>> order.current = 3
    >>> [marker[1].tag for marker in order.parts.markers]
    ['path', 'path', 'path']
    """

    steps: Sequence[str]
    current: int
    spacing: float | None
    tone: Tone

    def __init__(self, steps: Sequence[str], *, current: int = 0, spacing: float | None = None,
                 tone: Tone = "primary", **attributes: Any) -> None:
        super().__init__(**attributes)
        self.steps, self.current, self.spacing, self.tone = steps, current, spacing, tone

    def draw(self) -> dict[str, Element]:
        """The lines between the steps, their circles and their names.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> steps = svg.ui.Steps(["Start", "End"])
        >>> list(steps.draw())
        ['lines', 'markers', 'names']
        """
        names = [str(step) for step in self.steps]
        if not names:
            raise ValueError("Steps has no steps: pass their names")
        current = int(self.current)
        if not 0 <= current <= len(names):
            raise ValueError(f"steps current {self.current!r} is out of range for {count(len(names), 'step')}")
        tone = check_tone("steps", self.tone)
        size = font_of(self, "text")
        radius = size * STEPS["radius"]
        widths = [measure(name, size, bold=True) for name in names]
        spacing = (max(max(widths) + size * STEPS["spacing"], radius * 4) if self.spacing is None
                   else float(self.spacing))
        first = max(radius, widths[0] / 2)
        top = radius * 2 + size * STEPS["gap"]
        lines, markers, shown = Group(), Group(), Group()
        for index, name in enumerate(names):
            x = first + index * spacing
            if index:
                role = tone_role(tone) if index <= current else ui_role("track")
                lines.add(colored_line(x - spacing + radius, radius, x - radius, radius, STEPS["line"], role))
            if index < current:
                side = radius * STEPS["mark"]
                mark = check_mark(x - side / 2, radius - side / 2, side, size * STEPS["check"],
                                  tone_role(tone, "on"))
                markers.add(Group(Circle(x, radius, radius).as_role(tone_role(tone)), mark))
            elif index == current:
                ring = Circle(x, radius, radius - STEPS["line"] / 2, stroke_width=STEPS["line"])
                markers.add(Group(Circle(x, radius, radius).as_role(tone_role(tone, "soft")),
                                  ring.as_role(tone_role(tone, "edge")),
                                  label(str(index + 1), x, radius, size, tone_role(tone, "ink"), anchor="middle",
                                        bold=True)))
            else:
                markers.add(Group(Circle(x, radius, radius - 0.5).as_role(ui_role("field")),
                                  label(str(index + 1), x, radius, size, ui_role("muted"), anchor="middle")))
            role = ui_role("muted") if index > current else ui_role("text")
            shown.add(label(name, x, top + size * LINE_BOX / 2, size, role, anchor="middle", bold=index == current))
        return {"lines": lines, "markers": markers, "names": shown}
