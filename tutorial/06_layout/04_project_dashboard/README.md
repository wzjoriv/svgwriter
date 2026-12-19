# Project: a dashboard card

You will build: a weather station dashboard card made of stacks and a grid that size themselves, with a
reusable `Meter` component that redraws when its value changes, a speech-bubble alert pinned to a corner,
saved and opened again with its meters intact.

Run it from this folder with ``python dashboard.py``, or open ``dashboard.ipynb``.

Skills from this module: stacks, grids, spacers, pins and callouts (lesson 1), components and their parts
(lesson 2) and shared definitions (lesson 3).

```python
import svgwriter as svg
```

The data the card shows. Change a number and the whole card redraws.

```python
READINGS = [("Temperature", "21 °C", 0.55), ("Humidity", "64 %", 0.64), ("Wind", "12 km/h", 0.3),
            ("Sunshine", "7 h", 0.7)]
FONT = "Arial, Helvetica, sans-serif"
INK, MUTED, ACCENT = "#0f172a", "#64748b", "#0284c7"
```

A `Meter` is a component: a track and a filled bar, named so they can be edited later. Every meter
shares one gradient definition.

```python
@svg.component("tutorial.meter", preview={"value": 0.6})
class Meter(svg.Group):
    """A horizontal meter filled to *value* (0 to 1)."""

    value: float = 0.5
    width: float = 120

    def draw(self) -> dict[str, svg.Element]:
        return {"track": svg.rect(0, 0, self.width, 8, rx=4, fill="#e2e8f0"),
                "bar": svg.rect(0, 0, self.width * self.value, 8, rx=4,
                                fill=svg.LinearGradient.horizontal("#38bdf8", ACCENT))}


Meter(0.6)
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 1 of Project: a dashboard card" width="200"></p>

One tile per reading: a `VStack` of a label, a big value and a meter, on a rounded background.

```python
def tile(label: str, value: str, level: float) -> svg.VStack:
    """A reading tile."""
    return svg.VStack(
        svg.text(label, font_size=12, fill=MUTED, font_family=FONT),
        svg.text(value, font_size=26, font_weight="bold", fill=INK, font_family=FONT),
        Meter(level),
        gap=8, padding=14,
        corner_radius=12, fill="white", stroke="#e2e8f0",
    )


tile(*READINGS[0])
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 2 of Project: a dashboard card" width="200"></p>

A `Grid` of two columns holds the tiles; a header `HStack` puts the title on the left and the time on the
right with a `Spacer` between them.

```python
header = svg.HStack(svg.text("Station Lakeside", font_size=20, font_weight="bold", fill=INK, font_family=FONT),
                    svg.Spacer(),
                    svg.text("updated 09:41", font_size=12, fill=MUTED, font_family=FONT),
                    align="center")
grid = svg.Grid(*(tile(*reading) for reading in READINGS), columns=2, gap=12)
card = svg.VStack(header, grid, gap=16, padding=20, align="stretch",
                  corner_radius=20, fill="#f1f5f9")
dashboard = svg.Document()
dashboard += card
dashboard
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 3 of Project: a dashboard card" width="350"></p>

One change re-lays out the card: a wider gap moves every tile and grows the card around them. A meter
redraws when its value changes, and an edit to its `bar` part (a warning outline) stays.

```python
grid.gap = 20
wind = grid.slots[2].slots[2]
wind.parts.bar.stroke = "#dc2626"
wind.value = 0.9
dashboard
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 4 of Project: a dashboard card" width="359"></p>

A `Callout` pinned to the wind tile's top-right corner flags the gusts. Pinned children float over the
layout, so the tile keeps its size.

```python
alert = svg.Callout("Gusts!", tail="bottom-left", tail_offset=(10, 8), padding=(4, 8),
                    fill="#fee2e2", stroke="#dc2626", font_size=11, font_family=FONT)
wind_tile = grid.slots[2]
wind_tile.add(alert)
wind_tile.pin(alert, "top-right", offset=(-10, 10))
dashboard
```

<p align="center"><img src="outputs/13-1.svg" alt="Figure 5 of Project: a dashboard card" width="359"></p>

Save it, then open the file again: the meters come back as `Meter` objects, and the four meters share a
single gradient in the file.

```python
dashboard.save("04_dashboard.svg")
again = svg.Document.open("04_dashboard.svg")
meters = [element for element in again.root.iter() if isinstance(element, Meter)]
print(len(meters), "meters;", dashboard.to_string().count("<linearGradient"), "gradient definition")
again
```

```text
4 meters; 1 gradient definition
```

<p align="center"><img src="outputs/15-1.svg" alt="Figure 6 of Project: a dashboard card" width="359"></p>

Next: [7.1 Animation](../../07_motion/01_animation/) makes things move.
