# PowerPoint

You will build: a three-slide launch deck for a new lava lamp with a drawing of the lamp, a diagram and an editable
equation, then open a deck made in PowerPoint.

Run it from this folder with ``python powerpoint.py``, or open ``powerpoint.ipynb``. Saving ``.pptx`` needs
the office extra: ``pip install "pysvgwriter[office]"``.

```python
import math

import svgwriter as svg
```

A slide is a document. The theme gives every slide the same look, and each shape stays editable in PowerPoint.
This one is the default theme with a white background, near-black ink, one pink accent and a big title.
`slide` returns the slide and its title, so the rest of the slide can be placed from the title. The
subtitle's `baseline_left` hangs from the title's: four tenths of the title size for its descenders, then a
subtitle line and a half, so every slide has the same spacing.

```python
WIDTH, HEIGHT, MARGIN = 480, 270, 36
INK, ACCENT = "#0b0f19", "#db2777"
THEME = svg.themes.get("default").replace(
    name="launch", palette={"background": "#ffffff", "surface": "#ffffff", "border": "#d1d5db",
                            "primary": INK, "foreground": INK, "accent": ACCENT},
    fonts={"sizes": {"title": 30, "subtitle": 12, "text": 13}})


def slide(title: str, subtitle: str, *, y: float = 64, size: float = 30,
          subtitle_size: float = 12) -> tuple[svg.Document, svg.Text]:
    """An empty slide with a bold title, *size* units tall, and a quiet subtitle under it.

    The subtitle hangs from the title's baseline, not its ink, so it sits the same distance under a title
    with descenders ("How Lumo works") as under one without ("The model").
    """
    doc = svg.Document(WIDTH, HEIGHT, theme=THEME)
    doc.rect(0, 0, WIDTH, HEIGHT).as_role("background")
    heading = doc.text(title, x=MARGIN, y=y, font_size=size).as_role("title")
    line = doc.text(subtitle).as_role("subtitle").update(font_size=subtitle_size)
    line.baseline_left = heading.baseline_left + (0, 0.4 * size + 1.5 * subtitle_size)
    return doc, heading
```

The cover is a product shot of the lamp, drawn the way you would describe it: a tapered glass body full of
colored liquid, a pool of wax at the bottom with blobs rising above it, a cap on top and a metal base under it.
`blob` makes each piece of wax a closed polygon through a few points and `smooth()` turns it into a flowing
outline; `round_corners` softens the glass. Gradients stay gradients in PowerPoint. The lamp stands on a dark
disc in the right half of the slide; the words make one column beside it, with a small pink line above the title.

```python
def blob(width: float, height: float, wobble: tuple[float, ...]) -> svg.Path:
    """A smooth closed outline *width* by *height*, each point pushed in or out by its share of *wobble*."""
    count = len(wobble)
    points = [((width / 2) * (1 + w) * math.cos(2 * math.pi * i / count),
               (height / 2) * (1 + w) * math.sin(2 * math.pi * i / count)) for i, w in enumerate(wobble)]
    return svg.polygon(points).smooth()


cover, name = slide("Meet Lumo.", "A lava lamp for slow evenings.", y=146, size=44, subtitle_size=18)
cover.text("NEW \N{MIDDLE DOT} SPRING 2027").as_role("text").update(
    fill=ACCENT, font_size=10, font_weight="bold", letter_spacing=1.5).above(name, gap=14, align="left")
METAL = svg.LinearGradient.horizontal("#94a3b8", "#f8fafc", "#64748b")
LIQUID = svg.LinearGradient.horizontal("#4c1d95", "#a855f7", "#4c1d95")
WAX = svg.RadialGradient(svg.Stop(0, "#fde047"), svg.Stop(0.5, "#f97316"), svg.Stop(1, "#dc2626"))
stage = cover.circle(88, fill=svg.RadialGradient(svg.Stop(0, "#3b2a6b"), svg.Stop(1, "#1e1b4b"))).place(cover.view_box.width * 0.8, cover.view_box.height / 2)
glass = cover.add(svg.polygon([(-19, 0), (19, 0), (36, 110), (-36, 110)], fill=LIQUID).round_corners(10))
glass.align(stage)
pool = cover.add(blob(60, 26, (0, 0.05, -0.1, 0.05, 0, 0.1, -0.05, 0.05)).update(fill=WAX))
pool.align(glass, "bottom_center", offset=(0, -4))
rising = cover.add(blob(22, 29, (0.05, -0.1, 0.1, 0, -0.05, 0.1)).update(fill=WAX)).above(pool, gap=-6)
for scale, drift, gap in ((0.8, -12, 10), (0.45, 10, 6)):
    rising = cover.add(blob(22 * scale, 29 * scale, (0, 0.1, -0.1, 0.05, 0.1, -0.05)).update(fill=WAX)).above(
        rising, gap=gap).translate(drift)
cover.add(svg.polygon([(-3, 0), (3, 0), (6, 62), (2, 66)], fill="#ffffff", opacity=0.3).smooth()).align(
    glass, "top_left", offset=(14, 10))
cap = cover.add(svg.polygon([(-21, 0), (21, 0), (16, -22), (-16, -22)], fill=METAL, stroke="#475569",
                            stroke_width=1).round_corners(5)).above(glass, gap=-1)
base = cover.add(svg.polygon([(-30, 0), (30, 0), (44, 46), (-44, 46)], fill=METAL, stroke="#475569",
                             stroke_width=1).round_corners(6)).below(glass, gap=-1)
cover.rect(width=38, height=4, rx=2, fill="#334155").align(base, "bottom_center", offset=(0, -8))
cover
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 1 of PowerPoint" width="480"></p>

A diagram slide: cards, labels and arrows from the theme roles. The first card sits 48 units under the
title, each next card 36 units right of the one before. The number sits 14 units inside each card's top left
corner; the step's `baseline_left` sits 18 units above the card's bottom edge, so steps with and without
descenders ("warm up", "rise") line up. Each arrow joins one card's right side to the next card's left side.

```python
flow, heading = slide("How Lumo works", "Each step is a native shape")
previous = None
for index, label in enumerate(("warm up", "rise", "cool and sink")):
    card = flow.rect(width=112, height=80, rx=10).as_role("box")
    if previous is None:
        card.below(heading, gap=48, align="left")
    else:
        card.right_of(previous, gap=36)
        flow += svg.paths.arrow(previous.center_right + (8, 0), card.center_left - (8, 0), head=6)
    flow.text(f"0{index + 1}").as_role("title").update(fill=ACCENT, font_size=20).align(
        card, "top_left", offset=(14, 14))
    step = flow.text(label).as_role("text")
    step.baseline_left = card.bottom_left + (14, -18)
    previous = card
flow
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 2 of PowerPoint" width="480"></p>

A formula from `svg.latex` becomes a real PowerPoint equation you can still edit. It sits under the subtitle,
centered in the slide, with a one-line caption under it.

```python
math_slide, heading = slide("Why the wax rises", "An editable equation")
formula = svg.latex(r"F = \left(\rho_{\mathrm{liquid}} - \rho_{\mathrm{wax}}\right) V g", display=True)
shape = math_slide.add(formula.scale(3)).below(heading, gap=56)
shape.place(math_slide.view_box.width / 2, shape.center[1])
math_slide.text("Warm wax is less dense than the liquid, so the force points up.").as_role("text").below(
    shape, gap=24, align="center")
math_slide
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 3 of PowerPoint" width="480"></p>

A list of documents saves as one slide each, and `Document.open_all` reads every slide back. Side by side,
in a `Grid` from module 6, the shapes come back as drawn; the equation, a PowerPoint equation now, comes
back as a typeset formula again. The same slides save to any other format too: as TikZ, each one is a
picture for a LaTeX paper.

```python
DECK = [cover, flow, math_slide]
svg.Document.save_all(DECK, "03_powerpoint.pptx")
for number, page in enumerate(DECK, start=1):
    page.save(f"03_slide{number}.tikz")
slides = svg.Document.open_all("03_powerpoint.pptx")


def picture(page: svg.Document, caption: str) -> svg.VStack:
    """A slide with a caption under it."""
    return svg.VStack(page, svg.text(caption, font_size=14, fill="#6b7280"), gap=8, align="center")


cells = []
for made, back in zip(DECK[1:], slides[1:], strict=True):  # the diagram and the equation slides
    cells += [picture(made, "SVG"), picture(back, "PowerPoint, read back")]
compare = svg.Document()
compare += svg.Grid(*cells, columns=2, gap=16, padding=16, fill="#e5e7eb")
compare.save("03_powerpoint.svg")
compare
```

```text
C:\Users\josue\AppData\Local\Temp\ipykernel_74920\4117537291.py:4: ExportLossWarning: tikz: 4 gradients reduced to TikZ shadings (two or three evenly spaced colors)
  page.save(f"03_slide{number}.tikz")
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 4 of PowerPoint" width="480"></p>

## A deck made in PowerPoint

`assets/quarterly.pptx` was made in PowerPoint. Each slide opens as a drawing you can edit.
Next: [10.4 Import](../04_import/) opens SVG, PDF and PowerPoint files made elsewhere.

```python
quarterly = svg.Document.open_all("assets/quarterly.pptx")
print(len(quarterly), "slide(s) in quarterly.pptx")
quarterly[0]
```

```text
1 slide(s) in quarterly.pptx
```

<p align="center"><img src="outputs/13-1.svg" alt="Figure 5 of PowerPoint" width="480"></p>
