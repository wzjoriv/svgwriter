# Animation

You will build: an animated title card where a ring draws itself, a star morphs into a circle and the
caption types itself out, saved as an animated SVG and a GIF, and a sheet of ten more presets: wipes from
every side, slides, bounces, pulses and color cycles.

Run it from this folder with ``python animation.py``, or open ``animation.ipynb``; the SVG plays in the notebook.

```python
import svgwriter as svg
```

`element.animate` adds ready-made animations that play in any browser. `draw` traces a ring like a pen.

```python
WIDTH, HEIGHT = 300, 184
NAVY, GOLD, CORAL, TEAL = "#14213d", "#fca311", "#ff6b6b", "#2ec4b6"

doc = svg.Document(WIDTH, HEIGHT)
doc.rect(0, 0, WIDTH, HEIGHT, rx=16, fill=NAVY)
ring = doc.circle(80, 90, 52, fill="none", stroke=GOLD, stroke_width=6, stroke_linecap="round")
ring.animate.draw(1.2, begin=0.2)
doc
```

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of Animation" width="300"></p>

Animations chain: the star fades in, `morph`s into a circle and `tween`s its color at the same time.

```python
star = svg.Polygon.regular(80, 90, 34, 5, fill=CORAL).to_path()
doc.add(star)
star.animate.fade_in(0.4, begin=0.8).morph(svg.circle(80, 90, 30), 1.0, begin=1.4).tween(
    "fill", CORAL, TEAL, duration=1.0, begin=1.4)
doc
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 2 of Animation" width="300"></p>

`stagger` animates each shape of a group a little after the one before.

```python
dots = doc.group()
for index, color in enumerate((CORAL, GOLD, TEAL, "#e5e5e5", "#8ecae6")):
    dots.add(svg.circle(160 + index * 28, 60, 10, fill=color))
dots.animate.stagger("fade_in", step=0.2, duration=0.3, begin=0.6).stagger("grow", step=0.2, duration=0.5, begin=0.6)
doc
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 3 of Animation" width="300"></p>

`spin` turns a shape forever, and `typewriter` reveals text one letter at a time.

```python
spinner = doc.add(svg.Polygon.regular(244, 122, 16, 4, fill=GOLD))
spinner.animate.fade_in(0.4, begin=1.0).spin(2.4, begin=1.0, repeat="indefinite")
caption = doc.text("svgwriter", x=160, y=170, font_size=26, font_family="Arial, Helvetica, sans-serif",
                   font_weight="bold", fill="white")
caption.animate.typewriter(1.2, begin=1.2)
doc
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 4 of Animation" width="300"></p>

`doc.snapshot(seconds)` is a still picture of any moment: here, after three seconds.

```python
doc.snapshot(3.0)
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 5 of Animation" width="300"></p>

## Entrances and loops

Every preset takes a duration and a `begin`. `wipe` reveals a shape behind a moving edge, from any side:
`soft=` feathers the edge, `"center"` grows a circle from the middle and `out=True` runs it backwards so the
shape leaves. `slide_in` moves a shape in from one side; `bounce`, `pulse`, `shake` and `color_cycle` keep
playing. Each sample sits above its name in a `Grid` (module 6).

```python
def sample(name: str) -> svg.Rect:
    """A card for the preset *name*, animated with it."""
    card = svg.rect(width=96, height=60, rx=10, fill=TEAL)
    move = card.animate
    if name == "wipe left":
        move.wipe_in("left", 1.0, begin=0.3)
    elif name == "wipe top, soft":
        move.wipe_in("top", 1.0, soft=0.4, begin=0.3)
    elif name == "wipe center":
        move.wipe_in("center", 1.0, soft=0.3, begin=0.3)
    elif name == "wipe right, out":
        move.wipe_out("right", 1.0, begin=1.4)
    elif name == "slide_in":
        move.slide_in("left", 0.8, distance=40, begin=0.3).fade_in(0.8, begin=0.3)
    elif name == "bounce":
        move.bounce(1.0, height=12, repeat="indefinite")
    elif name == "pulse":
        move.pulse(1.0, scale=1.12)
    elif name == "shake":
        move.shake(0.6, distance=5, begin=0.6, repeat="indefinite")
    elif name == "color_cycle":
        move.color_cycle([TEAL, GOLD, CORAL, TEAL], 3.0)
    else:
        card.update(fill="none", stroke=GOLD, stroke_width=4)
        move.draw(1.2, begin=0.3)
    return card


PRESETS = ("wipe left", "wipe top, soft", "wipe center", "wipe right, out", "slide_in",
           "bounce", "pulse", "shake", "color_cycle", "draw")
LABEL = {"font_size": 12, "fill": "#e5e5e5", "font_family": "Arial, Helvetica, sans-serif"}
presets = svg.Document()
presets += svg.Grid(*(svg.VStack(sample(name), svg.text(name, **LABEL), gap=10, align="center", sizing="geometry")
                      for name in PRESETS),
                    columns=5, gap=(16, 24), padding=24, sizing="geometry", fill=NAVY)
presets
```

<p align="center"><img src="outputs/13-1.svg" alt="Figure 6 of Animation" width="480"></p>

## Building blocks

For full control, add animation elements to a shape yourself: a blade spins, a dot follows a circle,
pulses and hides after a while.

```python
SPEED = 1.0
blocks = svg.Document(200, 200)
blade = blocks.add(svg.rect(95, 20, 10, 80, rx=5, fill="steelblue"))
blade.append(svg.AnimateTransform.spin(100, 100, dur=SPEED))

track = blocks.define(svg.path().circle(100, 100, 70))
dot = blocks.add(svg.circle(8, fill="tomato"))
dot.append(svg.AnimateMotion(svg.elements.MPath(track), dur=SPEED * 2, repeat_count=float("inf")))
dot.append(svg.Animate(attribute_name="r", values=[6, 10, 6], dur=1, repeat_count=float("inf")))
dot.append(svg.elements.Set("visibility", "hidden", begin=SPEED * 4, fill=svg.types.AnimationFill.FREEZE))
blocks
```

<p align="center"><img src="outputs/15-1.svg" alt="Figure 7 of Animation" width="200"></p>

Save the animated SVG and a small GIF (`fps` and `duration` keep it light).
Next: [7.2 Per-frame animations](../02_per_frame/) gives shapes motion written in Python.

```python
doc.save("01_animation.svg")
doc.save("01_animation.gif", fps=12, duration=3.6)
blocks.save("01_blocks.svg")
presets.save("01_presets.svg")
presets.save("01_presets.gif", fps=12, duration=3.0)
```
