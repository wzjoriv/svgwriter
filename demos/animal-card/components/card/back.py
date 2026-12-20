"""The card back: the same on every card, so a hand held away or a deck face down gives nothing away."""

import math

import svgwriter as svg

GAME = "CRITTER CODEX"
"""The made-up game the cards belong to."""
NIGHT, DEEP, GILT = "#1f2a5a", "#141b3d", "#e8c468"
"""The back's two blues and the gilt of its frame and emblem."""


def emblem(size: float) -> svg.Group:
    """A compass of four leaves round a ring, *size* units across."""
    mark = svg.Group()
    half = size / 2
    for angle in range(0, 360, 90):
        leaf = svg.path(f"M0 {-half} C{half * 0.32} {-half * 0.55} {half * 0.32} {-half * 0.25} 0 {-half * 0.16} "
                        f"C{-half * 0.32} {-half * 0.25} {-half * 0.32} {-half * 0.55} 0 {-half} Z", fill=GILT)
        mark.add(leaf.rotate(angle, about=(0, 0)))
    for angle in range(45, 360, 90):
        x, y = half * 0.5 * math.cos(math.radians(angle)), half * 0.5 * math.sin(math.radians(angle))
        mark.circle(x, y, size * 0.035, fill=GILT)
    mark.circle(0, 0, half * 0.62, fill="none", stroke=GILT, stroke_width=size * 0.025)
    mark.circle(0, 0, half * 0.1, fill=GILT)
    return mark


def card_back(*, width: float, height: float, radius: float) -> svg.Group:
    """The back of a *width* by *height* card with corners rounded by *radius*."""
    back = svg.Group()
    back.rect(0, 0, width, height, rx=radius, fill=NIGHT)
    rings = svg.Group()
    step = width * 0.09
    for index in range(1, 12):
        rings.circle(width / 2, height / 2, index * step, fill="none", stroke=DEEP, stroke_width=step * 0.42)
    back.add(rings.clip(svg.rect(0, 0, width, height, rx=radius)))
    inset = width * 0.07
    back.rect(inset, inset, width - 2 * inset, height - 2 * inset, rx=max(radius - inset * 0.6, 3), fill="none",
              stroke=GILT, stroke_width=width * 0.012)
    back.rect(inset * 1.5, inset * 1.5, width - 3 * inset, height - 3 * inset, rx=max(radius - inset, 2),
              fill="none", stroke=GILT, stroke_width=width * 0.004, opacity=0.7)
    back.add(emblem(width * 0.46).translate(width / 2, height * 0.45))
    words = GAME.split()
    for index, word in enumerate(words):
        back.add(svg.text(word, x=width / 2, y=height * (0.74 + 0.075 * index), text_anchor="middle", fill=GILT,
                          font_weight=800, font_size=width * 0.075, letter_spacing=width * 0.012))
    return back
