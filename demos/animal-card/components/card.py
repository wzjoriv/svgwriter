"""The card face: stock, name and habitat badge, the framed drawing, the stat bars and the fun fact."""

import textwrap
from typing import NamedTuple

import svgwriter as svg

from .animals import Drawing
from .animals._colors import INK
from .stats import BORDER, MUTED, stat_bar

MARGIN = 12       # clear space around the card
PAD = 18          # inner padding of the card
ART = 0.72        # height of the drawing panel, as a share of the card width
FACT_CHARS = 32   # the fun fact wraps at about this many characters a line


class Animal(NamedTuple):
    """One card's content: the habitat badge, the stats out of ten, the fun fact and the drawing."""

    habitat: str
    stats: dict[str, int]
    fact: str
    draw: Drawing


def card_face(doc: svg.Document, name: str, animal: Animal, accent: svg.Color, *, width: float,
              height: float, radius: float) -> svg.Group:
    """Draw the card for *animal* into *doc* at the margin and return its group."""
    left, top = MARGIN + PAD, MARGIN + PAD
    inner = width - 2 * PAD
    with doc.group() as group:
        doc.rect(MARGIN, MARGIN, width, height, rx=radius, stroke=BORDER, stroke_width=1).as_role("surface")

        doc.text(name, x=left, y=top + 18, font_weight="bold", fill=INK).as_role("title")
        badge_w = 7 * len(animal.habitat) + 18
        badge_x = MARGIN + width - PAD - badge_w
        doc.rect(badge_x, top + 2, badge_w, 20, rx=10, fill=accent.with_alpha(0.14))
        doc.text(animal.habitat, x=badge_x + badge_w / 2, y=top + 16, text_anchor="middle",
                 font_weight=600, fill=accent).as_role("caption")

        art_top, art_h = top + 34, inner * ART
        doc.rect(left, art_top, inner, art_h, rx=max(radius - 6, 4), fill=accent.with_alpha(0.12))
        size = art_h * 0.84
        place = svg.Matrix.translate(left + (inner - size) / 2, art_top + (art_h - size) / 2) @ svg.Matrix.scale(size / 120)
        with doc.group(transform=place):
            animal.draw(doc)

        y = art_top + art_h + 20
        for label, value in animal.stats.items():
            stat_bar(doc, label, value, accent, x=left, y=y, width=inner)
            y += 22

        doc.line(left, y + 2, left + inner, y + 2, stroke=BORDER, stroke_width=1)
        for line in textwrap.wrap(animal.fact, FACT_CHARS):
            y += 18
            doc.text(line, x=left, y=y, fill=MUTED, font_style="italic").as_role("caption")
    return group
