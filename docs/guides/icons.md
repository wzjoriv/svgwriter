# Icons

`svg.icon(name)` draws one of about sixty built-in icons: weather, interface controls and arrows. Each is
drawn on a 24-unit grid with round-capped 2-unit lines in the current color, so icons from the three sets sit
together and take their color from wherever they are placed.

```python
import svgwriter as svg

doc = svg.Document(200, 40)
for index, name in enumerate(["sun", "rain", "storm", "search", "settings", "arrows.right"]):
    doc.add(svg.icon(name, size=32, color="#1f2937")).translate(4 + 33 * index, 4)
```

## Every icon

`svg.icons.list()` names them all and `svg.icons.swatches()` is a sheet of them:

```python
sheet = svg.icons.swatches()
```

Names have a set and a name, joined by a dot: `weather.rain`, `ui.search`, `arrows.left`. The name alone finds
an icon when no other icon ends with it, so `svg.icon("rain")` is `svg.icon("weather.rain")`; a name two
icons share raises an error that lists both. A misspelled name suggests the closest ones.

## Size, color and weight

`size=` sets the width and height in user units; the line weight stays in grid units, so a 48-unit icon has
lines twice as thick as a 24-unit one, and `stroke_width=` changes the weight at any size. The icon's group
takes any presentation attribute:

```python
doc = svg.Document(160, 48)
doc.add(svg.icon("heart", size=40, color="crimson")).translate(4, 4)
doc.add(svg.icon("heart", size=40, color="crimson", filled=True)).translate(58, 4)
doc.add(svg.icon("heart", size=40, stroke="slateblue", stroke_width=1.25)).translate(112, 4)
```

The lines and the filled shapes are painted `currentColor`, so `color=` colors the whole icon, and an icon
without a color takes its parent's. `stroke=` colors the filled shapes too. A theme role that sets `color`
restyles every icon it is given to.

`filled=True` draws the solid variant: suns, clouds, hearts, stars, the play and pause buttons and more.
Shapes with a mark inside (`ui.info`, `ui.lock`, `ui.location`) cut the mark out of the solid shape. An icon
without a solid variant draws its outline.

## Named parts

An icon's pieces are named parts, reached with a string index (`icon["drops"]`) or all at once through
`icon.parts`. A part can be colored or animated on its own without redrawing the icon:

```python
doc = svg.Document(64, 64)
storm = doc.add(svg.icon("storm", size=56, filled=True, color="#94a3b8")).translate(4, 4)
storm["bolt"].color = "#f59e0b"
rain = svg.icon("rain", size=56, color="#2563eb")
rain["drops"].animate.translate(-1, 3, duration=0.8, repeat="indefinite")
print(list(rain.parts))
```

Clouds hide what is behind them with a clear gap (`weather.partly_cloudy`, `weather.clouds`), so a part in
front can take another color and still read cleanly.

## Your own icon

`svg.registry.icon` adds an icon. Draw it on the 24-unit grid and return its pieces, by part name in a
dictionary, or as an element or a list. Lines inherit the round caps and the current color; give a filled
shape `fill="currentColor"`. Taking a `filled` keyword gives the icon a solid variant:

```python
@svg.registry.icon(name="brand.badge")
def badge(*, filled: bool = False) -> dict[str, svg.Element]:
    return {"ring": svg.circle(12, 12, 9, fill="currentColor" if filled else None),
            "mark": svg.path("M8 12.5L11 15.5L16.5 9", stroke="white" if filled else None)}

doc = svg.Document(64, 32)
doc.add(svg.icon("badge", size=28, color="teal")).translate(2, 2)
doc.add(svg.icon("brand.badge", size=28, color="teal", filled=True)).translate(34, 2)
svg.registry.icon.unregister("brand.badge")
```

Start a package's icon names with the package's import name (`brand.badge`). A package adds icons for
everyone who installs it through the `svgwriter.icon` entry-point group ({doc}`extending/packages`).
