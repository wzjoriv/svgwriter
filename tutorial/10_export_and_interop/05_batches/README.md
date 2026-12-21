# Batches

You will build: a scatter plot of 20,000 colored points and a spiral of 1,500 arrows that move, turn and
fade one by one.

Run it from this folder with ``python batches.py``, or open ``batches.ipynb``.

```python
import numpy as np

import svgwriter as svg
```

Two clusters of 10,000 points each. `svg.batch.points` takes the coordinate arrays as they are; the
colormap turns each point's distance from the center into a color, and the shared opacity applies to
every dot, so dense regions come out darker.

```python
rng = np.random.default_rng(21)
x = np.concatenate([rng.normal(170, 45, 10_000), rng.normal(330, 30, 10_000)])
y = np.concatenate([rng.normal(220, 60, 10_000), rng.normal(150, 35, 10_000)])
distance = np.hypot(x - 250, y - 200)

plot = svg.Document(500, 400)
plot.rect(0, 0, 500, 400, fill="#fbfbf8")
dots = plot.add(svg.batch.points(x, y, 2.2, fill=svg.batch.colormap("viridis", distance), opacity=0.55))
print(len(dots), "points,", len(plot.to_string()) // 1024, "KiB of SVG")
```

```text
20000 points, 1556 KiB of SVG
```

Axes and labels are ordinary elements; a batch of lines draws the ticks and a batch of texts their labels.
Twenty thousand points make an SVG of several hundred KiB, too much for a notebook preview, so it is shown
here as a small picture with `rasterize`; the saved files hold the real points.

```python
ticks = np.arange(50, 500, 50)
plot.line(40, 370, 480, 370, stroke="#333")
plot.add(svg.batch.lines(ticks, 370, ticks, 376, stroke="#333"))
plot.add(svg.batch.texts([str(t) for t in ticks], x=ticks, y=390, font_size=10, text_anchor="middle", fill="#333"))
plot.save("05_scatter.svg")
plot.save("05_scatter.png")
svg.Image(plot.rasterize(scale=0.4))
```

<p align="center"><img src="outputs/05-1.png" alt="Figure 1 of Batches" width="216"></p>

A particle field: one arrow repeated 1,500 times with `svg.batch.instances`. Each copy sits on a spiral,
turns along it and takes a color from the plasma map.

```python
count = 1500
turn = np.linspace(0, 14 * np.pi, count)
radius = 6 + turn * 4
arrow = svg.polygon([(-4, -2), (4, 0), (-4, 2)])
field = svg.Document(500, 500)
field.rect(0, 0, 500, 500, fill="#101018")
particles = field.add(svg.batch.instances(arrow, 250 + radius * np.cos(turn), 250 + radius * np.sin(turn),
                                          angle=np.degrees(turn) + 90, fill=svg.batch.colormap("plasma", turn)))
field
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 2 of Batches" width="480"></p>

Vectorized transforms move every particle by its own amount: a radial push that grows outwards, a
random turn and a size that shrinks towards the center. `set` fades the inner particles.

```python
push = rng.uniform(0, 1, count) * radius / 20
particles.translate(push * np.cos(turn), push * np.sin(turn))
particles.rotate(rng.normal(0, 15, count))
particles.scale(np.linspace(0.6, 1.8, count))
particles.set(opacity=np.clip(radius / radius.max() + 0.2, 0, 1))
field.save("05_field.png")
field
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 3 of Batches" width="480"></p>

Reading an item turns the batch into real elements, which then edit and animate like any other. Here
30 large particles on the outer turn fade in one after another with a staggered preset, and the first
turns gold; the SVG plays it.
Next: [10.6 Project: slide deck](../06_project_slide_deck/) puts this module together in a slide deck.

```python
outer, far = turn[-30:], radius[-30:]
tail = svg.batch.instances(arrow, 250 + far * np.cos(outer), 250 + far * np.sin(outer),
                           angle=np.degrees(outer) + 90, scale=2.5, fill="white")
tail.animate.fade_in(0.4, stagger=0.05)
tail[0].fill = "gold"
field.add(tail)
field.save("05_field.svg")
print(len(tail), "arrows; the first is", tail[0].get("fill"))
field
```

```text
30 arrows; the first is gold
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 4 of Batches" width="480"></p>
