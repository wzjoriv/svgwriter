"""The card face: one layout holding the name and habitat badge, the framed drawing, the stat bars and the fun fact."""

from typing import NamedTuple

import svgwriter as svg

from .animals import Drawing
from .animals._colors import INK
from .stats import BORDER, MUTED, stat_bar

MARGIN = 12
"""Clear space around the card."""
PAD = 18
"""Inner padding of the card."""
ART = 0.68
"""Height of the drawing panel, as a share of the card's inner width."""
HOLOGRAM = svg.gradients.iridescent(angle=45)
"""The art panel's paint on a rare card."""


class Animal(NamedTuple):
    """One card's content: the habitat badge, the stats out of ten, the fun fact and the drawing."""

    habitat: str
    stats: dict[str, int]
    fact: str
    draw: Drawing


def _drawing(draw: Drawing, size: float) -> svg.Group:
    """The animal drawn in its 120 x 120 box, scaled to *size*."""
    art = svg.Group(svg.rect(0, 0, 120, 120, fill="none"))
    draw(art)
    return art.fit((size, size))


def card_face(name: str, animal: Animal, accent: svg.Color, *, width: float, height: float, radius: float,
              rare: bool = False) -> svg.VStack:
    """The card for *animal*: *width* by *height*, its corners rounded by *radius*, holographic when *rare*."""
    inner = width - 2 * PAD
    art_height = inner * ART
    badge = svg.Overlay(svg.text(animal.habitat, font_weight=600, fill=accent).as_role("caption"),
                        padding=(3, 10), fill=accent.with_alpha(0.14), corner_radius=10)
    header = svg.HStack(svg.text(name, font_weight="bold", fill=INK).as_role("title"), svg.Spacer(), badge,
                        width=inner, align="center")
    panel_fill = HOLOGRAM if rare else accent.with_alpha(0.12)
    panel = svg.Overlay(_drawing(animal.draw, art_height * 0.84), width=inner, height=art_height,
                        fill=panel_fill, corner_radius=max(radius - 6, 4))
    if rare:
        panel.box.opacity = 0.55
    stats = svg.VStack(*(stat_bar(label, value, accent, width=inner) for label, value in animal.stats.items()),
                       gap=4, width=inner)
    rule = svg.rect(0, 0, inner, 1, fill=BORDER)
    fact = svg.TextBlock(animal.fact, max_lines=3, width=inner, line_height=1.45, font_style="italic",
                         text_fill=MUTED).as_role("caption")
    return svg.VStack(header, panel, stats, rule, fact, width=width, height=height, padding=PAD, gap=10,
                      fill="surface", stroke=BORDER, stroke_width=1, corner_radius=radius, shadow="card")
