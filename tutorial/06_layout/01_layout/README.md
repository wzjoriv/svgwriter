# Layout

You will build: a calculator whose keys, keypad and card size themselves, so changing one setting re-lays out
the whole design, a shelf of price tags with pinned ribbons, and a pile of notes with a speech bubble.

Run it from this folder with ``python layout.py``, or open ``layout.ipynb``.

```python
import svgwriter as svg
```

A key is a `VStack` holding one label, centred, with padding and a rounded box (`fill=`, `radius=`). The box
is sized to the stack, whatever the label.

```python
OPERATORS = "÷×−+="


def key(label: str) -> svg.VStack:
    """One calculator key: the label on a rounded rect, in the accent role for operators."""
    role = "accent" if label in OPERATORS else "box"
    return svg.VStack(svg.text(label, font_size=20).as_role("text"), padding=(12, 16), align="center",
                      fill=role, radius=10)


seven = key("7")
seven
```

<p align="center"><img src="outputs/03-1.svg" alt="Output of cell 3" width="183"></p>

The keypad is a `Grid` of four equal columns. `"1fr"` columns without a fixed width take the widest key,
so every key comes out the same size, and the default `"stretch"` sizes each key to its cell. The zero
key spans two columns.

```python
labels = ["C", "±", "%", "÷", "7", "8", "9", "×", "4", "5", "6", "−", "1", "2", "3", "+", "0", ".", "="]
keys = [key(label) for label in labels]
keypad = svg.Grid(*keys, columns=4, gap=8)
keypad.span(keys[labels.index("0")], columns=2)
keypad
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="231"></p>

The card stacks a display above the keypad. In the display a `Spacer` pushes the number to the right
edge, and `align="stretch"` makes the display as wide as the keypad.

```python
display = svg.HStack(svg.Spacer(), svg.text("1,234.5", font_size=32).as_role("title"),
                     padding=(10, 14), fill="surface", radius=10)
card = svg.VStack(display, keypad, gap=12, padding=16, align="stretch",
                  fill="background", radius=20)
doc = svg.Document(theme="dark")
doc += card
doc.save("01_calculator.svg")
states = [doc.rasterize(scale=2)]
doc
```

<p align="center"><img src="outputs/07-1.png" alt="Output of cell 7" width="260"></p>

One setting re-lays out everything: a wider gap moves the keys and grows the keypad, the display and the card.

```python
keypad.gap = 14
card.padding = 24
doc.save("01_calculator_roomy.svg")
states.append(doc.rasterize(scale=2))
doc
```

<p align="center"><img src="outputs/09-1.png" alt="Output of cell 9" width="294"></p>

Changing content works the same way: a longer number widens the display and the card follows.

```python
display[1].text_content = "3.14159265358979"
doc.save("01_calculator.pdf")
doc
```

<p align="center"><img src="outputs/11-1.png" alt="Output of cell 11" width="352"></p>

Put the three states side by side. The row is itself an `HStack`: each picture of the card becomes an
`Image`, shown at half the pixel size because it was rendered at twice the size.

```python
states.append(doc.rasterize(scale=2))
row = svg.HStack(*(svg.Image(state, width=state.shape[1] / 2, height=state.shape[0] / 2) for state in states),
                 gap=24, padding=48, align="center", fill="#e2e8f0")
both = svg.Document()
both += row
both.save("01_layout.svg")
both
```

<p align="center"><img src="outputs/13-1.png" alt="Output of cell 13" width="480"></p>

Every layout draws its own box: `padding` inside, then `fill`, `stroke`, `radius` and a theme `shadow`
(`"card"`, `"raised"` or `"overlay"`). A `Box` layers its children in that box, so a `Box` around one
column is a card. Here a shelf of price tags: big dollars with small raised cents, a unit price, a barcode
of thin rects, and a ribbon pinned on each tag's corner with `card.pin`, so it floats over the paper.

```python
INK = "#1c1917"


def price(dollars: int, cents: int) -> svg.HStack:
    """A big price with small cents raised beside it."""
    return svg.HStack(svg.text(f"${dollars}", font_size=40, font_weight="800", fill=INK),
                      svg.text(f"{cents:02d}", font_size=18, font_weight="800", fill=INK), gap=1, align="start")


def barcode(seed: int) -> svg.HStack:
    """Thin bars of a few widths, different for each seed."""
    return svg.HStack(*(svg.rect(0, 0, 1 + (seed * 7 + i * 5) % 3, 16, fill=INK) for i in range(22)), gap=1.2)


def tag(name: str, dollars: int, cents: int, unit: str, ribbon: str, paper: str, colour: str,
        seed: int) -> svg.Box:
    """One shelf tag on warm paper, with its ribbon on the top-left corner."""
    body = svg.VStack(
        svg.VStack(svg.circle(0, 0, 4, fill="white", stroke="#78716c", stroke_width=1),
                   svg.TextBlock(name.upper(), max_lines=2, align="center", font_size=12, font_weight="700",
                                 letter_spacing=0.6, text_fill=INK),
                   gap=16, align="center", width=140),
        price(dollars, cents),
        svg.text(unit, font_size=11, fill="#57534e"),
        barcode(seed),
        gap=6, align="center",
    )
    label = svg.Box(svg.text(ribbon, font_size=10, font_weight="800", letter_spacing=1.5, fill="white"),
                    padding=(3, 8), fill=colour, radius=3)
    card = svg.Box(body, label, padding=(12, 18, 14, 18), width=176, fill=paper, stroke=INK, stroke_width=2,
                   radius=8, shadow="raised")
    card.pin(label, "top-left", offset=(8, 8))
    return card


shelf = svg.Document(theme="light")
shelf += svg.HStack(
    tag("Honeycrisp apples", 2, 49, "$0.16 / oz", "LOCAL", "#fde68a", "#15803d", 1),
    tag("Sourdough loaf", 5, 99, "$0.25 / oz", "FRESH", "#e7d3b1", "#9a3412", 2),
    tag("Oat milk", 3, 99, "$0.06 / fl oz", "SALE", "#fef08a", "#dc2626", 3),
    gap=18, padding=24, fill="#f5f5f4",
)
shelf.save("01_shelf_tags.svg")
shelf
```

<p align="center"><img src="outputs/15-1.png" alt="Output of cell 15" width="480"></p>

A layout can float a child, too. `display.pin` puts a memory badge on the display's top-right corner
without changing the display's size, and a `TextBlock` wraps a long note to the card's width,
at most two lines.

```python
badge = svg.Box(svg.text("M", font_size=11).as_role("text"), padding=(2, 6),
                fill="accent", radius=8)
display.append(badge)
display.pin(badge, ("center", "top-right"), offset=(-8, 0))
note = svg.TextBlock("Memory holds 3.14159265358979; press M again to recall it, or C twice to clear "
                     "both the display and the memory. Long-press any key to see what it does, and swipe the display "
                     "left to delete the last digit.", font_size=12, max_lines=2).as_role("caption")
card.append(note)
doc.save("01_calculator_note.svg")
doc
```

<p align="center"><img src="outputs/17-1.png" alt="Output of cell 17" width="352"></p>

Two more layouts. A `Cascade` piles its children, each one `offset` further on and turned by an angle from
the `rotate` range, like notes dropped on a desk. A `Callout` is a speech bubble: its outline fits the text
(wrapped to `width`) and its tail starts from a point of the box, here the left edge.

```python
notes = svg.Cascade(
    *(svg.TextBlock(text, width=110, font_size=12, padding=10, fill=paper, shadow="card")
      for text, paper in (("Buy oat milk", "#fef08a"), ("Call the bakery", "#bbf7d0"), ("Shelf tags!", "#fecaca"))),
    offset=(34, 34), rotate=(-8, 8), seed=4,
)
bubble = svg.Callout("Three things before noon, and the tags come first.", width=150, tail="left",
                     tail_offset=(-18, 10), stroke="#44403c", font_size=13)
desk = svg.Document(theme="light")
desk += svg.HStack(notes, bubble, gap=40, padding=24, align="center", fill="#f5f5f4")
desk.save("01_callouts.svg")
desk
```

<p align="center"><img src="outputs/19-1.png" alt="Output of cell 19" width="438"></p>

`shape=` picks the bubble's outline: `"speech"` (the default), `"rect"`, `"round"`, `"thought"` and
`"shout"`. Each one fits the text and follows the tail, and `svg.paths.callout(shape=...)` draws the same
outline as a plain path. Next: [6.2 Components](../02_components/) makes shapes of your own
that survive saving.

```python
kinds = svg.Document(theme="light")
kinds += svg.HStack(*(svg.Callout(name.title(), shape=name, stroke="#44403c", font_size=13, tail_offset=(18, 22))
                      for name in ("speech", "rect", "round", "thought", "shout")),
                    gap=28, padding=(20, 24, 40, 24), align="start", fill="#f5f5f4")
kinds.save("01_callout_shapes.svg")
kinds
```

<p align="center"><img src="outputs/21-1.svg" alt="Output of cell 21" width="479"></p>
