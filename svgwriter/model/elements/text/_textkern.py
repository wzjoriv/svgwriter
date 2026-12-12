"""
Pair kerning between neighbouring characters of a text run, on unless ``font-kerning`` is ``none``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...._internal._typography._font_constants import KERNING_OFF
from ...attributes.cascade import computed

if TYPE_CHECKING:
    from ...attributes.rules import Rule
    from ..core import Element

__all__ = ["Kerning"]


class Kerning:
    """Kerning for one layout: whether each element kerns, and the font each character is drawn in.

    Parameters
    ----------
    rules : list of Rule
        Style sheet rules of the tree.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.elements.text._textkern import Kerning
    >>> kerning = Kerning([])
    >>> key = ("sans-serif", 100.0, 400, False, None, ())
    >>> _ = kerning.step(svg.text("AV"), "A", key)
    >>> kerning.step(svg.text("AV"), "V", key)[0] < 0
    True
    """

    def __init__(self, rules: list[Rule]) -> None:
        self.rules = rules
        self.kerns: dict[int, bool] = {}
        self.previous: tuple[str, Any] | None = None

    def on(self, source: Element) -> bool:
        """Whether *source* kerns its text (its computed ``font-kerning`` is not ``none``)."""
        if id(source) not in self.kerns:
            self.kerns[id(source)] = str(computed(source, "font-kerning", "auto", self.rules)).strip() != KERNING_OFF
        return self.kerns[id(source)]

    def step(self, source: Element, char: str, key: tuple[Any, ...]) -> tuple[float, float]:
        """Move on to *char* and return the kerning it makes with the character before.

        Parameters
        ----------
        source : Element
            The innermost element holding *char*.
        char : str
            The character.
        key : tuple
            Its ``(family, size, weight, italic, language, axes)``.

        Returns
        -------
        (float, float)
            Change to the previous character's advance and to this one's; zero across fonts or sizes.
        """
        from ...._internal._typography._fonts import font_for
        from ...._internal._typography._shaping import pair_kerning

        if not self.on(source):
            self.previous = None
            return 0.0, 0.0
        font = font_for(char, *key)
        previous, self.previous = self.previous, (char, font)
        if previous is None or not _same(previous[1], font):
            return 0.0, 0.0
        return pair_kerning(font, previous[0] + char)

    def stop(self) -> None:
        """Break the run: the next character is not kerned against the one before."""
        self.previous = None


def _same(first: Any, second: Any) -> bool:
    return first is second or (first.getTypeface().uniqueID() == second.getTypeface().uniqueID()
                                and first.getSize() == second.getSize())
