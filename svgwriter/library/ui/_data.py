"""
Data at a glance: ``Table``, ``KeyValueList``, ``Stat`` and ``Timeline``, real text in rows and columns.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from numbers import Real
from typing import Any, Literal

from ..._internal._component import component
from ...model.elements import Circle, Element, Group, Line, Path, Rect
from ...types import TableRows, TimelineEvents
from ._constants import KEY_VALUE, LINE_BOX, STAT, TABLE, TIMELINE, TREND_TONES
from ._style import Tone, check, check_tone, colored_line, font_of, label, measure, tone_role, ui_role

__all__ = ["KeyValueList", "Stat", "Table", "Timeline", "table_cells", "timeline_events"]

TextAlign = Literal["start", "center", "end"]
"""Where text sits in a table column."""


def _is_number(value: Any) -> bool:
    return isinstance(value, Real) and not isinstance(value, bool)


def _frame_rows(rows: Any) -> tuple[list[Any], list[list[Any]]] | None:
    """The header and rows of a data frame (anything with ``columns`` and ``itertuples``), else None."""
    if not (hasattr(rows, "columns") and hasattr(rows, "itertuples")):
        return None
    return [str(name) for name in rows.columns], [list(row) for row in rows.itertuples(index=False)]


def table_cells(rows: Any, header: Sequence[Any] | None) -> tuple[list[str] | None, list[list[Any]]]:
    """The header and the rows of cells *rows* holds: rows of cells, rows as mappings, or columns by name.

    Rows as mappings take the header from their keys in the order first met, columns by name from the mapping's
    keys; a header given names the columns instead. Short rows are filled with empty cells.
    """
    frame = _frame_rows(rows)
    if frame is not None:
        names, cells = frame
    elif isinstance(rows, Mapping):
        names = [str(name) for name in rows]
        columns = [list(column) for column in rows.values()]
        length = max((len(column) for column in columns), default=0)
        cells = [[column[index] if index < len(column) else "" for column in columns] for index in range(length)]
    else:
        listed = list(rows)
        if listed and all(isinstance(row, Mapping) for row in listed):
            names = list(dict.fromkeys(str(key) for row in listed for key in row))
            cells = [[row.get(name, "") for name in names] for row in listed]
        else:
            names, cells = [], [list(row) if isinstance(row, (list, tuple)) else [row] for row in listed]
    heading = [str(name) for name in header] if header is not None else (names or None)
    count = max([len(heading or ()), *(len(row) for row in cells)], default=0)
    if heading is not None:
        heading = [*heading, *([""] * (count - len(heading)))]
    return heading, [[*row, *([""] * (count - len(row)))] for row in cells]


@component("ui.table", category="ui", tags=("data",),
           preview={"rows": [["Ada", "Analyst", 1843], ["Grace", "Admiral", 1952]], "header": ["Name", "Role", "Year"]})
class Table(Group):
    """A table: a header row and rows of cells as real text, numbers lined up at the end of their column.

    Each column is as wide as its widest cell plus padding (or as `column_widths` says), every row the same
    height, and every other row striped. The top left corner is at the origin. ``font_size=`` sets the size (the
    theme's text size by default) and the padding follows it.

    Parameters
    ----------
    rows : sequence of sequences, sequence of mappings, mapping of sequences or data frame
        The cells, row by row; rows as mappings (``{"Name": "Ada", "Year": 1843}``) or a mapping of columns
        (``{"Name": [...], "Year": [...]}``) or a data frame name the columns too.
    header : sequence of str, optional
        The column names in a bold row at the top. Defaults to None: the names the rows carry, or no header.
    text_align : {"start", "center", "end"} or sequence of them, optional
        Where text sits in each column, or one for every column. Defaults to None: numbers at the end, other
        text at the start.
    format : str, optional
        How numbers are written, as a format spec (``",.2f"``) or a template (``"${:,.0f}"``). Defaults to None,
        as Python writes them.
    zebra : bool, optional
        Stripe every other row; without stripes a rule runs under each row. Defaults to True.
    column_widths : sequence of float, optional
        Each column's width. Defaults to None, each sized to its text.
    **attributes
        Attributes of the table's group (``font_size=``, ``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    ValueError
        If a `text_align` is unknown, or `text_align` or `column_widths` names a different number of columns.

    See Also
    --------
    KeyValueList : Two columns of names and values.
    svgwriter.ui.Card : A panel to put the table on.

    Notes
    -----
    The table is a component (``ui.table``) whose parts are ``stripes``, ``header``, ``rules`` and ``cells``
    (groups of text by row). The stripes take ``ui.stripe``, the rules ``ui.line`` and the text ``ui.text``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> people = svg.ui.Table([{"Name": "Ada", "Born": 1815}, {"Name": "Grace", "Born": 1906}])
    >>> [cell.text_content for cell in people.parts.header.find_all("text")]
    ['Name', 'Born']
    >>> [cell.get("text-anchor") for cell in people.parts.cells[0]]
    [None, 'end']
    >>> svg.ui.Table({"City": ["Oslo"], "Price": [1234.5]}, format="${:,.0f}").parts.cells[0][1].text_content
    '$1,234'
    """

    rows: TableRows
    header: Sequence[str] | None
    text_align: TextAlign | Sequence[TextAlign] | None
    format: str | None
    zebra: bool
    column_widths: Sequence[float] | None

    def __init__(self, rows: TableRows, *, header: Sequence[str] | None = None,
                 text_align: TextAlign | Sequence[TextAlign] | None = None, format: str | None = None,  # noqa: A002
                 zebra: bool = True, column_widths: Sequence[float] | None = None, **attributes: Any) -> None:
        super().__init__(**attributes)
        frame = _frame_rows(rows)
        if frame is not None:
            names, rows = frame
            header = names if header is None else header
        self.rows, self.header, self.text_align, self.format = rows, header, text_align, format
        self.zebra, self.column_widths = zebra, column_widths

    def _written(self, value: Any) -> str:
        if not _is_number(value) or self.format is None:
            return str(value)
        spec = str(self.format)
        return spec.format(value) if "{" in spec else format(value, spec)

    def _aligns(self, cells: list[list[Any]], count: int) -> list[str]:
        given = self.text_align
        if given is None:
            return ["end" if any(row[column] != "" for row in cells)
                    and all(_is_number(row[column]) or row[column] == "" for row in cells) else "start"
                    for column in range(count)]
        aligns = [given] * count if isinstance(given, str) else list(given)
        if len(aligns) != count:
            raise ValueError(f"the table has {count} columns but text_align names {len(aligns)}")
        return [check("table", "text_align", align, ("start", "center", "end")) for align in aligns]

    def draw(self) -> dict[str, Element]:
        """The stripes, the header, the rules and the cells.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> table = svg.ui.Table([[1, 2]], header=["a", "b"], zebra=False)
        >>> list(table.draw())
        ['stripes', 'header', 'rules', 'cells']
        """
        heading, rows = table_cells(self.rows, self.header)
        written = [[self._written(cell) for cell in row] for row in rows]
        count = len(heading) if heading else len(rows[0]) if rows else 0
        size = font_of(self, "table")
        pad_y, pad_x = (size * share for share in TABLE["padding"])
        step = size + 2 * pad_y
        if self.column_widths is None:
            widths = [max([measure(row[column], size) for row in written if row[column]] +
                          ([measure(heading[column], size, bold=True)] if heading else []) + [0.0]) + 2 * pad_x
                      for column in range(count)]
        else:
            widths = [float(width) for width in self.column_widths]
            if len(widths) != count:
                raise ValueError(f"the table has {count} columns but column_widths gives {len(widths)}")
        aligns = self._aligns(rows, count)
        lefts = [sum(widths[:column]) for column in range(count)]
        total = sum(widths)

        def line(words: list[str], top: float, bold: bool) -> Group:
            cells = Group()
            for column, text in enumerate(words):
                align = aligns[column]
                x = lefts[column] + (pad_x if align == "start" else widths[column] - pad_x if align == "end"
                                     else widths[column] / 2)
                anchor = "start" if align == "start" else "end" if align == "end" else "middle"
                cells.add(label(text, x, top + step / 2, size, ui_role("text"), anchor=anchor, bold=bold))
            return cells

        top = step if heading else 0.0
        stripes, rules, body = Group().as_role(ui_role("stripe")), Group().as_role(ui_role("line")), Group()
        header = line(heading, 0.0, True) if heading else Group()
        if heading:
            rules.add(Line(0, step, total, step, stroke_width=TABLE["rule"] * 2 if self.zebra else TABLE["rule"]))
        for index, row in enumerate(written):
            y = top + index * step
            if self.zebra and index % 2 == 1:
                stripes.add(Rect(0, y, total, step))
            elif not self.zebra and index < len(written) - 1:
                rules.add(Line(0, y + step, total, y + step))
            body.add(line(row, y, False))
        return {"stripes": stripes, "header": header, "rules": rules, "cells": body}


@component("ui.key_value_list", category="ui", tags=("data",),
           preview={"items": {"Status": "Active", "Plan": "Team", "Seats": 12}})
class KeyValueList(Group):
    """Names and their values in two lined-up columns: specifications, settings, a summary of an order.

    The names are muted in the first column, as wide as the widest one; the values follow in the text color.
    The top left corner is at the origin. ``font_size=`` sets the size (the theme's text size by default).

    Parameters
    ----------
    items : mapping or sequence of (str, value) pairs
        The names and values, in order; values are written with ``str``.
    dividers : bool, optional
        A rule between rows. Defaults to False.
    key_width : float, optional
        Width of the names' column. Defaults to None, the widest name plus room.
    **attributes
        Attributes of the list's group (``font_size=``, ``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    ValueError
        If an item is not a pair.

    See Also
    --------
    Table : Rows and columns with a header.

    Notes
    -----
    The list is a component (``ui.key_value_list``) whose parts are ``keys``, ``values`` and ``dividers``, in the
    ``ui.muted``, ``ui.text`` and ``ui.line`` roles.

    Examples
    --------
    >>> import svgwriter as svg
    >>> specs = svg.ui.KeyValueList({"Weight": "1.2 kg", "Battery": "18 h"}, dividers=True)
    >>> [word.text_content for word in specs.parts.values]
    ['1.2 kg', '18 h']
    >>> len(specs.parts.dividers)
    1
    """

    items: Mapping[str, Any] | Sequence[tuple[str, Any]]
    dividers: bool
    key_width: float | None

    def __init__(self, items: Mapping[str, Any] | Sequence[tuple[str, Any]], *, dividers: bool = False,
                 key_width: float | None = None, **attributes: Any) -> None:
        super().__init__(**attributes)
        self.items, self.dividers, self.key_width = items, dividers, key_width

    def draw(self) -> dict[str, Element]:
        """The names, the values and the rules between rows.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> key_value_list = svg.ui.KeyValueList([("a", 1)])
        >>> list(key_value_list.draw())
        ['keys', 'values', 'dividers']
        """
        pairs = list(self.items.items()) if isinstance(self.items, Mapping) else list(self.items)
        for pair in pairs:
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                raise ValueError(f"a key-value list takes (name, value) pairs, got {pair!r}")
        size = font_of(self, "text")
        step, gap = size * KEY_VALUE["row"], size * KEY_VALUE["gap"]
        names = [str(name) for name, _ in pairs]
        values = [str(value) for _, value in pairs]
        column = (max((measure(name, size) for name in names), default=0.0) + gap if self.key_width is None
                  else float(self.key_width))
        right = column + max((measure(value, size) for value in values), default=0.0)
        keys, shown, rules = Group(), Group(), Group().as_role(ui_role("line"))
        for index, (name, value) in enumerate(zip(names, values, strict=True)):
            middle = index * step + step / 2
            keys.add(label(name, 0, middle, size, ui_role("muted")))
            shown.add(label(value, column, middle, size, ui_role("text")))
            if self.dividers and index < len(pairs) - 1:
                rules.add(Line(0, (index + 1) * step, right, (index + 1) * step))
        return {"keys": keys, "values": shown, "dividers": rules}


def _trend(change: Any) -> str:
    if _is_number(change):
        return "up" if change > 0 else "down" if change < 0 else "flat"
    text = str(change).strip()
    return "up" if text.startswith("+") else "down" if text[:1] in ("-", "\u2212") else "flat"


@component("ui.stat", category="ui", tags=("data",), preview={"value": "$48.2k", "title": "Revenue", "change": 0.12})
class Stat(Group):
    """A statistic: a muted title, a large value and how it changed, green or red by whether that is good.

    The lines are stacked from the top left corner at the origin. ``font_size=`` sets the title's size (the theme's
    text size by default); the value is 2.15 times as large. Put it in a :class:`Card` for a tile.

    Parameters
    ----------
    value : str or float
        The figure, written as given (``"$48.2k"``) or with ``str``.
    title : str, optional
        What the figure is, above it. Defaults to ``""``, none.
    change : str or float, optional
        How it changed: a number is a fraction written as a signed percentage (0.12 reads ``+12%``), text is
        written as is and its sign (``"+3"``, ``"-2 pts"``) sets the direction. Defaults to None, no change line.
    note : str, optional
        Muted text after the change (``"vs last month"``). Defaults to None.
    good : {"up", "down"}, optional
        Which direction is good: ``"up"`` for sales, ``"down"`` for costs or errors. A good change takes the
        success tone, a bad one the error tone and no change the neutral one. Defaults to ``"up"``.
    **attributes
        Attributes of the statistic's group (``font_size=``, ``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    ValueError
        If `good` is unknown.

    Notes
    -----
    The statistic is a component (``ui.stat``) whose parts are ``title``, ``value``, ``change`` (an arrow and the
    change) and ``note``, in the ``ui.muted``, ``ui.text``, ``ui.<tone>.ink`` and ``ui.muted`` roles.

    Examples
    --------
    >>> import svgwriter as svg
    >>> revenue = svg.ui.Stat("$48.2k", title="Revenue", change=0.12, note="vs last month")
    >>> revenue.parts.change[-1].text_content, revenue.parts.change.classes
    ('+12%', ['role-ui-success-ink'])
    >>> svg.ui.Stat(14, title="Open bugs", change="+3", good="down").parts.change.classes
    ['role-ui-error-ink']
    """

    value: str | float
    title: str
    change: str | float | None
    note: str | None
    good: Literal["up", "down"]

    def __init__(self, value: str | float, *, title: str = "", change: str | float | None = None,
                 note: str | None = None, good: Literal["up", "down"] = "up", **attributes: Any) -> None:
        super().__init__(**attributes)
        self.value, self.title, self.change, self.note, self.good = value, title, change, note, good

    def draw(self) -> dict[str, Element]:
        """The title, the value, the change and the note.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> stat = svg.ui.Stat("98%")
        >>> list(stat.draw())
        ['value']
        """
        good = check("stat", "good", self.good, ("up", "down"))
        size = font_of(self, "text")
        big, gap = size * STAT["value"], size * STAT["gap"]
        parts: dict[str, Element] = {}
        y = 0.0
        if self.title:
            parts["title"] = label(str(self.title), 0, size * LINE_BOX / 2, size, ui_role("muted"))
            y = size * LINE_BOX + gap
        parts["value"] = label(str(self.value), 0, y + big * LINE_BOX / 2, big, ui_role("text"), bold=True)
        y += big * LINE_BOX + gap
        if self.change is not None:
            trend = _trend(self.change)
            state = "flat" if trend == "flat" else "good" if trend == good else "bad"
            words = f"{self.change:+.0%}" if _is_number(self.change) else str(self.change)
            middle, arrow = y + size * LINE_BOX / 2, size * STAT["trend"] / 2
            if trend == "flat":
                dash = size * STAT["dash"]
                mark: Element = Rect(0, middle - dash / 2, arrow * 2, dash, rx=dash / 2)
            else:
                rise = 1 if trend == "up" else -1
                tip, base = middle - rise * arrow, middle + rise * arrow * STAT["base"]
                mark = Path(f"M0 {base:g} L{arrow:g} {tip:g} L{arrow * 2:g} {base:g} Z")
            shown = label(words, arrow * 2 + gap, middle, size, None, bold=True)
            parts["change"] = Group(mark, shown).as_role(tone_role(TREND_TONES[state], "ink"))
            if self.note:
                after = arrow * 2 + gap * 2 + measure(words, size, bold=True)
                parts["note"] = label(str(self.note), after, middle, size, ui_role("muted"))
        return parts


def timeline_events(events: Any) -> list[tuple[str, str, str]]:
    """The (date, title, text) of each event: pairs, triples, mappings with those keys, or one mapping of dates."""
    if isinstance(events, Mapping):
        return [(str(date), str(title), "") for date, title in events.items()]
    found = []
    for event in events:
        if isinstance(event, Mapping):
            found.append((str(event.get("date", "")), str(event.get("title", "")), str(event.get("text", "") or "")))
        elif isinstance(event, (list, tuple)) and len(event) in (2, 3):
            found.append((str(event[0]), str(event[1]), str(event[2]) if len(event) == 3 else ""))
        else:
            raise ValueError(f"a timeline event is (date, title), (date, title, text) or a mapping, got {event!r}")
    return found


@component("ui.timeline", category="ui", tags=("data",),
           preview={"events": [("2019", "Founded"), ("2022", "First release"), ("2025", "1M users")], "current": 1})
class Timeline(Group):
    """A timeline: events along a line, each a dot with its date, title and optional text.

    Down the page (the default) the dots sit on a line at the left with the text beside them, each event below
    the last; across, the dots sit on a line at the top `spacing` apart with the text centered under them.
    Events up to `current` are done (filled dots, a tinted line), the rest upcoming. The top left corner is at the
    origin. ``font_size=`` sets the size of the titles (the theme's text size by default).

    Parameters
    ----------
    events : sequence or mapping
        The events in order: ``(date, title)`` or ``(date, title, text)`` tuples, mappings with ``"date"``,
        ``"title"`` and ``"text"``, or one mapping of dates to titles. ``"\\n"`` in a text starts a line.
    direction : {"vertical", "horizontal"}, optional
        Down the page or across. Defaults to ``"vertical"``.
    current : int, optional
        The index of the latest event done; those after it are upcoming. Defaults to None, all done.
    spacing : float, optional
        Distance between dots across. Defaults to 140.
    tone : {"primary", "neutral", "info", "success", "warning", "error"}, optional
        The color of the done dots and line. Defaults to ``"primary"``.
    **attributes
        Attributes of the timeline's group (``font_size=``, ``id=``, ``color_scheme="dark"``, ...).

    Raises
    ------
    ValueError
        If an event has another shape, or `direction` or `tone` is unknown.

    See Also
    --------
    Steps : The steps of a process, numbered.

    Notes
    -----
    The timeline is a component (``ui.timeline``) whose parts are ``line``, ``dots``, ``dates``, ``titles`` and
    ``texts``. The done line and dots take ``ui.<tone>``, the rest ``ui.track`` and ``ui.field``; the dates and
    texts take ``ui.muted`` and the titles ``ui.text``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> story = svg.ui.Timeline([("2019", "Founded"), ("2022", "Launch", "Version 1.0"), ("2025", "Next")],
    ...                         current=1)
    >>> [title.text_content for title in story.parts.titles]
    ['Founded', 'Launch', 'Next']
    >>> [dot.classes for dot in story.parts.dots]
    [['role-ui-primary'], ['role-ui-primary'], ['role-ui-field']]
    >>> across = svg.ui.Timeline({"Q1": "Plan", "Q2": "Build"}, direction="horizontal", spacing=100)
    >>> across.parts.dots[1].get("cx") - across.parts.dots[0].get("cx")
    100.0
    """

    events: TimelineEvents
    direction: Literal["vertical", "horizontal"]
    current: int | None
    spacing: float
    tone: Tone

    def __init__(self, events: TimelineEvents, *, direction: Literal["vertical", "horizontal"] = "vertical",
                 current: int | None = None, spacing: float = TIMELINE["spacing"], tone: Tone = "primary",
                 **attributes: Any) -> None:
        super().__init__(**attributes)
        self.events, self.direction, self.current, self.spacing, self.tone = events, direction, current, spacing, tone

    def draw(self) -> dict[str, Element]:
        """The line, the dots and the text of each event.

        Returns
        -------
        dict of str to Element
            The parts by name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> timeline = svg.ui.Timeline([("Mon", "Start")])
        >>> list(timeline.draw())
        ['line', 'dots', 'dates', 'titles', 'texts']
        """
        found = timeline_events(self.events)
        direction = check("timeline", "direction", self.direction, ("vertical", "horizontal"))
        tone = check_tone("timeline", self.tone)
        size = font_of(self, "text")
        small = size * TIMELINE["small"]
        dot, width, step = TIMELINE["dot"], TIMELINE["line"], small * TIMELINE["line_height"]
        last = len(found) - 1 if self.current is None else int(self.current)
        line, dots, dates, titles, texts = Group(), Group(), Group(), Group(), Group()
        centers: list[tuple[float, float]] = []
        if direction == "vertical":
            indent, y = dot * 2 + size * TIMELINE["indent"], 0.0
            for date, title, text in found:
                rows = text.split("\n") if text else []
                centers.append((dot, y + small * LINE_BOX / 2))
                dates.add(label(date, indent, y + small * LINE_BOX / 2, small, ui_role("muted")))
                y += small * LINE_BOX + size * TIMELINE["between"]
                titles.add(label(title, indent, y + size * LINE_BOX / 2, size, ui_role("text"), bold=True))
                y += size * LINE_BOX
                for row in rows:
                    texts.add(label(row, indent, y + step / 2, small, ui_role("muted")))
                    y += step
                y += size * TIMELINE["gap"]
        else:
            spacing = float(self.spacing)
            left = dot
            if found:
                date, title, text = found[0]
                widest = max(measure(date, small), measure(title, size, bold=True),
                             *(measure(row, small) for row in text.split("\n")))
                left = max(dot, widest / 2)
            for index, (date, title, text) in enumerate(found):
                x = left + index * spacing
                centers.append((x, dot))
                y = dot * 2 + size * TIMELINE["below"]
                dates.add(label(date, x, y + small * LINE_BOX / 2, small, ui_role("muted"), anchor="middle"))
                y += small * LINE_BOX + size * TIMELINE["between"]
                titles.add(label(title, x, y + size * LINE_BOX / 2, size, ui_role("text"), anchor="middle", bold=True))
                y += size * LINE_BOX
                for row in text.split("\n") if text else []:
                    texts.add(label(row, x, y + step / 2, small, ui_role("muted"), anchor="middle"))
                    y += step
        for index in range(len(centers) - 1):
            (x1, y1), (x2, y2) = centers[index], centers[index + 1]
            role = tone_role(tone) if index < last else ui_role("track")
            line.add(colored_line(x1, y1, x2, y2, width, role))
        for index, (x, y) in enumerate(centers):
            done = index <= last
            if done:
                dots.add(Circle(x, y, dot).as_role(tone_role(tone)))
            else:
                dots.add(Circle(x, y, dot - 0.5).as_role(ui_role("field")))
        return {"line": line, "dots": dots, "dates": dates, "titles": titles, "texts": texts}
