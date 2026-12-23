"""
Keyword arguments of earlier versions: a call with one raises a TypeError spelling the current form.
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable, Mapping
from typing import Any, Final, TypeVar, cast

__all__ = ["FFMPEG_DECODER", "FFMPEG_ENCODER", "renamed_keywords"]

F = TypeVar("F", bound=Callable[..., Any])


def _ffmpeg_setting(keyword: str) -> Callable[[Any], str]:
    def spelled(value: object) -> str:
        shown = repr(value) if value is not None else "..."
        return f"{keyword}=svg.video.backends.ffmpeg.configure(executable={shown})"

    return spelled


FFMPEG_ENCODER: Final = {"ffmpeg": _ffmpeg_setting("encoder")}
"""The ``ffmpeg=`` keyword of earlier versions on what writes video, and what replaces it."""
FFMPEG_DECODER: Final = {"ffmpeg": _ffmpeg_setting("decoder")}
"""The ``ffmpeg=`` keyword of earlier versions on what reads video, and what replaces it."""


def _error(owner: str, renames: Mapping[str, Callable[[Any], str]], keywords: Mapping[str, Any]) -> TypeError:
    old = next(name for name in keywords if name in renames)
    return TypeError(f"{owner}({old}=) is now {renames[old](keywords[old])}")


def renamed_keywords(owner: str, renames: Mapping[str, Callable[[Any], str]]) -> Callable[[F], F]:
    """Make a function reject the keywords of earlier versions in *renames*, naming what replaces each.

    The function keeps its name, signature and docstring; only calls with keywords pay for the check.

    Parameters
    ----------
    owner : str
        The function as the error names it (``"Document.to_video"``).
    renames : mapping of str to callable
        Each old keyword, and a function turning the value passed into the current spelling
        (``lambda path: f"encoder=...configure(executable={path!r})"``).

    Returns
    -------
    callable
        A decorator; coroutine functions stay coroutine functions.

    Examples
    --------
    >>> from svgwriter._internal._keywords import renamed_keywords
    >>> @renamed_keywords("paint", {"colour": lambda value: f"color={value!r}"})
    ... def paint(*, color: str = "black") -> str:
    ...     return color
    >>> paint(color="red")
    'red'
    >>> paint(colour="red")
    Traceback (most recent call last):
    ...
    TypeError: paint(colour=) is now color='red'
    """
    olds = frozenset(renames)

    def apply(function: F) -> F:
        if inspect.iscoroutinefunction(function):
            @functools.wraps(function)
            async def waited(*args: Any, **kwargs: Any) -> Any:
                if kwargs and not olds.isdisjoint(kwargs):
                    raise _error(owner, renames, kwargs)
                return await function(*args, **kwargs)

            return cast("F", waited)

        @functools.wraps(function)
        def call(*args: Any, **kwargs: Any) -> Any:
            if kwargs and not olds.isdisjoint(kwargs):
                raise _error(owner, renames, kwargs)
            return function(*args, **kwargs)

        return cast("F", call)

    return apply
