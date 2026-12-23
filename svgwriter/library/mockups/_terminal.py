"""
The terminal mockup: a window with a title bar over a screen of prompt lines and their output.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, ClassVar

from ..._internal._component import component
from ...model.elements import Element, Group, Rect
from ...model.theme.theme import Theme
from ..code import CodeBlock
from ._constants import TERMINAL, TERMINAL_MINIMUM, WINDOW_RADIUS, WINDOW_TITLE
from ._mockup import FitMode, Option, content_size
from ._window import Chrome, Windowed

if TYPE_CHECKING:
    from ...model.units.sizes import PageSize

__all__ = ["Terminal"]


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




@component("mockups.terminal", category="mockups", tags=("window",),
           preview=lambda: Terminal("$ python greet.py\nHi mockups!\n$ ", title="shell"))
class Terminal(Windowed):
    """A terminal window: a title bar over a screen of commands and their output.

    A string is a session: lines starting with `prompt` are commands, the prompt drawn in the ``code.prompt``
    role and the command in the text color, and the other lines are output (``code.output``). The text is the
    theme's monospace. A terminal is dark unless its ``color_scheme`` says otherwise (:attr:`default_color_scheme`).
    The window's top left corner is at the origin. See :class:`Mockup` for what every mockup shares.

    Parameters
    ----------
    content : str or Element, optional
        The session as text, or any drawing to show on the screen. Defaults to None, an empty screen.
    size : str, PageSize or (float, float), optional
        The screen's size: a size name, a :class:`~svgwriter.PageSize` or a width and height. Defaults to None:
        the content's size, at least 480 by 140.
    title : str, optional
        The title in the title bar. Defaults to None, no title.
    prompt : str, optional
        What starts a command line; ``""`` makes every line output. Defaults to ``"$ "``.
    cursor : bool, optional
        Draw a block cursor after the last line of a session. Defaults to True.
    font_size : float, optional
        The session's font size. Defaults to None, the theme's text size.
    chrome : {"mac", "windows", "plain"}, optional
        The window buttons, as for :class:`Window`. Defaults to ``"mac"``.
    fit : {"contain", "cover", "fill", "none"}, optional
        How the content is scaled to the screen; ``"none"`` keeps its size at the top left. Defaults to
        ``"none"``.
    corner_radius : float, optional
        Corner radius of the window. Defaults to 10.
    shadow : str or float, optional
        A theme elevation token or an elevation level. Defaults to None.
    **kwargs
        Attributes of the terminal's group; ``color_scheme="auto"`` follows the theme around it instead of the
        dark side.

    Raises
    ------
    ValueError
        If the screen has no width or height, `chrome` is unknown, or `corner_radius` or `shadow` is out of range.

    See Also
    --------
    Editor : A code editor window.
    Window : A plain window.

    Notes
    -----
    The terminal is a component (``mockups.terminal``) with the parts of a :class:`Window`. Its colors are the
    ``frame.*`` roles of a window and the ``code``, ``code.prompt`` and ``code.output`` roles.

    Examples
    --------
    >>> import svgwriter as svg
    >>> shell = svg.mockups.Terminal("$ pip install pysvgwriter\\nInstalled pysvgwriter\\n$ ", title="zsh")
    >>> [span.text_content for span in shell.find_all("tspan")]
    ['$ ', 'Installed pysvgwriter', '$ ']
    >>> shell.screen.y, shell.color_scheme
    (38.0, 'dark')
    >>> svg.mockups.Terminal(size=(400, 200), color_scheme="auto").screen.width
    400.0
    """

    _parameters: ClassVar[dict[str, tuple[str, Any]]] = {
        "fit": ("content_fit", "none"), "prompt": ("prompt", "$ "), "cursor": ("cursor", True),
        "font_size": ("font_size", None)}
    _screen_name: ClassVar[str] = "a terminal's screen"
    default_color_scheme: ClassVar[str | None] = "dark"

    prompt = Option(lambda terminal, value: str(value), "What starts a command line.")
    cursor = Option(lambda terminal, value: bool(value), "Whether a block cursor follows the session.")
    font_size = Option(lambda terminal, value: None if value is None else float(value),
                       "The session's font size, or None for the theme's text size.")

    def __init__(self, content: str | Element | None = None,
                 size: str | PageSize | tuple[float, float] | None = None, *, title: str | None = None,
                 prompt: str = "$ ", cursor: bool = True, font_size: float | None = None, chrome: Chrome = "mac",
                 fit: FitMode = "none", corner_radius: float = WINDOW_RADIUS, shadow: str | float | None = None,
                 parts: Mapping[str, Mapping[str, Any]] | None = None, **kwargs: Any) -> None:
        self._preset(title=title, prompt=prompt, cursor=cursor, font_size=font_size, chrome=chrome)
        super().__init__(content, size, fit=fit, corner_radius=corner_radius, shadow=shadow, parts=parts,  # type: ignore[arg-type]
                         **kwargs)

    def shown(self) -> Element | None:
        """The session drawn from text, or the drawing as given (see :meth:`Mockup.shown`)."""
        content = self.__dict__.get("_option_content")
        if isinstance(content, str):
            return _screen(content, self.prompt, self.cursor, self.font_size)
        return super().shown()

    def screen_size(self, shown: Element | None) -> tuple[float, float]:
        """:attr:`size`, or the session's own size and at least 480 by 140."""
        return content_size(self.size, shown, TERMINAL_MINIMUM)

    def insets(self) -> tuple[float, float, float, float]:
        """The title bar above the screen (see :meth:`Mockup.insets`)."""
        return (WINDOW_TITLE, 0.0, 0.0, 0.0)
