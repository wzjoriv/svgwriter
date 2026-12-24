"""Die-cut stickers: a character with its caption, a white edge that follows their outline, and the cut line
around that edge."""

from dataclasses import dataclass

import svgwriter as svg

from .characters import character
from .faces import Palette

BORDER = 9.0
"""Width of the white edge around the art, in the art's units."""
CAPTION = 19.0
"""Font size of a sticker's caption."""
FONT = "'Segoe UI', Helvetica, Arial, sans-serif"
"""The caption's font, named on the text itself so the cut line is measured around the same letters."""
LIFT = 4.0
"""How far the shadow falls below a sticker on screen."""


@dataclass
class Sticker:
    """One sticker's pieces, centered on the origin: *art* (the character and its caption), *edge* (the white
    backing behind it) and *cut* (the line a cutter follows, the outside of the edge)."""

    name: str
    art: svg.Group
    edge: svg.Path
    cut: svg.PathData

    def drawing(self, *, shadow: bool = True, cut_line: bool = False, named: bool = True) -> svg.Group:
        """The sticker as it looks on screen: optionally lifted by a soft shadow, and with the cut line dashed
        around it. *named* gives it the id ``sticker-<name>``; a second drawing of the same sticker on one page
        goes without, as ids are unique in a file."""
        parts: list[svg.Element] = []
        if shadow:
            parts.append(svg.path(self.cut, opacity=0.16).as_role("shadow").translate(0, LIFT))
        parts += [self.edge.copy(), self.art.copy()]
        if cut_line:
            parts.append(svg.path(self.cut).as_role("cut_line"))
        return svg.group(*parts, id=f"sticker-{self.name}" if named else None)


def sticker(name: str, palette: Palette, caption: str | None = None, *, border: float = BORDER) -> Sticker:
    """The sticker of the character *name*: its art with *caption* under it, the white edge *border* wide that
    hugs both, holes and gaps filled, and the cut line along the outside of that edge."""
    art = character(name, palette)
    if caption:
        words = svg.text(caption, font_size=CAPTION, font_family=FONT, font_weight="bold",
                         fill=palette["foreground"])
        words.below(art, gap=2)
        art = svg.group(art, words)
    edge = art.silhouette(holes=False).offset(border, join="round").as_role("sticker_border")
    return Sticker(name, art, edge, edge.d)

