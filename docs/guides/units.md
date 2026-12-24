# Units and angles

Draw in millimeters, points or inches, size pages for print, and turn things by degrees, radians or turns.
Lengths and angles carry their unit, convert on demand and combine across units, so `5 * svg.inch - 7 * svg.mm`
just works. Named page sizes (`size="a4"`) are in [Page sizes](export.md#page-sizes).

| Kind | On `svg` | Under `svg.units` |
|---|---|---|
| Length | `px`, `pt`, `mm`, `cm`, `inch`, `em`, `percent` | `pc`, `q`, `ex`, `m`, `km`, `um`, `nmi`, `ft`, `yd`, `mi`, `furlong`, `mil` |
| Angle | `deg`, `rad`, `turn` | `grad` |

Plain numbers are user units (CSS pixels, 96 per inch) wherever an attribute takes one, and
rotations read them as degrees. Lengths carry units and combine across them; the result keeps the
length's unit. A plain number next to a length or angle has a default unit, user units and degrees
unless you change it; see [Default units](#default-units). Units also size pages and set print resolution; see
[Print and color](print-and-color.md).

```python
import svgwriter as svg

width = 5 * svg.inch - 7 * svg.mm            # 4.7244in
print(width.to("mm"), round(svg.inch(1) / svg.mm(25.4), 6))   # 120mm 1.0
page = svg.Document(85 * svg.mm, 55 * svg.mm)    # a business card; coordinates inside are millimeters
band = page.rect(5, 5, 75, 20, fill="steelblue")
page.text("85 x 55 mm", font_size=8, fill="white").place(band.center, at="center")
# page.save("card.png", dpi=300)                # 1004 x 650 pixels
spin = svg.rect(0, 0, 40, 20, fill="tomato") @ svg.turn(0.125)  # angles: deg, rad, turn (svg.units.grad too)
svg.show(page, spin)
```

Lengths read as text build a length too: `svg.Length("10mm") == svg.mm(10)`, `svg.Length("50%")`.

A document sized in a physical unit with a matching `viewBox`, such as `svg.Document(size="a4")` or
the page above, counts its user units in that unit. Lengths you give there mean the same thing
everywhere: `rect(width=svg.mm(20))`, `stroke_width=svg.pt(1)`, batch geometry
(`svg.batch.circles(x, y, "2mm")`), layout gaps and path tools such as `round_corners(svg.mm(3))` all
resolve against the page, so the rectangle is written as
`width="20"` and prints 20 mm wide in browsers and in every export (writing `20mm` there would make
browsers scale the millimeters a second time). Lengths set on an element before it joins the page
convert when it is added; attribute text read from an SVG file keeps its SVG meaning. Lengths compare
by physical size, and a user-unit length equals the plain number: `svg.Length(5) == 5` and
`svg.inch(1) == svg.mm(25.4)`. A size given as text works the same way: `svg.Document("60mm", "40mm")`
gets `viewBox="0 0 60 40"` and counts in millimeters, like `svg.Document(60 * svg.mm, 40 * svg.mm)`.

The page size reads back as a length: `svg.Document(size="a4").width` is `svg.mm(210)`. Keep it a
length to draw with it (`doc.width / 2` is `svg.mm(105)`, the middle of the page), or read the number
in the unit you want: `doc.width.to("mm").value` is 210, and `doc.view_box.width` is the width in
user units. `float()` of a length always gives CSS pixels (`float(svg.mm(210))` is 793.7), which on a
millimeter page are not the user units.

## Default units

Next to a length, a plain number (or unitless text such as `"5"`) is in user units; next to an
angle, it is in degrees. The result keeps the length's or angle's unit whichever side the number is
on, and comparisons and `==` read the number the same way:

```python
print(svg.inch(1) + 96, 96 + svg.inch(1))   # 2in 2in
print(svg.mm(10) > 5)                       # True: 10 mm is about 38 px
print(svg.inch(1) == 96)                    # True
print(svg.deg(10) + 5, svg.rad(1) + 90)     # 15deg 2.5708rad
print(svg.turn(0.5) == 180)                 # True
```

`svg.units.default(...)` changes those units. A length unit sets the length default, an angle unit
the angle default, and one of each sets both. Called on its own it applies to the whole process, in
every thread:

```python
svg.units.default("mm")           # plain numbers next to lengths are millimeters
print(svg.mm(10) + 5)             # 15mm
svg.units.default("rad")          # ... next to angles, radians
svg.units.default("mm", "rad")    # both at once
svg.units.default("", "deg")      # back to user units and degrees
print(svg.mm(10) == 10)           # False: 10 is user units again
```

As a context manager it applies inside the block only, in the current thread or async task, and the
previous units come back on exit, even after an error. Blocks nest, and an inner block that sets only
one kind keeps the outer block's other one:

```python
with svg.units.default("mm", "turn"):
    print(svg.cm(1) + 5, svg.mm(5) == 5, svg.deg(0) + 0.25)     # 1.5cm True 90deg
    with svg.units.default("in"):
        print(svg.mm(0) + 1, svg.deg(0) + 0.5)                  # 25.4mm 180deg: angles still count turns
print(svg.mm(5) == 5)                                           # False again: 5 is user units
```

Scaling is unchanged (`svg.mm(10) * 3`, `svg.mm(10) / 4`), a length and an angle never add, and
relative lengths (`em`, `ex`, `%`) take a plain number only when the default is that same unit. The
default covers arithmetic, ordering and `==` only: element coordinates and attributes keep reading
plain numbers as user units (which on a millimeter page, above, already means millimeters), and
rotations keep reading degrees.

Because `==` follows the default, lengths and angles cannot be dict keys or set members (hashing
them raises `TypeError`). Key by a plain number instead: `length.to("px").value` for a length,
`angle.degrees` for an angle.

## Relative lengths

`%`, `em` and `ex` resolve the way browsers resolve them. `em` and `ex` use the element's font size,
inherited from its parents (16 by default). A percentage resolves against the nearest viewport: the
document or nested `<svg>` around the element, by its `viewBox` size, else its `width` and `height`.
Widths and `x` take the viewport width, heights and `y` its height, and radii its normalized diagonal.

A detached element and the content of an auto-sized `Document()` have no viewport: the document is
sized from its content, so a percentage of it would be circular. There, a box that depends on a
percentage is `None`, the auto-size measures only the rest, and saving writes the percentage as
given. Reading a point or outline that needs the number (`center`, `fit`, `to_path`) raises
`svg.errors.RelativeLengthError`, which says how to fix it: add the element to a sized document, or
give absolute lengths.

```python
bar = svg.rect(0, 0, "50%", 10)
print(bar.width, bar.bbox)                   # 50%, None: no viewport yet
page = svg.Document(200, 100)
page.add(bar)
print(bar.bbox)                              # BBox(x=0.0, y=0.0, width=100.0, height=10.0)
label = svg.group(font_size=10).add(svg.rect(0, 0, "2em", "1ex"))
print(label.bbox.width)                      # 20.0
auto = svg.Document()
auto.rect(0, 0, "100%", "100%", fill="whitesmoke")
auto.circle(20, 20, 20)
print(auto.content_bbox())                   # the circle only; the backdrop fills the 40 by 40 page
svg.show(page, label, auto)
```

## Units in transforms and motion

Moves follow the same rule. `translate`, `place`, `align` offsets, `position` and the edge setters
(`left`, `top`, ...), `rotate`/`scale`/`skew` pivots given as points, and the motion presets
(`translate`, `place`, `slide_in`, `shake`, `bounce` and pivots of `animate.rotate` or
`animate.scale`) take lengths, which count in the page's unit: on a millimeter page `svg.mm(5)` moves
5 mm. A move made before the element joins the page is rescaled when it is added. A bare
`svg.Matrix.translate(svg.mm(5))` knows no page and converts as in SVG (96 user units per inch).

```python
page = svg.Document(100 * svg.mm, 50 * svg.mm)
label = svg.rect(0, 0, 20, 10, fill="teal").translate(svg.mm(5), svg.mm(5))  # not on the page yet
page.add(label)
print(label.matrix)                                # translate(5): five millimeters
page.circle(0, 0, 3, fill="tomato").place(svg.cm(5), svg.mm(25)).animate.slide_in(distance=svg.mm(30))
page
```

The everyday units are on `svg` itself: `px`, `pt`, `mm`, `cm`, `inch`, `em`, `percent`, `deg`, `rad` and
`turn`. Every unit, the rarer ones included, is in `svg.units`: `pc`, `q` (quarter millimeters, written `Q`),
`ex`, `grad`, and units SVG has no suffix for, written in the nearest SVG unit: `m`, `km`, `um`
(micrometers) and `nmi` (nautical miles) as millimeters; `ft`, `yd`, `mi`, `furlong` and `mil`
(thousandths of an inch) as inches. A unit on its own is one of itself, so `height=svg.inch` is one
inch and `svg.turn` is a full turn.

```python
print(svg.units.mi(2), svg.units.km(1.5), svg.units.pc(3))   # 126720in 1500000mm 3pc
print(svg.units.grad(100).to("deg"))                         # 90deg
```

`svg.length(value, unit)` and `svg.angle(value, unit)` take the unit as text, spelled short or in full
(`"mm"`, `"millimeters"`, `"inches"`, `"degrees"`, `"gon"`, `"turns"`, ...); output always uses the
short suffix. Text also takes units with no factory, written in the nearest unit: lengths `dm`, `dam`,
`hm`, `nm` and `twip` (a twentieth of a point), angles `arcmin` (`'`), `arcsec` (`"`), `mrad`, `urad`,
`nrad` and `right` (a right angle), each spelled short or in full (`"arcminutes"`, `"nanometers"`, ...).

```python
print(svg.length(1.2, "meters"), svg.length(2, "ft"), svg.Length.from_string("3 inches"))
print(svg.angle(0.25, "turns"), svg.angle(100, "gon").to("deg"), svg.Angle.from_string("30'"))
```

An unknown unit raises a `ValueError` that lists every unit it knows (`svg.Length("5 parsecs")`). A length's
`value` and `unit` are its parts, `absolute` says whether it converts without context (not `em`, `ex` or `%`),
and `to_user_units(units_per_inch=, font_size=, reference=)` resolves any length to a number yourself,
relative ones included: `svg.Length("2em").to_user_units(font_size=12)` is 24 and
`svg.Length("50%").to_user_units(reference=300)` is 150. An angle reads back as `degrees` or `radians`.

`em`, `ex` and `%` only combine with themselves, because converting them needs a font size or a
reference length. A length and an angle never add: `svg.mm(1) + svg.deg(1)` raises `TypeError`.
`dpi=` on raster exports sets pixels per inch (96 is `scale=1`).

## Calculating with units

Multiplying and dividing lengths and angles works like a math problem: the dimensions travel with the
numbers as powers of length and angle. A length times a length is an area (a `Quantity`), dividing
it by a length gives a length again, and a length over a length is a plain number. An attribute only
accepts the dimension it needs, so mistakes surface where the value is used:

```python
area = svg.mm(30) * svg.mm(20)               # 600mm², dimension length²
side = area / svg.mm(40)                     # 15mm, a Length again
ratio = svg.inch(1) / svg.mm(25.4)           # 1.0
spin = svg.deg(90) / svg.mm(10)              # length⁻¹·angle: turn per millimeter
print(area, side, ratio, spin * svg.mm(5))   # ... 45deg
box = svg.rect(0, 0, side, side, fill="seagreen")      # 15mm square
try:
    box.width = area
except TypeError as error:
    print(error)                             # width needs a length, got length²
tip = svg.mm(10) @ svg.deg(30)               # a Point: 10mm at 30 degrees from +x
box
```

Quantities keep the unit of the first length and angle in them, with the number in that unit:
`svg.mm(2) ** 2` is `4mm²` (`.value == 4`), and `svg.mm(3) * svg.cm(2)` is `60mm²`. Mixing a relative
length (`2em`, `50%`) with an absolute one raises `svg.errors.RelativeLengthError`, which says the length
needs an element to resolve against.

Lengths and angles also round and take remainders, keeping the left unit and converting the right:

```python
print(round(svg.mm(2.3456), 2), svg.mm(10) % svg.cm(0.3), svg.mm(10) // svg.cm(0.3))   # 2.35mm 1mm 3.0
print(divmod(svg.mm(10), svg.mm(3)), svg.mm(10) // 3, svg.deg(370) % svg.deg(360))     # (3.0, 1mm) 3mm 10deg
```

`length // length` is a whole number of times it fits, `length % length` the remainder, and a plain
number divides the length as in `length / number`.

A point read from an element counts lengths in that element's user units, so on `svg.Document(size="a4")`
(millimeter units) `rect.center + (svg.mm(1), svg.mm(1))` moves one unit; plain tuples of numbers stay
user units, and a point with no page converts at 96 per inch.

Angles have helpers for direction work. Positive angles turn from +x towards +y, clockwise on screen;
`direction="counterclockwise"` asks for the counter-clockwise way round:

```python
heading = svg.deg(350)
print(heading.difference(10), heading.difference(10, direction="counterclockwise"))   # 20deg, -340deg (shortest arc, then forced)
print(heading.interpolate(10, 0.5).wrap(), svg.deg(-90).wrap())   # 0deg, 270deg
print(svg.deg(30).sin(), svg.deg(100).clamp(0, 90), svg.deg(100).clamp(350, 20, circular=True))
print(svg.turn(0.25).arc_length(svg.mm(20)))            # 31.4159mm
```

## Arrays of lengths and angles

A unit applied to an array, list or tuple of numbers converts them all at once. Lengths come back as a
plain float numpy array in user units (pixels) and angles as degrees, the units every coordinate and
angle argument takes, so the result goes straight into points, polylines and batches:

```python
import numpy as np

xs = svg.mm(np.arange(0, 50, 10))            # array([ 0., 37.8, 75.6, ...]) in pixels
ys = np.array([0, 5, 0, 5, 0]) * svg.mm      # the same, written the other way round
zigzag = svg.polyline(np.column_stack([xs, ys]), fill="none", stroke="black")
dots = svg.batch.circles(xs, ys, 2).rotate(svg.turn([0, 0.1, 0.2, 0.3, 0.4]))
print(svg.inch([1, 2]), svg.rad([np.pi]))    # [ 96. 192.] [180.]
svg.show(zigzag, dots)
```

Single numbers still give a `Length` or `Angle`. `em`, `ex` and `percent` raise
`svg.errors.RelativeLengthError` for arrays, since they only resolve against an element.
