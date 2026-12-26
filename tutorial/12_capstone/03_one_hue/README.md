# A brand from one hue

You will build: everything a small bakery needs from one hue: a theme whose colors are worked out from it, a
logo, and a brand sheet with palette swatches, a business card and a web banner, plus app icons, with a slider
that tries other hues.

Run it from this folder with ``python one_hue.py``, or open ``one_hue.ipynb``.

```python
import vecscript as vs
```

A theme can carry tables of its own (lesson 3.5), and its palette can be worked out from them. Here the
`[brand]` table holds the bakery's name and one hue, and every color is an expression of that hue: the
primary color in OKLCH, so every hue gets the same lightness, an accent blended toward gold, a pale
background and the ink that reads best on the primary.

`brand(hue)` is the same theme with another hue: `replace(data=...)` changes the table, and every color
worked out from it follows. A row of tiles for six hues shows it: each tile is the primary color, with
"Aa" in the ink chosen for it and a dot of the accent.

```python
BRAND = vs.Theme.from_toml("""
name = "crumb"

[brand]
name = "Crumb & Co."
motto = "bread, every morning"
hue = 40

[palette]
primary = "=oklch(0.55, 0.14, {brand.hue})"
accent = "=mix({palette.primary}, gold, 0.6, 'oklch')"
background = "=tint({palette.primary}, 0.92)"
on_primary = "=readable({palette.primary})"
""")
FONT = "Georgia, serif"


def brand(hue: float) -> vs.Theme:
    """The brand theme with its colors worked out from *hue* (degrees)."""
    return BRAND.replace(data={"brand": {"hue": hue}})


HUES = (20, 40, 90, 150, 220, 300)
preview = vs.Document(len(HUES) * 70 + 10, 100)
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

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of A brand from one hue" width="430"></p>

The logo: a round loaf cut with three scores, drawn from the theme like the logo in lesson 12.2.

```python
def logo(theme: vs.Theme, size: float = 100) -> vs.Document:
    """The logo mark on a rounded tile."""
    palette = theme.palette
    doc = vs.Document(size, size)
    doc.rect(0, 0, size, size, rx=size * 0.24, fill=palette.primary)
    loaf = vs.ellipse(size / 2, size * 0.55, size * 0.32, size * 0.24)
    for index in range(3):
        loaf -= vs.rect(size * (0.32 + index * 0.13), size * 0.38, size * 0.05, size * 0.3, rx=size * 0.02)
    doc += loaf.update(fill=palette.on_primary)
    doc.circle(size * 0.74, size * 0.26, size * 0.07, fill=palette.accent)
    return doc


logo(brand(40))
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 2 of A brand from one hue" width="100"></p>

The brand sheet: logo, palette swatches, a business card and a web banner, all from `brand(hue)`.
`doc.add(logo(...))` puts a whole logo document on the sheet as a group, so it stays sharp vector art and
lines up by its points like any shape. Every piece hangs off the one before it: the name beside the logo, the
swatches under it, the business card under the swatches and the banner beside the card.
`@vs.widgets.controls` gives the hue a slider for `vs.explore`.

```python
@vs.widgets.controls(hue=vs.widgets.Slider(0, 360, step=1, format="{:.0f}°"))
def sheet(hue: float = BRAND.data.brand.hue) -> vs.Document:
    """The whole brand kit for one hue."""
    theme = brand(hue)
    palette = theme.palette
    doc = vs.Document(560, 300, theme=theme)
    page = doc.rect(width=560, height=300, fill=palette.background)
    mark = doc.add(logo(theme))
    mark.top_left = page.top_left + (20, 20)
    name = doc.text(theme.data.brand.name, font_size=32, font_weight="bold", fill=palette.primary, font_family=FONT)
    name.bottom_left = mark.center_right + (20, 0)
    motto = doc.text(theme.data.brand.motto, font_size=15, font_style="italic", fill=palette.muted, font_family=FONT)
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

<p align="center"><img src="outputs/07-1.svg" alt="Figure 3 of A brand from one hue" width="480"></p>

Explore other hues with the slider (`pip install "vecscript[widget]"`), or try one directly.

```python
view = vs.explore(sheet)
view.update(hue=150)
sheet(hue=150)
```

```text
Controls for hue; they appear while the notebook runs.
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 4 of A brand from one hue" width="480"></p>

Save the sheet, an animation that sweeps through the hues, and the app icons of the logo.
Next: [12.4 Project: launch kit](../04_project_launch_kit/) keeps a theme like this one in a
project's `theme.toml` and builds a whole app launch from it.

```python
if __name__ == "__main__":
    sheet().save("03_brand_sheet.svg")
    vs.sweep(sheet, hue=(0, 360), duration=4, fps=8).save("03_brand_hues.svg")
    mark = logo(brand(40))
    for size in (32, 180, 512):
        mark.save(f"03_icon-{size}.png", pixels=size)
    mark.save("03_favicon.ico", sizes=(16, 32, 48))
```
