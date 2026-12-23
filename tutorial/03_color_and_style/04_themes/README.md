# Themes

You will build: one small diagram drawn in every built-in theme, and a sheet showing them all side by side.

Run it from this folder with ``python themes.py``, or open ``themes.ipynb``.

```python
import svgwriter as svg
```

Instead of colors, give shapes a role such as `as_role("box")` or `as_role("title")`. The theme decides
how each role looks, so one drawing can wear many looks. Shapes from `svg.paths` come with a role already.
Roles bring effects too: `card` floats on the theme's elevation shadow, so no shadow is drawn by hand.

```python
WIDTH, HEIGHT = 320, 220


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
            box.below(caption, gap=34, align="left")
        else:
            box.right_of(previous, gap=28)
            doc += svg.paths.arrow(previous.center_right + (5, 0), box.center_left - (5, 0), head=6)
        doc.text(label).as_role("text").center = box.center
        previous = box
    dot = frame
    for index in range(3):
        previous, dot = dot, doc.add(svg.paths.dot(0, 0, 5))
        if index == 0:
            dot.align(frame, "bottom_left", offset=(21, -23))
        else:
            dot.right_of(previous, gap=6)
    pill = doc.rect(width=80, height=24, rx=12).as_role("shape").align(frame, "bottom_right", offset=(-20, -16))
    doc.text("done").as_role("label").center = pill.center
    doc.add(svg.paths.star(0, 0, 14, 6)).align(frame, "top_right", offset=(-16, 20))
    return doc


card()
```

<p align="center"><img src="outputs/03-1.png" alt="Figure 1 of Themes" width="320"></p>

Every built-in theme is a family with a light and a dark side. `color_scheme="dark"` shows the dark one
(`"auto"` follows the viewer's own setting), so the drawing needs no second version.

```python
card(color_scheme="dark")
```

<p align="center"><img src="outputs/05-1.png" alt="Figure 2 of Themes" width="320"></p>

The same drawing in other built-in themes: `paper` and its dark side Noir, `print`, `mono` and
`brutalist`.

```python
card("paper", "dark")
```

<p align="center"><img src="outputs/07-1.png" alt="Figure 3 of Themes" width="320"></p>

```python
card("print")
```

<p align="center"><img src="outputs/08-1.svg" alt="Figure 4 of Themes" width="320"></p>

```python
card("mono")
```

<p align="center"><img src="outputs/09-1.png" alt="Figure 5 of Themes" width="320"></p>

```python
card("brutalist")
```

<p align="center"><img src="outputs/10-1.png" alt="Figure 6 of Themes" width="320"></p>

Each theme gives its roles a signature effect, subtle by default: Noir and `dracula` let the title glow,
the dark sides put a soft halo on `accent`, `sketch` draws outlines with a wobble. Layouts take part
through their box: `shadow="card"`, `"raised"` or `"overlay"` floats the whole stack.

```python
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
```

<p align="center"><img src="outputs/12-1.png" alt="Figure 7 of Themes" width="241"></p>

Every theme side by side. `svg.themes.list()` names the families, `theme.side("dark")` gives a family's
dark side and its `label` the name to show (`Noir`, `One Dark`); themes with no dark side of their own
borrow `default`'s, so each look appears once. A `Grid` (module 6) lays the cards out, four to a row.
Each card is a whole document, and keeps its own theme on the sheet.

```python
COLUMNS, GAP = 4, 12


def looks(names: list[str] | None = None) -> dict[str, tuple[str, str]]:
    """Each distinct look, by label: its theme and side, in registration order."""
    found: dict[str, tuple[str, str]] = {}
    for name in names or svg.themes.list():
        for side in ("light", "dark"):
            found.setdefault(svg.themes.get(name).side(side).label, (name, side))
    return found


def sheet(names: list[str] | None = None) -> svg.Document:
    """One card per look in a grid."""
    doc = svg.Document()
    doc += svg.Grid(*(card(*look) for look in looks(names).values()), columns=COLUMNS, gap=GAP)
    return doc


sheet()
```

<p align="center"><img src="outputs/14-1.svg" alt="Figure 8 of Themes" width="480"></p>

Save the sheet and one file per theme. Next: [3.5 Custom themes](../05_custom_themes/) makes a theme
of your own.

```python
sheet().save("04_themes.svg")
for label, look in looks().items():
    card(*look).save(f"04_theme_{label.lower().replace(' ', '-')}.svg")
```
