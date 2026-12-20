# Reuse

You will build: a row of sparkles drawn once and placed many times, and a deep-space picture of glowing
nebulae, thousands of stars and distant galaxies.

Run it from this folder with ``python reuse.py``, or open ``reuse.ipynb``.

```python
import numpy as np

import svgwriter as svg
```

A sparkle: four points joined by curves that bend in towards the middle. `doc.define` keeps it out of sight
in the file, ready to copy; `doc.use(shape, at)` places a copy with its center at `at`. The sparkle leaves
`fill` unset, so each copy brings its own color.

```python
WIDTH, HEIGHT = 400, 160
sky = svg.Document(WIDTH, HEIGHT)
sky.rect(0, 0, WIDTH, HEIGHT, rx=16, fill="#0b1026")
sparkle = sky.define(
    svg.path().move_to(0, -20).quad_to(3, -3, 20, 0).quad_to(3, 3, 0, 20).quad_to(-3, 3, -20, 0)
    .quad_to(-3, -3, 0, -20).close()
)
for x, color in ((70, "#fde68a"), (200, "#a5f3fc"), (330, "#f9a8d4")):
    sky.use(sparkle, (x, 80), fill=color)
sky
```

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of Reuse" width="400"></p>

A copy is an element like any other: it moves, scales, turns and takes its own style, while the sparkle it
shows stays as it was.

```python
for x, y, size, turn in ((125, 40, 0.5, 45), (140, 120, 0.35, 0), (265, 120, 0.6, 20), (275, 35, 0.3, 45)):
    sky.use(sparkle, (x, y), fill="white", opacity=0.8).scale(size).rotate(turn)
sky
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 2 of Reuse" width="400"></p>

The file holds the sparkle's outline once and each copy is one short line, so the file stays small. And
since every copy shows the same shape, one edit changes them all: turn the sparkle and every copy turns.

```python
sparkle.rotate(45)
sky
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 3 of Reuse" width="400"></p>

For thousands of copies, `svg.batch.instances` places them all in one call from arrays of positions,
sizes, turns and colors (lesson 10.5 covers batches in full). Fifteen hundred sparkles, from a seeded random
generator so the picture comes out the same every run. Pictures this busy are shown here as pixels with
`rasterize`; the saved files hold the real shapes.

```python
rng = np.random.default_rng(7)
count = 1500
field = svg.Document(WIDTH, HEIGHT)
field.rect(0, 0, WIDTH, HEIGHT, rx=16, fill="#0b1026")
field.add(svg.batch.instances(sparkle, rng.uniform(0, WIDTH, count), rng.uniform(0, HEIGHT, count),
                              angle=rng.uniform(0, 90, count), scale=0.04 + 0.4 * rng.uniform(0, 1, count) ** 8,
                              fill=svg.batch.colormap("plasma", rng.uniform(0.5, 1, count), vmin=0, vmax=1)))
svg.Image(field.rasterize())
```

<p align="center"><img src="outputs/09-1.png" alt="Figure 4 of Reuse" width="404"></p>

## Choosing a way to copy

Four ways to draw many of the same thing, with rough numbers for 10,000 small stars:

| Way | Use it for | Build | File | Each copy | What varies | Animation and export |
|---|---|---|---|---|---|---|
| A loop of elements (`clone`) | a few hundred copies that each change shape | 2 s | 1.1 MB | a full element | anything | everything works |
| `doc.use` | dozens to hundreds of copies of one drawing | 1.4 s | 0.6 MB | a full element; edit the source to change all | place, size, turn, style | animates like any element; keep the count low for PNG |
| `svg.batch.circles`, `rects`, ... | thousands of plain shapes | instant | 0.45 MB | one item in a batch | position, size, color, opacity | vectorized moves and fades; fastest to render |
| `svg.batch.instances` | thousands of copies of any drawing | instant | 0.7 MB | one item in a batch | place, size, turn, color, opacity | as other batches; written as `<use>` |

Copying a whole group with `copy()` works like the loop but makes the biggest file; prefer `use` for a group.
Lesson 10.5 goes deeper into batches.

## A deep field

Point a big telescope at a dark patch of sky for days and it fills with light: glowing gas, thousands of
stars and, behind them, whole galaxies. First the dark: a black sky that turns deep blue towards one corner,
with soft glows of gas: radial gradients (lesson 3.1) blurred by a filter (lesson 4.5).

Noise gives the gas its texture. `FeTurbulence` makes cloudy noise, `FeColorMatrix` turns it into
see-through patches, and `FeComposite` keeps the shape's own color only where the patches are, so each cloud
is thick in places and thin in others. One filter serves every cloud.

```python
WIDTH, HEIGHT = 640, 400
deep = svg.Document(WIDTH, HEIGHT)
deep.rect(0, 0, WIDTH, HEIGHT, fill=svg.RadialGradient(svg.Stop(0, "#0a1a3f"), svg.Stop(1, "#010208"),
                                                        cx=0.7, cy=0.35, r=0.9))
haze = svg.filters.blur(18)
for x, y, rx, ry, color, strength in ((430, 150, 220, 130, "#db2777", 0.5), (530, 240, 150, 110, "#f97316", 0.4),
                                       (290, 230, 240, 120, "#0d9488", 0.45), (170, 110, 150, 90, "#6366f1", 0.35)):
    glow = svg.RadialGradient(svg.Stop(0, color, stop_opacity=strength), svg.Stop(1, color, stop_opacity=0))
    deep.ellipse(x, y, rx, ry, fill=glow, filter=haze)
noise = svg.elements.FeTurbulence(0.011, 5, seed=3, type=svg.types.TurbulenceType.FRACTAL_NOISE)
patches = svg.elements.FeColorMatrix(values=[0] * 15 + [2.2, 0, 0, 0, -0.75])
clouds = svg.Filter(noise, patches, svg.elements.FeComposite(svg.types.CompositeOperator.IN, in_=svg.types.StandardInput.SOURCE_GRAPHIC,
                                                    in2=patches), x=0, y=0, width="100%", height="100%")
for x, y, rx, ry, color in ((450, 160, 250, 150, "#f472b6"), (540, 250, 150, 120, "#fb923c"),
                            (270, 220, 230, 130, "#2dd4bf")):
    gas = svg.RadialGradient(svg.Stop(0, color, stop_opacity=0.9), svg.Stop(1, color, stop_opacity=0))
    deep.ellipse(x, y, rx, ry, fill=gas, filter=clouds)
svg.Image(deep.rasterize(scale=0.5))
```

<p align="center"><img src="outputs/12-1.png" alt="Figure 5 of Reuse" width="324"></p>

Thousands of faint stars, each a copy of one small dot. Most are tiny, a few larger; their colors follow
star temperatures, from hot blue-white to cool orange.

```python
TEMPERATURES = ["#9bb0ff", "#cad7ff", "#f8f7ff", "#fff4ea", "#ffd2a1", "#ffb56c"]
count = 2200
dot = svg.circle(0, 0, 1)
deep.add(svg.batch.instances(dot, rng.uniform(0, WIDTH, count), rng.uniform(0, HEIGHT, count),
                             scale=0.3 + 1.2 * rng.uniform(0, 1, count) ** 8,
                             fill=rng.choice(TEMPERATURES, count, p=[0.12, 0.18, 0.3, 0.2, 0.12, 0.08]),
                             opacity=rng.uniform(0.25, 1, count)))
svg.Image(deep.rasterize(scale=0.5))
```

<p align="center"><img src="outputs/14-1.png" alt="Figure 6 of Reuse" width="324"></p>

Bright stars in a big telescope show sharp spikes, made by its mirror and struts: six long ones and two short
ones. One bright star, drawn once: a halo that takes its color from the copy, a white core and the spikes,
each a thin diamond that fades out along its length.

```python
fade = svg.RadialGradient(svg.Stop(0, "white"), svg.Stop(1, "white", stop_opacity=0))
spike = svg.polygon([(0, -60), (1.2, 0), (0, 60), (-1.2, 0)], fill=fade)
star = deep.define(svg.group(
    svg.circle(0, 0, 10, opacity=0.8, filter=svg.filters.blur(5)),
    *(spike.clone().rotate(turn, about=(0, 0)) for turn in (0, 60, 120)),
    spike.clone().scale(0.4).rotate(90, about=(0, 0)),
    svg.circle(0, 0, 2.2, fill="white"),
))
for x, y, size, color in ((470, 110, 1.3, "#93c5fd"), (150, 290, 0.9, "#fde68a"), (580, 330, 0.7, "#fbcfe8"),
                          (90, 70, 0.55, "#bae6fd"), (330, 360, 0.5, "#fed7aa")):
    deep.use(star, (x, y), fill=color).scale(size)
svg.Image(deep.rasterize(scale=0.5))
```

<p align="center"><img src="outputs/16-1.png" alt="Figure 7 of Reuse" width="324"></p>

Far behind the stars sit galaxies: a spiral with two arms round a warm core, and a plain glowing oval. Each
is drawn once and reused at many sizes and angles, squashed to show it tilted away from us.

```python
core = svg.RadialGradient(svg.Stop(0, "#fff7ed"), svg.Stop(0.4, "#fdba74", stop_opacity=0.7),
                          svg.Stop(1, "#fdba74", stop_opacity=0))
arm = svg.path(fill="none", stroke="#bfdbfe", stroke_width=3, stroke_linecap="round", opacity=0.55)
arm.move_to(0, 0).curve_to(10, -6, 18, 6, 10, 14).curve_to(4, 20, -10, 22, -22, 14)
spiral = deep.define(svg.group(arm, arm.clone().rotate(180, about=(0, 0)), svg.circle(0, 0, 9, fill=core),
                               filter=svg.filters.blur(1.5)))
oval = deep.define(svg.ellipse(0, 0, 12, 8, fill=core))
for shape in [spiral] * 9 + [oval] * 7:
    size = rng.uniform(0.2, 0.7)
    deep.use(shape, (rng.uniform(20, WIDTH - 20), rng.uniform(20, HEIGHT - 20)), opacity=rng.uniform(0.6, 0.95)) \
        .scale(size, size * rng.uniform(0.35, 1)).rotate(rng.uniform(0, 180))
svg.Image(deep.rasterize())
```

<p align="center"><img src="outputs/18-1.png" alt="Figure 8 of Reuse" width="480"></p>

Save it. Next: [2.3 Measuring](../03_measuring/) measures paths and finds points on them.

```python
sky.save("02_sparkles.svg")
deep.save("02_deep_field.svg")
deep.save("02_deep_field.png")
```
