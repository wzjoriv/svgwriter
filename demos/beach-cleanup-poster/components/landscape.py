"""The photo-like top of the poster: a sunset sky with a low sun over a rolling sea."""

import svgwriter as svg


def landscape(width: float, *, horizon: float, shore: float) -> svg.Group:
    """The sky down to *horizon* mm with the sun on it, then the sea with waves down to *shore* mm."""
    group = svg.Group()
    group += svg.rect(0, 0, width, horizon, fill=svg.gradients.sunset(angle=90))
    group += svg.circle(width * 0.8, horizon - 6, 20).as_role("sun")
    group += svg.rect(0, horizon, width, shore - horizon, fill=svg.gradients.ocean(angle=90))
    group += svg.rect(0, horizon, width, shore - horizon, opacity=0.35,
                      fill=svg.patterns.waves(wavelength=9, amplitude=1.1, gap=4.5, width=0.35, role="foam"))
    return group
