# Units

You will build: a 10 cm ruler drawn in millimeters, with a label in points and a little compass turned in
fractions of a turn.

Run it from this folder with ``python units.py``, or open ``units.ipynb``.

```python
import svgwriter as svg
```

A plain number is a user unit: one CSS pixel, 96 to the inch. `svg.mm`, `svg.cm`, `svg.inch` and `svg.pt`
make lengths that remember their unit. They add up across units, and `to` converts.

```python
width = 5 * svg.cm + 12 * svg.mm
print(width, "=", width.to("mm"), "=", width.to("px"))
print(svg.inch(1) == svg.mm(25.4), svg.pt(72) == svg.inch(1))
```

```text
6.2cm = 62mm = 234.3307px
True True
```

Give a document a size in millimeters and every plain number inside it counts millimeters too. This page
is 120 by 40 mm, so the ruler body below is 110 mm long wherever the file is shown or printed.

```python
doc = svg.Document(120 * svg.mm, 40 * svg.mm)
ruler = doc.rect(5, 8, 110, 24, rx=1.5, fill="#fef9c3", stroke="#a16207", stroke_width=0.4)
doc
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 1 of Units" width="480"></p>

Ticks every millimeter, longer every 5 mm, with a number every centimeter. A length in another unit still
fits in: the numbers are 7 points tall and the tick lines 0.5 points thick, and svgwriter converts both to
the page's millimeters.

```python
FONT = "Arial, Helvetica, sans-serif"
for mm in range(101):
    tall = 7 if mm % 10 == 0 else 4.5 if mm % 5 == 0 else 2.5
    doc.line((10 + mm, 8), (10 + mm, 8 + tall), stroke="#713f12", stroke_width=svg.pt(0.5))
    if mm % 10 == 0:
        doc.text(str(mm // 10), x=10 + mm, y=21, font_size=svg.pt(7), text_anchor="middle", fill="#713f12",
                 font_family=FONT)
doc.text("cm", font_size=svg.pt(7), fill="#713f12", font_family=FONT).align(ruler, "bottom_right", offset=(-3, -3))
doc
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 2 of Units" width="480"></p>

Angles have units as well: `svg.deg`, `svg.rad` and `svg.turn`, where one turn is a full circle. A plain
number in `rotate` is degrees; any angle works too. The compass needle turns an eighth of a turn, 45 degrees,
to point north-east.

```python
print(svg.turn(1 / 8).to("deg"), svg.rad(3.14159).to("deg"))
compass = svg.Document(120, 130)
dial = compass.circle(60, 70, 50, fill="#f8fafc", stroke="#334155", stroke_width=2)
compass.text("N", font_size=12, fill="#334155", font_family="Arial, Helvetica, sans-serif").above(dial, gap=4)
with compass.group() as needle:
    compass.polygon([(60, 28), (66, 70), (54, 70)], fill="#dc2626")
    compass.polygon([(60, 112), (66, 70), (54, 70)], fill="#94a3b8")
needle.rotate(svg.turn(1 / 8), about=dial.center)
compass
```

```text
45deg 179.9998deg
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 3 of Units" width="120"></p>

`svg.units.default` changes what a plain number means next to a length or an angle. Inside a `with` block
it applies only there, which suits a calculation done in one unit.

```python
with svg.units.default("mm"):
    print(svg.cm(1) + 5)         # 5 here is 5 mm
    print(svg.inch(1) > 20)      # 1 inch is more than 20 mm
print(svg.cm(1) + 5)             # outside the block, 5 is 5 user units
```

```text
1.5cm
True
1.1323cm
```

Save the ruler; it prints 10 cm long. Next: [1.3 Transforms](../03_transforms/) turns, flips and
moves shapes.

```python
doc.save("02_ruler.svg")
compass.save("02_compass.svg")
```
