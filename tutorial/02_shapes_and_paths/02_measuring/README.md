# Measuring

You will build: a trail with a marker every kilometre, and a lake that knows which campsites are on its shore.

Run it from this folder with ``python measuring.py``, or open ``measuring.ipynb``.

```python
import numpy as np

import svgwriter as svg
```

A winding trail and a lake.

```python
FONT = "Arial, Helvetica, sans-serif"
doc = svg.Document(360, 240)
doc.rect(0, 0, 360, 240, rx=16, fill="#ecfccb")
lake = doc.ellipse(250, 70, 80, 42, fill="#7dd3fc")
trail = (doc.path(fill="none", stroke="#b45309", stroke_width=4, stroke_linecap="round")
         .move_to(30, 200).curve_to(90, 220, 110, 130, 170, 150).smooth_curve_to(250, 230, 330, 180))
doc
```

<p align="center"><img src="outputs/03-1.svg" alt="Output of cell 3" width="360"></p>

`length` is how long the trail is, measured along its curves.

```python
length = trail.length
print(f"the trail is {length:.0f} units long")
```

```text
the trail is 334 units long
```

`at_length(d)` finds the point `d` units along it. If 60 units is one kilometre, here are the markers.

```python
KM = 60
for km in range(1, int(length // KM) + 1):
    spot = trail.at_length(km * KM)
    doc.circle(spot.x, spot.y, 9, fill="white", stroke="#b45309", stroke_width=2)
    doc.text(str(km), x=spot.x, y=spot.y + 4, font_size=11, text_anchor="middle", font_family=FONT)
doc
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="360"></p>

`contains` checks points against a shape: campsites in the water turn grey, the rest green.

```python
rng = np.random.default_rng(3)
camps = rng.uniform((160, 20), (340, 120), size=(40, 2))
wet = lake.contains(camps)
for (x, y), in_lake in zip(camps, wet, strict=True):
    doc.circle(x, y, 3, fill="#64748b" if in_lake else "#15803d")
print(f"{wet.sum()} of {len(camps)} campsites are in the lake")
doc
```

```text
25 of 40 campsites are in the lake
```

<p align="center"><img src="outputs/09-1.svg" alt="Output of cell 9" width="360"></p>

Save it. Next: [2.3 Booleans](../03_booleans/) merges and cuts shapes.

```python
doc.save("02_measuring.svg")
```
