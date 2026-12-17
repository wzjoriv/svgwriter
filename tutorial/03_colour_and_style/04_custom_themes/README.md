# Custom themes

You will build: your own brand theme made from a built-in one, with colours that follow each other, and a
theme kept in a TOML file.

Run it from this folder with ``python custom_themes.py``, or open ``custom_themes.ipynb``.

```python
import svgwriter as svg
```

The diagram from the previous lesson, drawn only with roles, here in the dark theme.

```python
WIDTH, HEIGHT = 320, 190


def card(theme: svg.Theme | str = "light") -> svg.Document:
    """A small diagram drawn only with roles."""
    doc = svg.Document(WIDTH, HEIGHT, theme=theme)
    doc.rect(0, 0, WIDTH, HEIGHT, rx=12).as_role("background")
    doc.text("Pipeline", x=20, y=38).as_role("title")
    doc.text(f"theme: {doc.theme.name}", x=20, y=60).as_role("caption")
    previous = None
    for index, label in enumerate(("read", "draw", "save")):
        box = doc.rect(20 + index * 100, 90, 80, 50).as_role("card")
        doc.text(label).as_role("text").center = box.center
        if previous is not None:
            doc += svg.paths.arrow(previous.center_right + (2, 0), box.center_left - (2, 0), head=6)
        previous = box
    for index in range(3):
        doc += svg.paths.dot(26 + index * 16, 166, 5)
    pill = doc.rect(220, 154, 80, 24, rx=12).as_role("shape")
    doc.text("done").as_role("label").center = pill.center
    doc += svg.paths.star(290, 34, 14, 6)
    return doc


card("dark")
```

<p align="center"><img src="outputs/03-1.png" alt="Output of cell 3" width="320"></p>

`replace` makes a new theme from an existing one: here the dark theme with a pink main colour and a serif font.
A value starting with `=` works like a spreadsheet formula, so `"=readable({palette.primary})"` picks a text
colour that stays readable on the pink. A role can carry an `effect` too: the title gets a short long shadow
and the cards float higher, with a pink edge. Roles nest: inside `"arrow"`, the mappings `"line"` and `"head"` are
the roles `arrow.line` and `arrow.head`, and both inherit the `opacity` set on `arrow` itself.

```python
brand = svg.themes.get("dark").replace(
    name="brand",
    palette={
        "primary": "#f472b6",
        "on_primary": "=readable({palette.primary})",
        "surface": "=lighten({palette.background}, 0.08)",
        "accent": "=mix({palette.primary}, {palette.background}, 0.4, 'oklch')",
    },
    fonts={"family": "Georgia, serif"},
    roles={
        "card": {"stroke": "{palette.primary}", "effect": {"name": "elevation", "level": 2}},
        "title": {"effect": {"name": "long_shadow", "length": 3, "color": "{palette.accent}"}},
        "arrow": {"opacity": 0.8, "line": {"stroke": "{palette.accent}"}, "head": {"fill": "{palette.accent}"}},
    },
)
card(brand)
```

<p align="center"><img src="outputs/05-1.png" alt="Output of cell 5" width="320"></p>

Themes can live in TOML text files. Changing a theme read from a file keeps its comments and only
rewrites the values you changed.

```python
NIGHT = """# Night: sky blue on the dark theme
name = "night"
extends = "dark"

[palette]
primary = "#38bdf8"   # sky
on_primary = "=readable({palette.primary})"
accent = "{palette.primary}"

[roles.title]
fill = "{palette.primary}"
font-size = "={fonts.sizes.title} * 1.1"
effect = {name = "glow", radius = 4, color = "{palette.primary}", opacity = 0.4}

[roles.card]
effect = "none"       # flat cards: no elevation shadow
"""
night = svg.Theme.from_toml(NIGHT)
dusk = night.replace(name="dusk", palette={"primary": "#f59e0b"})
print(dusk.to_toml())
card(dusk)
```

```text
# Night: sky blue on the dark theme
name = "dusk"
extends = "dark"

[palette]
primary = "#f59e0b"   # sky
on_primary = "=readable({palette.primary})"
accent = "{palette.primary}"

[roles.title]
fill = "{palette.primary}"
font-size = "={fonts.sizes.title} * 1.1"
effect = {name = "glow", radius = 4, color = "{palette.primary}", opacity = 0.4}

[roles.card]
effect = "none"       # flat cards: no elevation shadow
```

<p align="center"><img src="outputs/07-1.png" alt="Output of cell 7" width="320"></p>

`with theme:` makes a theme the default for every document created inside the block.

```python
with svg.themes.get("paper"):
    default = svg.Document(120, 40)
default.theme.name
```

```text
'paper'
```

Save the brand theme as TOML and the drawing in it. Next: [3.5 Project: themed
card](../05_project_themed_card/) puts this module together in a themed card.

```python
brand.save("04_brand.toml")
card(brand).save("04_brand.svg")
card(dusk).save("04_dusk.svg")
```

```text
WindowsPath('04_dusk.svg')
```
