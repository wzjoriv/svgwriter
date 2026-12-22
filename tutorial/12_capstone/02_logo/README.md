# Logo

You will build: an app logo in light, dark and mono versions, plus the PNG sizes, favicon and app icons made
from it.

Run it from this folder with ``python logo.py``, or open ``logo.ipynb``.

```python
import svgwriter as svg
```

The logo is a function of a theme, so its colors come from the theme's palette. With a single ink
(the `mono` theme) the mark is cut out of the tile instead.

```python
SIZE = 100.0
PADDING = 4.0
VARIANTS = ("light", "dark", "mono")
STANDING = ((-22, 18), (0, -24), (22, 18), (0, 6))
STRIDE = ((-24, 20), (5, -24), (22, 14), (3, 5))


def logo(theme: svg.Theme | str = "light", *, stride: bool = False) -> svg.Document:
    """The logo as a document, colored by a theme.

    Parameters
    ----------
    theme : Theme or str
        A theme or the name of a registered one (``"light"``, ``"dark"``, ``"mono"``, ...).
    stride : bool, optional
        Draw the occasional alternative mark, leaning forward mid-stride. Defaults to False.

    Returns
    -------
    Document
        A ``SIZE x SIZE`` drawing centered on the origin.
    """
    palette = svg.Theme.of(theme).palette
    doc = svg.Document(root=svg.Svg(view_box=(-SIZE / 2, -SIZE / 2, SIZE, SIZE)))
    ground = svg.rect(-SIZE / 2, -SIZE / 2, SIZE, SIZE, rx=SIZE * 0.22)
    left, apex, right, center = STRIDE if stride else STANDING
    pen = svg.path().move_to(*left).line_to(*apex).line_to(*right)
    mark = pen.to_path(stroke="black", stroke_width=12, fill="none").stroked(12)
    dot = svg.circle(*center, 7)
    if palette.accent.hex == palette.primary.hex:
        doc += (ground - mark - dot).update(fill=palette.primary)
        return doc
    doc += ground.update(fill=palette.primary)
    doc += mark.update(fill=palette.on_primary)
    doc += dot.update(fill=palette.accent)
    return doc
```

The default light variant.

```python
logo()
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 1 of Logo" width="480"></p>

The dark variant.

```python
logo("dark")
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 2 of Logo" width="480"></p>

The mono variant, a single path.

```python
logo("mono")
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 3 of Logo" width="480"></p>

The occasional alternative: the same mark leaning forward mid-stride.

```python
logo(stride=True)
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 4 of Logo" width="480"></p>

Any theme works, including a variant made on the spot.

```python
logo(svg.themes.get("light").replace(palette={"primary": "#7c3aed", "accent": "#f472b6"}))
```

<p align="center"><img src="outputs/13-1.svg" alt="Figure 5 of Logo" width="480"></p>

Every file a project needs comes from that one function: SVG versions, PNGs at many sizes, a favicon
and app icons. Next: [12.3 Project: brand
kit](../03_project_brand_kit/) puts the whole course together in a brand kit.

```python
if __name__ == "__main__":
    for variant in VARIANTS:
        logo(variant).save(f"02_logo-{variant}.svg")
    logo(stride=True).save("02_logo-stride.svg")
    light = logo()
    for size in (16, 32, 48, 64, 128, 256, 512, 1024):
        light.save(f"02_logo-{size}.png", pixels=size, padding=PADDING)
    light.save("02_favicon.ico", padding=PADDING, sizes=(16, 32, 48))
    light.save("02_logo.icns", padding=PADDING)
    light.save("02_apple-touch-icon.png", padding=PADDING, pixels=180, background=svg.themes.get("light").palette.primary)
```
