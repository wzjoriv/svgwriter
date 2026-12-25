"""
The code editor mockup: a window with a title bar, an optional activity bar and file list, a strip of file tabs,
the code with its line numbers, and a status bar.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import TYPE_CHECKING, Any, ClassVar

from ..._internal._component import component
from ...model.elements import Element, Group, Rect, Text
from ...model.pathdata.data import BBox
from ..code import CodeBlock, display_name, language_for
from ..icons import icon
from ._browser import shortened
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
from ._mockup import FitMode, Option, content_size, role
from ._window import Chrome, Windowed

if TYPE_CHECKING:
    from ...model.units.sizes import PageSize
    from ...types import RoleLike, TextAnchor

__all__ = ["Editor"]

ACTIVITY_ICONS = ("files.file", "ui.search", "files.branch", "media.play", "ui.blocks")
"""The activity bar's icons from the top, the first one current; ``ui.settings`` sits at the bottom."""
LINE_STROKE = 1.5
"""Line width of the editor's icons, in user units."""


def _icon(name: str, size: float, x: float, y: float, part: str) -> Group:
    """Icon *name* at *size* with its top left at ``(x, y)``, colored by the mockup role *part*."""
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
        rows.add(_label(shortened(shown, room), x + size + 8, y + row / 2, "text"))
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
        words = shortened(title, wide - 2 * padding - close - 6)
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
        x -= gap + text_width(item, role=role("icon"), font_size=size)
    return bar


def _status_items(status: bool | str | Sequence[str], language: str | None, code: bool) -> list[str]:
    """The status bar's items: the language and encoding of code for True, else the ones given."""
    if status is True:
        return [display_name(language), "UTF-8"] if code else []
    if status is False:
        return []
    return [status] if isinstance(status, str) else [str(item) for item in status]




_CODE = 'def greet(name):\n    """Say hello."""\n    return f"Hi {name}!"\n\nprint(greet("mockups"))'
"""The code of the editor's preview."""


def _check_names(editor: Any, value: Any) -> tuple[str, ...] | None:
    if value is None:
        return None
    if isinstance(value, str):
        raise TypeError(f"tabs and files are sequences of names ([{value!r}]), got the string {value!r}")
    return tuple(str(name) for name in value) or None


def _check_status(editor: Any, value: Any) -> bool | str | tuple[str, ...]:
    if isinstance(value, (bool, str)):
        return value
    return tuple(str(item) for item in value)


def _check_highlight(editor: Any, value: Any) -> int | tuple[int, ...] | None:
    if value is None or isinstance(value, int):
        return value
    return tuple(int(line) for line in value)


@component("mockups.editor", category="mockups", tags=("window",),
           preview=lambda: Editor(_CODE, tabs=["greet.py", "notes.md"], files=["src/", "  greet.py"], highlight=3))
class Editor(Windowed):
    """A code editor window: file tabs over the code, with an optional file list, and a status bar.

    A string is code, drawn as a :class:`~vecscript.CodeBlock` with line numbers and highlighted in `language`
    (or the language of the first tab's file name). Any other drawing shows in the code area as it is. The
    window's top left corner is at the origin. See :class:`Mockup` for what every mockup shares.

    Parameters
    ----------
    content : str or Element, optional
        The code, or any drawing for the code area. Defaults to None, an empty code area.
    size : str, PageSize or (float, float), optional
        The code area's size: a size name, a :class:`~vecscript.PageSize` or a width and height. Defaults to
        None: the content's size, at least 480 by 200.
    tabs : sequence of str, optional
        The open files' names, the first one active. Defaults to None, no strip of tabs.
    files : sequence of str, optional
        The file list at the left, one entry per row: two leading spaces indent an entry a level and a trailing
        ``/`` makes it a folder; the active tab's file is selected. Defaults to None, no list.
    activity : bool, optional
        Draw the activity bar, a column of icons at the far left. Defaults to False.
    language : str, optional
        The code's language (see :class:`~vecscript.CodeBlock`). Defaults to None: from the first tab's file
        name, else ``"python"``.
    line_numbers : bool, optional
        Number the lines of code. Defaults to True.
    highlight : int or collection of int, optional
        Lines of code to mark with a band. Defaults to None.
    status : bool, str or sequence of str, optional
        The status bar's items, at its right; True shows the language and the encoding of code, False drops the
        bar. Defaults to True.
    title : str, optional
        The title in the title bar. Defaults to None, no title.
    chrome : {"mac", "windows", "plain"}, optional
        The window buttons, as for :class:`Window`. Defaults to ``"mac"``.
    fit : {"contain", "cover", "fill", "none"}, optional
        How a drawing is scaled to the code area; ``"none"`` keeps its size at the top left. Defaults to
        ``"none"``.
    corner_radius : float, optional
        Corner radius of the window. Defaults to 10.
    shadow : str, Role or float, optional
        A theme elevation token or an elevation level. Defaults to None.
    **kwargs
        Attributes of the editor's group; ``color_scheme="dark"`` draws a dark editor, and the code's roles and
        unstyled text take the dark theme too.

    Raises
    ------
    ValueError
        If the code area has no width or height, `chrome` is unknown, or `corner_radius` or `shadow` is out of
        range.

    See Also
    --------
    Terminal : A terminal window.
    Window : A plain window.
    vecscript.CodeBlock : The code itself.

    Notes
    -----
    The editor is a component (``mockups.editor``). Besides the parts of a :class:`Window` it has
    ``activity``, ``files``, ``tabs`` and ``status_bar``; its colors add ``mockup.sidebar`` (the file list),
    ``mockup.selection`` (the selected file) and ``mockup.accent`` (the active tab's line and the activity
    marker), and the code takes the ``code.*`` roles. The layout is an original mockup of an editor, not any
    product's.

    Examples
    --------
    >>> import vecscript as vs
    >>> code = "def area(r):\\n    return 3.14159 * r ** 2"
    >>> editor = vs.mockups.Editor(code, tabs=["shapes.py", "README.md"], files=["src/", "  shapes.py"])
    >>> editor.screen.x, editor.screen.y
    (208.0, 74.0)
    >>> vs.mockups.Editor(size=(600, 300), status=False, activity=True).bbox.height
    338.0
    >>> editor.highlight = 2
    >>> editor.content.highlight
    2
    """

    _parameters: ClassVar[dict[str, tuple[str, Any]]] = {
        "fit": ("content_fit", "none"), "tabs": ("tabs", None), "files": ("files", None),
        "activity": ("activity", False), "language": ("language", None), "line_numbers": ("line_numbers", True),
        "highlight": ("highlight", None), "status": ("status", True)}
    _screen_name: ClassVar[str] = "an editor's code area"

    tabs = Option(_check_names, "The open files' names, the first one active, or None for no strip of tabs.")
    files = Option(_check_names, "The file list's entries, or None for no list.")
    activity = Option(lambda editor, value: bool(value), "Whether the activity bar shows.")
    language = Option(lambda editor, value: None if value is None else str(value),
                      "The code's language, or None for the first tab's.")
    line_numbers = Option(lambda editor, value: bool(value), "Whether the lines of code are numbered.")
    highlight = Option(_check_highlight, "The lines of code marked with a band, or None.")
    status = Option(_check_status, "The status bar's items, True for the language and encoding, False for none.")

    def __init__(self, content: str | Element | None = None,
                 size: str | PageSize | tuple[float, float] | None = None, *, tabs: Sequence[str] | None = None,
                 files: Sequence[str] | None = None, activity: bool = False, language: str | None = None,
                 line_numbers: bool = True, highlight: int | Collection[int] | None = None,
                 status: bool | str | Sequence[str] = True, title: str | None = None, chrome: Chrome = "mac",
                 fit: FitMode = "none", corner_radius: float = WINDOW_RADIUS, shadow: RoleLike | float | None = None,
                 parts: Mapping[str, Mapping[str, Any]] | None = None, **kwargs: Any) -> None:
        self._preset(tabs=tabs, files=files, activity=activity, language=language, line_numbers=line_numbers,
                     highlight=highlight, status=status, title=title, chrome=chrome)
        super().__init__(content, size, fit=fit, corner_radius=corner_radius, shadow=shadow, parts=parts,  # type: ignore[arg-type]
                         **kwargs)

    def _language(self) -> str:
        titles = self.tabs or ()
        return self.language or (language_for(titles[0]) if titles else None) or "python"

    def shown(self) -> Element | None:
        """The code as a code block, or the drawing as given (see :meth:`Mockup.shown`)."""
        content = self.__dict__.get("_option_content")
        if isinstance(content, str):
            highlight = self.highlight
            return CodeBlock(content, language=self._language(), line_numbers=self.line_numbers,
                             highlight=() if highlight is None else highlight, background=False)
        return super().shown()

    def screen_size(self, shown: Element | None) -> tuple[float, float]:
        """:attr:`size`, or the code's own size and at least 480 by 200; code fills the area's width."""
        width, height = content_size(self.size, shown, EDITOR_MINIMUM)
        if isinstance(shown, CodeBlock) and self.content_fit == "none":
            shown.min_width = width
        return width, height

    def insets(self) -> tuple[float, float, float, float]:
        """The title bar and the tabs above, the side bars at the left and the status bar below."""
        left = (EDITOR_ACTIVITY["width"] if self.activity else 0.0) + (EDITOR_FILES["width"] if self.files else 0.0)
        bar = EDITOR_BAR if self.tabs else 0.0
        bottom = 0.0 if self.status is False else EDITOR_STATUS["height"]
        return (WINDOW_TITLE + bar, 0.0, bottom, left)

    def draw_inside(self, body: Group, box: BBox, width: float, height: float) -> dict[str, Element]:
        """The activity bar, the file list, the tabs and the status bar (see :meth:`Windowed.draw_inside`)."""
        titles = list(self.tabs or ())
        parts: dict[str, Element] = {}
        left, middle = box.x, box.y - WINDOW_TITLE + box.height
        if self.activity:
            parts["activity"] = body.add(_activity(WINDOW_TITLE, middle))
            body.add(Rect(EDITOR_ACTIVITY["width"] - 1, WINDOW_TITLE, 1, middle).as_role(role("control")))
        if self.files:
            start = EDITOR_ACTIVITY["width"] if self.activity else 0.0
            parts["files"] = body.add(_files(list(self.files), start, WINDOW_TITLE, middle,
                                             titles[0] if titles else None))
            body.add(Rect(left - 1, WINDOW_TITLE, 1, middle).as_role(role("control")))
        if titles:
            parts["tabs"] = body.add(_tabs(titles, left, box.width, WINDOW_TITLE))
        if self.status is not False:
            code = isinstance(self.__dict__.get("_option_content"), str)
            items = _status_items(self.status, self._language(), code)
            parts["status_bar"] = body.add(_status(items, width, height - EDITOR_STATUS["height"]))
        return parts
