# Colors

You will build: a palette card with named colors, lighter and darker steps, smooth blends mixed in OKLCH and
labels that pick readable ink on their own.

Run it from this folder with ``python colors.py``, or open ``colors.ipynb``.

```python
import svgwriter as svg
```

`svg.colors` holds every CSS color name, so your editor can complete them: `svg.colors.tomato`,
`svg.colors.teal`. Each is a `Color` you can print, compare and change.

```python
FONT = "Arial, Helvetica, sans-serif"
NAMES = ["tomato", "gold", "seagreen", "royalblue", "orchid"]
row = svg.Document(5 * 64, 64)
for index, name in enumerate(NAMES):
    color = svg.colors.get(name)
    row.rect(index * 64, 0, 64, 64, fill=color)
print(svg.colors.tomato.hex, svg.colors.tomato.rgba)
row
```

```text
#ff6347 (1.0, 0.38823529411764707, 0.2784313725490196, 1.0)
```

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of Colors" width="320"></p>

`svg.Color.from_string` reads any color text: hex, `rgb(...)`, `hsl(...)` or `oklch(...)`. OKLCH is lightness,
chroma (how colorful) and hue (the angle round the color wheel), so it is easy to reason about.

```python
teal = svg.Color.from_string("#0f766e")
sky = svg.Color.from_string("oklch(75% 0.12 230)")
print(teal.to_css("oklch", precision=3), sky.hex)
```

```text
oklch(0.511 0.086 186.391) #4ebceb
```

Make lighter and darker steps of one color. `tint` mixes in white and `shade` mixes in black, keeping the
same hue, so the steps look like one family.

```python
steps = svg.Document(7 * 48, 48)
for index, amount in enumerate((0.75, 0.5, 0.25, 0, 0.25, 0.5, 0.75)):
    step = teal.tint(amount) if index < 3 else teal.shade(amount)
    steps.rect(index * 48, 0, 48, 48, fill=step)
steps
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 2 of Colors" width="336"></p>

`mix` blends two colors. In the default `srgb` space the middle of tomato and royal blue turns a dull
purple; mixing in `oklch` keeps the colors bright all the way.

```python
blend = svg.Document(11 * 30, 70)
for column in range(11):
    t = column / 10
    blend.rect(column * 30, 0, 30, 34, fill=svg.colors.tomato.mix(svg.colors.royalblue, t))
    blend.rect(column * 30, 36, 30, 34, fill=svg.colors.tomato.mix(svg.colors.royalblue, t, space="oklch"))
blend
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 3 of Colors" width="330"></p>

Text needs ink that reads on its background. `readable()` gives black or white, whichever contrasts more,
and `contrast` gives the ratio (4.5 or more is good for small text).

```python
chips = svg.Document(5 * 64, 40)
for index, name in enumerate(NAMES):
    color = svg.colors.get(name)
    chip = chips.rect(index * 64, 0, 64, 40, fill=color)
    chips.text(name, font_size=11, font_family=FONT, fill=color.readable()).center = chip.center
print({name: round(svg.colors.get(name).contrast("white"), 1) for name in NAMES})
chips
```

```text
{'tomato': 2.9, 'gold': 1.4, 'seagreen': 4.2, 'royalblue': 4.8, 'orchid': 2.9}
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 4 of Colors" width="320"></p>

A theme has a palette too. `doc.theme.palette` names the colors by job (`primary`, `background`,
`on_primary` for ink on the primary color), so drawings can use the theme's colors by role.

```python
palette = svg.themes.get("default").palette
print(palette.primary, palette.on_primary, palette.background)
```

```text
#0f766e
```

```text
 #ffffff #ffffff
```

Everything together on one card: the theme's primary color, its tints, an OKLCH blend and readable labels.
Each piece is placed by what it sits next to: the header 16 units inside the card, its title 16 units in
from the header's left, a row of chips 12 units under the header with 8 units between them, and the blend
16 units under the chips.

```python
card = svg.Document(360, 200)
frame = card.rect(0, 0, 360, 200, rx=16, fill=palette.background, stroke=palette.primary.tint(0.6))
header = card.rect(width=328, height=56, rx=10, fill=palette.primary).align(frame, "top_left", offset=(16, 16))
title = card.text("Palette", font_size=22, font_weight="bold", fill=palette.on_primary, font_family=FONT)
title.align(header, "center_left", offset=(16, 0))
tones = []
for index in range(6):
    tone = palette.primary.tint(0.15 * index)
    chip = card.rect(width=48, height=40, rx=8, fill=tone)
    if tones:
        chip.right_of(tones[-1], gap=8)
    else:
        chip.below(header, gap=12, align="left")
    tones.append(chip)
    card.text(tone.hex, font_size=9, fill=tone.readable(), font_family=FONT).center = chip.center
blend = card.group()
for column in range(41):
    blend.rect(column * 8, 0, 8, 40, fill=palette.primary.mix(svg.colors.gold, column / 40, space="oklch"))
blend.below(tones[0], gap=16, align="left")
card
```

<p align="center"><img src="outputs/15-1.svg" alt="Figure 5 of Colors" width="360"></p>

Save the card. Next: [3.3 Color spaces and profiles](../03_color_spaces/) converts colors
between spaces and checks what a printer can reach.

```python
card.save("02_colors.svg")
```
