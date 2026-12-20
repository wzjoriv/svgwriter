"""Rarity: the foil a card's border is printed in, and the glint that sweeps across a foil card."""

import svgwriter as svg

RARITIES = ("common", "rare", "legendary")
"""Plain border, silver foil, gold foil."""
FOIL_WIDTH = 7
"""Width of the foil border, in card units."""
GLINT_PERIOD = 3.2
"""Seconds between two glints on a card that shimmers by itself."""
SWEEP_SHARE = 0.4
"""Share of the period the band spends crossing the card; the rest of the way runs past its edge, unseen."""


def is_foil(rarity: str) -> bool:
    """Whether a card of *rarity* is printed in foil, and so catches the light."""
    return rarity != "common"


def foil(rarity: str) -> svg.LinearGradient | None:
    """The border paint of *rarity*: None for a common card's plain edge, else silver or gold foil."""
    if not is_foil(rarity):
        return None
    return svg.gradients.metallic("#c9ced6" if rarity == "rare" else "#e0b13a", angle=60)


def glint(width: float, height: float, radius: float, *, at: float | None = None) -> svg.Group:
    """A band of light across a *width* by *height* card, clipped to its rounded outline.

    *at* places the band, 0 before the left edge and 1 past the right; None leaves it sweeping across by
    itself, once every ``GLINT_PERIOD`` seconds.
    """
    band_width = width * 0.32
    shine = svg.LinearGradient(svg.Stop(0, "#ffffff", 0), svg.Stop(0.5, "#ffffff", 0.6), svg.Stop(1, "#ffffff", 0))
    lean = height * 0.45
    band = svg.polygon([(0, 0), (band_width, 0), (band_width - lean, height), (-lean, height)], fill=shine)
    travel = width + band_width + lean
    start = -band_width
    if at is None:
        band.translate(start, 0)
        band.animate.translate(travel / SWEEP_SHARE, 0, duration=GLINT_PERIOD, repeat="indefinite")
    else:
        band.translate(start + travel * at, 0)
    return svg.Group(band).clip(svg.rect(0, 0, width, height, rx=radius))
