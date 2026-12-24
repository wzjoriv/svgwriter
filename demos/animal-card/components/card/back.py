"""The card back: the same on every card, so a hand held away or a deck face down gives nothing away."""

import svgwriter as svg

GAME = "CRITTER CODEX"
"""The made-up game the cards belong to."""
NIGHT, DEEP, GILT = "#1f2a5a", "#141b3d", "#e8c468"
"""The back's two blues and the gilt of its frame and emblem."""


def emblem(size: float) -> svg.Group:
    """A compass of four leaves round a ring, *size* units across."""
    half = size / 2
    ring = svg.circle(0, 0, half * 0.62, fill="none", stroke=GILT, stroke_width=size * 0.025)
    hub = svg.circle(0, 0, half * 0.1, fill=GILT)
    width = half * 0.42
    leaf = svg.circle(-width * 0.55, 0, half * 0.5) & svg.circle(width * 0.55, 0, half * 0.5)
    leaf.place(ring.center + (0, -half), at="top_center")
    seed = svg.circle(ring.at(0.875), size * 0.035)
    return svg.Group(svg.path(svg.ops.union(*(leaf.copy().rotate(angle, about=ring.center) for angle in range(0, 360, 90))),
                              fill=GILT),
                     *(seed.copy().rotate(angle, about=ring.center).update(fill=GILT) for angle in range(0, 360, 90)),
                     ring, hub)


def card_back(*, width: float, height: float, radius: float) -> svg.Group:
    """The back of a *width* by *height* card with corners rounded by *radius*."""
    card = svg.rect(0, 0, width, height, rx=radius, fill=NIGHT)
    step = width * 0.09
    rings = svg.Group(*(svg.circle(card.center, index * step, fill="none", stroke=DEEP, stroke_width=step * 0.42)
                        for index in range(1, 12)))
    inset = width * 0.07
    frame = svg.path(card.offset(-inset).round_corners(radius * 0.6), fill="none", stroke=GILT, stroke_width=width * 0.012)
    fillet = svg.path(card.offset(-inset * 1.5).round_corners(radius * 0.4), fill="none", stroke=GILT, stroke_width=width * 0.004, opacity=0.7)
    mark = emblem(width * 0.46).place(card.center + (0, -height * 0.05))
    words = svg.VStack(*(svg.text(word, fill=GILT, font_weight=800, font_size=width * 0.075,
                                  letter_spacing=width * 0.012) for word in GAME.split()), gap=width * 0.03,
                      align="center")
    words.place(mark.bbox.bottom_center + (0, height * 0.06), at="top_center")
    return svg.Group(card, rings.clip(card.copy()), frame, fillet, mark, words)
