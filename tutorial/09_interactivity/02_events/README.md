# Events

You will build: a little control panel whose buttons switch a lamp on and off when clicked and change when
the pointer is over them, checked frame by frame in Python, and saved as an SVG that reacts in a browser.

Run it from this folder with ``python events.py``, or open ``events.ipynb``. Open the saved ``02_panel.svg``
in a browser and click the buttons.

```python
import svgwriter as svg
```

The panel: two buttons on the left and a lamp on the right, all drawn as usual. The lamp starts dim. Each
label lets the pointer through (`pointer_events="none"`), so a click on the word reaches its button.

```python
FONT = "Arial, Helvetica, sans-serif"
doc = svg.Document(260, 130)
panel = doc.rect(0, 0, 260, 130, rx=14, fill="#f8fafc", stroke="#cbd5e1")
on = doc.rect(24, 22, 96, 36, rx=10, fill="#2563eb", id="on")
off = doc.rect(24, 72, 96, 36, rx=10, fill="#64748b", id="off")
for key, word in ((on, "On"), (off, "Off")):
    doc.text(word, font_size=16, fill="white", font_family=FONT, pointer_events="none").align(key)
lamp = doc.circle(30, fill="#facc15", stroke="#a16207", stroke_width=2, opacity=0.25, id="lamp")
lamp.align(panel, "center_right", offset=(-40, 0))
doc
```

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of Events" width="260"></p>

`animate.on(event, element)` starts an animation when something happens to *element*, instead of at a
time: the lamp brightens when "On" is clicked and dims when "Off" is. Neither needs a script: the saved SVG
plays them by itself.

```python
lamp.animate.on("click", on).tween("opacity", 0.25, 1, duration=0.4)
lamp.animate.on("click", off).tween("opacity", 1, 0.25, duration=0.4)
print(len(lamp.children), "animations wait for clicks")
```

```text
2 animations wait for clicks
```

`interact.hover` gives a style that holds only while the pointer is over a shape. `interact.button()` is a
ready-made bundle that dims a shape under the pointer and flashes it when pressed; `@svg.registry.interaction`
adds bundles of your own.

```python
on.interact.hover(fill="#1d4ed8", stroke="#93c5fd", stroke_width=3)
off.interact.button()
print(svg.registry.interaction.list())
```

```text
['hover', 'button', 'highlight', 'elevate', 'brighten', 'underline', 'halo', 'reveal', 'lift', 'zoom', 'tilt', 'scrub']
```

A picture cannot be clicked, so to check the panel in Python, tell `doc.at` what the viewer did.
`events=` lists `(where, event, seconds)`, where *where* is an element or a point on the page. Before any
click the lamp is dim; with the pointer resting on "On" the button shows its hover style; after a click on
"On" at 1 second the lamp is lit at 2 seconds; and a click on "Off" at 2 seconds puts it out again.

```python
frames = [doc.snapshot(0.5),
          doc.snapshot(0.5, events=[(on.center, "mousemove", 0.2)]),
          doc.snapshot(2, events=[(on, "click", 1)]),
          doc.snapshot(3, events=[(on, "click", 1), (off, "click", 2)])]
print([frame["lamp"].opacity for frame in frames])
svg.show(*frames)
```

```text
[0.25, 0.25, 1.0, 0.25]
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 2 of Events" width="480"></p>

Save the panel and open it in a browser to click it. Next: [9.3 Widgets](../03_widgets/) puts
sliders and buttons beside a drawing.

```python
doc.save("02_panel.svg")
```
