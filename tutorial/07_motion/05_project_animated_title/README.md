# Project: an animated title

You will build: the opening title of a video channel: a planet that draws itself, a moon in orbit, a title
that types itself out and a little star that wobbles, saved as an animated SVG and a GIF.

Run it from this folder with ``python animated_title.py``, or open ``animated_title.ipynb``; the SVG plays in
the notebook.

Skills from this module: ready-made animations (lesson 1), per-frame animations (lesson 2) and scenes that move
from Python frame by frame (lesson 3).

```python
import math

import svgwriter as svg
```

The colors and the size of the title card. The ring is tipped by `TILT` degrees and is `SQUASH` times as
tall as it is wide, as if we saw it from just above.

```python
WIDTH, HEIGHT = 400, 225
SPACE, TEXT, GOLD, MOON = "#0b1026", "#f8fafc", "#fde68a", "#e2e8f0"
FONT = "Arial, Helvetica, sans-serif"
CENTER, PLANET_R, RING_R, MOON_R = (102, 114), 40, 70, 82
TILT, SQUASH = -14, 0.26


def tilted(angle: float, radius: float) -> tuple[float, float]:
    """The point at *angle* (radians) on a tilted, squashed orbit of *radius* round the planet."""
    x, y = radius * math.cos(angle), radius * math.sin(angle) * SQUASH
    turn = math.radians(TILT)
    return (CENTER[0] + x * math.cos(turn) - y * math.sin(turn),
            CENTER[1] + x * math.sin(turn) + y * math.cos(turn))


def half_ring(front: bool) -> str:
    """Path data for one half of the ring: the back half over the top, the front half under the bottom."""
    (x0, y0), (x1, y1) = (tilted(0, RING_R), tilted(math.pi, RING_R)) if front else \
        (tilted(math.pi, RING_R), tilted(0, RING_R))
    return f"M{x0:.2f} {y0:.2f} A{RING_R} {RING_R * SQUASH:.2f} {TILT} 0 1 {x1:.2f} {y1:.2f}"
```

A per-frame animation of our own: `orbit` moves a shape round the planet, a full turn every `period` seconds.
A moon has to pass *behind* the planet and then in front of it, but a shape has one place in the drawing
order. So the scene draws two moons, one under the planet and one over it, and `orbit` shows each only on
its own half: `front=True` while the moon is nearer us (the lower half), `front=False` on the far half.

```python
@svg.registry.animation(per_frame=True)
def orbit(element: svg.types.Drawable, seconds: float, *, front: bool = True, period: float = 4.0) -> None:
    """Circle round the planet, one turn per *period*, shown only on the near or the far half."""
    angle = 2 * math.pi * seconds / period
    element.matrix = element.home.matrix
    element.translate(*tilted(angle, MOON_R))
    element.opacity = 1 if (math.sin(angle) >= 0) == front else 0
```

The scene builds everything once, back to front: the sky and a soft glow, the far half of the ring and the
far moon, the planet, then the near half of the ring and the near moon. Each half is a wide faint band under
a thin bright line, and the far half is a darker gold, as if in the planet's shadow. Both halves draw
themselves, one after the other, so the ring closes round the planet. The title types out, the subtitle fades in under it and the
star wobbles with the built-in `wiggle`.

```python
class Title(svg.video.Scene):
    width, height, fps, duration = WIDTH, HEIGHT, 12, 4.0

    def build(self, doc: svg.Document) -> None:
        doc.rect(0, 0, WIDTH, HEIGHT, fill=SPACE)
        for index in range(40):
            x, y = (index * 137) % WIDTH, (index * 71 + index * index * 7) % HEIGHT
            if 196 < x < 392 and 70 < y < 150:  # keep the sky behind the words clear
                continue
            doc.circle(x, y, 0.6 + index % 3 * 0.4, fill=TEXT, opacity=0.35 + index % 3 * 0.2)
        halo = svg.RadialGradient(svg.Stop(0.55, "#7c3aed", stop_opacity=0.35), svg.Stop(1, "#7c3aed", stop_opacity=0))
        doc.circle(*CENTER, PLANET_R * 1.6, fill=halo)
        moon = svg.RadialGradient(svg.Stop(0, "white"), svg.Stop(1, "#94a3b8"), cx=0.35, cy=0.3)
        bands = []
        for front in (False, True):
            if front:
                glow = svg.RadialGradient(svg.Stop(0, "#c4b5fd"), svg.Stop(0.55, "#7c3aed"),
                                          svg.Stop(1, "#3b0764"), cx=0.35, cy=0.3, r=0.85)
                doc.circle(*CENTER, PLANET_R, fill=glow)
            color = GOLD if front else "#b7954a"
            for width, opacity in ((10, 0.25), (3, 1)):
                bands.append((front, doc.path(half_ring(front), fill="none", stroke=color,
                                              stroke_width=width, opacity=opacity)))
            doc.circle(0, 0, 7, fill=moon).animate.orbit(front=front)
        for front, band in bands:
            band.animate.draw(0.7, begin=0.7 if front else 0)
        title = doc.text("Space Notes", font_size=30, font_weight="bold", fill=TEXT, font_family=FONT)
        title.bottom_left = (204, 110)
        title.animate.typewriter(1.2, begin=0.6)
        subtitle = doc.text("a weekly trip round the sky", font_size=14, fill=GOLD, font_family=FONT,
                            letter_spacing=0.5)
        subtitle.below(title, gap=10, align="left")
        subtitle.animate.fade_in(0.6, begin=1.9)
        star = doc.add(svg.paths.star(364, 42, 10, 4.5, fill=GOLD))
        star.animate.wiggle(angle=15, period=0.5)


title = Title()
title.snapshot(3.0)
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 1 of Project: an animated title" width="400"></p>

A still of any moment with `snapshot(seconds)`: here the first half second, while the ring is drawing.

```python
title.snapshot(0.5)
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 2 of Project: an animated title" width="400"></p>

`bake()` turns the Python motion into animation a browser plays on its own.

```python
baked = title.bake()
baked
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 3 of Project: an animated title" width="400"></p>

Save an animated SVG and a small GIF. Next: [8.1 Live preview](../../08_interactivity/01_live_preview/)
redraws a picture every time you save.

```python
if __name__ == "__main__":
    title.save("05_title.svg")
    title.save("05_title.gif")
```
