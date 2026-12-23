# Custom themes

You will build: your own brand theme made from a built-in one, with colors that follow each other, and a
theme kept in a TOML file.

Run it from this folder with ``python custom_themes.py``, or open ``custom_themes.ipynb``.

```python
import svgwriter as svg
```

The diagram from the previous lesson, drawn only with roles, here in the dark side of `default`.

```python
WIDTH, HEIGHT = 320, 190


def card(theme: svg.Theme | str = "default", color_scheme: str | None = None) -> svg.Document:
    """A small diagram drawn only with roles, in one side of a theme."""
    doc = svg.Document(WIDTH, HEIGHT, theme=theme, color_scheme=color_scheme)
    shown = doc.theme if color_scheme is None else doc.theme.side(color_scheme)
    frame = doc.rect(0, 0, WIDTH, HEIGHT, rx=12).as_role("background")
    title = doc.text("Pipeline", x=20, y=38).as_role("title")
    caption = doc.text(f"theme: {shown.label}").as_role("caption").below(title, gap=6, align="left")
    previous = None
    for label in ("read", "draw", "save"):
        box = doc.rect(width=76, height=50).as_role("card")
        if previous is None:
            box.below(caption, gap=24, align="left")
        else:
            box.right_of(previous, gap=28)
            doc += svg.paths.arrow(previous.center_right + (5, 0), box.center_left - (5, 0), head=6)
        doc.text(label).as_role("text").center = box.center
        previous = box
    dot = frame
    for index in range(3):
        previous, dot = dot, doc.add(svg.paths.dot(0, 0, 5))
        if index == 0:
            dot.align(frame, "bottom_left", offset=(21, -19))
        else:
            dot.right_of(previous, gap=6)
    pill = doc.rect(width=80, height=24, rx=12).as_role("shape").align(frame, "bottom_right", offset=(-20, -12))
    doc.text("done").as_role("label").center = pill.center
    doc.add(svg.paths.star(0, 0, 14, 6)).align(frame, "top_right", offset=(-16, 20))
    return doc


card(color_scheme="dark")
```

<p align="center"><img src="outputs/03-1.png" alt="Figure 1 of Custom themes" width="320"></p>

`replace` makes a new theme from an existing one: here `default`'s dark side with a pink main color and a
serif font.
A value starting with `=` works like a spreadsheet formula, so `"=readable({palette.primary})"` picks a text
color that stays readable on the pink. A role can carry an `effect` too: the title gets a short long shadow
and the cards float higher, with a pink edge. Roles nest: inside `"arrow"`, the mappings `"line"` and `"head"` are
the roles `arrow.line` and `arrow.head`, and both inherit the `opacity` set on `arrow` itself.

```python
brand = svg.themes.get("default").dark.replace(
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

<p align="center"><img src="outputs/05-1.png" alt="Figure 2 of Custom themes" width="320"></p>

When a nested role looks wrong, ask the theme where its values come from. `resolve` merges the role with its
parents: `chain` lists the roles it read, nearest last, and `origins` names the role that set each value.

```python
head = brand.resolve("arrow.head")
print(head.chain)
print(dict(head.origins))
head
```

```text
('arrow', 'arrow.head')
{'opacity': 'arrow', 'fill': 'arrow.head', 'stroke': 'arrow.head'}
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 3 of Custom themes" width="317"></p>

Themes can live in TOML text files. Changing a theme read from a file keeps its comments and only
rewrites the values you changed.

```python
NIGHT = """# Night: sky blue on the dark side of default
name = "night"
extends = {theme = "default", color_scheme = "dark"}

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
dusk = night.replace(name="dusk", palette={"primary": "#a78bfa"})
print(dusk.to_toml())
card(dusk)
```

```text
# Night: sky blue on the dark side of default
name = "dusk"
extends = {theme = "default", color_scheme = "dark"}

[palette]
primary = "#a78bfa"   # sky
on_primary = "=readable({palette.primary})"
accent = "{palette.primary}"

[roles.title]
fill = "{palette.primary}"
font-size = "={fonts.sizes.title} * 1.1"
effect = {name = "glow", radius = 4, color = "{palette.primary}", opacity = 0.4}

[roles.card]
effect = "none"       # flat cards: no elevation shadow
```

<p align="center"><img src="outputs/09-1.png" alt="Figure 4 of Custom themes" width="320"></p>

Sizes are theme keys too. `[dimensions]` (or `dimensions=` in `replace`) holds four base tokens, `radius`,
`padding`, `gap` and `line_height`, and the sizes of components worked out from them: a code block
rounds its corners at `code.radius`, written `"={dimensions.radius} - 2"`. Change the base and every
size that follows it changes too; `explain` shows the chain, and lengths may be written in `mm` or `em`.

```python
soft = svg.themes.get("default").replace(name="soft", dimensions={"radius": 14, "padding": "1em"})
print(soft.explain("dimensions.code.radius"))
with soft:
    snippet = svg.Document(220, 60)
    snippet += svg.CodeBlock("print('rounder')", language="python")
snippet
```

```text
dimensions.code.radius = ={dimensions.radius} - 2 = 12  (library/code)
  dimensions.radius = 14  (soft)
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 5 of Custom themes" width="220"></p>

Before using a theme file, `svgwriter theme check night.toml` (or `svg.Theme.check(path)`) lists every
problem in it at once: unknown keys with the closest names, values out of range, and the keys that use
a broken one.

`with theme:` makes a theme the default for every document created inside the block.

```python
with svg.themes.get("paper"):
    default = svg.Document(120, 40)
default.theme.name
```

```text
'paper'
```

Save the brand theme as TOML and the drawing in it. Next: [3.6 Project: themed
card](../06_project_themed_card/) puts this module together in a themed card.

```python
brand.save("05_brand.toml")
card(brand).save("05_brand.svg")
card(dusk).save("05_dusk.svg")
```
