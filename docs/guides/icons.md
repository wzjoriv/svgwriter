# Icons

`vs.icon(name)` places one of about three hundred built-in icons, from interface controls, media and devices
to travel, weather, health and the `vs.paths` shapes. Each is drawn on a 24-unit grid with round-capped 2-unit lines in the current color, so
icons from every set sit together and take their color from wherever they are placed. How icons differ from
shapes, mockups and layouts is in [Shapes, icons, mockups and components](components.md#shapes-icons-mockups-and-components).

```python
import vecscript as vs

doc = vs.Document()
names = ["sun", "rain", "storm", "search", "settings", "arrows.right"]
doc += vs.HStack(*(vs.icon(name, size=32, color="#1f2937") for name in names), gap=4, padding=4)
doc
```

An icon is a group whose top left corner is at the origin, so place it like any element: in a stack or grid,
`right_of(...)`, `place(...)` or `align(...)` ([Place, transform and measure](geometry.md)). Layouts measure it by
its whole square, *size* wide and tall, so icons of one size line up and space evenly however much of the grid
they draw on; `icon.bbox` is still the box of what is drawn.

## Every icon

`vs.icons.list()` names them all and `vs.icons.swatches()` is a sheet of them:

```python
sheet = vs.icons.swatches()
sheet
```

Names have a set and a name, joined by a dot: `weather.rain`, `ui.search`, `arrows.left`, `shapes.spiral`.

| Set | What is in it |
| --- | --- |
| `ui` | actions and controls: search, settings, lock, filter, sort, link, bookmark, flag, tag, zoom, help |
| `arrows` | straight, diagonal and turning arrows, chevrons, sync, swap, expand and collapse |
| `text` | editor buttons: bold, italic, alignment, lists, indents, quote |
| `layout` | windows, panels, columns, tiles, layers and the window buttons |
| `media` | the player's controls, volume, microphone, camera, video, image, music |
| `communication` | mail, inbox, chat, phone, send, reply, contact, megaphone |
| `devices` | laptop, phone, tablet, watch, printer, keyboard, battery, network, chip |
| `files` | pages, folders, archive, clipboard, cloud upload and download, code and its history |
| `data` | database, table and the kinds of chart |
| `commerce` | cart, bag, card, wallet, receipt, gift, store, price tag, delivery |
| `travel` | map pin, map, compass, route, vehicles, globe, buildings, luggage, tickets |
| `weather` | sun, moon, clouds, rain, snow, wind, sunrise, rainbow |
| `nature` | leaf, tree, flower, mountain, flame, water, paw |
| `people` | a person, a group, adding and removing someone, an identity card |
| `time` | clock, calendar, timer, stopwatch, hourglass, alarm, history |
| `education` | books, graduation cap, flask, atom, light bulb, puzzle |
| `health` | heartbeat, first aid, pill, bandage, hospital |
| `social` | like, comment, repost, hashtag, trophy, sparkles |
| `shapes` | the `vs.paths` shapes ([below](#shapes-as-icons)) |

The name alone finds an icon when no other icon ends with it, so `vs.icon("rain")` is
`vs.icon("weather.rain")`; a name two icons share raises an error that lists both. A misspelled name
raises `vs.errors.UnknownNameError` with the closest ones (`vs.icon("rian")`: "did you mean 'weather.rain'
or 'travel.train' ...?"). `vs.icons.get(name)` looks an icon up from a variable, and `icon.name` is the full
name of a placed one.

## Light, dark and system

`weather.sun`, `weather.moon` and `ui.contrast` (a circle half solid) make the usual switch between a light
look, a dark one and following the system:

```python
doc = vs.Document(112, 40)
sun = doc.add(vs.icon("sun", size=32, color="#b45309")).translate(4, 4)
moon = doc.add(vs.icon("moon", size=32, color="#4338ca")).right_of(sun, gap=6)
doc.add(vs.icon("contrast", size=32, color="#1f2937")).right_of(moon, gap=6)
doc
```

## Shapes as icons

The `shapes.` set holds the `vs.paths` shapes (`heart`, `star`, `gear`, `arrow`, `cross`, `spiral`, `wave`,
`grid`, `regular_polygon`, `rounded_rect`, `callout`), drawn on the grid in icon style by the same functions:
`vs.icon("shapes.heart")` is the outline `vs.paths.heart(12, 12, 18)` draws. The closed ones have a solid
variant. A short name gives way to the other sets: `"heart"` and `"star"` are `ui.heart` and `ui.star`,
while `"spiral"` finds `shapes.spiral`.

```python
doc = vs.Document()
names = ["shapes.heart", "shapes.star", "gear", "spiral", "wave", "shapes.arrow"]
doc += vs.HStack(*(vs.icon(name, size=28, color="#0f766e") for name in names), gap=5, padding=6)
doc
```

## One symbol, many placements

The first `vs.icon("rain")` in a document defines one `<symbol id="icon-weather-rain">` (its 24-unit grid
is the `viewBox`), and every placement is a `<use>` of it inside the icon's group, so a page of forty rain
icons holds the drawing once. The solid variant is a second symbol. Everything else works as for any group:
boxes, layouts, `fit`, export to PNG, PDF, PowerPoint and the other formats.

```python
doc = vs.Document()
doc += vs.HStack(*(vs.icon("rain", size=20, color="steelblue") for _ in range(5)), gap=4, padding=2)
print(doc.to_string().count("<symbol"), doc.to_string().count("<use"))  # 1 5
doc
```

An icon is a placed linked clone (`symbol.clone(linked=True)`); reading a part turns it into an unlinked
clone ([Named parts](#named-parts)). It is also a component: a saved file keeps the name and size and opens as
the icon again.

## Size, color and weight

`size=` sets the width and height in user units; the line weight stays in grid units, so a 48-unit icon has
lines twice as thick as a 24-unit one, and `stroke_width=` changes the weight at any size. The icon's group
takes any presentation attribute:

```python
doc = vs.Document()
doc += vs.HStack(vs.icon("heart", size=40, color="crimson"),
                  vs.icon("heart", size=40, color="crimson", filled=True),
                  vs.icon("heart", size=40, stroke="slateblue", stroke_width=1.25),
                  vs.icon("heart", size=24, color="crimson", opacity=0.5), gap=14, padding=4, align="center")
doc
```

The lines and the filled shapes are painted `currentColor`, so `color=` colors the whole icon, and an icon
without a color takes its parent's. `stroke=` colors the filled shapes too. A theme role that sets `color`
restyles every icon it is given to.

`filled=True` draws the solid variant: suns, clouds, hearts, stars, the play and pause buttons and more.
Shapes with a mark inside (`ui.info`, `ui.lock`, `travel.location`) cut the mark out of the solid shape. An icon
without a solid variant draws its outline.

## Named parts

An icon's pieces are named parts, reached with a string index (`icon["drops"]`) or through `icon.parts`
(`icon.parts.drops`, `list(icon.parts)`), as for charts and other components. Reading one turns that
placement's `<use>` into its own copy of the drawing (copy on write; `icon.linked` turns False), so a part can
be colored or animated on its own without changing the other placements:

```python
doc = vs.Document(64, 64)
storm = doc.add(vs.icon("storm", size=56, filled=True, color="#94a3b8")).translate(4, 4)
storm["bolt"].color = "#f59e0b"
rain = vs.icon("rain", size=56, color="#2563eb")
rain["drops"].animate.translate(-1, 3, duration=0.8, repeat="indefinite")
print(list(rain.parts))
vs.show(doc, rain)
```

A saved file keeps the part edits and opens as the icon again, edits included. Clouds hide what is behind them with a clear gap (`weather.partly_cloudy`, `weather.clouds`), so a part in
front can take another color and still read cleanly.

## Icons as markers

An icon, like any drawn element, can end a line: `marker_end=vs.icon(...)` wraps it in a `<marker>` that
turns with the line, five stroke widths across, and paints it in the line's stroke color unless the icon has a
`color=` of its own. The marker shows the icon's one `<symbol>` too. `vs.Marker(icon, anchor=, size=)` sets
the point on the vertex and the size in stroke widths ([markers](presets.md#markers)).

```python
doc = vs.Document(160, 40)
doc.path("M10 30 C50 0 90 40 140 12", fill="none", stroke="#be123c", stroke_width=2,
         marker_end=vs.icon("heart", filled=True))
doc
```

## Your own icon

`vs.registry.icon` adds an icon. Draw it on the 24-unit grid and return its pieces, by part name in a
dictionary, or as an element or a list. Lines inherit the round caps and the current color; give a filled
shape `fill="currentColor"`. Taking a `filled` keyword gives the icon a solid variant:

```python
@vs.registry.icon(name="brand.badge")
def badge(*, filled: bool = False) -> dict[str, vs.Element]:
    return {"ring": vs.circle(12, 12, 9, fill="currentColor" if filled else None),
            "mark": vs.path("M8 12.5L11 15.5L16.5 9", stroke="white" if filled else None)}

doc = vs.Document()
doc += vs.HStack(vs.icon("badge", size=28, color="teal"), vs.icon("brand.badge", size=28, color="teal", filled=True),
                  gap=4, padding=2)
vs.registry.icon.unregister("brand.badge")
doc
```

Start a package's icon names with the package's import name (`brand.badge`). A name already taken raises
`ValueError` unless you pass `replace=True`. A package adds icons for
everyone who installs it through the `vecscript.icon` entry-point group ({doc}`extending/packages`).
