"""``fall`` and ``drift``: rain streaks that drop and fade on a loop, and rain cells that wander and come back."""

import math

import svgwriter as svg


@svg.registry.animation(per_frame=True)
def fall(element: svg.types.Drawable, seconds: float, *, drop: float = 30, phase: float = 0, period: float = 1) -> None:
    """Drop *drop* down once per *period*, fading in at the top and out at the bottom, then start again."""
    share = (seconds / period + phase) % 1
    element.matrix = element.home.matrix
    element.translate(-share * drop * 0.2, share * drop)
    element.opacity = math.sin(math.pi * share)


@svg.registry.animation(per_frame=True)
def drift(element: svg.types.Drawable, seconds: float, *, dx: float = 30, dy: float = 8, phase: float = 0,
          period: float = 4) -> None:
    """Sway *dx* across and *dy* down on a closed loop once per *period*, so the scene repeats without a seam."""
    angle = math.tau * seconds / period + phase
    element.matrix = element.home.matrix
    element.translate(dx * math.sin(angle), dy * math.sin(2 * angle))
