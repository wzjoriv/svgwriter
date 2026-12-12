# PowerPoint

You will build: a three-slide product launch deck with a product drawing, a diagram and an editable
equation, then open a deck made in PowerPoint.

Run it from this folder with ``python powerpoint.py``, or open ``powerpoint.ipynb``. Saving ``.pptx`` needs
the office extra: ``pip install "pysvgwriter[office]"``.

```python
import svgwriter as svg
```

A slide is a document. The theme gives every slide the same look, and each shape stays editable in PowerPoint.
This one is the light theme with a warm paper background, near-black ink, one orange accent and a big title.

```python
WIDTH, HEIGHT, MARGIN = 480, 270, 36
THEME = svg.themes.get("light").replace(
    name="launch", palette={"background": "#f5f4f0", "surface": "#ffffff", "border": "#d6d3cb",
                            "primary": "#0b0f19", "foreground": "#0b0f19", "accent": "#e04e12"},
    fonts={"sizes": {"title": 30, "subtitle": 12, "text": 13}})


def slide(title: str, subtitle: str, *, y: float = 64, size: float = 30,
          subtitle_size: float = 12) -> svg.Document:
    """An empty slide with a bold title, *size* units tall, and a quiet subtitle 12 units under it."""
    doc = svg.Document(WIDTH, HEIGHT, theme=THEME)
    doc.rect(0, 0, WIDTH, HEIGHT).as_role("background")
    heading = doc.text(title, x=MARGIN, y=y, font_size=size).as_role("title")
    doc.text(subtitle).as_role("subtitle").update(font_size=subtitle_size).below(heading, gap=12, align="left")
    return doc
```

The cover is a product shot, drawn with shapes: a speaker made of a rounded body, a glowing ring and a soft
shadow, all painted with gradients, on a pale disc. Gradients stay gradients in PowerPoint. The words make
one column beside it: a small orange line above the title, the title, and the tagline as its subtitle.

```python
cover = slide("Meet Halo.", "Sound you can see.", y=146, size=44, subtitle_size=18)
cover.text("LAUNCH REVIEW \N{MIDDLE DOT} SPRING 2026", x=MARGIN, y=96).as_role("text").update(
    fill="#e04e12", font_size=10, font_weight="bold", letter_spacing=1.5)
cover.circle(360, 135, 96, fill="#ebe8e1")
cover.ellipse(360, 234, 70, 9, fill=svg.RadialGradient(svg.Stop(0, "#0b0f19", 0.4), svg.Stop(1, "#0b0f19", 0)))
cover.rect(310, 66, 100, 168, rx=44, fill=svg.LinearGradient.horizontal("#1b1f29", "#4a5161", "#14171f"))
cover.rect(320, 96, 10, 110, rx=5, fill=svg.LinearGradient.vertical("white", "#1b1f29"), opacity=0.25)
cover.ellipse(360, 80, 30, 6, fill="none", stroke="#e04e12", stroke_width=3)
cover.circle(360, 214, 2.5, fill="#e04e12")
cover
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="480"></p>

A diagram slide: cards, labels and arrows from the theme roles. The labels sit 14 units inside each card's
corners and each arrow joins one card's right side to the next card's left side.

```python
flow = slide("How Halo listens", "Each step is a native shape")
previous = None
for index, label in enumerate(("hear", "think", "answer")):
    card = flow.rect(MARGIN + index * 148, 130, 112, 80, rx=10).as_role("box")
    number = flow.text(f"0{index + 1}").as_role("title").update(fill="#e04e12", font_size=20)
    number.top_left = card.top_left + (14, 14)
    flow.text(label).as_role("text").bottom_left = card.bottom_left + (14, -14)
    if previous is not None:
        flow += svg.paths.arrow(previous.center_right + (8, 0), card.center_left - (8, 0), head=6)
    previous = card
flow
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="480"></p>

A formula from `svg.latex` becomes a real PowerPoint equation you can still edit.

```python
math = slide("The model", "An editable equation")
formula = svg.latex(r"\hat{y} = \sigma\left(\sum_{i=1}^{n} w_i x_i + b\right)", display=True)
math.add(formula.scale(2).place(WIDTH / 2, 170))
math
```

<p align="center"><img src="outputs/09-1.svg" alt="Output of cell 9" width="480"></p>

A list of documents saves as one slide each, and `Document.open_all` reads every slide back. Side by side,
in a `Grid` from module 6, the shapes come back as drawn; the equation, a PowerPoint equation now, comes
back as a typeset formula again.

```python
DECK = [cover, flow, math]
svg.export.save(DECK, "03_powerpoint.pptx")
slides = svg.Document.open_all("03_powerpoint.pptx")


def picture(page: svg.Document, caption: str) -> svg.VStack:
    """A slide as pixels with a caption under it."""
    return svg.VStack(svg.Image(page.rasterize(scale=2), width=WIDTH, height=HEIGHT),
                      svg.text(caption, font_size=14, fill="#6b7280"), gap=8, align="center")


cells = []
for made, back in zip(DECK[1:], slides[1:], strict=True):  # the diagram and the equation slides
    cells += [picture(made, "SVG"), picture(back, "PowerPoint, read back")]
compare = svg.Document()
compare += svg.Grid(*cells, columns=2, gap=16, padding=16, fill="#d6d3cb")
compare.save("03_powerpoint.svg")
compare
```

<p align="center"><img src="outputs/11-1.png" alt="Output of cell 11" width="480"></p>

## A deck made in PowerPoint

`assets/quarterly.pptx` was made in PowerPoint. Each slide opens as a drawing you can edit.
Next: [8.4 Math and diagrams](../04_math_and_diagrams/) adds formulas and diagrams.

```python
quarterly = svg.Document.open_all("assets/quarterly.pptx")
print(len(quarterly), "slide(s) in quarterly.pptx")
quarterly[0]
```

```text
1 slide(s) in quarterly.pptx
```

<p align="center"><img src="outputs/13-1.svg" alt="Output of cell 13" width="480"></p>
