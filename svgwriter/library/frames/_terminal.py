"""
The terminal frame: a window with a title bar over a screen of prompt lines and their output.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...model.elements import Element, Group, Rect
from ...model.pathdata.data import BBox
from ...model.theme.theme import Theme
from ..code import CodeBlock
from ._constants import TERMINAL, TERMINAL_MINIMUM, WINDOW_RADIUS, WINDOW_TITLE
from ._frame import DeviceFrame, FitMode, content_size, role
from ._window import Chrome, WindowShell, check_chrome, check_radius, title_bar

if TYPE_CHECKING:
    from ...model.units.sizes import PageSize

__all__ = ["terminal"]


def _screen(text: str, prompt: str, cursor: bool, size: float | None) -> Group:
    """The session as a code block without a background, and a block cursor after its last line."""
    from ...ops._text_ops import text_width

    pad, spacing = TERMINAL["padding"], TERMINAL["line_height"]
    sized: dict[str, Any] = {} if size is None else {"font_size": size}
    block = CodeBlock(text, language=None, prompt=prompt, padding=pad, line_height=spacing, background=False, **sized)
    shown = Group(block)
    lines = block.lines
    if cursor and lines:
        fonts = Theme.current().fonts
        font, family = float(fonts.sizes["text"]) if size is None else float(size), str(fonts.monospace)
        last = "".join(words for _, words in lines[-1])
        step, tall = font * spacing, font * TERMINAL["cursor_height"]
        top = pad + (len(lines) - 1) * step + (step - tall) / 2
        left = pad + (text_width(last, font_family=family, font_size=font) if last else 0.0)
        shown.add(Rect(left, top, font * TERMINAL["cursor_width"], tall).as_role("code"))
    return shown


def terminal(content: str | Element | None, size: str | PageSize | tuple[float, float] | None = None, *,
             title: str | None = None, prompt: str = "$ ", cursor: bool = True, font_size: float | None = None,
             chrome: Chrome = "mac", radius: float = WINDOW_RADIUS, shadow: float = 0, color_scheme: str = "dark",
             fit: FitMode | None = None, **properties: Any) -> DeviceFrame:
    """Draw a terminal window: a title bar over a screen of commands and their output.

    A string is a session: lines starting with `prompt` are commands, the prompt drawn in the
    ``code.prompt`` role and the command in the text color, and the other lines are output (``code.output``).
    The text is the theme's monospace. The window's top left corner is at the origin.

    Parameters
    ----------
    content : str, Element or None
        The session as text, or any drawing to show on the screen; None leaves it empty.
    size : str, PageSize or (float, float), optional
        The screen's size: a size name, a :class:`~svgwriter.PageSize` or a width and height. Defaults to
        None: the content's size, at least 480 by 140.
    title : str, optional
        The title in the title bar. Defaults to None, no title.
    prompt : str, optional
        What starts a command line; ``""`` makes every line output. Defaults to ``"$ "``.
    cursor : bool, optional
        Draw a block cursor after the last line of a session. Defaults to True.
    font_size : float, optional
        The session's font size. Defaults to None, the theme's text size.
    chrome : {"mac", "windows", "plain"}, optional
        The window buttons, as for :func:`window`. Defaults to ``"mac"``.
    radius : float, optional
        Corner radius of the window. Defaults to 10.
    shadow : float, optional
        Elevation level of the window's shadow, 0 for none. Defaults to 0.
    color_scheme : {"auto", "light", "dark"}, optional
        The side of the theme the terminal and its session show (see :attr:`svgwriter.Element.color_scheme`):
        ``"dark"`` draws a dark terminal, and the session's roles and unstyled text take the dark theme too.
        Defaults to ``"dark"``, as a terminal usually is; ``"auto"`` follows the theme around the frame.
    fit : {"contain", "cover", "fill"} or None, optional
        How the content is scaled to the screen; None keeps its size at the top left. Defaults to None.
    **properties
        Attributes of the frame's group (``id=``, ``opacity=``, ``transform=``).

    Returns
    -------
    DeviceFrame
        The terminal; ``frame.screen`` is the screen, a placement target.

    Raises
    ------
    ValueError
        If the screen has no width or height, `chrome` is unknown, or `radius` or `shadow` is out of range.
    TypeError
        For ``dark=``: ``color_scheme="dark"`` replaced it.

    See Also
    --------
    editor : A code editor window.
    window : A plain window.

    Notes
    -----
    The frame is a component (``frames.terminal``). Its colors are the ``frame.*`` roles of :func:`window`
    and the ``code``, ``code.prompt`` and ``code.output`` roles, from the dark side of the theme unless
    `color_scheme` says otherwise.

    Examples
    --------
    >>> import svgwriter as svg
    >>> shell = svg.frames.terminal("$ pip install pysvgwriter\\nInstalled pysvgwriter\\n$ ", title="zsh")
    >>> [span.text_content for span in shell.find_all("tspan")]
    ['$ ', 'Installed pysvgwriter', '$ ']
    >>> shell.screen.y
    38.0
    >>> svg.frames.terminal(None, (400, 200), color_scheme="auto").screen.width
    400.0
    """
    chrome = check_chrome(chrome)  # type: ignore[assignment]
    shown = _screen(content, prompt, cursor, font_size) if isinstance(content, str) else content
    width, height = content_size(size, shown, TERMINAL_MINIMUM)
    if width <= 0 or height <= 0:
        raise ValueError(f"a terminal's screen needs a positive width and height, got {size!r}")
    total = WINDOW_TITLE + height
    shell = WindowShell(width, total, check_radius(radius, width, total), shadow, "terminal", color_scheme,
                        properties)
    shell.screen(BBox(0, WINDOW_TITLE, width, height), shown, fit)
    shell.add(Rect(0, WINDOW_TITLE - 1, width, 1).as_role(role("control")))
    shell.add(title_bar(title, chrome, width))
    return shell.done()
