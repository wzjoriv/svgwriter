"""
Keyword arguments of earlier versions: a call with one raises a TypeError spelling the current form.

One mechanism serves functions (:func:`renamed_keywords`), component classes (``guard_renamed`` with the
``RENAMED_PARAMETERS`` table) and format options (``Format.renamed_options``); :func:`renamed_keyword` builds
every message, ``X(old=) is now new=`` or, when the value converts, ``X(old=value) is now new=converted``.
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable, Mapping
from typing import Any, Final, TypeAlias, TypeVar, cast

__all__ = ["FFMPEG_DECODER", "FFMPEG_ENCODER", "Expression", "Rename", "renamed_keyword", "renamed_keywords"]

F = TypeVar("F", bound=Callable[..., Any])

Rename: TypeAlias = "str | tuple[str, Callable[[Any], Any]]"
"""A parameter's current name, or the name and a function converting a value given under the old one."""


def renamed_keyword(owner: str, renames: Mapping[str, Rename], keywords: Mapping[str, Any]) -> TypeError:
    """The error for a call of *owner* with a parameter name of an earlier version, naming the current one.

    Parameters
    ----------
    owner : str
        The callable as the message names it (``"Bar"``, ``"Document.to_video"``).
    renames : mapping of str to Rename
        Old names to their current names, or to ``(name, convert)`` pairs that also convert the value.
    keywords : mapping of str to Any
        The call's keywords; the first old one is reported.

    Returns
    -------
    TypeError
        The error to raise; a converted value is shown as its ``repr``.

    Examples
    --------
    >>> from svgwriter._internal._keywords import renamed_keyword
    >>> renamed_keyword("Star", {"sides": "points"}, {"sides": 5})
    TypeError('Star(sides=) is now points=')
    >>> print(renamed_keyword("Bar", {"horizontal": ("direction", lambda on: "horizontal" if on else "vertical")},
    ...                       {"horizontal": True}))
    Bar(horizontal=True) is now direction='horizontal'
    """
    old = next(name for name in keywords if name in renames)
    rename = renames[old]
    if not isinstance(rename, tuple):
        return TypeError(f"{owner}({old}=) is now {rename}=")
    new, convert = rename
    try:
        now = f"{new}={convert(keywords[old])!r}"
    except Exception:  # noqa: BLE001 - a value the converter can't read still gets the new name
        now = f"{new}="
    return TypeError(f"{owner}({old}={keywords[old]!r}) is now {now}")


def renamed_keywords(owner: str, renames: Mapping[str, Rename]) -> Callable[[F], F]:
    """Make a function reject the keywords of earlier versions in *renames*, naming what replaces each.

    The function keeps its name, signature and docstring; only calls with keywords pay for the check.

    Parameters
    ----------
    owner : str
        The function as the error names it (``"Document.to_video"``).
    renames : mapping of str to Rename
        As for :func:`renamed_keyword`.

    Returns
    -------
    callable
        A decorator; coroutine functions stay coroutine functions.

    Examples
    --------
    >>> from svgwriter._internal._keywords import renamed_keywords
    >>> @renamed_keywords("paint", {"colour": "color"})
    ... def paint(*, color: str = "black") -> str:
    ...     return color
    >>> paint(color="red")
    'red'
    >>> paint(colour="red")
    Traceback (most recent call last):
    ...
    TypeError: paint(colour=) is now color=
    """
    olds = frozenset(renames)

    def apply(function: F) -> F:
        if inspect.iscoroutinefunction(function):
            @functools.wraps(function)
            async def waited(*args: Any, **kwargs: Any) -> Any:
                if kwargs and not olds.isdisjoint(kwargs):
                    raise renamed_keyword(owner, renames, kwargs)
                return await function(*args, **kwargs)

            return cast("F", waited)

        @functools.wraps(function)
        def call(*args: Any, **kwargs: Any) -> Any:
            if kwargs and not olds.isdisjoint(kwargs):
                raise renamed_keyword(owner, renames, kwargs)
            return function(*args, **kwargs)

        return cast("F", call)

    return apply


class Expression(str):
    """Python source standing for a value, shown as itself where a message shows a value's ``repr``.

    Examples
    --------
    >>> from svgwriter._internal._keywords import Expression
    >>> repr(Expression("svg.video.backends.ffmpeg"))
    'svg.video.backends.ffmpeg'
    """

    __slots__ = ()

    def __repr__(self) -> str:
        return str(self)


def _ffmpeg_backend(executable: object) -> Expression:
    """How to make the ffmpeg video backend running *executable* (the backend's own ``repr``)."""
    made = "svg.video.backends.ffmpeg"
    return Expression(made if executable is None else f"{made}.configure(executable={str(executable)!r})")


FFMPEG_ENCODER: Final[Mapping[str, Rename]] = {"ffmpeg": ("encoder", _ffmpeg_backend)}
"""The ``ffmpeg=`` keyword of earlier versions on what writes video: now ``encoder=`` with the ffmpeg backend."""
FFMPEG_DECODER: Final[Mapping[str, Rename]] = {"ffmpeg": ("decoder", _ffmpeg_backend)}
"""The ``ffmpeg=`` keyword of earlier versions on what reads video: now ``decoder=`` with the ffmpeg backend."""
