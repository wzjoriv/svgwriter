"""# Paint

You will build: a sunset seen through an oval window, painted with gradients, a wave pattern, a fading mask
and a clip.

Run it from this folder with ``python paint.py``, or open ``paint.ipynb``.
"""

import vecscript as vs

# %% [markdown]
# A gradient is a fill that blends colors. `LinearGradient.vertical` runs top to bottom: the sky goes from
# purple through pink to yellow at the horizon. The `view` group will hold the whole scene.

# %%
WIDTH, HEIGHT = 480, 300
MIDDLE = WIDTH / 2
doc = vs.Document(WIDTH, HEIGHT)
view = doc.group()
sky = vs.LinearGradient.vertical("#7c3aed", "#fb7185", "#fde047")
view.add(vs.rect(0, 0, WIDTH, 200, fill=sky))
doc

# %% [markdown]
# A radial gradient spreads out in rings from a center. Each `Stop` sets a color at a distance from 0 (the
# center) to 1 (the edge): a sun glowing white in the middle.

# %%
sun = vs.RadialGradient(vs.Stop(0, "white"), vs.Stop(0.4, "#fef08a"), vs.Stop(1, "#f97316"))
view.add(vs.circle(MIDDLE, 190, 50, fill=sun))
doc

# %% [markdown]
# A `Pattern` repeats a small tile, here 20 by 12 units with one wave line in it. `doc.define` stores it in the
# document so a fill can use it. The sea is a blue rectangle with the waves laid over it.

# %%
wave = vs.path("M0 6 Q5 0 10 6 T20 6", fill="none", stroke="#bae6fd", stroke_width=1.5)
waves = doc.define(vs.Pattern(wave, width=20, height=12, pattern_units="userSpaceOnUse"))
view.add(vs.rect(0, 200, WIDTH, 100, fill="#0369a1"))
view.add(vs.rect(0, 200, WIDTH, 100, fill=waves, opacity=0.6))
doc

# %% [markdown]
# A `Mask` fades a shape: where the mask is white the shape shows, where it is black the shape is hidden. A
# tall yellow oval on the horizon, masked by a white-to-black box below the horizon, becomes the sun's
# reflection fading into the sea.

# %%
fade = vs.LinearGradient.vertical("white", "black")
veil = doc.define(vs.Mask(vs.rect(MIDDLE - 50, 200, 100, 80, fill=fade)))
view.add(vs.ellipse(MIDDLE, 200, 40, 80, fill="#fde68a", mask=veil))
doc

# %% [markdown]
# A `ClipPath` keeps only what lies inside its shape. Clipping the `view` group to an oval turns the whole scene
# into a view through an oval window, and a thick dark ring makes the frame.

# %%
window = doc.define(vs.ClipPath(vs.ellipse(MIDDLE, HEIGHT / 2, 230, 140)))
view.clip_path = window
doc.ellipse(MIDDLE, HEIGHT / 2, 230, 140, fill="none", stroke="#1e293b", stroke_width=10)
doc

# %% [markdown]
# Save it. Next: [3.2 Colors](../02_colors/colors.py) names, mixes and checks colors.

# %%
doc.save("01_paint.svg")
