"""
Wording shared by error messages: the "did you mean" hint, a list of choices and a counted noun.
"""

from __future__ import annotations

import difflib
from collections.abc import Iterable

from ._constants import SUGGESTION_CUTOFF, SUGGESTION_DEPTH_SHARE, SUGGESTIONS

__all__ = ["UnknownValueError", "count", "one_of", "suggest"]


def suggest(name: str, choices: Iterable[str], *, n: int = SUGGESTIONS) -> str:
    """``"; did you mean 'x'?"`` for the names in *choices* closest to *name*, or ``""``.

    Parameters
    ----------
    name : str
        The name that matched nothing.
    choices : iterable of str
        The names that exist.
    n : int, optional
        How many close names to offer at most. Defaults to ``SUGGESTIONS``.

    Returns
    -------
    str
        The hint, ready to append to a message, or an empty string when nothing is close.

    Examples
    --------
    >>> from vecscript._internal._messages import suggest
    >>> suggest("tomatoe", ["tomato", "teal"])
    "; did you mean 'tomato'?"
    >>> suggest("xyz", ["tomato"])
    ''

    Dotted names compare by what follows the part they share, so a shared group adds no likeness:

    >>> suggest("chart.axs", ["chart.axis", "chart.band", "chart.value"])
    "; did you mean 'chart.axis'?"
    """
    scored = sorted(((-_likeness(name, choice), index, choice) for index, choice in enumerate(dict.fromkeys(choices))
                     if choice != name), key=lambda entry: entry[:2])
    close = [choice for score, _, choice in scored if -score >= SUGGESTION_CUTOFF][:n]
    return f"; did you mean {' or '.join(map(repr, close))}?" if close else ""


def one_of(choices: Iterable[object]) -> str:
    """The quoted *choices* as prose: ``'a'``, ``'a' or 'b'``, ``'a', 'b' or 'c'``.

    Examples
    --------
    >>> from vecscript._internal._messages import one_of
    >>> one_of(["contain", "cover", "fill", "none"])
    "'contain', 'cover', 'fill' or 'none'"
    """
    names = [repr(choice) for choice in choices]
    return " or ".join(names) if len(names) < 3 else f"{', '.join(names[:-1])} or {names[-1]}"


def count(number: int, noun: str, plural: str | None = None) -> str:
    """*number* and *noun*, the noun plural unless the number is one: ``1 sheet``, ``3 sheets``.

    Parameters
    ----------
    number : int
        How many.
    noun : str
        The singular noun.
    plural : str, optional
        The plural, for nouns that do not take an ``s``. Defaults to None, *noun* plus ``s``.

    Examples
    --------
    >>> from vecscript._internal._messages import count
    >>> count(1, "sheet"), count(3, "sheet"), count(2, "vertex", "vertices")
    ('1 sheet', '3 sheets', '2 vertices')
    """
    return f"{number} {noun if number == 1 else plural or noun + 's'}"


class UnknownValueError(ValueError):
    """A ``ValueError`` for a name that matched nothing, whose "did you mean" hint is worked out only when shown.

    Code that tries a value and catches the error (is this string a color?) stays fast, since the close
    names are looked for only when the message is read.

    Parameters
    ----------
    message : str
        The message without the hint.
    name : str
        The name that matched nothing.
    choices : iterable of str
        The names that exist.
    otherwise : str, optional
        What follows the message when no name is close. Defaults to nothing.

    Examples
    --------
    >>> from vecscript._internal._messages import UnknownValueError
    >>> str(UnknownValueError("unknown color 'tomatoe'", "tomatoe", ["tomato"]))
    "unknown color 'tomatoe'; did you mean 'tomato'?"
    """

    def __init__(self, message: str, name: str, choices: Iterable[str], otherwise: str = "") -> None:
        super().__init__(message)
        self.name = name
        self.choices = choices
        self.otherwise = otherwise

    def __str__(self) -> str:
        return f"{self.args[0]}{suggest(self.name, self.choices, n=1) or self.otherwise}"


def _likeness(name: str, choice: str) -> float:
    """How alike *choice* is to *name*, past the dotted groups they share: below ``SUGGESTION_CUTOFF`` is not alike.
    A close name in *name*'s own group comes first (above 1), then a group *name* extends (1), then names of
    other groups, a share ``SUGGESTION_DEPTH_SHARE`` less alike for each level of depth they differ by."""
    shared = 0
    for part, other in zip(name.split("."), choice.split("."), strict=False):
        if part != other:
            break
        shared += len(part) + 1
    if shared and shared > len(choice):
        return 1.0
    mine, theirs = name[shared:].split("."), choice[shared:].split(".")
    depth = min(len(mine), len(theirs))
    likeness = difflib.SequenceMatcher(None, ".".join(mine[-depth:]), ".".join(theirs[-depth:])).ratio()
    if len(mine) == len(theirs):
        return 1.0 + likeness if shared and likeness >= SUGGESTION_CUTOFF else likeness
    return likeness * SUGGESTION_DEPTH_SHARE ** abs(len(mine) - len(theirs))
