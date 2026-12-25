"""
Bidirectional text: embedding levels for a run and its directional pieces in visual order.

A compact form of the Unicode Bidirectional Algorithm for one run without explicit embeddings:
strong letters, numbers and neutrals are resolved (rules W1-W7, N1-N2, I1-I2), then pieces of
equal level are ordered for display (rule L2).
"""

from __future__ import annotations

import unicodedata

from ._font_constants import (
    BIDI_ARABIC_LETTER,
    BIDI_ARABIC_NUMBER,
    BIDI_EUROPEAN_NUMBER,
    BIDI_LEFT,
    BIDI_RIGHT,
    BIDI_SPACING_MARK,
)

__all__ = ["base_rtl", "visual_runs"]


def base_rtl(text: str) -> bool:
    """Whether the first strong character of *text* is right to left (False when it has none)."""
    for char in text:
        kind = unicodedata.bidirectional(char)
        if kind == BIDI_LEFT:
            return False
        if kind in (BIDI_RIGHT, BIDI_ARABIC_LETTER):
            return True
    return False


def _levels(text: str, rtl: bool) -> list[int]:
    """The resolved embedding level of each character of *text* in a paragraph of direction *rtl*."""
    base = int(rtl)
    kinds = [unicodedata.bidirectional(char) for char in text]
    for index, kind in enumerate(kinds):  # W1: a mark takes the class of the character before it
        if kind == BIDI_SPACING_MARK:
            kinds[index] = kinds[index - 1] if index else (BIDI_RIGHT if rtl else BIDI_LEFT)
    strong = BIDI_RIGHT if rtl else BIDI_LEFT
    for index, kind in enumerate(kinds):  # W2, W3, W7: numbers after Arabic letters are Arabic, after L are L
        if kind in (BIDI_LEFT, BIDI_RIGHT, BIDI_ARABIC_LETTER):
            strong = kind
            if kind == BIDI_ARABIC_LETTER:
                kinds[index] = BIDI_RIGHT
        elif kind == BIDI_EUROPEAN_NUMBER:
            kinds[index] = (BIDI_ARABIC_NUMBER if strong == BIDI_ARABIC_LETTER
                            else BIDI_LEFT if strong == BIDI_LEFT else kind)
    numbers = (BIDI_EUROPEAN_NUMBER, BIDI_ARABIC_NUMBER)
    resolved = list(kinds)
    index = 0
    while index < len(kinds):  # N1, N2: neutrals between equal directions take it, others the base
        if kinds[index] in (BIDI_LEFT, BIDI_RIGHT, *numbers):
            index += 1
            continue
        stop = index
        while stop < len(kinds) and kinds[stop] not in (BIDI_LEFT, BIDI_RIGHT, *numbers):
            stop += 1
        before = _direction(kinds[index - 1]) if index else _strong(rtl)
        after = _direction(kinds[stop]) if stop < len(kinds) else _strong(rtl)
        resolved[index:stop] = [before if before == after else _strong(rtl)] * (stop - index)
        index = stop
    levels = []
    for kind in resolved:  # I1, I2
        if base % 2 == 0:
            levels.append(base + (1 if kind == BIDI_RIGHT else 2 if kind in numbers else 0))
        else:
            levels.append(base + (1 if kind in (BIDI_LEFT, *numbers) else 0))
    return levels


def _strong(rtl: bool) -> str:
    """The strong class of a paragraph direction."""
    return BIDI_RIGHT if rtl else BIDI_LEFT


def _direction(kind: str) -> str:
    """The strong direction a resolved class counts as for neutrals (numbers count as right to left)."""
    return BIDI_LEFT if kind == BIDI_LEFT else BIDI_RIGHT


def visual_runs(text: str, rtl: bool | None = None) -> list[tuple[int, int, bool]]:
    """Split *text* into pieces of one direction, in the order they are displayed from left to right.

    Parameters
    ----------
    text : str
        One run of text.
    rtl : bool, optional
        The paragraph direction (the ``direction`` property). Defaults to None, which takes the
        direction of the first strong character.

    Returns
    -------
    list of (int, int, bool)
        ``(start, stop, right_to_left)`` slices of *text*, leftmost first.

    Examples
    --------
    >>> from vecscript._internal._typography._bidi import visual_runs
    >>> visual_runs("abc")
    [(0, 3, False)]
    >>> visual_runs("\\u05e9\\u05dc 123", rtl=False)  # the number belongs to the Hebrew phrase
    [(3, 6, False), (0, 3, True)]
    >>> visual_runs("\\u05e9\\u05dc abc", rtl=False)
    [(0, 2, True), (2, 6, False)]
    >>> visual_runs("\\u05e9\\u05dc abc", rtl=True)
    [(3, 6, False), (0, 3, True)]
    """
    if not text:
        return []
    levels = _levels(text, base_rtl(text) if rtl is None else rtl)
    pieces: list[tuple[int, int, int]] = []
    start = 0
    for index in range(1, len(text) + 1):
        if index == len(text) or levels[index] != levels[start]:
            pieces.append((start, index, levels[start]))
            start = index
    order = list(range(len(pieces)))
    lowest_odd = min((level for *_, level in pieces if level % 2), default=None)
    if lowest_odd is not None:
        for level in range(max(level for *_, level in pieces), lowest_odd - 1, -1):  # L2
            index = 0
            while index < len(order):
                if pieces[order[index]][2] < level:
                    index += 1
                    continue
                stop = index
                while stop < len(order) and pieces[order[stop]][2] >= level:
                    stop += 1
                order[index:stop] = reversed(order[index:stop])
                index = stop
    return [(pieces[i][0], pieces[i][1], pieces[i][2] % 2 == 1) for i in order]
