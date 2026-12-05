"""# Filters

You will build: a "Play" button with a soft shadow and a neon glow on a paper-textured background.

Run it from this folder with ``python filters.py``, or open ``filters.ipynb``.
"""

import svgwriter as svg

# %% [markdown]
# A plain button to start with.

# %%
WIDTH, HEIGHT = 360, 220
FONT = "Arial, Helvetica, sans-serif"
doc = svg.Document(WIDTH, HEIGHT)
background = doc.rect(0, 0, WIDTH, HEIGHT, fill="#f1f5f9")
button = doc.rect(90, 70, 180, 64, rx=32, fill="#4f46e5")
label = doc.text("Play", x=WIDTH / 2, y=111, font_size=26, font_weight="bold", font_family=FONT,
                 text_anchor="middle", fill="white")
doc

# %% [markdown]
# Ready-made filters live in `svg.filters`. A drop shadow lifts the button off the page.

# %%
button.filter = svg.filters.drop_shadow(0, 6, blur=6, color="#1e1b4b", opacity=0.4)
doc

# %% [markdown]
# A glow makes the label shine.

# %%
label.filter = svg.filters.glow(3, color="#a5b4fc")
doc

# %% [markdown]
# Other ready-made filters work the same way: here `long_shadow` on a badge.

# %%
badge = doc.circle(300, 60, 22, fill="#f59e0b")
badge.filter = svg.filters.long_shadow()
doc.text("NEW", x=300, y=64, font_size=11, font_weight="bold", font_family=FONT, text_anchor="middle")
doc

# %% [markdown]
# ## Building your own
#
# A `Filter` chains small steps. Noise (`FeTurbulence`) turned grey (`FeColorMatrix`) makes a paper texture
# for the background.

# %%
noise = svg.FeTurbulence(0.04, 4, seed=7, type=svg.TurbulenceType.FRACTAL_NOISE)
paper = svg.Filter(noise, svg.FeColorMatrix.saturate(0), x=0, y=0, width="100%", height="100%")
background.update(filter=paper, opacity=0.3)
doc

# %% [markdown]
# Each step can take an earlier step as its input (`in_`). Here the shape's blurred outline is lit like a bump
# (`FeSpecularLighting`), the light is kept inside the shape and added to its colour: a shiny ball.

# %%
bump = svg.FeGaussianBlur(4, in_=svg.StandardInput.SOURCE_ALPHA)
light = svg.FeSpecularLighting(svg.FePointLight(-50, -100, 200), in_=bump, surface_scale=5,
                               specular_constant=0.8, specular_exponent=20, lighting_color="white")
shine = svg.FeComposite(svg.CompositeOperator.IN, in_=light, in2=svg.StandardInput.SOURCE_ALPHA)
lit = svg.FeComposite(svg.CompositeOperator.ARITHMETIC, in_=svg.StandardInput.SOURCE_GRAPHIC, in2=shine,
                      k1=0, k2=1, k3=1, k4=0)
doc.circle(50, 170, 30, fill="darkorange", filter=svg.Filter(bump, light, shine, lit))
doc

# %% [markdown]
# Save it. Next: [4.5 Presets](../05_presets/presets.py) shows every ready-made pattern, gradient, filter and marker.

# %%
doc.save("04_filters.svg")
