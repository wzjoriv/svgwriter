"""
Source code split into lines of tokens, each token tagged with its code role, through Pygments when it is installed.
"""

from __future__ import annotations

import functools
import warnings
from typing import Any

from ..._internal._errors import UnknownNameError
from ._constants import EXTRA, PLAIN_LANGUAGES, TOKEN_ROLES

__all__ = ["Token", "display_name", "has_highlighter", "language_for", "split"]

Token = tuple[str | None, str]
"""A run of code: its role suffix (``"keyword"``, ...; None for the line's own color) and its text."""

_warned: list[bool] = []


def has_highlighter() -> bool:
    """Whether Pygments is installed, so code is highlighted."""
    try:
        import pygments  # noqa: F401
    except ImportError:
        return False
    return True


def _plain(language: str | None) -> bool:
    return language is None or language.lower() in PLAIN_LANGUAGES


@functools.lru_cache(maxsize=64)
def _lexer(language: str) -> Any:
    """The Pygments lexer for *language* (a name or alias), keeping the code's own line breaks."""
    from pygments.lexers import get_lexer_by_name
    from pygments.util import ClassNotFound

    try:
        return get_lexer_by_name(language, stripnl=False, ensurenl=False)
    except ClassNotFound:
        raise UnknownNameError(f"no highlighter for the language {language!r}: use a Pygments language name "
                               "or alias ('python', 'js', 'rust', 'bash', ...), or 'text' for plain code") from None


def _role(kind: Any) -> str | None:
    """The code role of a Pygments token type: its own entry, or its nearest parent's."""
    while kind is not None and kind.parent is not None:
        name = str(kind).removeprefix("Token.")
        if name in TOKEN_ROLES:
            return TOKEN_ROLES[name]
        kind = kind.parent
    return None


def split(code: str, language: str | None, tab_size: int, prompt: str | None = None) -> list[list[Token]]:
    """*code* as lines of tokens, tabs expanded to *tab_size* columns and runs of one role joined.

    Without Pygments every line is one plain token, and naming a language warns once that the code is drawn
    plain. With a *prompt*, lines starting with it are commands (the prompt a ``prompt`` token, the command
    highlighted) and the others are ``output``; an empty prompt makes every line output.

    Examples
    --------
    >>> split("x = 1\\n\\ty", None, 4)
    [[(None, 'x = 1')], [(None, '    y')]]
    >>> split("$ ls\\nnotes.txt", None, 4, prompt="$ ")
    [[('prompt', '$ '), (None, 'ls')], [('output', 'notes.txt')]]
    """
    code = code.replace("\r\n", "\n").replace("\r", "\n")
    if prompt is not None:
        return [_session_line(line, language, tab_size, prompt) for line in code.split("\n")]
    if _plain(language):
        return [[(None, line.expandtabs(tab_size))] if line else [] for line in code.split("\n")]
    if not has_highlighter():
        if not _warned:
            _warned.append(True)
            warnings.warn(f"code is drawn without highlighting: highlighting needs Pygments ({EXTRA})",
                          stacklevel=4)
        return split(code, None, tab_size)
    lines: list[list[Token]] = [[]]
    column = 0
    for kind, value in _lexer(str(language).lower()).get_tokens(code):
        role = _role(kind)
        for index, piece in enumerate(value.split("\n")):
            if index:
                lines.append([])
                column = 0
            if not piece:
                continue
            if "\t" in piece:
                piece = (" " * column + piece).expandtabs(tab_size)[column:]
            column += len(piece)
            last = lines[-1]
            if last and last[-1][0] == role:
                last[-1] = (role, last[-1][1] + piece)
            else:
                last.append((role, piece))
    return lines


def _session_line(line: str, language: str | None, tab_size: int, prompt: str) -> list[Token]:
    """A line of a session: a prompt and its highlighted command, or a line of output."""
    if not prompt or not line.startswith(prompt):
        return [("output", line.expandtabs(tab_size))] if line else []
    command = line[len(prompt):]
    return [("prompt", prompt), *(split(command, language, tab_size)[0] if command else [])]


def language_for(filename: str) -> str | None:
    """The language of a file by its name (``"main.rs"`` is ``"rust"``); None when unknown or without Pygments.

    Examples
    --------
    >>> language_for("notes") is None
    True
    """
    if not has_highlighter():
        return None
    from pygments.lexers import get_lexer_for_filename
    from pygments.util import ClassNotFound

    try:
        lexer = get_lexer_for_filename(filename)
    except ClassNotFound:
        return None
    return str(lexer.aliases[0]) if lexer.aliases else None


def display_name(language: str | None) -> str:
    """The name a status bar shows for *language* (``"Python"``), or ``"Plain Text"``.

    Examples
    --------
    >>> display_name(None)
    'Plain Text'
    """
    if _plain(language):
        return "Plain Text"
    if has_highlighter():
        try:
            return str(_lexer(str(language).lower()).name)
        except UnknownNameError:
            pass
    return str(language).title()
