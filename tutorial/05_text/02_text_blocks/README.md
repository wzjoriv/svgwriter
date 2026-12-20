# Text blocks

You will build: a magazine page with a headline, a three-column story that wraps on its own, a centered quote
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

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of Text blocks" width="260"></p>

`align` lines each line up at the `"start"`, `"center"` or `"end"`, and `line_height` sets the space between
lines as a multiple of the font size.

```python
QUOTE = "The river does not hurry, yet it always arrives."
quotes = svg.Document(540, 120)
page = quotes.rect(0, 0, 540, 120, fill="white")
box = None
for align in ("start", "center", "end"):
    previous, box = box, quotes.rect(width=150, height=88, fill="none", stroke="#d6d3d1", stroke_dasharray=(3, 3))
    if previous is None:
        box.align(page, "top_left", offset=(20, 16))
    else:
        box.right_of(previous, gap=25)
    quote = svg.TextBlock(QUOTE, width=150, align=align, line_height=1.5, font_size=14, font_style="italic",
                          font_family=FONT, text_fill="#78350f")
    quotes.add(quote).top_left = box.top_left + (0, 8)
quotes
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 2 of Text blocks" width="480"></p>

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

<p align="center"><img src="outputs/07-1.svg" alt="Figure 3 of Text blocks" width="260"></p>

A block has the same points as any shape (lesson 1.4), so it lines up with others: a small photo
(lesson 4.2) and a two-line caption stacked in a card with slightly rounded corners.

```python
photo = svg.Image.open("assets/fuji.jpg").fit(svg.rect(width=160, height=90), mode="cover")
note = svg.TextBlock("Snow on the far peaks feeds the river.", width=160, max_lines=2, align="center",
                     font_size=11, font_family=FONT, text_fill="#57534e")
badge = svg.VStack(photo, note, gap=8, padding=10, fill="white", stroke="#d6d3d1", corner_radius=3)
preview = svg.Document(210, 190)
card = preview.rect(width=210, height=190, fill="white")
preview.add(badge.clone()).center = card.center
preview
```

<p align="center"><img src="outputs/09-1.png" alt="Figure 4 of Text blocks" width="210"></p>

The whole page: the headline across the top, the story in two columns under it with the photo card beside
them, and the quote under a rule. Each piece is placed from the one before it with `below` and `right_of`
(`align="left"` lines up left edges, `align="top"` top edges), so changing a size or the margin moves the rest
along. `svg.line(length=...)` draws a rule from the origin, ready to be placed the same way.

```python
WIDTH, HEIGHT, MARGIN, COLUMN, GAP = 670, 260, 24, 200, 20
words = STORY.split()
half = -(-len(words) // 2)
magazine = svg.Document(WIDTH, HEIGHT)
page = magazine.rect(width=WIDTH, height=HEIGHT, fill="white")
headline = magazine.add(svg.TextBlock("Spring on the river", width=WIDTH - 2 * MARGIN, font_size=38,
                                      font_weight="bold", font_family=FONT, text_fill="#1c1917"))
headline.top_left = page.top_left + (MARGIN, MARGIN)
left, right = (magazine.add(svg.TextBlock(" ".join(words[index * half:(index + 1) * half]), width=COLUMN,
                                          font_size=13, line_height=1.45, font_family=FONT, text_fill="#292524"))
               for index in range(2))
left.below(headline, gap=16, align="left")
right.right_of(left, gap=GAP, align="top")
magazine.add(badge.clone()).center_right = page.center_right - (MARGIN, 0)
rule = magazine.add(svg.line(length=2 * COLUMN + GAP, stroke="#d6d3d1")).below(left, gap=16, align="left")
magazine.add(svg.TextBlock(QUOTE, width=rule.bbox.width, align="center", font_size=16, font_style="italic",
                           font_family=FONT, text_fill="#78350f")).below(rule, gap=12)
magazine
```

<p align="center"><img src="outputs/11-1.png" alt="Figure 5 of Text blocks" width="480"></p>

Save the page. Next: [5.3 Fonts and variable fonts](../03_variable_fonts/) bends one font from thin
to bold and from narrow to wide.

```python
magazine.save("02_magazine.svg")
```
