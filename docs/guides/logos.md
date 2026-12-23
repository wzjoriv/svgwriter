# Logos and icons

Keep a logo as a Python function with variants and generate every asset from it. Output is deterministic,
so regenerating and comparing bytes tells whether checked-in assets are stale.

```python
import svgwriter as svg

def logo(theme: svg.Theme | str = "default", color_scheme: str | None = None) -> svg.Document:
    chosen = svg.Theme.of(theme)
    palette = (chosen if color_scheme is None else chosen.side(color_scheme)).palette
    doc = svg.Document(root=svg.Svg(view_box=(-50, -50, 100, 100)))
    doc.rect(-50, -50, 100, 100, rx=22, fill=palette.primary)
    doc.path(fill="none", stroke=palette.on_primary, stroke_width=12).move_to(-22, 18).line_to(0, -24).line_to(22, 18)
    return doc

light = logo()
for size in (16, 32, 64, 256):
    light.save(f"logo-{size}.png", pixels=size, padding=4)
light.save("favicon.ico", sizes=(16, 32, 48))
light.save("logo.icns")
logo(color_scheme="dark").save("logo-dark.svg")
```

Variants are themes and their sides ([Themes](themes.md)): `logo(color_scheme="dark")`, `logo("mono")`, or any
`svg.themes.get("default").replace(palette={...})`. `tutorial/12_capstone/02_logo/logo.py` in the repository is a complete version with light, dark and mono variants and the full
asset set.

As a project, `svgwriter new brand --preset logo` starts the same idea: `logo(doc)` draws the mark once, and
`svgwriter build` writes the SVG, PNGs at 16, 32, 180, 192 and 512 pixels, the favicon `.ico`, the macOS
`.icns` and a web app manifest colored from `theme.toml` (see [Projects](projects.md#presets)).
`svgwriter new set --preset icons` does the same for an icon set: one SVG per icon and a sprite.
