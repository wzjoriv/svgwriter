"""The card face: one layout holding the name and habitat badge, the framed drawing, the stat bars, the fun fact
and the card number, its border printed in the foil of its rarity."""

from typing import NamedTuple

import svgwriter as svg

from ..animals import Drawing
from ..animals._colors import INK
from .foil import FOIL_WIDTH, foil
from .habitats import habitat_icon
from .stats import BORDER, MUTED, stat_bar

MARGIN = 12
"""Clear space around the card."""
PAD = 18
"""Inner padding of the card."""
ART = 0.64
"""Height of the drawing panel, as a share of the card's inner width."""
HOLOGRAM = svg.gradients.iridescent(angle=45)
"""The art panel's paint on a foil card."""


class Animal(NamedTuple):
    """One card's content: the habitat, the stats out of ten, the fun fact, the drawing, its number and rarity."""

    habitat: str
    stats: dict[str, int]
    fact: str
    draw: Drawing
    number: str = "01/01"
    rarity: str = "common"


def _drawing(draw: Drawing, size: float) -> svg.Group:
    """The animal drawn in its 120 x 120 box, scaled to *size*."""
    art = svg.Group(svg.rect(0, 0, 120, 120, fill="none"))
    draw(art)
    return art.fit((size, size))


def card_face(name: str, animal: Animal, accent: svg.Color, *, width: float, height: float, radius: float,
              rarity: str | None = None, shadow: str | None = "card") -> svg.VStack:
    """The card for *animal*: *width* by *height*, its corners rounded by *radius*.

    *rarity* overrides the animal's own. A rare or legendary card has a silver or gold foil border and a
    holographic art panel; :func:`~.foil.glint` adds the light that crosses it. The foil is printed inside
    the card's edge, so every card takes the same room whatever its rarity. *shadow* is the theme's
    shadow under the card, or None for a card that gets its shadow elsewhere (the table casts its own).
    """
    rarity = rarity or animal.rarity
    border = foil(rarity)
    inner = width - 2 * PAD
    art_height = inner * ART
    badge = svg.Overlay(svg.HStack(habitat_icon(animal.habitat, accent, size=11),
                                   svg.text(animal.habitat, font_weight=600, fill=accent).as_role("caption"),
                                   gap=4, align="center"),
                        padding=(3, 9), fill=accent.with_alpha(0.14), corner_radius=10)
    header = svg.HStack(svg.text(name, font_weight="bold", fill=INK).as_role("title"), svg.Spacer(), badge,
                        width=inner, align="center")
    panel = svg.Overlay(_drawing(animal.draw, art_height * 0.84), width=inner, height=art_height,
                        fill=HOLOGRAM if border else accent.with_alpha(0.12), corner_radius=max(radius - 6, 4))
    if border:
        panel.box.opacity = 0.55
    stats = svg.VStack(*(stat_bar(label, value, accent, width=inner) for label, value in animal.stats.items()),
                       gap=4, width=inner)
    rule = svg.rect(0, 0, inner, 1, fill=BORDER)
    fact = svg.TextBlock(animal.fact, max_lines=2, width=inner, line_height=1.4, font_style="italic",
                         text_fill=MUTED).as_role("caption")
    footer = svg.HStack(svg.text(rarity.upper(), font_weight=700, fill=MUTED, letter_spacing=1).as_role("fine"),
                        svg.Spacer(), svg.text(animal.number, font_weight=600, fill=MUTED).as_role("fine"),
                        width=inner, align="center")
    edge = FOIL_WIDTH if border else 1
    inset = (edge - 1) / 2
    face = svg.VStack(header, panel, stats, rule, fact, svg.Spacer(), footer, width=width - 2 * inset,
                      height=height - 2 * inset, padding=PAD - inset, gap=9, fill="surface", stroke=border or BORDER,
                      stroke_width=edge, corner_radius=radius - inset, shadow=shadow)
    return face.translate(inset, inset)
