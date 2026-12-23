# Widgets

You will build: a playing card with buttons for rank and suit, sliders for color and corners and a glow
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
    face = doc.rect(MARGIN, MARGIN, WIDTH, HEIGHT, rx=radius, stroke=accent, stroke_width=3,
                    fill=svg.LinearGradient.vertical(svg.Color.from_hsl(hue, 0.6, 0.98),
                                                     svg.Color.from_hsl(hue, 0.55, 0.9)))
    if glow:
        face.filter = svg.filters.glow(6)
    doc.rect(width=WIDTH - 16, height=HEIGHT - 16, rx=max(radius - 6, 0), fill="none", stroke=accent,
             stroke_width=1, opacity=0.35).align(face)
    doc.circle(44, fill=svg.Color.from_hsl(hue, 0.6, 0.86)).align(face)
    ink = SUITS[suit]
    doc.text(suit, font_size=64, fill=ink).align(face)
    for turn in (0, 180):
        with doc.group(fill=ink) as corner:
            letter = doc.text(rank, font_size=22, font_weight="bold")
            doc.text(suit, font_size=18).below(letter, gap=4)
        corner.align(face, "top_left", offset=(12, 14))
        corner.rotate(turn, about=face.center)
    return doc


card(rank="Q", suit="♥", hue=330, glow=True).save("03_card.svg")
card()
```

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of Widgets" width="174"></p>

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

One still per suit, side by side in an `HStack`: the controls are only parameters, so the states are plain
calls.

```python
suits = svg.Document()
suits += svg.HStack(*(card(rank=rank, suit=suit, hue=hue, radius=6 * index)
                      for index, (rank, suit, hue) in enumerate(zip("AKQJ", SUITS, (220, 350, 30, 140), strict=True))))
suits.save("03_suits.svg")
suits
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 2 of Widgets" width="480"></p>

`svg.sweep` turns settings into an animation: a `(start, end)` pair glides, a list steps through its values.
It saves as an animated SVG or a GIF.

```python
sweep = svg.sweep(card, hue=(0, 360), radius=(0, 24), suit=list(SUITS), duration=4, fps=12, ease="ease-in-out")
sweep.save("03_card_sweep.svg")
sweep.save("03_card_sweep.gif")
sweep
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 3 of Widgets" width="174"></p>

**Explore the layout from lesson 6.1.** The calculator there is a stack of stacks, so it too is a function of
its settings: the card width, the padding, the gap between keys and the display text. The controls change
those numbers and the layout reflows on every change. Next: [10.1
Formats](../../10_export_and_interop/01_formats/) saves drawings as PNG, PDF, PowerPoint and more.

```python
OPERATORS = "÷×−+="
LABELS = ["C", "±", "%", "÷", "7", "8", "9", "×", "4", "5", "6", "−", "1", "2", "3", "+", "0", ".", "="]


@svg.widgets.controls(
    width=svg.widgets.Slider(220, 400, step=10),
    padding=svg.widgets.Slider(8, 40, step=1),
    gap=svg.widgets.Slider(2, 20, step=1, label="key gap"),
    number=svg.widgets.TextInput(),
)
def calculator(width: float = 260, padding: float = 16, gap: float = 8, number: str = "1,234.5") -> svg.Document:
    """The lesson 6.1 calculator, sized by *width* and spaced by *padding* and *gap*."""
    keys = []
    for label in LABELS:
        role = "accent" if label in OPERATORS else "box"
        keys.append(svg.VStack(svg.text(label, font_size=20).as_role("text"), padding=(12, 16), align="center",
                               fill=role, corner_radius=10))
    keypad = svg.Grid(*keys, columns=4, gap=gap)
    keypad.span(keys[LABELS.index("0")], columns=2)
    display = svg.HStack(svg.Spacer(), svg.text(number, font_size=32).as_role("title"), padding=(10, 14),
                         fill="surface", corner_radius=10)
    card = svg.VStack(display, keypad, gap=12, padding=padding, align="stretch", width=width,
                      fill="background", corner_radius=20)
    doc = svg.Document(color_scheme="dark")
    doc += card
    return doc


calculator().save("03_calculator.svg")
calculator()
```

<p align="center"><img src="outputs/11-1.png" alt="Figure 4 of Widgets" width="260"></p>

```python
svg.explore(calculator)
```

```text
Controls for width, padding, key gap, number; they appear while the notebook runs.
```
