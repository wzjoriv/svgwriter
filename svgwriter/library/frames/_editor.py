"""
The code editor frame: a window with a title bar, an optional activity bar and file list, a strip of file tabs,
the code with its line numbers, and a status bar.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from typing import TYPE_CHECKING, Any

from ...model.elements import Element, Group, Rect, Text
from ...model.pathdata.data import BBox
from ..code import CodeBlock, display_name, language_for
from ..icons import icon
from ._browser import _shortened
from ._constants import (
    EDITOR_ACTIVITY,
    EDITOR_BAR,
    EDITOR_FILES,
    EDITOR_MINIMUM,
    EDITOR_STATUS,
    EDITOR_TAB,
    ICON_GRID,
    WINDOW_RADIUS,
    WINDOW_TEXT,
    WINDOW_TITLE,
)
from ._frame import DeviceFrame, FitMode, content_size, role
from ._window import Chrome, WindowShell, check_chrome, check_radius, title_bar

if TYPE_CHECKING:
    from ...model.units.sizes import PageSize
    from ...types import TextAnchor

__all__ = ["editor"]

ACTIVITY_ICONS = ("files.file", "ui.search", "files.branch", "media.play", "ui.blocks")
"""The activity bar's icons from the top, the first one current; ``ui.settings`` sits at the bottom."""
LINE_STROKE = 1.5
"""Line width of the editor's icons, in user units."""


def _icon(name: str, size: float, x: float, y: float, part: str) -> Group:
    """Icon *name* at *size* with its top left at ``(x, y)``, colored by the frame role *part*."""
    return Group(icon(name, size, stroke_width=LINE_STROKE * ICON_GRID / size).translate(x, y)).as_role(role(part))


def _label(words: str, x: float, middle: float, part: str, size: float = WINDOW_TEXT,
           anchor: TextAnchor | None = None) -> Text:
    """A line of interface text centered on height *middle*."""
    return Text(words, x=x, y=middle + size * 0.35, font_size=size, text_anchor=anchor).as_role(role(part))


def _activity(top: float, height: float) -> Group:
    """The activity bar: a column of icons, the first one current with a marker, and settings at the bottom."""
    wide, size, step = EDITOR_ACTIVITY["width"], EDITOR_ACTIVITY["icon"], EDITOR_ACTIVITY["step"]
    bar = Group()
    for index, name in enumerate(ACTIVITY_ICONS):
        y = top + step * index + (step - size) / 2
        if y + size > top + height - step:
            break
        bar.add(_icon(name, size, (wide - size) / 2, y, "text" if index == 0 else "icon"))
    bar.add(Rect(0, top + (step - size) / 2, EDITOR_ACTIVITY["marker"], size).as_role(role("accent")))
    bar.add(_icon("ui.settings", size, (wide - size) / 2, top + height - step + (step - size) / 2, "icon"))
    return bar


def _files(entries: Sequence[str], left: float, top: float, height: float, current: str | None) -> Group:
    """The file list: a header, then a row per entry; two leading spaces indent a level, ``/`` ends a folder."""
    wide, header, row = EDITOR_FILES["width"], EDITOR_FILES["header"], EDITOR_FILES["row"]
    size, inset = EDITOR_FILES["icon"], EDITOR_FILES["inset"]
    rows = Group(Rect(left, top, wide, height).as_role(role("sidebar")))
    rows.add(_label("FILES", left + inset, top + header / 2, "icon", EDITOR_STATUS["font_size"]))
    for index, entry in enumerate(entries):
        name = entry.strip()
        depth = (len(entry) - len(entry.lstrip(" "))) // 2
        folder = name.endswith("/")
        shown = name.rstrip("/")
        y = top + header + row * index
        if shown == current and not folder:
            rows.add(Rect(left, y, wide, row).as_role(role("selection")))
        x = left + inset + depth * EDITOR_FILES["indent"]
        rows.add(_icon("files.folder" if folder else "files.file", size, x, y + (row - size) / 2, "icon"))
        room = wide - (x - left) - size - 8 - inset
        rows.add(_label(_shortened(shown, room), x + size + 8, y + row / 2, "text"))
    rows.clip(Rect(left, top, wide, height))
    return rows


def _tabs(titles: Sequence[str], left: float, width: float, top: float) -> Group:
    """The file tabs: the first one active, joined to the code below and marked by a line along its top."""
    wide = min(EDITOR_TAB["width"], width / len(titles))
    padding, close = EDITOR_TAB["padding"], EDITOR_TAB["close"]
    strip = Group(Rect(left, top + EDITOR_BAR - 1, width, 1).as_role(role("control")))
    middle = top + EDITOR_BAR / 2
    for index, title in enumerate(titles):
        x = left + index * wide
        words = _shortened(title, wide - 2 * padding - close - 6)
        if index == 0:
            strip.add(Rect(x, top, wide, EDITOR_BAR).as_role(role("screen")))
            strip.add(Rect(x, top, wide, EDITOR_TAB["accent"]).as_role(role("accent")))
            strip.add(_label(words, x + padding, middle, "text"))
            strip.add(_icon("ui.close", close, x + wide - padding - close, middle - close / 2, "icon"))
        else:
            strip.add(_label(words, x + padding, middle, "icon"))
        strip.add(Rect(x + wide - 0.5, top, 1, EDITOR_BAR).as_role(role("control")))
    return strip


def _status(items: Sequence[str], width: float, top: float) -> Group:
    """The status bar along the bottom, its items at the right."""
    from ...ops._text_ops import text_width

    tall, size, gap, inset = (EDITOR_STATUS[key] for key in ("height", "font_size", "gap", "inset"))
    bar = Group(Rect(0, top, width, 1).as_role(role("control")))
    x = width - inset
    for item in reversed(items):
        bar.add(_label(item, x, top + tall / 2, "icon", size, "end"))
        x -= gap + text_width(item, font_size=size)
    return bar


def _status_items(status: bool | str | Sequence[str], language: str | None, code: bool) -> list[str]:
    """The status bar's items: the language and encoding of code for True, else the ones given."""
    if status is True:
        return [display_name(language), "UTF-8"] if code else []
    if status is False:
        return []
    return [status] if isinstance(status, str) else [str(item) for item in status]


def editor(content: str | Element | None, size: str | PageSize | tuple[float, float] | None = None, *,
           tabs: Sequence[str] | None = None, files: Sequence[str] | None = None, activity: bool = False,
           language: str | None = None, line_numbers: bool = True, highlight: int | Collection[int] | None = None,
           status: bool | str | Sequence[str] = True, title: str | None = None, chrome: Chrome = "mac",
           radius: float = WINDOW_RADIUS, shadow: float = 0, color_scheme: str = "auto",
           fit: FitMode | None = None, **properties: Any) -> DeviceFrame:
    """Draw a code editor window: file tabs over the code, with an optional file list, and a status bar.

    A string is code, drawn as a :class:`~svgwriter.CodeBlock` with line numbers and highlighted in
    `language` (or the language of the first tab's file name). Any other drawing shows in the code area as it
    is. The window's top left corner is at the origin.

    Parameters
    ----------
    content : str, Element or None
        The code, or any drawing for the code area; None leaves it empty.
    size : str, PageSize or (float, float), optional
        The code area's size: a size name, a :class:`~svgwriter.PageSize` or a width and height. Defaults to
        None: the content's size, at least 480 by 200.
    tabs : sequence of str, optional
        The open files' names, the first one active. Defaults to None, no strip of tabs.
    files : sequence of str, optional
        The file list at the left, one entry per row: two leading spaces indent an entry a level and a
        trailing ``/`` makes it a folder; the active tab's file is selected. Defaults to None, no list.
    activity : bool, optional
        Draw the activity bar, a column of icons at the far left. Defaults to False.
    language : str, optional
        The code's language (see :class:`~svgwriter.CodeBlock`). Defaults to None: from the first tab's file
        name, else ``"python"``.
    line_numbers : bool, optional
        Number the lines of code. Defaults to True.
    highlight : int or collection of int, optional
        Lines of code to mark with a band. Defaults to None.
    status : bool, str or sequence of str, optional
        The status bar's items, at its right; True shows the language and the encoding of code, False drops
        the bar. Defaults to True.
    title : str, optional
        The title in the title bar. Defaults to None, no title.
    chrome : {"mac", "windows", "plain"}, optional
        The window buttons, as for :func:`window`. Defaults to ``"mac"``.
    radius : float, optional
        Corner radius of the window. Defaults to 10.
    shadow : float, optional
        Elevation level of the window's shadow, 0 for none. Defaults to 0.
    color_scheme : {"auto", "light", "dark"}, optional
        The side of the theme the editor and its code show (see :attr:`svgwriter.Element.color_scheme`):
        ``"dark"`` draws a dark editor, and the code's roles and unstyled text take the dark theme too.
        Defaults to ``"auto"``, the theme around the frame.
    fit : {"contain", "cover", "fill"} or None, optional
        How a drawing is scaled to the code area; None keeps its size at the top left. Defaults to None.
    **properties
        Attributes of the frame's group (``id=``, ``opacity=``, ``transform=``).

    Returns
    -------
    DeviceFrame
        The editor; ``frame.screen`` is the code area, a placement target.

    Raises
    ------
    ValueError
        If the code area has no width or height, `chrome` is unknown, or `radius` or `shadow` is out of range.
    TypeError
        For ``dark=``: ``color_scheme="dark"`` replaced it.

    See Also
    --------
    terminal : A terminal window.
    window : A plain window.
    svgwriter.CodeBlock : The code itself.

    Notes
    -----
    The frame is a component (``frames.editor``). Besides the roles of :func:`window` it uses
    ``frame.sidebar`` (the file list), ``frame.selection`` (the selected file) and ``frame.accent`` (the
    active tab's line and the activity marker), and the code takes the ``code.*`` roles;
    ``color_scheme="dark"`` takes them from the dark side of the theme. The layout is an original mockup of
    an editor, not any product's.

    Examples
    --------
    >>> import svgwriter as svg
    >>> code = "def area(r):\\n    return 3.14159 * r ** 2"
    >>> frame = svg.frames.editor(code, tabs=["shapes.py", "README.md"], files=["src/", "  shapes.py"])
    >>> frame.screen.x, frame.screen.y
    (208.0, 74.0)
    >>> svg.frames.editor(None, (600, 300), status=False, activity=True).bbox.height
    338.0
    """
    chrome = check_chrome(chrome)  # type: ignore[assignment]
    titles = [str(name) for name in tabs] if tabs else []
    code = isinstance(content, str)
    if language is None:
        language = (language_for(titles[0]) if titles else None) or "python"
    shown: Element | None = None
    if isinstance(content, str):
        shown = CodeBlock(content, language=language, line_numbers=line_numbers, highlight=highlight or (),
                          background=False)
    else:
        shown = content
    width, height = content_size(size, shown, EDITOR_MINIMUM)
    if width <= 0 or height <= 0:
        raise ValueError(f"an editor's code area needs a positive width and height, got {size!r}")
    if isinstance(shown, CodeBlock) and fit is None:
        shown.min_width = width
    left = (EDITOR_ACTIVITY["width"] if activity else 0.0) + (EDITOR_FILES["width"] if files else 0.0)
    bar = EDITOR_BAR if titles else 0.0
    bottom = 0.0 if status is False else EDITOR_STATUS["height"]
    total_width, total_height = left + width, WINDOW_TITLE + bar + height + bottom
    shell = WindowShell(total_width, total_height, check_radius(radius, total_width, total_height), shadow, "editor",
                        color_scheme, properties)
    shell.screen(BBox(left, WINDOW_TITLE + bar, width, height), shown, fit)
    middle = bar + height
    if activity:
        shell.add(_activity(WINDOW_TITLE, middle))
        shell.add(Rect(EDITOR_ACTIVITY["width"] - 1, WINDOW_TITLE, 1, middle).as_role(role("control")))
    if files:
        start = EDITOR_ACTIVITY["width"] if activity else 0.0
        shell.add(_files([str(entry) for entry in files], start, WINDOW_TITLE, middle,
                         titles[0] if titles else None))
        shell.add(Rect(left - 1, WINDOW_TITLE, 1, middle).as_role(role("control")))
    if titles:
        shell.add(_tabs(titles, left, width, WINDOW_TITLE))
    if status is not False:
        shell.add(_status(_status_items(status, language, code), total_width, total_height - bottom))
    shell.add(Rect(0, WINDOW_TITLE - 1, total_width, 1).as_role(role("control")))
    shell.add(title_bar(title, chrome, total_width))
    return shell.done()
