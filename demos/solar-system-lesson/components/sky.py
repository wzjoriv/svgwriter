"""The night sky behind every slide: faint stars scattered over an area."""

import random

import svgwriter as svg

DENSITY = 1 / 9000
"""Stars per square pixel."""


def starfield(area: svg.Element, *, seed: int = 4) -> svg.Group:
    """Faint stars of a few sizes scattered over *area*'s box, the same ones for the same *seed*."""
    box = area.bbox
    pick = random.Random(seed)
    sky = svg.Group().as_role("stardust")
    for _ in range(round(box.width * box.height * DENSITY)):
        size = pick.choice((0.6, 0.6, 0.9, 1.3))
        sky += svg.circle(box.x + pick.random() * box.width, box.y + pick.random() * box.height, size,
                          opacity=round(pick.uniform(0.15, 0.6), 2))
    return sky
