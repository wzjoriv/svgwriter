"""# Project: an animated title

You will build: the opening title of a video channel: a planet that draws itself, a moon in orbit, a title
that types itself out and a little star that wobbles, saved as an animated SVG and a GIF.

Run it from this folder with ``python animated_title.py``, or open ``animated_title.ipynb``; the SVG plays in
the notebook.

Skills from this module: ready-made animations (lesson 1), per-frame animations (lesson 2) and scenes that move
from Python frame by frame (lesson 3).
"""

import math

import svgwriter as svg

# %% [markdown]
# The colours and the size of the title card.

# %%
WIDTH, HEIGHT = 400, 225
SPACE, PLANET, MOON, TEXT = "#0b1026", "#7c3aed", "#fde68a", "#f8fafc"
FONT = "Arial, Helvetica, sans-serif"

# %% [markdown]
# A per-frame animation of our own: `orbit` moves a shape round a centre, a full turn every `period` seconds.

# %%
@svg.registry.animation(per_frame=True)
def orbit(element: svg.Element, seconds: float, *, center: tuple[float, float] = (0, 0), radius: float = 50,
          period: float = 3.0) -> None:
    """Circle round *center* at *radius*, one turn per *period*."""
    angle = 2 * math.pi * seconds / period
    element.matrix = element.home.matrix
    element.translate(center[0] + radius * math.cos(angle), center[1] + radius * math.sin(angle) * 0.4)


# %% [markdown]
# The scene builds everything once. The planet's ring draws itself, the title types out, the star wobbles
# with the built-in `wiggle` and the moon follows our `orbit` round the planet's centre. The title starts 20
# units right of the ring, and the subtitle sits under it.

# %%
class Title(svg.Scene):
    width, height, fps, duration = WIDTH, HEIGHT, 12, 3.0

    def build(self, doc: svg.Document) -> None:
        doc.rect(0, 0, WIDTH, HEIGHT, fill=SPACE)
        for index in range(30):
            x, y = (index * 137) % WIDTH, (index * 71 + index * index * 7) % HEIGHT
            doc.circle(x, y, 1 + index % 2, fill=TEXT, opacity=0.6)
        planet = doc.circle(100, 112, 42, fill=PLANET)
        ring = doc.ellipse(100, 112, 66, 16, fill="none", stroke=MOON, stroke_width=4)
        ring.animate.draw(1.2)
        moon = doc.circle(0, 0, 9, fill=MOON)
        moon.animate.orbit(center=planet.center, radius=72, period=3.0)
        title = doc.text("Space Notes", font_size=30, font_weight="bold", fill=TEXT, font_family=FONT)
        title.bottom_left = ring.center_right + (20, 0)
        title.animate.typewriter(1.2, begin=0.4)
        subtitle = doc.text("a weekly trip round the sky", font_size=14, fill=MOON, font_family=FONT)
        subtitle.top_left = title.bottom_left + (0, 8)
        subtitle.animate.fade_in(0.6, begin=1.6)
        star = doc.add(svg.paths.star(350, 50, 12, 5, fill=MOON))
        star.animate.wiggle(angle=15, period=0.5)


title = Title()
title.render_png(2.0)

# %% [markdown]
# A still of any moment with `render_png(seconds)`: here the first half second, while the ring is drawing.

# %%
title.render_png(0.5)

# %% [markdown]
# `bake()` turns the Python motion into animation a browser plays on its own.

# %%
baked = title.bake()
baked

# %% [markdown]
# Save an animated SVG and a small GIF. Next: [8.1 Formats](../../08_export_and_interop/01_formats/formats.py) saves
# drawings as PNG, PDF, PowerPoint and more.

# %%
if __name__ == "__main__":
    title.save("04_title.svg")
    title.save("04_title.gif")
