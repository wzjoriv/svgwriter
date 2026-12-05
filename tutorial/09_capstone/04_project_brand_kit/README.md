# Project: a brand kit

You will build: everything a small bakery needs from one hue: a logo, a colour palette, a business card and a
web banner on one brand sheet, plus app icons, all controlled by a slider you can explore.

Run it from this folder with ``python brand_kit.py``, or open ``brand_kit.ipynb``.

Skills from the whole course, and from this module: a logo from a theme (lesson 2) and controls you can
explore and sweep (lesson 3). Lesson 1 shows how to turn this into a project folder with ``svgwriter new``.

```python
import svgwriter as svg
```

The brand is one function of a hue: it makes a theme whose primary colour comes from OKLCH, so every hue
gives the same lightness and readable ink.

```python
NAME, FONT = "Crumb & Co.", "Georgia, serif"


def brand(hue: float) -> svg.Theme:
    """The brand theme for *hue* (degrees)."""
    primary = svg.Color.from_space("oklch", (0.55, 0.14, hue))
    return svg.themes.get("light").replace(
        name="crumb",
        palette={"primary": primary.hex, "accent": primary.mix("gold", 0.6, space="oklch").hex,
                 "background": primary.tint(0.92).hex, "on_primary": "=readable({palette.primary})"},
        fonts={"family": FONT},
    )


brand(40).palette.primary
```

<p align="center"><img src="outputs/03-1.svg" alt="Output of cell 3" width="200"></p>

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

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="100"></p>

The brand sheet: logo, palette swatches, a business card and a web banner, all from `brand(hue)`.
A logo goes on the sheet as its own `<svg>`, moved by its `x` and `y`, so it stays sharp vector art.
`@svg.widgets.controls` gives the hue a slider for `svg.explore`.

```python
def place(drawing: svg.Document, x: float, y: float) -> svg.Svg:
    """*drawing* as a nested ``<svg>`` with its top-left corner at (*x*, *y*)."""
    root = drawing.root
    root.x, root.y = x, y
    return root


@svg.widgets.controls(hue=svg.widgets.Slider(0, 360, step=1, format="{:.0f}°"))
def sheet(hue: float = 40) -> svg.Document:
    """The whole brand kit for one hue."""
    theme = brand(hue)
    palette = theme.palette
    doc = svg.Document(560, 300, theme=theme)
    doc.rect(0, 0, 560, 300, fill=palette.background)
    doc += place(logo(theme), 20, 20)
    doc.text(NAME, x=140, y=62, font_size=32, font_weight="bold", fill=palette.primary, font_family=FONT)
    doc.text("bread, every morning", x=140, y=90, font_size=15, font_style="italic", fill=palette.muted,
             font_family=FONT)
    for index, color in enumerate((palette.primary, palette.accent, palette.primary.shade(0.4),
                                   palette.primary.tint(0.6))):
        doc.rect(20 + index * 36, 140, 30, 30, rx=6, fill=color)
    card = doc.rect(20, 190, 170, 94, rx=8, fill="white", stroke=palette.primary.tint(0.6))
    doc.text("Ada Baker", x=36, y=228, font_size=15, font_weight="bold", fill=palette.primary, font_family=FONT)
    doc.text("head baker", x=36, y=246, font_size=11, fill=palette.muted, font_family=FONT)
    doc += place(logo(theme, 40), card.right - 52, card.top + 12)
    doc.rect(210, 140, 330, 144, rx=12, fill=palette.primary)
    doc.text("Fresh sourdough", x=232, y=200, font_size=28, font_weight="bold", fill=palette.on_primary,
             font_family=FONT)
    doc.text("Saturday market, stall 12", x=232, y=228, font_size=14, fill=palette.on_primary, font_family=FONT)
    doc.rect(232, 244, 120, 26, rx=13, fill=palette.accent)
    doc.text("Order now", x=292, y=262, font_size=13, text_anchor="middle", fill=palette.accent.readable(),
             font_family=FONT)
    return doc


sheet()
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="480"></p>

Explore other hues with the slider (`pip install "pysvgwriter[widget]"`), or try one directly.

```python
view = svg.explore(sheet)
view.update(hue=150)
sheet(hue=150)
```

```text
Controls for hue; they appear while the notebook runs.
```

<p align="center"><img src="outputs/09-1.svg" alt="Output of cell 9" width="480"></p>

Save the sheet, an animation that sweeps through the hues, and the app icons of the logo.
Next: [10.1 Batches](../../10_advanced/01_batches/) draws thousands of shapes fast.

```python
if __name__ == "__main__":
    sheet().save("04_brand_sheet.svg")
    svg.sweep(sheet, hue=(0, 360), duration=4, fps=8).save("04_brand_hues.svg")
    mark = logo(brand(40))
    for size in (32, 180, 512):
        mark.save(f"04_icon-{size}.png", pixels=size)
    mark.save("04_favicon.ico", sizes=(16, 32, 48))
```
