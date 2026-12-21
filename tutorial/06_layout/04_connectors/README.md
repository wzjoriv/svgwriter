# Connectors

You will build: a small process flowchart of boxes and a decision, joined by straight, elbow and curved
arrows with labels, that stays joined when a box moves.

Run it from this folder with ``python connectors.py``, or open ``connectors.ipynb``.

```python
import svgwriter as svg
```

In [6.3 Shared definitions](../03_shared_definitions/) the arrows ran between points read
from the boxes, so moving a box left its arrows behind. Give `doc.line` two elements instead of two points
and it joins them: the line leaves each one where it faces the other, and follows when either moves.

```python
INK = "#334155"
ARROW = {"stroke": INK, "stroke_width": 2, "fill": "none", "marker_end": "arrow"}
doc = svg.Document(320, 120)
doc.rect(0, 0, 320, 120, fill="#f8fafc")
a = doc.rect(20, 40, 70, 40, rx=8, fill="#bae6fd")
b = doc.circle(250, 60, 24, fill="#fde68a")
wire = doc.line(a, b, **ARROW)
doc
```

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of Connectors" width="320"></p>

Move the circle. The line is drawn again the next time the document is shown or saved, still ending on the
circle's outline.

```python
b.translate(0, 30)
doc
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 2 of Connectors" width="320"></p>

`doc.path(a, b, kind=...)` draws the other kinds: `"elbow"` (the default) runs across and down with
right-angle turns, `"curved"` bends smoothly, leaving each end straight out. `start=` and `end=` pick the
side, with the point names from [1.4 Alignment](../../01_basics/04_alignment/): `"top"`,
`"right"`, `"bottom_left"`, ...

```python
kinds = svg.Document(320, 150)
kinds.rect(0, 0, 320, 150, fill="#f8fafc")
left = kinds.rect(20, 20, 70, 36, rx=8, fill="#bae6fd")
right = kinds.rect(230, 94, 70, 36, rx=8, fill="#bae6fd")
kinds.path(left, right, **ARROW)
kinds.path(left, right, kind="curved", **ARROW, stroke_dasharray="5 4")
kinds.path(left, right, start="bottom", end="left", **ARROW, opacity=0.5)
kinds
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 3 of Connectors" width="320"></p>

Now a process: fill in a form, check it, and either send it or go back and fix it. `step` makes a box with
its words on it, and the decision is a diamond. `below` and `right_of` place them as you would say it.

```python
FONT = "Arial, Helvetica, sans-serif"


def step(words: str, *, fill: str = "#e0f2fe", round_ends: bool = False) -> svg.VStack:
    """A box that sizes itself to its words; with round ends for start and finish."""
    return svg.VStack(svg.text(words, font_size=14, fill="#0c4a6e", font_family=FONT), padding=(10, 16),
                      fill=fill, stroke="#0369a1", stroke_width=1.5, corner_radius=20 if round_ends else 6)


def decision(words: str) -> svg.Group:
    """A diamond with its question in the middle."""
    shape = svg.polygon([(70, 0), (140, 40), (70, 80), (0, 40)], fill="#fef3c7", stroke="#b45309",
                        stroke_width=1.5)
    question = svg.text(words, font_size=14, fill="#78350f", font_family=FONT)
    question.center = shape.center
    return svg.group(shape, question)


chart = svg.Document(520, 420)
chart.rect(0, 0, 520, 420, fill="#f8fafc")
begin = chart.add(step("Start", fill="#dcfce7", round_ends=True)).place(150, 24, at="top_center")
form = chart.add(step("Fill in the form")).below(begin, gap=36)
check = chart.add(decision("Complete?")).below(form, gap=36)
send = chart.add(step("Send it")).right_of(check, gap=70)
done = chart.add(step("Done", fill="#dcfce7", round_ends=True)).below(send, gap=40)
fix = chart.add(step("Fix the gaps", fill="#fee2e2")).below(check, gap=40)
chart
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 4 of Connectors" width="480"></p>

Join them. Straight arrows run down the main line, an elbow leaves the diamond's right corner for "yes", and
a curve loops back from "Fix the gaps" to the form, leaving and entering on the left. `label=` sets a word
beside the middle of an arrow.

```python
chart.line(begin, form, **ARROW)
chart.line(form, check, **ARROW)
chart.path(check, send, start="right", label="yes", **ARROW)
chart.line(check, fix, label="no", **ARROW)
chart.line(send, done, **ARROW)
chart.path(fix, form, kind="curved", start="left", end="left", **ARROW)
chart
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 5 of Connectors" width="480"></p>

The page needs room for a note, so move "Send it" and "Done" to the right. Every arrow touching them follows,
and so do their labels. `keep=True` makes a placement follow too: "Done" was placed below "Send it" once,
so it stays where it was put; placed with `keep=True` it moves along.

```python
done.below(send, gap=40, keep=True)
send.translate(60, 0)
chart
```

<p align="center"><img src="outputs/13-1.svg" alt="Figure 6 of Connectors" width="480"></p>

A callout's tail can point at an element the same way, with `target=`, and stays pointed when either moves.

```python
note = chart.add(svg.Callout("Checked by hand", font_size=12, font_family=FONT, stroke=INK, target=fix))
note.place(240, fix.bbox.bottom + 16, at="top_left")
chart
```

<p align="center"><img src="outputs/15-1.svg" alt="Figure 7 of Connectors" width="480"></p>

Save the flowchart. The arrows stay attached in Inkscape too, and PowerPoint export makes native connectors.
Next: [6.5 Project: dashboard card](../05_project_dashboard/) puts this module together in a
dashboard card.

```python
chart.save("04_flowchart.svg")
```
