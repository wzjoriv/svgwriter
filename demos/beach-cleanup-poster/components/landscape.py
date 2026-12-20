"""The photo-like top of the poster: a sunset sky with a low sun over a rolling sea that meets a sand beach."""

import svgwriter as svg


def _shoreline(width: float, y: float, *, waves: int = 6, amplitude: float = 2.2) -> str:
    """Path data for a gentle wave from the left edge to the right edge around height *y*."""
    step = width / waves
    data = f"M0 {y:g}"
    for i in range(waves):
        sign = 1 if i % 2 == 0 else -1
        data += f" Q{(i + 0.5) * step:g} {y + sign * amplitude * 2:g} {(i + 1) * step:g} {y:g}"
    return data


def landscape(width: float, *, horizon: float, shore: float, sand: float) -> svg.Group:
    """The sky down to *horizon* mm with the sun, the sea with waves to *shore* mm and the sand down to *sand* mm."""
    group = svg.Group()
    group += svg.rect(0, 0, width, horizon, fill=svg.gradients.sunset(angle=90))
    group += svg.circle(width * 0.84, horizon - 6, 18).as_role("sun")
    group += svg.rect(0, horizon, width, shore - horizon + 4, fill=svg.gradients.ocean(angle=90))
    group += svg.rect(0, horizon, width, shore - horizon, opacity=0.35,
                      fill=svg.patterns.waves(wavelength=9, amplitude=1.1, gap=4.5, width=0.35, role="foam"))
    edge = _shoreline(width, shore)
    group += svg.path(f"{edge} L{width:g} {sand:g} L0 {sand:g} Z").as_role("sand")
    group += svg.path(edge).as_role("surf").path_effect.roughen(2.5, 0.5, seed=3)
    return group
