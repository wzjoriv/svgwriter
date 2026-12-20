"""The far sky: a night gradient, a pixel moon and a field of twinkling stars."""

import numpy as np

import svgwriter as svg

from ..pixels import sprite

MOON = (852, 82, 9)     # centre and radius in moon pixels
MOON_CELL = 4
CRATERS = ((-3, -2, 2.2), (3, 3, 1.6), (2, -4, 1.1), (-2, 4, 1.2))   # offsets and radii in moon pixels
STARS = 90
STAR_SEED = 11
TWINKLE = 3.0           # seconds for one star to dim and brighten


def sky(width: float, height: float) -> svg.Group:
    """The gradient filling the panel."""
    gradient = svg.gradients.blend("#0b0f2a", "#1b1745", "#3a2456", angle=90)
    return svg.Group(svg.rect(0, 0, width, height, fill=gradient))


def moon() -> svg.Group:
    """A full moon of square pixels with a few craters and a soft halo."""
    cx, cy, radius = MOON
    span = range(-radius, radius + 1)
    rows = []
    for y in span:
        row = ""
        for x in span:
            if x * x + y * y > radius * radius + radius:
                row += "."
            elif any((x - a) ** 2 + (y - b) ** 2 <= r * r for a, b, r in CRATERS):
                row += "c"
            else:
                row += "r" if x + y > radius else "m"
        rows.append(row)
    disc = sprite(rows, {"m": "#f6efd2", "r": "#d9cfa9", "c": "#c7bd97"}, cell=MOON_CELL)
    size = len(rows) * MOON_CELL
    disc.place(cx, cy, at="center")
    halo = svg.circle(cx, cy, size * 0.85, fill="#f6efd2", opacity=0.06)
    glow = svg.circle(cx, cy, size * 0.65, fill="#f6efd2", opacity=0.08)
    return svg.Group(halo, glow, disc)


def stars(width: float, height: float) -> svg.batch.Batch:
    """Seeded stars over the upper sky, each twinkling on its own beat, staggered over one twinkle."""
    rng = np.random.default_rng(STAR_SEED)
    field = svg.batch.circles(rng.uniform(0, width, STARS), rng.uniform(0, height, STARS),
                              rng.choice([0.8, 1.2, 1.8], STARS, p=[0.5, 0.35, 0.15]), fill="#ffffff")
    field.animate.twinkle(low=rng.uniform(0.1, 0.5, STARS), duration=TWINKLE, stagger=TWINKLE / STARS)
    return field
