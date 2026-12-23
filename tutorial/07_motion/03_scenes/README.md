# Scenes

You will build: a planet orbiting its sun, moved from Python frame by frame, then a title card and a growing
bar chart kept as named scenes in one file and rendered to video from the command line.

Run it from this folder with ``python scenes.py`` (writes SVG stills), or render the scenes:

```console
$ python -m svgwriter animate scenes.py --list
$ python -m svgwriter animate scenes.py Orbit --format gif
```

```python
import math

import svgwriter as svg
```

A scene is a class: its settings give the size, frame rate and length, and `build` draws the first frame.

```python
ORBIT = 50


class Orbit(svg.video.Scene):
    width = height = 160
    fps = 24
    duration = 2.0

    def build(self, doc: svg.Document) -> None:
        center = self.width / 2
        glow = doc.radial_gradient(svg.Stop(0, "gold"), svg.Stop(1, "orangered"))
        doc.rect(0, 0, self.width, self.height, fill="midnightblue")
        doc.circle(center, center, ORBIT, fill="none", stroke="slategray", stroke_dasharray=(3, 3))
        doc.circle(center, center, 18, fill=glow)
        self.planet = doc.circle(center + ORBIT, center, 7, fill="deepskyblue")

    def step(self, seconds: float) -> None:
        angle = 2 * math.pi * seconds / self.duration
        center = self.width / 2
        self.planet.cx = center + ORBIT * math.cos(angle)
        self.planet.cy = center + ORBIT * math.sin(angle)


orbit = Orbit()
orbit
```

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of Scenes" width="160"></p>

Shown in a notebook, a scene plays. `step(seconds)` moves things to one moment, and `scene.document` is
the drawing as it is now: a quarter of the way through, the planet is a quarter round.

```python
orbit.step(Orbit.duration / 4)
orbit.document
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 2 of Scenes" width="160"></p>

## Several scenes in one file

Scenes can share a base class. Its name starts with `_`, so it is not rendered as a scene of its own.

```python
INK = "#1f2937"
PAPER = "#f8fafc"
ACCENT = "#0ea5e9"


class _Card(svg.video.Scene):
    width, height = 320, 180
    fps = 24

    def build(self, doc: svg.Document) -> None:
        doc.rect(0, 0, self.width, self.height, fill=PAPER)
```

`Title` needs no `step`: the ready-made animations from lesson 7.1 are enough.

```python
class Title(_Card):
    def build(self, doc: svg.Document) -> None:
        super().build(doc)
        title = doc.text("svgwriter", x=self.width / 2, y=90, font_size=40, fill=INK, text_anchor="middle")
        title.animate.fade_in(1)
        rule = doc.add(svg.line(length=200, stroke=ACCENT, stroke_width=4)).below(title, gap=14)
        rule.animate.draw(1.5)


Title()
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 3 of Scenes" width="320"></p>

`Bars` draws a ready-made chart, `svg.charts.Bar`, set in from the card's edges so its labels have room, and
animates its bars: they sit in the chart's `series` part, and each wipes up from the baseline a little after
the one before. Animating single bars edits the chart's drawing, so the scene then adds a plain copy
(`.plain()`, ordinary shapes that no longer redraw). These are the same ready-made animations, so a saved
SVG plays them with no Python.

```python
SALES = {"Q1": 40, "Q2": 90, "Q3": 60, "Q4": 75}


class Bars(_Card):
    duration = 1.5

    def build(self, doc: svg.Document) -> None:
        super().build(doc)
        chart = svg.charts.Bar(SALES, width=self.width - 48, height=self.height - 40, colors=[ACCENT])
        for step, bar in enumerate(chart.parts.series.find_all("rect")):
            bar.animate.wipe_in("bottom", 0.6, begin=0.25 * step)
        doc.add(chart.plain()).top_left = (24, 20)


bars = Bars()
bars
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 4 of Scenes" width="320"></p>

`scene.save("orbit.mp4")` makes a video (`.gif` and `.webm` too); `python -m svgwriter animate` does
the same for every scene in the file. Here each scene is saved as an SVG still.
Next: [7.4 Make a short explainer video](../04_explainer_video/) renders a scene to video and
cuts it.

```python
if __name__ == "__main__":
    orbit.step(0)
    for scene in (orbit, Title(), bars):
        scene.document.save(f"03_{scene.name}.svg")
```
