# PowerPoint

You will build: a three-slide quarterly review deck with a diagram and an editable equation, then open a deck
made in PowerPoint.

Run it from this folder with ``python powerpoint.py``, or open ``powerpoint.ipynb``. Saving ``.pptx`` needs
the office extra: ``pip install "pysvgwriter[office]"``.

```python
import svgwriter as svg
```

A slide is a document. The theme gives every slide the same look, and each shape stays editable in PowerPoint.

```python
WIDTH, HEIGHT = 480, 270
THEME = "light"


def slide(title: str, subtitle: str) -> svg.Document:
    """An empty slide with a title and a subtitle."""
    doc = svg.Document(WIDTH, HEIGHT, theme=THEME)
    doc.rect(0, 0, WIDTH, HEIGHT).as_role("background")
    doc.rect(0, 0, 8, HEIGHT).as_role("shape")
    doc.text(title, x=32, y=52).as_role("title")
    doc.text(subtitle, x=32, y=76).as_role("caption")
    return doc


cover = slide("Quarterly review", "Made with svgwriter")
cover += svg.paths.star(420, 200, 36, 16)
for index in range(3):
    cover += svg.paths.dot(36 + index * 18, 236, 5)
cover
```

<p align="center"><img src="outputs/03-1.svg" alt="Output of cell 3" width="480"></p>

A diagram slide: boxes, labels and arrows from the theme roles.

```python
flow = slide("Pipeline", "Each step is a native shape")
for index, label in enumerate(("collect", "model", "report")):
    x = 40 + index * 150
    flow.rect(x, 130, 110, 60, rx=10).as_role("box")
    flow.text(label, x=x + 55, y=166, text_anchor="middle").as_role("text")
    if index:
        flow += svg.paths.arrow(x - 36, 160, x - 4, 160, head=7)
flow
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="480"></p>

A formula from `svg.latex` becomes a real PowerPoint equation you can still edit.

```python
math = slide("The model", "An editable equation")
formula = svg.latex(r"\hat{y} = \sigma\left(\sum_{i=1}^{n} w_i x_i + b\right)", display=True)
math.add(formula.scale(2).place(WIDTH / 2, 170))
math
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="480"></p>

A list of documents saves as one slide each, and `Document.open_all` reads every slide back. Side by side,
in a `Grid` from module 6, the shapes come back as drawn; the equation, a PowerPoint equation now, comes
back as its plain text.

```python
DECK = [cover, flow, math]
svg.export.save(DECK, "03_powerpoint.pptx")
slides = svg.Document.open_all("03_powerpoint.pptx")


def picture(page: svg.Document, caption: str) -> svg.VStack:
    """A slide as pixels with a caption under it."""
    return svg.VStack(svg.Image(page.rasterize(scale=2), width=WIDTH, height=HEIGHT),
                      svg.text(caption, font_size=14, fill="#475569"), gap=8, align="center")


cells = []
for made, back in zip(DECK[1:], slides[1:], strict=True):  # the diagram and the equation slides
    cells += [picture(made, "SVG"), picture(back, "PowerPoint, read back")]
compare = svg.Document()
compare += svg.Grid(*cells, columns=2, gap=16, padding=16, background=svg.rect(0, 0, 1, 1, fill="#e2e8f0"))
compare.save("03_powerpoint.svg")
compare
```

<p align="center"><img src="outputs/09-1.png" alt="Output of cell 9" width="480"></p>

## A deck made in PowerPoint

`quarterly.pptx`, beside this example, was made in PowerPoint. Each slide opens as a drawing you can edit.
Next: [8.4 Math and diagrams](../04_math_and_diagrams/) adds formulas and diagrams.

```python
quarterly = svg.Document.open_all("quarterly.pptx")
print(len(quarterly), "slide(s) in quarterly.pptx")
quarterly[0]
```

```text
1 slide(s) in quarterly.pptx
```

<p align="center"><img src="outputs/11-1.svg" alt="Output of cell 11" width="480"></p>
