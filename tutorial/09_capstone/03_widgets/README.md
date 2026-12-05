# Widgets

You will build: a playing card with buttons for rank and suit, sliders for colour and corners and a glow
switch, plus a still per suit and an animation that sweeps through the settings.

Run it from this folder with ``python widgets.py``, or open ``widgets.ipynb`` to use the controls.

```python
import svgwriter as svg
```

The card is an ordinary function. `@svg.widgets.controls` names a control for each setting: buttons
(`Segmented`), `Slider`s and a `Toggle`. Calling the function directly still works.

```python
SUITS = {"♠": "#1f2937", "♥": "#dc2626", "♦": "#dc2626", "♣": "#1f2937"}
WIDTH, HEIGHT, MARGIN = 150, 210, 12


@svg.widgets.controls(
    rank=svg.widgets.Segmented(["A", "K", "Q", "J"]),
    suit=svg.widgets.Segmented(list(SUITS)),
    hue=svg.widgets.Slider(0, 360, step=1, format="{:.0f}°"),
    radius=svg.widgets.Slider(0, 24, step=0.5, label="corner radius"),
    glow=svg.widgets.Toggle(label="glow"),
)
def card(rank: str = "A", suit: str = "♠", hue: float = 220, radius: float = 12, glow: bool = False) -> svg.Document:
    """A playing card on a tinted face with a border in *hue*."""
    doc = svg.Document(WIDTH + 2 * MARGIN, HEIGHT + 2 * MARGIN)
    accent = svg.Color.from_hsl(hue, 0.7, 0.45)
    face = doc.rect(MARGIN, MARGIN, WIDTH, HEIGHT, rx=radius, fill=svg.Color.from_hsl(hue, 0.6, 0.96),
                    stroke=accent, stroke_width=3)
    if glow:
        face.filter = svg.filters.glow(6)
    doc.rect(MARGIN + 8, MARGIN + 8, WIDTH - 16, HEIGHT - 16, rx=max(radius - 6, 0), fill="none",
             stroke=accent, stroke_width=1, stroke_dasharray="4 3")
    ink = SUITS[suit]
    centre_x, centre_y = MARGIN + WIDTH / 2, MARGIN + HEIGHT / 2
    doc.text(suit, x=centre_x, y=centre_y + 26, font_size=76, text_anchor="middle", fill=ink)
    for turn in (0, 180):
        with doc.group(transform=f"rotate({turn} {centre_x} {centre_y})", fill=ink, text_anchor="middle"):
            doc.text(rank, x=MARGIN + 20, y=MARGIN + 30, font_size=22, font_weight="bold")
            doc.text(suit, x=MARGIN + 20, y=MARGIN + 50, font_size=18)
    return doc


card(rank="Q", suit="♥", hue=330, glow=True).save("03_card.svg")
card()
```

<p align="center"><img src="outputs/03-1.svg" alt="Output of cell 3" width="174"></p>

In a notebook, `svg.explore(card)` shows the controls beside the card (`pip install "pysvgwriter[widget]"`).
`.code()` gives the call for the current settings, to paste into a script.

```python
view = svg.explore(card)
view.update(rank="K", suit="♦", hue=40, radius=4)
view.code()
```

```text
Controls for rank, suit, hue, corner radius, glow; they appear while the notebook runs.
```

```text
"card(rank='K', suit='♦', hue=40.0, radius=4.0, glow=False)"
```

One still per suit: the controls are only parameters, so the states are plain calls.

```python
step = WIDTH + 2 * MARGIN
suits = svg.Document(len(SUITS) * step, HEIGHT + 2 * MARGIN)
for index, (rank, suit, hue) in enumerate(zip("AKQJ", SUITS, (220, 350, 30, 140), strict=True)):
    face = card(rank=rank, suit=suit, hue=hue, radius=6 * index).root
    face.x = index * step
    suits += face
suits.save("03_suits.svg")
suits
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="480"></p>

`svg.sweep` turns settings into an animation: a `(start, end)` pair glides, a list steps through its values.
It saves as an animated SVG or a GIF.

```python
sweep = svg.sweep(card, hue=(0, 360), radius=(0, 24), suit=list(SUITS), duration=4, fps=12, ease="ease-in-out")
sweep.save("03_card_sweep.svg")
sweep.save("03_card_sweep.gif")
sweep
```

<p align="center"><img src="outputs/09-1.svg" alt="Output of cell 9" width="174"></p>

A sweep works on any function that has controls, so a wider picture is one more function: a fanned hand
of three cards that share the suit, the corner radius and the hue, each card a little further round the colour wheel.

```python
OVERLAP = 120


@svg.widgets.controls(
    suit=svg.widgets.Segmented(list(SUITS)),
    hue=svg.widgets.Slider(0, 360, step=1, format="{:.0f}°"),
    radius=svg.widgets.Slider(0, 24, step=0.5, label="corner radius"),
)
def hand(suit: str = "♠", hue: float = 220, radius: float = 12) -> svg.Document:
    """Three cards, a rank each, overlapping from left to right."""
    doc = svg.Document(WIDTH + 2 * MARGIN + 2 * OVERLAP, HEIGHT + 2 * MARGIN)
    for index, rank in enumerate("AKQ"):
        face = card(rank=rank, suit=suit, hue=(hue + 40 * index) % 360, radius=radius).root
        face.x = index * OVERLAP
        doc += face
    return doc


svg.sweep(hand, hue=(0, 360), radius=(0, 24), suit=list(SUITS), duration=4, fps=12, ease="ease-in-out").save(
    "03_hand_sweep.gif")
hand()
```

<p align="center"><img src="outputs/11-1.svg" alt="Output of cell 11" width="414"></p>

**Explore the layout from lesson 6.1.** The calculator there is a stack of stacks, so it too is a function of
its settings: the card width, the padding, the gap between keys and the display text. The controls change
those numbers and the layout reflows on every change. Next: [9.4 Project: brand
kit](../04_project_brand_kit/) puts the whole course together in a brand kit.

```python
OPERATORS = "÷×−+="
LABELS = ["C", "±", "%", "÷", "7", "8", "9", "×", "4", "5", "6", "−", "1", "2", "3", "+", "0", ".", "="]


@svg.widgets.controls(
    width=svg.widgets.Slider(220, 400, step=10),
    padding=svg.widgets.Slider(8, 40, step=1),
    gap=svg.widgets.Slider(2, 20, step=1, label="key gap"),
    number=svg.widgets.Text(),
)
def calculator(width: float = 260, padding: float = 16, gap: float = 8, number: str = "1,234.5") -> svg.Document:
    """The lesson 6.1 calculator, sized by *width* and spaced by *padding* and *gap*."""
    keys = []
    for label in LABELS:
        role = "accent" if label in OPERATORS else "box"
        keys.append(svg.VStack(svg.text(label, font_size=20).as_role("text"), padding=(12, 16), align="center",
                               background=svg.rect(0, 0, 1, 1, rx=10).as_role(role)))
    keypad = svg.Grid(*keys, columns=4, gap=gap)
    keypad.span(keys[LABELS.index("0")], columns=2)
    display = svg.HStack(svg.Spacer(), svg.text(number, font_size=32).as_role("title"), padding=(10, 14),
                         background=svg.rect(0, 0, 1, 1, rx=10).as_role("surface"))
    card = svg.VStack(display, keypad, gap=12, padding=padding, align="stretch", width=width,
                      background=svg.rect(0, 0, 1, 1, rx=20).as_role("background"))
    doc = svg.Document(theme="dark")
    doc += card
    return doc


calculator().save("03_calculator.svg")
calculator()
```

<p align="center"><img src="outputs/13-1.svg" alt="Output of cell 13" width="260"></p>

```python
svg.explore(calculator)
```

```text
Controls for width, padding, key gap, number; they appear while the notebook runs.
```
