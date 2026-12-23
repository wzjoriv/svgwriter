# PowerPoint

You will build: a three-slide launch deck for a toy robot with a drawing of the toy, a diagram and an editable
equation, then open a deck made in PowerPoint.

Run it from this folder with ``python powerpoint.py``, or open ``powerpoint.ipynb``. Saving ``.pptx`` needs
the office extra: ``pip install "pysvgwriter[office]"``.

```python
import svgwriter as svg
```

A slide is a document. The theme gives every slide the same look, and each shape stays editable in PowerPoint.
This one is the default theme with a white background, near-black ink, one blue accent and a big title.
`slide` returns the slide and its title, so the rest of the slide can be placed from the title. The
subtitle's `baseline_left` hangs from the title's: four tenths of the title size for its descenders, then a
subtitle line and a half, so every slide has the same spacing.

```python
WIDTH, HEIGHT, MARGIN = 480, 270, 36
INK, ACCENT = "#0b0f19", "#2563eb"
THEME = svg.themes.get("default").replace(
    name="launch", palette={"background": "#ffffff", "surface": "#ffffff", "border": "#d1d5db",
                            "primary": INK, "foreground": INK, "accent": ACCENT},
    fonts={"sizes": {"title": 30, "subtitle": 12, "text": 13}})


def slide(title: str, subtitle: str, *, y: float = 64, size: float = 30,
          subtitle_size: float = 12) -> tuple[svg.Document, svg.Text]:
    """An empty slide with a bold title, *size* units tall, and a quiet subtitle under it.

    The subtitle hangs from the title's baseline, not its ink, so it sits the same distance under a title
    with descenders ("How Pip dances") as under one without ("The model").
    """
    doc = svg.Document(WIDTH, HEIGHT, theme=THEME)
    doc.rect(0, 0, WIDTH, HEIGHT).as_role("background")
    heading = doc.text(title, x=MARGIN, y=y, font_size=size).as_role("title")
    line = doc.text(subtitle).as_role("subtitle").update(font_size=subtitle_size)
    line.baseline_left = heading.baseline_left + (0, 0.4 * size + 1.5 * subtitle_size)
    return doc, heading
```

The cover is a product shot of a wind-up toy robot, drawn with shapes and built the way you would describe
it: a head on top of the body, two eyes and a smile inside the head, an antenna on top of the head, an arm on
each side of the body, two feet under it and a dial on its belly. Gradients stay gradients in
PowerPoint. The robot stands on a pale disc in the right half of the slide; the words make one column
beside it, with a small blue line above the title.

```python
cover, name = slide("Meet Pip.", "A wind-up robot that dances.", y=146, size=44, subtitle_size=18)
cover.text("LAUNCH REVIEW \N{MIDDLE DOT} SPRING 2026").as_role("text").update(
    fill=ACCENT, font_size=10, font_weight="bold", letter_spacing=1.5).above(name, gap=14, align="left")
METAL = svg.LinearGradient.horizontal("#cbd5e1", "#f8fafc", "#94a3b8")
stage = cover.circle(88, fill="#f1f5f9").place(WIDTH * 0.78, HEIGHT / 2)
body = cover.rect(width=76, height=64, rx=12, fill=svg.LinearGradient.vertical("#f87171", "#b91c1c"))
body.align(stage, "center", offset=(0, 30))
head = cover.rect(width=64, height=50, rx=14, fill=METAL, stroke="#64748b", stroke_width=1.5).above(body, gap=4)
for side in (-1, 1):
    cover.circle(7, fill=INK).align(head, offset=(side * 14, -5))
    cover.rect(width=14, height=42, rx=7, fill=METAL, stroke="#64748b", stroke_width=1.5).align(
        body, "top_right" if side < 0 else "top_left", to="top_left" if side < 0 else "top_right",
        offset=(side * 4, 6))
    cover.rect(width=26, height=12, rx=6, fill="#334155").below(body, gap=2, align="left" if side < 0 else "right")
cover.rect(width=22, height=4, rx=2, fill=INK).align(head, "bottom_center", offset=(0, -10))
antenna = cover.rect(width=4, height=14, fill="#64748b").above(head)
cover.circle(6, fill=ACCENT).above(antenna)
cover.circle(10, fill="#facc15", stroke="#a16207", stroke_width=2).align(body)
cover
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 1 of PowerPoint" width="480"></p>

A diagram slide: cards, labels and arrows from the theme roles. The first card sits 40 units under the
title, each next card 36 units right of the one before; the number and the step sit 14 units inside each
card's corners, and each arrow joins one card's right side to the next card's left side.

```python
flow, heading = slide("How Pip dances", "Each step is a native shape")
previous = None
for index, label in enumerate(("listen", "count", "dance")):
    card = flow.rect(width=112, height=80, rx=10).as_role("box")
    if previous is None:
        card.below(heading, gap=48, align="left")
    else:
        card.right_of(previous, gap=36)
        flow += svg.paths.arrow(previous.center_right + (8, 0), card.center_left - (8, 0), head=6)
    flow.text(f"0{index + 1}").as_role("title").update(fill=ACCENT, font_size=20).align(
        card, "top_left", offset=(14, 14))
    flow.text(label).as_role("text").align(card, "bottom_left", offset=(14, -14))
    previous = card
flow
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 2 of PowerPoint" width="480"></p>

A formula from `svg.latex` becomes a real PowerPoint equation you can still edit. It is centered in the
space under the subtitle.

```python
math, heading = slide("The model", "An editable equation")
formula = svg.latex(r"\hat{y} = \sigma\left(\sum_{i=1}^{n} w_i x_i + b\right)", display=True)
math.add(formula.scale(2)).place(WIDTH / 2, 170)
math
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 3 of PowerPoint" width="480"></p>

A list of documents saves as one slide each, and `Document.open_all` reads every slide back. Side by side,
in a `Grid` from module 6, the shapes come back as drawn; the equation, a PowerPoint equation now, comes
back as a typeset formula again. The same slides save to any other format too: as TikZ, each one is a
picture for a LaTeX paper.

```python
DECK = [cover, flow, math]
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
