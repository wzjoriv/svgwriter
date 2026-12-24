"""The far sky: a night gradient, a pixel moon and a field of twinkling stars."""

import numpy as np

import svgwriter as svg

from ..pixels import pixelate, sprite

MOON_CELL = 4
MOON_RADIUS = 10        # in moon pixels
CRATERS = ((0.6, 0.45, 0.25), (0.15, 0.42, 0.17), (0.78, 0.2, 0.16))
"""Each crater: where its center lies along the moon's outline, how far in from the rim, and its radius, as
shares of the moon's radius."""
STARS = 90
STAR_SEED = 11
TWINKLE = 3.0           # seconds for one star to dim and brighten


def sky(width: float, height: float) -> svg.Group:
    """The gradient filling the panel."""
    gradient = svg.gradients.blend("#0b0f2a", "#1b1745", "#3a2456", angle=90)
    return svg.Group(svg.rect(0, 0, width, height, fill=gradient))


def moon(center: svg.Point) -> svg.Group:
    """A full moon of square pixels around *center*: a disc, its shaded rim and craters, in a soft halo."""
    disc = svg.circle(*center, MOON_RADIUS * MOON_CELL)
    lit = disc.clone().translate(-disc.r * 0.22, -disc.r * 0.22)
    rim = disc - lit
    craters = []
    for along, inward, size in CRATERS:
        spot = disc.center + (disc.at(along) - disc.center) * (1 - inward)
        craters.append(svg.circle(*spot, disc.r * size) & disc)
    rows = pixelate([("m", disc), ("r", rim), *(("c", crater) for crater in craters)], area=disc.bbox,
                    cell=MOON_CELL)
    face = sprite(rows, {"m": "#f6efd2", "r": "#d9cfa9", "c": "#c7bd97"}, cell=MOON_CELL)
    face.place(disc.center, at="center")
    halo = svg.circle(*center, disc.r * 1.7, fill="#f6efd2", opacity=0.06)
    glow = svg.circle(*center, disc.r * 1.3, fill="#f6efd2", opacity=0.08)
    return svg.Group(halo, glow, face)


def stars(width: float, height: float) -> svg.batch.Batch:
    """Seeded stars over the upper sky, each twinkling on its own beat, staggered over one twinkle."""
    rng = np.random.default_rng(STAR_SEED)
    field = svg.batch.circles(rng.uniform(0, width, STARS), rng.uniform(0, height, STARS),
                              rng.choice([0.8, 1.2, 1.8], STARS, p=[0.5, 0.35, 0.15]), fill="#ffffff")
    field.animate.twinkle(low=rng.uniform(0.1, 0.5, STARS), duration=TWINKLE, stagger=TWINKLE / STARS)
    return field
