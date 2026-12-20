# Shared definitions

You will build: a small flowchart whose arrows and box gradients are written once in the file and shared by
every shape that uses them.

Run it from this folder with ``python shared_definitions.py``, or open ``shared_definitions.ipynb``.

```python
import svgwriter as svg
```

Arrow heads, gradients and patterns are *definitions*: SVG writes them once in a `<defs>` block and shapes
point at them. `marker_end="arrow"` puts a ready-made arrow head on the end of a line.

```python
FONT = "Arial, Helvetica, sans-serif"
INK = "#334155"
doc = svg.Document(300, 80)
doc.rect(0, 0, 300, 80, fill="#f8fafc")
doc.line(20, 40, 140, 40, stroke=INK, stroke_width=2, marker_end="arrow")
doc.line(160, 40, 280, 40, stroke=INK, stroke_width=2, marker_start="dot", marker_end="open_arrow")
doc
```

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of Shared definitions" width="300"></p>

Ten lines with the same arrow still write one arrow definition: svgwriter notices they are equal and shares
it. `to_string()` shows the file, so you can count.

```python
fan = svg.Document(300, 160)
fan.rect(0, 0, 300, 160, fill="#f8fafc")
for index in range(10):
    fan.line(30, 80, 270, 10 + index * 15.5, stroke=INK, stroke_width=1.5, marker_end="arrow")
print(fan.to_string().count("<marker"), "arrow definition for 10 arrows")
fan
```

```text
1 arrow definition for 10 arrows
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 2 of Shared definitions" width="300"></p>

The same goes for gradients: every box below gets its own `LinearGradient`, made fresh each time, but
equal gradients are written once. The boxes are placed as you would say it: Sketch right of Idea, Draw right
of Sketch, Review under Sketch and Ship under Draw.

```python
def box(label: str) -> svg.Group:
    """A rounded box with a soft gradient and a centered label."""
    shape = svg.rect(width=100, height=44, rx=10, stroke="#0369a1", stroke_width=1.5,
                     fill=svg.LinearGradient.vertical("#e0f2fe", "#bae6fd"))
    words = svg.text(label, font_size=14, fill="#0c4a6e", font_family=FONT)
    words.center = shape.center
    return svg.group(shape, words)


chart = svg.Document(460, 180)
page = chart.rect(0, 0, 460, 180, fill="#f8fafc")
boxes = {name: chart.add(box(name)) for name in ("Idea", "Sketch", "Draw", "Review", "Ship")}
boxes["Idea"].align(page, "top_left", offset=(20, 20))
boxes["Sketch"].right_of(boxes["Idea"], gap=60)
boxes["Draw"].right_of(boxes["Sketch"], gap=60)
boxes["Review"].below(boxes["Sketch"], gap=46)
boxes["Ship"].below(boxes["Draw"], gap=46)
chart
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 3 of Shared definitions" width="460"></p>

Join the boxes with arrows from side to side, using the points you met in module 1.

```python
def join(start: str, end: str) -> None:
    """An arrow from box *start* to box *end*."""
    a, b = boxes[start], boxes[end]
    if abs(a.center.y - b.center.y) < 1:
        chart.line(a.center_right, b.center_left, stroke=INK, stroke_width=2, marker_end="arrow")
    else:
        chart.line(a.bottom_center, b.top_center, stroke=INK, stroke_width=2, marker_end="arrow")


for start, end in (("Idea", "Sketch"), ("Sketch", "Draw"), ("Sketch", "Review"), ("Review", "Ship")):
    join(start, end)
text = chart.to_string()
print(text.count("<linearGradient"), "gradient and", text.count("<marker"), "arrow for 5 boxes and 4 arrows")
chart
```

```text
1 gradient and 1 arrow for 5 boxes and 4 arrows
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 4 of Shared definitions" width="460"></p>

Save the chart. Next: [6.4 Connectors](../04_connectors/) joins boxes with arrows that follow them
when they move.

```python
chart.save("03_flowchart.svg")
```
