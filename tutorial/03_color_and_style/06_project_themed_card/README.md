# Project: a themed card

You will build: a recipe card drawn once with roles and theme colors, then shown in the default theme, its dark
side and a tomato theme of your own, side by side.

Run it from this folder with ``python themed_card.py``, or open ``themed_card.ipynb``.

Skills from this module: gradients (lesson 1), color steps and readable ink (lesson 2), roles and built-in
themes (lesson 3) and a theme of your own (lesson 4).

```python
import svgwriter as svg
```

The card asks the theme for its colors instead of naming them. Shapes that only need a look take a role;
the header gradient is made from the palette's `primary` color, so it changes with the theme too, and a
`ClipPath` rounds its top corners to match the card. Everything after the title is placed from what it sits
by: the subtitle under the title, the first step's box 30 units under the header and each next box 12 units
under the one before, each step's number bubble just inside its box, the step's name beside the bubble and
the detail under the name.

```python
WIDTH, HEIGHT = 260, 320
STEPS = [("Chop", "2 tomatoes, 1 onion"), ("Fry", "5 minutes in olive oil"), ("Simmer", "20 minutes, then salt")]


def recipe(theme: svg.Theme | str = "default") -> svg.Document:
    """A recipe card colored only by *theme*."""
    doc = svg.Document(WIDTH, HEIGHT, theme=theme)
    palette = doc.theme.palette
    doc.rect(0, 0, WIDTH, HEIGHT, rx=18).as_role("background")
    header = svg.LinearGradient.vertical(palette.primary, palette.primary.shade(0.35))
    corners = doc.define(svg.ClipPath(svg.rect(0, 0, WIDTH, HEIGHT, rx=18)))
    band = doc.rect(0, 0, WIDTH, 110, fill=header, clip_path=corners)
    name = doc.text("Tomato soup", x=20, y=60, font_size=26, font_weight="bold", fill=palette.on_primary,
                    font_family=doc.theme.fonts.family)
    doc.text("Serves 4  ·  30 min", font_size=13, fill=palette.on_primary,
             font_family=doc.theme.fonts.family).below(name, gap=10, align="left")
    box = None
    for index, (title, detail) in enumerate(STEPS):
        previous, box = box, doc.rect(width=WIDTH - 40, height=44, rx=10).as_role("box")
        if previous is None:
            box.below(band, gap=30)
        else:
            box.below(previous, gap=12)
        bubble = doc.circle(13, fill=palette.primary.tint(0.6)).align(box, "center_left", offset=(9, 0))
        doc.text(str(index + 1), font_size=13, font_weight="bold", fill=palette.primary.tint(0.6).readable(),
                 font_family=doc.theme.fonts.family).center = bubble.center
        heading = doc.text(title, font_weight="bold").as_role("text")
        heading.bottom_left = bubble.center_right + (11, 0)
        doc.text(detail).as_role("caption").below(heading, gap=3, align="left")
    return doc


recipe()
```

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of Project: a themed card" width="260"></p>

The same card in the dark side of `default`: `theme.dark` is that side as a theme of its own, so the colors
`recipe` reads from `doc.theme.palette` are the dark ones. Nothing in `recipe` changed.

```python
recipe(svg.themes.get("default").dark)
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 2 of Project: a themed card" width="260"></p>

A theme of your own: `default` with a deep tomato red (dark enough for white ink), an accent mixed in
OKLCH and a serif font.

```python
tomato = svg.themes.get("default").replace(
    name="tomato",
    palette={
        "primary": svg.colors.tomato.shade(0.25).hex,
        "on_primary": "=readable({palette.primary})",
        "background": "#f5f5f4",
        "accent": "=mix({palette.primary}, gold, 0.5, 'oklch')",
    },
    fonts={"family": "Georgia, serif"},
    roles={"box": {"fill": "white", "stroke": "{palette.accent}"}},
)
recipe(tomato)
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 3 of Project: a themed card" width="260"></p>

All three side by side on a gray sheet, in an `HStack` (module 6) with 16 units between them. Each card is a
whole document and keeps its own theme on the sheet.

```python
GAP = 16
sheet = svg.Document()
THEMES = [svg.themes.get("default"), svg.themes.get("default").dark, tomato]
sheet += svg.HStack(*(recipe(theme) for theme in THEMES), gap=GAP, padding=GAP, fill="#e2e8f0")
sheet
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 4 of Project: a themed card" width="480"></p>

Save the sheet, each card and your theme as TOML for later.
Next: [4.1 Pixels](../../04_images_and_effects/01_pixels/) mixes pictures made of pixels with shapes.

```python
sheet.save("06_themed_cards.svg")
for theme in THEMES:
    card = recipe(theme)
    card.save(f"06_card_{card.theme.label.lower().replace(' ', '-')}.svg")
tomato.save("06_tomato.toml")
```
