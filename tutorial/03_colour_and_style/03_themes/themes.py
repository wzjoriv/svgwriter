"""# Themes

You will build: one small diagram drawn in every built-in theme, and a sheet showing them all side by side.

Run it from this folder with ``python themes.py``, or open ``themes.ipynb``.
"""

import svgwriter as svg

# %% [markdown]
# Instead of colours, give shapes a role such as `as_role("box")` or `as_role("title")`. The theme decides
# how each role looks, so one drawing can wear many looks. Shapes from `svg.paths` come with a role already.
# Roles bring effects too: `card` floats on the theme's elevation shadow, so no shadow is drawn by hand.

# %%
WIDTH, HEIGHT = 320, 220


def card(theme: svg.Theme | str = "light") -> svg.Document:
    """A small diagram drawn only with roles."""
    doc = svg.Document(WIDTH, HEIGHT, theme=theme)
    doc.rect(0, 0, WIDTH, HEIGHT, rx=12).as_role("background")
    doc.text("Pipeline", x=20, y=38).as_role("title")
    doc.text(f"theme: {doc.theme.name}", x=20, y=60).as_role("caption")
    for index, label in enumerate(("read", "draw", "save")):
        x = 20 + index * 100
        doc.rect(x, 100, 80, 50).as_role("card")
        doc.text(label, x=x + 40, y=130, text_anchor="middle").as_role("text")
        if index:
            doc += svg.paths.arrow(x - 18, 125, x - 2, 125, head=6)
    for index in range(3):
        doc += svg.paths.dot(26 + index * 16, 192, 5)
    doc.rect(220, 180, 80, 24, rx=12).as_role("shape")
    doc.text("done", x=260, y=197, text_anchor="middle").as_role("label")
    doc += svg.paths.star(290, 34, 14, 6)
    return doc


card()

# %% [markdown]
# The same drawing in other built-in themes: `dark`, `print`, `mono` and `brutalist`.

# %%
card("dark")

# %%
card("print")

# %%
card("mono")

# %%
card("brutalist")

# %% [markdown]
# Each theme gives its roles a signature effect, subtle by default: `noir` and `dracula` let the title glow,
# the dark themes put a soft halo on `accent`, `sketch` draws outlines with a wobble. Layouts take part
# through their box: `shadow="card"`, `"raised"` or `"overlay"` floats the whole stack.

# %%
def panel(theme: str) -> svg.Document:
    """A stack floating on the theme's `raised` elevation, with a glowing accent bar."""
    doc = svg.Document(theme=theme)
    doc += svg.VStack(
        svg.text("Storage").as_role("title"),
        svg.text("42 GB of 64 GB used").as_role("caption"),
        svg.rect(width=0, height=8, rx=4).as_role("accent"),
        gap=8, padding=18, align="stretch", shadow="raised", width=220,
    )
    return doc


panel("dracula")

# %% [markdown]
# Every theme side by side. `svg.themes.list()` names them all; each card is turned into a picture with
# `rasterize` and laid on a grid.

# %%
COLUMNS, GAP, SCALE = 4, 12, 2


def sheet(names: list[str] | None = None) -> svg.Document:
    """One card per theme in a grid, in registration order."""
    names = names or svg.themes.list()
    rows = -(-len(names) // COLUMNS)
    doc = svg.Document(COLUMNS * (WIDTH + GAP) - GAP, rows * (HEIGHT + GAP) - GAP)
    for index, name in enumerate(names):
        x, y = (index % COLUMNS) * (WIDTH + GAP), (index // COLUMNS) * (HEIGHT + GAP)
        doc += svg.Image(card(name).rasterize(scale=SCALE), x, y, WIDTH, HEIGHT)
    return doc


sheet()

# %% [markdown]
# Save the sheet and one file per theme. Next: [3.4 Custom themes](../04_custom_themes/custom_themes.py) makes a theme
# of your own.

# %%
sheet().save("03_themes.svg")
for name in svg.themes.list():
    card(name).save(f"03_theme_{name}.svg")
