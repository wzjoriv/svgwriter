"""# Paint

You will build: a sunset seen through an oval window, painted with gradients, a wave pattern, a fading mask
and a clip.

Run it from this folder with ``python paint.py``, or open ``paint.ipynb``.
"""

import svgwriter as svg

# %% [markdown]
# A gradient is a fill: the sky blends from yellow through pink to purple.

# %%
WIDTH, HEIGHT = 480, 300
MIDDLE = WIDTH / 2
doc = svg.Document(WIDTH, HEIGHT)
view = doc.group()
sky = svg.LinearGradient(svg.Stop(0, "#7c3aed"), svg.Stop(0.6, "#fb7185"), svg.Stop(1, "#fde047"),
                         x1=0, y1=0, x2=0, y2=1)
view.add(svg.rect(0, 0, WIDTH, 200, fill=sky))
doc

# %% [markdown]
# A radial gradient spreads out from a centre: a glowing sun.

# %%
sun = svg.RadialGradient(svg.Stop(0, "white"), svg.Stop(0.4, "#fef08a"), svg.Stop(1, "#f97316"))
view.add(svg.circle(MIDDLE, 190, 50, fill=sun))
doc

# %% [markdown]
# A `Pattern` repeats a small tile: little wave lines fill the sea.

# %%
wave = svg.path("M0 6 Q5 0 10 6 T20 6", fill="none", stroke="#bae6fd", stroke_width=1.5)
waves = doc.define(svg.Pattern(wave, width=20, height=12, pattern_units="userSpaceOnUse"))
view.add(svg.rect(0, 200, WIDTH, 100, fill="#0369a1"))
view.add(svg.rect(0, 200, WIDTH, 100, fill=waves, opacity=0.6))
doc

# %% [markdown]
# A `Mask` fades a shape: white keeps it, black hides it. The sun's reflection fades out toward the bottom.

# %%
fade = svg.LinearGradient.vertical("white", "black")
veil = doc.define(svg.Mask(svg.rect(MIDDLE - 50, 200, 100, 60, fill=fade)))
view.add(svg.ellipse(MIDDLE, 230, 45, 28, fill="#fde047", opacity=0.7, mask=veil))
doc

# %% [markdown]
# A `ClipPath` keeps only what lies inside it: the whole view becomes a wide oval window.

# %%
window = doc.define(svg.ClipPath(svg.ellipse(MIDDLE, HEIGHT / 2, 230, 140)))
view.clip_path = window
doc.ellipse(MIDDLE, HEIGHT / 2, 230, 140, fill="none", stroke="#1e293b", stroke_width=10)
doc

# %% [markdown]
# Save it. Next: [3.2 Colours](../02_colours/colours.py) names, mixes and checks colours.

# %%
doc.save("01_paint.svg")
