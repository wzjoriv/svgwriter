# Text blocks

You will build: a magazine page with a headline, a three-column story that wraps on its own, a centred quote
and captions cut short with an ellipsis.

Run it from this folder with ``python text_blocks.py``, or open ``text_blocks.ipynb``.

```python
import svgwriter as svg
```

Plain `text` stays on one line. A `TextBlock` breaks its words into lines that fit a `width`, and stays real
text you can select and search. `lines` shows where it broke.

```python
FONT = "Georgia, serif"
STORY = ("Every spring the river wakes up. Snow melts on the hills, streams join one by one, and the water "
         "rises over the old stepping stones. Herons wait on the bank and the first swallows skim the surface. "
         "By June the river is calm again, warm enough for children to wade in up to their knees.")

block = svg.TextBlock(STORY, width=220, font_size=13, font_family=FONT)
print(block.lines[:3])
page = svg.Document(260, 220)
page.rect(0, 0, 260, 220, fill="white")
page.add(block).place(20, 20, at="top_left")
page
```

```text
['Every spring the river wakes up. Snow', 'melts on the hills, streams join one by', 'one, and the water rises over the old']
```

<p align="center"><img src="outputs/03-1.svg" alt="Output of cell 3" width="260"></p>

`align` lines each line up at the `"start"`, `"center"` or `"end"`, and `line_height` sets the space between
lines as a multiple of the font size.

```python
QUOTE = "The river does not hurry, yet it always arrives."
quotes = svg.Document(540, 120)
quotes.rect(0, 0, 540, 120, fill="white")
for column, align in enumerate(("start", "center", "end")):
    x = 20 + column * 175
    quotes.rect(x, 16, 150, 88, fill="none", stroke="#d6d3d1", stroke_dasharray=(3, 3))
    quote = svg.TextBlock(QUOTE, width=150, align=align, line_height=1.5, font_size=14, font_style="italic",
                          font_family=FONT, text_fill="#78350f")
    quotes.add(quote).place(x, 24, at="top_left")
quotes
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="480"></p>

`max_lines` stops after a number of lines and ends the last one with an ellipsis (…), so a caption never
runs out of its box.

```python
caption = svg.TextBlock(STORY, width=220, max_lines=2, font_size=12, font_family=FONT, text_fill="#57534e")
print(caption.lines)
short = svg.Document(260, 60)
short.rect(0, 0, 260, 60, fill="white")
short.add(caption).place(20, 14, at="top_left")
short
```

```text
['Every spring the river wakes up. Snow', 'melts on the hills, streams join one by…']
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="260"></p>

A block has the same points as any shape (lesson 1.3), so it lines up with others: a photo card (lesson 4.2),
cropped to a rounded frame, with a two-line caption 8 units under the frame.

```python
card = svg.group()
card += svg.rect(180, 150, rx=10, fill="white", stroke="#d6d3d1")
frame = svg.rect(10, 10, 160, 90, rx=6)
photo = svg.Image.open("assets/fuji.jpg").fit(frame, mode="cover")
card.add(svg.group(photo).clip(frame))
note = card.add(svg.TextBlock("Snow on the far peaks feeds the river all spring.",
                              width=160, max_lines=2, font_size=12, font_family=FONT, text_fill="#1c1917"))
note.top_left = (frame.left, frame.bottom + 8)
preview = svg.Document(200, 170)
preview.rect(0, 0, 200, 170, fill="white")
preview.add(card.clone()).place(10, 10, at="top_left")
preview
```

<p align="center"><img src="outputs/09-1.png" alt="Output of cell 9" width="200"></p>

The whole page: a headline, the story split into two columns, the card beside them and the quote under them.

```python
WIDTH, HEIGHT, COLUMN, GAP = 640, 330, 190, 20
words = STORY.split()
half = -(-len(words) // 2)
magazine = svg.Document(WIDTH, HEIGHT)
magazine.rect(0, 0, WIDTH, HEIGHT, fill="white")
headline = svg.TextBlock("Spring on the river", width=WIDTH - 40, font_size=40, font_weight="bold",
                         font_family=FONT, text_fill="#1c1917")
magazine.add(headline).place(20, 20, at="top_left")
for index in range(2):
    part = " ".join(words[index * half:(index + 1) * half])
    column = svg.TextBlock(part, width=COLUMN, font_size=13, line_height=1.45, font_family=FONT, text_fill="#292524")
    magazine.add(column).place(20 + index * (COLUMN + GAP), 90, at="top_left")
magazine.add(card.clone()).place(WIDTH - 20, 90, at="top_right")
magazine.line(20, 262, 20 + 2 * COLUMN + GAP, 262, stroke="#d6d3d1")
magazine.add(svg.TextBlock(QUOTE, width=2 * COLUMN + GAP, align="center", font_size=16, font_style="italic",
                           font_family=FONT, text_fill="#78350f")).place(20, 276, at="top_left")
magazine
```

<p align="center"><img src="outputs/11-1.png" alt="Output of cell 11" width="480"></p>

Save the page. Next: [5.3 Fonts and variable fonts](../03_variable_fonts/) bends one font from thin
to bold and from narrow to wide.

```python
magazine.save("02_magazine.svg")
```
