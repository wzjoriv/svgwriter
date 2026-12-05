"""# Colours

You will build: a palette card with named colours, lighter and darker steps, smooth blends mixed in OKLCH and
labels that pick readable ink on their own.

Run it from this folder with ``python colours.py``, or open ``colours.ipynb``.
"""

import svgwriter as svg

# %% [markdown]
# `svg.colors` holds every CSS colour name, so your editor can complete them: `svg.colors.tomato`,
# `svg.colors.teal`. Each is a `Color` you can print, compare and change.

# %%
FONT = "Arial, Helvetica, sans-serif"
NAMES = ["tomato", "gold", "seagreen", "royalblue", "orchid"]
row = svg.Document(5 * 64, 64)
for index, name in enumerate(NAMES):
    color = svg.colors.get(name)
    row.rect(index * 64, 0, 64, 64, fill=color)
print(svg.colors.tomato.hex, svg.colors.tomato.rgba)
row

# %% [markdown]
# `svg.Color.parse` reads any colour text: hex, `rgb(...)`, `hsl(...)` or `oklch(...)`. OKLCH is lightness,
# chroma (how colourful) and hue (the angle round the colour wheel), so it is easy to reason about.

# %%
teal = svg.Color.parse("#0f766e")
sky = svg.Color.parse("oklch(75% 0.12 230)")
print(teal.to_css("oklch", precision=3), sky.hex)

# %% [markdown]
# Make lighter and darker steps of one colour. `tint` mixes in white and `shade` mixes in black, keeping the
# same hue, so the steps look like one family.

# %%
steps = svg.Document(7 * 48, 48)
for index, amount in enumerate((0.75, 0.5, 0.25, 0, 0.25, 0.5, 0.75)):
    step = teal.tint(amount) if index < 3 else teal.shade(amount)
    steps.rect(index * 48, 0, 48, 48, fill=step)
steps

# %% [markdown]
# `mix` blends two colours. In the default `srgb` space the middle of tomato and royal blue turns a dull
# purple; mixing in `oklch` keeps the colours bright all the way.

# %%
blend = svg.Document(11 * 30, 70)
for column in range(11):
    t = column / 10
    blend.rect(column * 30, 0, 30, 34, fill=svg.colors.tomato.mix(svg.colors.royalblue, t))
    blend.rect(column * 30, 36, 30, 34, fill=svg.colors.tomato.mix(svg.colors.royalblue, t, space="oklch"))
blend

# %% [markdown]
# Text needs ink that reads on its background. `readable()` gives black or white, whichever contrasts more,
# and `contrast` gives the ratio (4.5 or more is good for small text).

# %%
chips = svg.Document(5 * 64, 40)
for index, name in enumerate(NAMES):
    color = svg.colors.get(name)
    chips.rect(index * 64, 0, 64, 40, fill=color)
    chips.text(name, x=index * 64 + 32, y=25, font_size=11, text_anchor="middle", font_family=FONT,
               fill=color.readable())
print({name: round(svg.colors.get(name).contrast("white"), 1) for name in NAMES})
chips

# %% [markdown]
# A theme has a palette too. `doc.theme.palette` names the colours by job (`primary`, `background`,
# `on_primary` for ink on the primary colour), so drawings can use the theme's colours by role.

# %%
palette = svg.themes.get("light").palette
print(palette.primary, palette.on_primary, palette.background)

# %% [markdown]
# Everything together on one card: the theme's primary colour, its tints, an OKLCH blend and readable labels.

# %%
card = svg.Document(360, 200)
card.rect(0, 0, 360, 200, rx=16, fill=palette.background, stroke=palette.primary.tint(0.6))
card.rect(16, 16, 328, 56, rx=10, fill=palette.primary)
card.text("Palette", x=32, y=52, font_size=22, font_weight="bold", fill=palette.on_primary, font_family=FONT)
for index in range(6):
    tone = palette.primary.tint(0.15 * index)
    card.rect(16 + index * 56, 84, 48, 40, rx=8, fill=tone)
    card.text(tone.hex, x=40 + index * 56, y=108, font_size=9, text_anchor="middle", fill=tone.readable(),
              font_family=FONT)
for column in range(41):
    card.rect(16 + column * 8, 140, 8, 40, fill=palette.primary.mix(svg.colors.gold, column / 40, space="oklch"))
card

# %% [markdown]
# Save the card. Next: [3.3 Themes](../03_themes/themes.py) restyles a whole drawing at once.

# %%
card.save("02_colours.svg")
