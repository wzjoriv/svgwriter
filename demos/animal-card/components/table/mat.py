"""The play mat's markings: a zone for each pile and slot on both halves, their labels, the halfway line and the
game's emblem in the middle, all drawn flat and projected onto the mat."""

import math

import numpy as np

import svgwriter as svg

from ..card.back import GILT, emblem
from .stage import CARD, MAT, MAT_TOP, Placement, Stage, flat, vec

ZONES = {"active": (0.0, 0.62), "habitat": (-2.45, 0.62), "discard": (2.45, 0.62),
         "bench 1": (-1.2, 1.95), "bench 2": (0.0, 1.95), "bench 3": (1.2, 1.95), "deck": (2.45, 1.95)}
"""Each zone's center on the player's half, as ``(x, z)``; the opponent's half is the same turned round."""
LABELS = {"active": "ACTIVE", "habitat": "HABITAT", "discard": "DISCARD", "bench 2": "BENCH", "deck": "DECK"}
"""The zones that carry a label under them; the bench is labeled once, under its middle slot."""
ZONE_PAD = 0.07
"""How much larger than a card a zone's outline is, on every side."""
INK = "#a8d5cf"
"""The color the markings are printed in."""
PX = 100
"""Drawing units per world unit while a label is laid out, before it is mapped onto the mat."""


def zone(name: str, *, opponent: bool = False, y: float = MAT_TOP) -> Placement:
    """Where a card in zone *name* lies; on the opponent's half it faces them."""
    x, z = ZONES[name]
    return flat(-x, -z, y=y, turned=True) if opponent else flat(x, z, y=y)


def _rounded(where: Placement, radius: float, steps: int = 5) -> list[np.ndarray]:
    """The outline of the rectangle *where* with rounded corners, as world points."""
    half_w, half_d = where.size[0] / 2 - radius, where.size[1] / 2 - radius
    points = []
    for (sx, sz), start in (((1, -1), -90), ((1, 1), 0), ((-1, 1), 90), ((-1, -1), 180)):
        for step in range(steps + 1):
            angle = math.radians(start + 90 * step / steps)
            x, z = sx * half_w + radius * math.cos(angle), sz * half_d + radius * math.sin(angle)
            points.append(where.center + where.across * x + where.down * z)
    return points


def _label(stage: Stage, text: str, where: Placement) -> svg.Element:
    """*text* printed on the mat just below the zone *where*, reading from that side."""
    width, height = 1.2, 0.2
    spot = Placement(where.center + where.down * (where.size[1] / 2 + 0.17), where.across, where.down, (width, height))
    word = svg.text(text, x=width * PX / 2, y=height * PX * 0.78, text_anchor="middle", fill=INK, font_weight=700,
                    font_size=height * PX * 0.62, letter_spacing=height * PX * 0.12, opacity=0.85)
    return stage.decal(svg.Group(word), width * PX, height * PX, spot)


def markings(stage: Stage) -> svg.Group:
    """Every zone outline and label on both halves, the border, the halfway line and the emblem."""
    printed = svg.Group()
    border = flat(0, 0, size=(MAT[0] - 0.24, MAT[1] - 0.24))
    printed.polygon(stage.outline(_rounded(border, 0.18)), fill="none", stroke=GILT, stroke_width=1.6, opacity=0.8)
    printed.polyline(stage.outline([vec(-MAT[0] / 2 + 0.12, MAT_TOP, 0), vec(MAT[0] / 2 - 0.12, MAT_TOP, 0)]),
                     stroke=INK, stroke_width=1.2, opacity=0.45)
    emblem_size = 0.9
    middle = flat(0, 0, size=(emblem_size, emblem_size))
    mark = svg.Group(svg.rect(0, 0, emblem_size * PX, emblem_size * PX, fill="none"),
                     emblem(emblem_size * PX * 0.92).translate(emblem_size * PX / 2, emblem_size * PX / 2))
    mark.opacity = 0.35
    printed.add(stage.decal(mark, emblem_size * PX, emblem_size * PX, middle))
    size = (CARD[0] + 2 * ZONE_PAD, CARD[1] + 2 * ZONE_PAD)
    for opponent in (False, True):
        for name in ZONES:
            spot = zone(name, opponent=opponent)
            area = Placement(spot.center, spot.across, spot.down, size)
            printed.polygon(stage.outline(_rounded(area, 0.07)), fill=INK, fill_opacity=0.07, stroke=INK,
                            stroke_width=1.3, stroke_dasharray="5 4" if name.startswith("bench") else None,
                            opacity=0.75)
            if name in LABELS:
                printed.add(_label(stage, LABELS[name], area))
    return printed
