"""
``skia.RSXform``, ``skia.TextBlob`` and ``skia.TextBlobBuilder``: runs of glyphs kept in Python and drawn through
the adapter, each glyph placed by a scaled rotation and a position.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple

from ._support import Partial
from ._text import Font
from ._values import Point, Rect

__all__ = ["RSXform", "TextBlob", "TextBlobBuilder"]


class RSXform(Partial):
    """A rotation with uniform scale, then a translation, as ``skia.RSXform``."""

    __slots__ = ("fSCos", "fSSin", "fTx", "fTy")

    def __init__(self, scos: float = 1.0, ssin: float = 0.0, tx: float = 0.0, ty: float = 0.0) -> None:
        self.fSCos, self.fSSin, self.fTx, self.fTy = float(scos), float(ssin), float(tx), float(ty)

    @classmethod
    def Make(cls, scos: float, ssin: float, tx: float, ty: float) -> RSXform:
        """The transform with these parts."""
        return cls(scos, ssin, tx, ty)

    def __repr__(self) -> str:
        return f"RSXform({self.fSCos:g}, {self.fSSin:g}, {self.fTx:g}, {self.fTy:g})"


class _Run(NamedTuple):
    """Glyphs of one font, each placed by four numbers: scaled cosine, scaled sine, x and y."""

    font: Font
    glyphs: list[int]
    transforms: list[float]


def _placed(xforms: Sequence[RSXform]) -> list[float]:
    return [value for xform in xforms for value in (xform.fSCos, xform.fSSin, xform.fTx, xform.fTy)]


def _advanced(font: Font, glyphs: list[int], x: float, y: float) -> list[float]:
    """Transforms setting *glyphs* side by side from ``(x, y)`` by their advances."""
    transforms = []
    for width in font.getWidths(glyphs):
        transforms += [1.0, 0.0, x, y]
        x += width
    return transforms


class TextBlob(Partial):
    """Glyph runs ready to draw, as ``skia.TextBlob``."""

    __slots__ = ("_runs",)

    def __init__(self, runs: list[_Run]) -> None:
        self._runs = runs

    @classmethod
    def MakeFromRSXform(cls, text: str, xforms: Sequence[RSXform], font: Font, encoding: object = None,
                        ) -> TextBlob | None:
        """*text* in *font*, one transform per code point; None for no text."""
        glyphs = font.textToGlyphs(text)
        return cls([_Run(font.makeWithSize(font.getSize()), glyphs, _placed(xforms))]) if glyphs else None

    @classmethod
    def MakeFromText(cls, text: str, font: Font, encoding: object = None) -> TextBlob | None:
        """*text* in *font* by its advances from the origin; None for no text."""
        glyphs = font.textToGlyphs(text)
        if not glyphs:
            return None
        return cls([_Run(font.makeWithSize(font.getSize()), glyphs, _advanced(font, glyphs, 0.0, 0.0))])

    MakeFromString = MakeFromText

    def bounds(self) -> Rect:
        """A rectangle holding every glyph's ink."""
        edges = []
        for run in self._runs:
            for glyph_rect, index in zip(run.font.getBounds(run.glyphs), range(len(run.glyphs)), strict=True):
                scos, ssin, tx, ty = run.transforms[4 * index:4 * index + 4]
                for x, y in ((glyph_rect.fLeft, glyph_rect.fTop), (glyph_rect.fRight, glyph_rect.fTop),
                             (glyph_rect.fLeft, glyph_rect.fBottom), (glyph_rect.fRight, glyph_rect.fBottom)):
                    edges.append((scos * x - ssin * y + tx, ssin * x + scos * y + ty))
        if not edges:
            return Rect()
        xs, ys = [x for x, _ in edges], [y for _, y in edges]
        return Rect(min(xs), min(ys), max(xs), max(ys))


class TextBlobBuilder(Partial):
    """Collects glyph runs into a :class:`TextBlob`, as ``skia.TextBlobBuilder``."""

    __slots__ = ("_runs",)

    def __init__(self) -> None:
        self._runs: list[_Run] = []

    def allocRun(self, font: Font, glyphs: Sequence[int], x: float, y: float) -> None:
        """Add *glyphs* set side by side from ``(x, y)``."""
        self._runs.append(_Run(font.makeWithSize(font.getSize()), list(glyphs), _advanced(font, list(glyphs), x, y)))

    def allocRunPos(self, font: Font, glyphs: Sequence[int], positions: Sequence[Point]) -> None:
        """Add *glyphs*, each at its position."""
        self._runs.append(_Run(font.makeWithSize(font.getSize()), list(glyphs),
                               [value for point in positions for value in (1.0, 0.0, point.fX, point.fY)]))

    def allocRunRSXform(self, font: Font, glyphs: Sequence[int], xforms: Sequence[RSXform]) -> None:
        """Add *glyphs*, each placed by its transform."""
        self._runs.append(_Run(font.makeWithSize(font.getSize()), list(glyphs), _placed(xforms)))

    def make(self) -> TextBlob | None:
        """The runs added so far as a blob, or None when there are none; the builder starts over."""
        runs, self._runs = [run for run in self._runs if run.glyphs], []
        return TextBlob(runs) if runs else None
