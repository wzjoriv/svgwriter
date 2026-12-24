"""The photo-like top of the poster: a sunset sky with the sun going down into a rolling sea that meets a sand beach."""

import svgwriter as svg

SUN = 0.09
"""The sun's radius as a share of the page width."""
SWELL = 2.2
"""Height of the surf line's waves above and below the shore, in mm."""


def landscape(width: float, *, horizon: float, shore: float, sand: float) -> svg.Group:
    """The sky down to *horizon* mm with the sun, the sea with waves to *shore* mm and the sand down to *sand* mm."""
    sky = svg.rect(0, 0, width, horizon, fill=svg.gradients.sunset(angle=90))
    sea = svg.rect(0, horizon, width, shore - horizon + 2 * SWELL, fill=svg.gradients.ocean(angle=90))
    disc = svg.circle(width * 0.84, horizon, width * SUN)
    halos = [(svg.circle(*disc.center, disc.r * grow) & sky).as_role("glow") for grow in (1.6, 1.25)]
    sun = (disc & sky).as_role("sun")
    shimmer = []
    for step, share in enumerate((0.95, 0.72, 0.5, 0.32, 0.18)):
        bar = svg.rect(0, 0, 2 * disc.r * share, 0.8, rx=0.4).as_role("shimmer")
        shimmer.append(bar.place(disc.center + (0, 2.5 + 3.2 * step), at="center"))
    foam = sea.clone().update(fill=svg.patterns.waves(wavelength=9, amplitude=1.1, gap=4.5, width=0.35, role="foam"),
                              height=shore - horizon, opacity=0.35)
    surf_line = svg.paths.wave(0, shore, width, amplitude=SWELL, wavelength=width / 3)
    beach = svg.path(surf_line.d).line_to(width, sand).line_to(0, sand).close().as_role("sand")
    wet = (beach - beach.clone().translate(0, 3.5)).as_role("wet")
    surf = svg.path(surf_line.d).as_role("surf")
    surf.path_effect.roughen(2.5, 0.5, seed=3)
    return svg.Group(sky, *halos, sun, sea, foam, *shimmer, beach, wet, surf)
