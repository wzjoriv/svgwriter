# Project: a brand kit

You will build: everything a small bakery needs from one hue: a logo, a color palette, a business card and a
web banner on one brand sheet, plus app icons, all controlled by a slider you can explore.

Run it from this folder with ``python brand_kit.py``, or open ``brand_kit.ipynb``.

Skills from the whole course, and from this module: a logo from a theme (lesson 2) and controls you can
explore and sweep (lesson 3). Lesson 1 shows how to turn this into a project folder with ``svgwriter new``.

```python
import svgwriter as svg
```

The brand is one function of a hue: it makes a theme whose primary color comes from OKLCH, so every hue
gives the same lightness and readable ink. A row of tiles for six hues shows it: each tile is the primary
color, with "Aa" in the ink chosen for it and a dot of the accent.

```python
NAME, FONT = "Crumb & Co.", "Georgia, serif"


def brand(hue: float) -> svg.Theme:
    """The brand theme for *hue* (degrees)."""
    primary = svg.Color([0.55, 0.14, hue], space="oklch")
    return svg.themes.get("default").replace(
        name="crumb",
        palette={"primary": primary.hex, "accent": primary.mix("gold", 0.6, space="oklch").hex,
                 "background": primary.tint(0.92).hex, "on_primary": "=readable({palette.primary})"},
        fonts={"family": FONT},
    )


HUES = (20, 40, 90, 150, 220, 300)
preview = svg.Document(len(HUES) * 70 + 10, 100)
tile = None
for hue in HUES:
    palette = brand(hue).palette
    previous, tile = tile, preview.rect(width=60, height=60, rx=12, fill=palette.primary)
    if previous is None:
        tile.place(10, 10, at="top_left")
    else:
        tile.right_of(previous, gap=10)
    preview.text("Aa", font_size=22, font_weight="bold", fill=palette.on_primary, font_family=FONT).center = tile.center
    preview.circle(5, fill=palette.accent).align(tile, "center", to="top_right", offset=(-11, 11))
    preview.text(f"{hue}°", font_size=12, fill="#57534e", font_family=FONT).below(tile, gap=8)
preview
```

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of Project: a brand kit" width="430"></p>

The logo: a round loaf cut with three scores, drawn from the theme like the logo in lesson 2.

```python
def logo(theme: svg.Theme, size: float = 100) -> svg.Document:
    """The logo mark on a rounded tile."""
    palette = theme.palette
    doc = svg.Document(size, size)
    doc.rect(0, 0, size, size, rx=size * 0.24, fill=palette.primary)
    loaf = svg.ellipse(size / 2, size * 0.55, size * 0.32, size * 0.24)
    for index in range(3):
        loaf -= svg.rect(size * (0.32 + index * 0.13), size * 0.38, size * 0.05, size * 0.3, rx=size * 0.02)
    doc += loaf.update(fill=palette.on_primary)
    doc.circle(size * 0.74, size * 0.26, size * 0.07, fill=palette.accent)
    return doc


logo(brand(40))
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 2 of Project: a brand kit" width="100"></p>

The brand sheet: logo, palette swatches, a business card and a web banner, all from `brand(hue)`.
`doc.add(logo(...))` puts a whole logo document on the sheet as a group, so it stays sharp vector art and
lines up by its points like any shape. Every piece hangs off the one before it: the name beside the logo, the
swatches under it, the business card under the swatches and the banner beside the card.
`@svg.widgets.controls` gives the hue a slider for `svg.explore`.

```python
@svg.widgets.controls(hue=svg.widgets.Slider(0, 360, step=1, format="{:.0f}°"))
def sheet(hue: float = 40) -> svg.Document:
    """The whole brand kit for one hue."""
    theme = brand(hue)
    palette = theme.palette
    doc = svg.Document(560, 300, theme=theme)
    page = doc.rect(width=560, height=300, fill=palette.background)
    mark = doc.add(logo(theme))
    mark.top_left = page.top_left + (20, 20)
    name = doc.text(NAME, font_size=32, font_weight="bold", fill=palette.primary, font_family=FONT)
    name.bottom_left = mark.center_right + (20, 0)
    motto = doc.text("bread, every morning", font_size=15, font_style="italic", fill=palette.muted, font_family=FONT)
    motto.below(name, gap=10, align="left")
    spot = mark.bottom_left + (0, 20)
    for color in (palette.primary, palette.accent, palette.primary.shade(0.4), palette.primary.tint(0.6)):
        swatch = doc.rect(width=30, height=30, rx=6, fill=color)
        swatch.top_left = spot
        spot = swatch.top_right + (6, 0)
    card = doc.rect(width=170, height=94, rx=8, fill="white", stroke=palette.primary.tint(0.6))
    card.top_left = mark.bottom_left + (0, 70)
    person = doc.text("Ada Baker", font_size=15, font_weight="bold", fill=palette.primary, font_family=FONT)
    person.top_left = card.top_left + (16, 26)
    doc.text("head baker", font_size=11, fill=palette.muted, font_family=FONT).top_left = person.bottom_left + (0, 6)
    doc.add(logo(theme, 40)).top_right = card.top_right + (-12, 12)
    banner = doc.rect(width=330, height=144, rx=12, fill=palette.primary)
    banner.bottom_left = card.bottom_right + (20, 0)
    button = doc.rect(width=120, height=26, rx=13, fill=palette.accent)
    button.bottom_left = banner.bottom_left + (22, -14)
    doc.text("Order now", font_size=13, fill=palette.accent.readable(), font_family=FONT).center = button.center
    where = doc.text("Saturday market, stall 12", font_size=14, fill=palette.on_primary, font_family=FONT)
    where.bottom_left = button.top_left - (0, 12)
    offer = doc.text("Fresh sourdough", font_size=28, font_weight="bold", fill=palette.on_primary, font_family=FONT)
    offer.bottom_left = where.top_left - (0, 8)
    return doc


sheet()
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 3 of Project: a brand kit" width="480"></p>

Explore other hues with the slider (`pip install "pysvgwriter[widget]"`), or try one directly.

```python
view = svg.explore(sheet)
view.update(hue=150)
sheet(hue=150)
```

```text
Controls for hue; they appear while the notebook runs.
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 4 of Project: a brand kit" width="480"></p>

Save the sheet, an animation that sweeps through the hues, and the app icons of the logo.
This is the last lesson of the course: the [demos](https://github.com/wzjoriv/svgwriter/tree/main/demos) show
whole projects to explore next.

```python
if __name__ == "__main__":
    sheet().save("03_brand_sheet.svg")
    svg.sweep(sheet, hue=(0, 360), duration=4, fps=8).save("03_brand_hues.svg")
    mark = logo(brand(40))
    for size in (32, 180, 512):
        mark.save(f"03_icon-{size}.png", pixels=size)
    mark.save("03_favicon.ico", sizes=(16, 32, 48))
```
