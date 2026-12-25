# Layout: stacks, grids and boxes

Stacks and grids place their children by size, so cards, panels, toolbars and keypads keep their spacing
when the content or a parameter changes. `svg.VStack` lays children out top to bottom, `svg.HStack` left
to right, `svg.Grid` in rows and columns, `svg.Overlay` on top of each other and `svg.Cascade` in a pile;
`svg.TextBlock` wraps text to a width and `svg.Callout` draws a speech bubble around its content. Each
is an `svg.Layout`, a `<g>`: it moves its children with transforms (and resizes the ones it stretches), so
the output is plain SVG that every exporter keeps.

```python
import svgwriter as svg

card = svg.VStack(
    svg.text("Storage", font_size=16).as_role("title"),
    svg.text("42 GB of 64 GB used", font_size=12).as_role("caption"),
    svg.rect(width=0, height=8, rx=4).as_role("accent"),
    gap=8, padding=16, align="stretch", fill="surface", corner_radius=12,
)
doc = svg.Document(theme="default")
doc += card
print(card.bbox)
doc
```

The card is one call: its box is sized to the stack, `align="stretch"` widens the bar to the
widest line, and the document sizes itself around the card.

| To | Use |
| --- | --- |
| put things in a column or a row | [`VStack`, `HStack`](#stacks) |
| line things up in rows and columns | [`Grid`](#grids) |
| paint a panel behind a layout | [`fill=`, `stroke=`, `corner_radius=`, `shadow=`](#the-box-fill-stroke-radius-and-shadow) |
| wrap text to a width | [`TextBlock`](#wrapped-text) |
| stack things on top of each other, or float a badge on a corner | [`Overlay`, `pin`](#boxes-and-pins) |
| fan out a pile of cards | [`Cascade`](#cascades) |
| draw a speech bubble | [`Callout`](#callouts) |
| scale one drawing into a box | [`el.fit(box)`](#figures-graphs-pictures-and-documents) |
| see why something sits where it does | [`layout.debug()`](#seeing-the-boxes) |

## Stacks

A stack's main axis runs along its children; the cross axis runs across them.

| Argument | Values | Meaning |
| --- | --- | --- |
| `gap` | length | space between neighbors |
| `padding` | length, `(vertical, horizontal)` or `(top, right, bottom, left)` | space inside the edges, as in CSS |
| `align` | `"start"`, `"center"`, `"end"`, `"stretch"`, `"baseline"` (`HStack` only), or the sides across the axis | placement across the axis (CSS `align-items`) |
| `justify` | `"start"`, `"center"`, `"end"`, `"space_between"`, `"space_around"`, `"space_evenly"` | free space along the axis (CSS `justify-content`; the hyphenated CSS spellings work too) |
| `width`, `height` | length or None | fixed outer size; None fits the content ([Sizing children](#sizing-children)) |
| `fill`, `stroke`, `stroke_width`, `corner_radius`, `shadow` | see [the box](#the-box-fill-stroke-radius-and-shadow) | the rect behind the children, sized to the stack |
| `sizing` | `"visual"` or `"geometry"` | whether shadows and glows take room ([Shadows, glows and strokes take room](#shadows-glows-and-strokes-take-room)) |

`"stretch"` resizes rects, images and nested layouts to the stack's cross size; other shapes keep their
size and sit at the start. A stretched child goes back to its own size when the stack shrinks.
`"baseline"` lines up the first baseline of the text in a row ([Text sizes](#text-sizes)).

`justify` only has room to work in when the stack is longer than its content, that is with a `width` (an
`HStack`) or a `height` (a `VStack`). `svg.Spacer()` takes the free space along the axis, so a toolbar
pushes its last buttons to the right edge. Spacers share the space by their `grow` weight;
`svg.Spacer(width=25)` is a fixed gap of its own instead:

```python
import svgwriter as svg

button = lambda label: svg.HStack(svg.text(label, font_size=12), padding=(4, 10), fill="box")
bar = svg.HStack(button("Back"), svg.Spacer(), button("Save"), button("Share"),
                 width=300, gap=6, align="center")
print([round(child.bbox.x) for child in bar if not isinstance(child, svg.Spacer)])
bar
```

The arguments are attributes too, and setting one lays the stack out again: `bar.gap = 10`,
`bar.padding = 8`. The placement keywords are read back as `align_items` and `justify_content`, because
`align()` is already every element's method for lining it up with another: write `bar.align_items = "end"`,
not `bar.align = "end"`.

The sides of an axis say the same as `"start"` and `"end"`: `"left"` and `"right"` across a `VStack` (and
along an `HStack`, in `justify`), `"top"` and `"bottom"` across an `HStack`. They are stored as `"start"` and
`"end"`, and `"middle"` or `"centre"` as `"center"`; a side of the wrong axis (`VStack(align="top")`)
raises an error naming the choices. The same words
work in `Grid(align=, justify=)`, `TextBlock(align=)` and the placers (`below(card, align="right")`):

```python
import svgwriter as svg

column = svg.VStack(svg.text("Total", font_size=12), svg.text("1 280", font_size=22),
                    padding=8, gap=2, align="right", fill="box")
print(column.align_items)          # end
column.align_items = "left"
column
```

## Grids

`columns` is a count of equal columns or one size per column, written like CSS grid tracks:

- `"auto"` fits the widest child in the column;
- a number or a length (`40`, `"12mm"`) is fixed;
- `"1fr"`, `"2fr"` share the free width, but never less than their content.

A list (`["auto", "1fr", 40]`) and a space-separated string (`"auto 1fr 40"`) are the same. Rows are
written the same way with `rows`; rows past the listed ones, or all of them by default, are `"1fr"`, so
they come out equal. Without a fixed size, `"1fr"` tracks take the size of the largest content, which
makes a keypad's keys equal.

```python
import svgwriter as svg

keys = [svg.VStack(svg.text(k, font_size=16), padding=10, align="center", fill="box")
        for k in "789456123"]
zero = svg.VStack(svg.text("0", font_size=16), padding=10, align="center", fill="box")
pad = svg.Grid(*keys, zero, columns=3, gap=(6, 6))
pad.span(zero, columns=3)
print(pad.bbox)
pad
```

`gap` is one length or `(column gap, row gap)`. In a cell, `justify` places a child horizontally and `align`
vertically (CSS `justify-items` and `align-items`, read back as `justify_items` and `align_items`); both
default to `"stretch"`, which sizes resizable children to the cell. `grid.span(child, columns=, rows=)` lets
a child cover several cells; children fill the grid row by row, skipping cells already taken. `columns` has
no default: `svg.Grid(a, b)` raises a `TypeError` asking for it.

`span` also fixes a child's cell with `column=` and `row=` (counted from 0). Fixed children are placed
first and the rest fill the cells left free, so a short row needs no `Spacer` padding. Spans and positions
may be fractions of a cell, for layouts in key units: a `columns=2.25` key is as wide as 2.25 cells plus
1.25 gaps, so it lines up with the 1u keys around it.

```python
import svgwriter as svg

key = lambda label: svg.VStack(svg.text(label, font_size=10), padding=4, align="center", fill="box")
tab, q, w, caps, a, enter = (key(label) for label in ("Tab", "Q", "W", "Caps", "A", "Enter"))
board = svg.Grid(tab, q, w, caps, a, enter, columns=[24] * 4, rows=[24, 24], gap=2)
board.span(tab, columns=1.5)
board.span(caps, columns=1.75, row=1)
board.span(enter, columns=1.25, column=2.75, row=1)
print(round(q.bbox.x, 2), round(enter.bbox.x, 2))  # 39.5 and 72.0: on the key-unit lattice
board
```

## The box: fill, stroke, radius and shadow

Every layout (`VStack`, `HStack`, `Grid`, `Overlay`, `Cascade`, `Callout`, `TextBlock` and your own) has one
box model: `padding` inside the edges, and a rect behind the children sized to the layout, drawn from these
parameters.

| Parameter | Values | Meaning |
| --- | --- | --- |
| `fill` | role name (`"surface"`), color (`"#eef"`, `svg.Color`), gradient or pattern | the box's paint; a string that parses as a color is a color, any other a theme role |
| `stroke`, `stroke_width` | paint, length or a length per side | the box's outline |
| `corner_radius` | length, or four lengths | rounds the box's corners, each its own with four |
| `shadow` | `"card"`, `"raised"`, `"overlay"` | the theme's elevation at that level; with no `fill`, also that role's panel |

```python
import svgwriter as svg

card = svg.VStack(svg.text("Inbox", font_size=14), svg.text("3 new", font_size=11),
                  padding=12, gap=4, fill="white", stroke="#d4d4d8", stroke_width=1, corner_radius=10)
menu = svg.VStack(svg.text("Open"), svg.text("Save"), padding=10, gap=6, shadow="overlay")
logo = svg.Overlay(svg.paths.star(0, 0, 14, 6), padding=6, fill="white", corner_radius=4)   # one child, boxed
doc = svg.Document(theme="default")
doc += svg.HStack(card, menu, logo, gap=20, padding=20)
print(card.box.rx)
doc
```

An `Overlay` with one child is the plain box around it: the rect fits the child plus `padding` and fits
again whenever the child changes. The shadow tokens are the theme's `card`, `raised` and `overlay`
[elevation roles](themes.md#elevation), so a theme change restyles them: soft shadows on `default`, solid
offset ones on `brutalist`, none on `print`. The box paints the layout, not the children: color the
children themselves, and give a `TextBlock` its text color with `text_fill=`.

The named parameters cover the common case; for anything else use `.box`, the rect itself. Every layout
has one, sized to the layout; `fill`, `stroke` or `shadow` draw it, and so does styling it directly (a fill,
stroke or filter other than `none`, or a class), while `layout.has_box` says whether it is drawn. Until then
it is not among the children and not saved, and what is set on it shows once it is drawn. It is never a
layout slot, is always drawn first, and is a plain `Rect`: what you set on it stays, because arranging only
sets its `x`, `y`, `width`, `height` and `rx`, and a box parameter only rewrites what it styles. Drawn, it
is also the layout's one part, `layout.parts.box`, so those edits save and reopen with the layout.

```python
import svgwriter as svg

card = svg.VStack(svg.text("Draft", font_size=14), padding=12, fill="surface", stroke="#a1a1aa", corner_radius=8)
card.box.stroke_dasharray = "4 2"                       # anything the parameters do not cover
card.box.effect.glass()
card.add(svg.text("grows, the box follows", font_size=11))
card
```

A layout with no box parameters draws its box once you style it:

```python
import svgwriter as svg

note = svg.VStack(svg.text("Styled by hand", font_size=13), padding=10)
note.box.fill = "#fef3c7"
note.box.stroke = "#f59e0b"
print(note.has_box)
note
```

Other keywords of a layout (`id=`, `opacity=`, `transform=`, ...) go to its `<g>`, never to the box.

### Corners and sides of their own

`corner_radius` takes four lengths for the top-left, top-right, bottom-right and bottom-left corners, and
`stroke_width` takes a width per side in `padding`'s order (`(top, right, bottom, left)`, or
`(vertical, horizontal)`). Radii too large for a side shrink together, as in CSS.

```python
import svgwriter as svg

tab = svg.VStack(svg.text("Overview", font_size=13), padding=(6, 12), fill="white",
                 stroke="#a1a1aa", stroke_width=(1, 1, 0, 1), corner_radius=(8, 8, 0, 0))
row = svg.VStack(svg.text("Underlined", font_size=13), padding=8, fill="#f4f4f5",
                 stroke="#2563eb", stroke_width=(0, 0, 2, 0))
doc = svg.Document()
doc += svg.HStack(tab, row, gap=16, padding=16)
print(tab.box.tag, list(row.parts))
doc
```

With four different radii the box is a `Path` rather than a `Rect` (one radius, or four equal ones, keep
the rect). Widths that differ between sides draw a second part, `layout.parts.border`: a path filled with
the `stroke` paint, centered on the box's edge as a stroke of that width would be, so a side of width 0
draws nothing. Both are plain shapes, so every export (SVG, PDF, PNG, PowerPoint, ...) draws them as they
are; edits to them save with the layout like edits to the box.

## Sizing children

Each child fits its content; the layout sizes itself around them. Layout groups take limits as arguments:
`min_width`, `max_width`, `min_height` and `max_height` bound the outer size, whether it fits the content,
is fixed or is stretched by the parent. `aspect_ratio` (width divided by height) gives a layout its other
side from one known side, or grows the short side of a layout that fits its content. To give a child a
size of its own, wrap it in a layout with that size; `svg.Spacer` takes a stack's free space.

A percentage (`width="50%"`, `max_width="25%"`) refers to the parent layout's inner box: its size minus
padding. Along a stack's direction the gaps come off first, so two `"50%"` children and a gap fill the row
exactly. While the parent fits its content there is nothing to refer to, and the percentage is ignored.

```python
import svgwriter as svg

half = svg.VStack(svg.text("Left", font_size=12), width="50%", padding=8, fill="box")
tile = svg.VStack(svg.text("Square", font_size=12), aspect_ratio=1, padding=8, fill="surface")
page = svg.HStack(half, tile, width=400, gap=10)
print(half.bbox.width, tile.bbox.width == tile.bbox.height)
page
```

Children that need more room than a fixed size (or a `max_width`/`max_height`) still draw, past the
layout's edge, and when the document is written the layout warns once with
`svg.errors.LayoutOverflowWarning`, naming the size the children need and the size it has
(`HStack overflows its width: the children need 100 but it is 50`). Reaching into the padding is not
overflow. Shrink or wrap the children, lower the gap, or give the layout more room; or pass `clip=True`,
which clips the content to the layout's box (the parent then measures the layout by that box) and keeps
the layout quiet.

## Wrapped text

`svg.TextBlock` is text that breaks into lines to fit the width it is given: its own `width`, its
`max_width`, or the width a stack gives it. It stays real SVG text, one `<text>` with a `<tspan>` per line,
measured with the same font measurement the layout uses for every label. Font settings go on the block and
the text inherits them.

```python
import svgwriter as svg

caption = svg.TextBlock("Reef fish gather where the current brings plankton past the coral heads.",
                        font_size=12, max_lines=2)
card = svg.VStack(svg.rect(0, 0, 160, 90).as_role("accent"), caption, width=160, gap=6)
print(caption.lines)                          # two lines, the second ending in an ellipsis
card
```

| Argument | Meaning |
| --- | --- |
| `max_lines` | most lines to show; the last one ends in `ellipsis` when words are left over |
| `ellipsis` | the mark, `"…"` by default; `""` cuts without one |
| `line_height` | baseline distance as a multiple of the font size (the theme's `text.line_height`, 1.2 in `default`) |
| `align` | `"start"`, `"center"` or `"end"` for each line (read back as `text_align`) |
| `text_fill`, `text_stroke` | the text's paint; `fill` and `stroke` paint the block's [box](#the-box-fill-stroke-radius-and-shadow) |

In a `VStack` with a width the block wraps to that width; in a `VStack` sized by its content it wraps to
the widest other child, so a caption never widens its card. In an `HStack` that is too narrow, text blocks
narrow down to their longest word before the row overflows; give a block a `width` (`"50%"` of the row,
say) to set its share. Newlines always break; a word longer than the width stays whole on its own line.
`block.lines` holds the lines as they were broken. Text set on a path, in columns or with rich runs is in
{doc}`text`.

## Boxes and pins

`svg.Overlay` puts its children on top of each other, later ones painted over earlier ones, each aligned
within the box by a point name: `"top_left"`, `"top"`, `"top_right"`, `"left"`, `"center"` (the default),
`"right"`, `"bottom_left"`, `"bottom"`, `"bottom_right"`. The box is as large as its largest child.

`layout.pin(child, point)` floats a child over its layout instead of laying it out, so it does not change
the layout's size or take room from neighbors. `layout.pin(badge, "top_right")` puts the child's top-right
corner on the layout's (`"top-right"` works too); a pair names the child's point and the layout's point, so
`layout.pin(badge, ("center", "top_right"))` centers a badge on the corner. `offset=(dx, dy)` shifts it and
`layout.unpin(child)` puts it back in the flow. An element not yet in the layout is added first, and one
that belongs to another element raises a `ValueError` (remove it there, or pin a `clone()`). Pins work in
every layout, and they are saved with it.

A row of shelf price tags puts it together. Each tag is an `Overlay` around one column (so the box model draws
the paper: `padding`, `fill`, `stroke`, `corner_radius` and a `shadow`), and the ribbon is pinned on the tag's
top-left corner, so it floats over the paper without taking room. The hole and the name share a column 140 wide
with a gap that clears the ribbon, and a `TextBlock` wraps a long name to two lines inside it:

```python
import svgwriter as svg

INK = "#1c1917"


def price(dollars, cents):
    """A big price with small cents raised beside it."""
    return svg.HStack(svg.text(f"${dollars}", font_size=40, font_weight="800", fill=INK),
                      svg.text(f"{cents:02d}", font_size=18, font_weight="800", fill=INK), gap=1, align="start")


def barcode(seed):
    return svg.HStack(*(svg.rect(0, 0, 1 + (seed * 7 + i * 5) % 3, 16, fill=INK) for i in range(22)), gap=1.2)


def tag(name, dollars, cents, unit, ribbon, paper, color, seed):
    body = svg.VStack(
        svg.VStack(svg.circle(0, 0, 4, fill="white", stroke="#78716c", stroke_width=1),        # the hole punch
                   svg.TextBlock(name.upper(), max_lines=2, align="center", font_size=12, font_weight="700",
                                 letter_spacing=0.6, text_fill=INK),
                   gap=16, align="center", width=140),
        price(dollars, cents),
        svg.text(unit, font_size=11, fill="#57534e"),
        barcode(seed),
        gap=6, align="center",
    )
    label = svg.Overlay(svg.text(ribbon, font_size=10, font_weight="800", letter_spacing=1.5, fill="white"),
                        padding=(3, 8), fill=color, corner_radius=3)
    card = svg.Overlay(body, label, padding=(12, 18, 14, 18), width=176, fill=paper, stroke=INK, stroke_width=2,
                       corner_radius=8, shadow="raised")
    card.pin(label, "top_left", offset=(8, 8))
    return card


shelf = svg.HStack(
    tag("Honeycrisp apples", 2, 49, "$0.16 / oz", "LOCAL", "#fde68a", "#15803d", 1),
    tag("Sourdough loaf", 5, 99, "$0.25 / oz", "FRESH", "#e7d3b1", "#9a3412", 2),
    tag("Oat milk", 3, 99, "$0.06 / fl oz", "SALE", "#fef08a", "#dc2626", 3),
    gap=18, padding=24, fill="#f5f5f4",
)
doc = svg.Document(theme="default")
doc += shelf
doc
```

## Cascades

`svg.Cascade` piles its children like a fanned deck of cards or a stack of parcels: each child's center sits
`offset` further than the one before (`(8, 8)` by default), later ones painted over earlier ones.
`reverse=True` paints the first child on top. `rotate` turns every child by one angle, or each by its own
angle picked in a `(min, max)` range; `seed` fixes those angles (without one the cascade picks a seed and
keeps it, so the pile stays put and saves as it is).

```python
import svgwriter as svg

suits = ["#dc2626", "#1c1917", "#dc2626", "#1c1917"]
cards = [svg.rect(0, 0, 50, 70, rx=5, fill="white", stroke=suit, stroke_width=2) for suit in suits]
hand = svg.Cascade(*cards, offset=(18, 2), rotate=(-6, 6), seed=7, padding=10, fill="#166534", corner_radius=8)
parcels = svg.Cascade(*(svg.rect(0, 0, 60 - 8 * i, 30, rx=2, fill="#d6a46b", stroke="#7c4a1e")
                        for i in range(4)), offset=(0, -26), rotate=(-4, 4), seed=2)
doc = svg.Document(theme="default")
doc += svg.HStack(hand, parcels, gap=24, padding=12, align="end")
doc
```

## Callouts

`svg.Callout` is a speech bubble: its content in a padded box whose outline runs out to a tail, drawn as
one path. A string becomes a `TextBlock`, which wraps when the callout has a `width` or `max_width`; any
other elements are layered like an `Overlay`. The bubble fits the content and is drawn again when the content,
the padding or the tail changes.

```python
import svgwriter as svg

ask = svg.Callout("Where does this go?", stroke="#334155", font_size=13)
answer = svg.Callout("Into the layout: the bubble follows its text, however long it gets.",
                     width=180, tail="right", tail_offset=(16, 0), fill="#dbeafe", shadow="card")
answer.parts.bubble.stroke = "#1d4ed8"     # the bubble is a part: edits survive every redraw
doc = svg.Document(theme="default")
doc += svg.HStack(ask, answer, gap=36, padding=16, align="center")
doc
```

| Argument | Meaning |
| --- | --- |
| `tail` | the point of the box the tip starts from: `"bottom_left"` (the default; with a `target`, the side facing it), `"bottom"`, `"bottom_right"`, `"left"`, `"right"`, `"top_left"`, `"top"`, `"top_right"`; or the tip itself as an `(x, y)` point from the box's top-left corner |
| `tail_offset` | where the tip lies from that point, right and down (14 out from the box, 16 in from a corner by default) |
| `target` | an element the tip points at, stopping just short of its outline, wherever either of them moves ([Pointing at an element](#pointing-at-an-element)) |
| `shape` | the outline, below |
| `padding`, `corner_radius` | the theme's `callout.padding` (8) and `callout.radius` [dimensions](custom-themes.md#dimensions) unless given |
| `fill` | the theme's `surface` role unless given; `stroke`, `stroke_width`, `shadow` and the other [box](#the-box-fill-stroke-radius-and-shadow) options as on any layout |

The bubble is the callout's part `bubble` and its content the part `content`.

`shape=` picks the outline: `"speech"` (the default), `"rect"` (square corners), `"round"` (a pill),
`"thought"` (a cloud and a trail of circles), `"shout"` (a jagged burst), `"oval"` (an ellipse),
`"pointer"` (a needle of a tail, for labels), `"tag"` (the side toward the tail narrows to a point) and
`"wavy"` (a wavy edge). The bubble is always one path and the `bubble` part.
`svg.paths.callout(x, y, width, height, tail=..., shape=...)` draws the same outline at a fixed size, from the
same geometry, for a bubble that is not a layout. An unknown name raises `svg.errors.UnknownNameError` listing
the shapes.

```python
import svgwriter as svg

kinds = [svg.Callout(name.title(), shape=name, stroke="#44403c") for name in svg.registry.callout.list()]
svg.show(*kinds, columns=5)
```

An outline is a function `outline(box, tail, radius)` (or `outline(box, tail)`) that returns a path, an
element with an outline, or path data for the padded content `box` (a `BBox`) and the tip's `tail` point.
Pass one as `shape=`, or register it, and the name works in both `svg.Callout` and `svg.paths.callout`:

```python
import svgwriter as svg


@svg.registry.callout.register(name="sticker")
def sticker(box, tail, radius):
    return svg.paths.callout(box.x, box.y, box.width, box.height, tail=tail, corner_radius=box.height / 2)


sale = svg.Callout("Sale", shape="sticker", fill="#fde68a")
print("sticker" in svg.callouts.list())
sale
```

`svg.callouts.list()` lists the outlines, `svg.registry.callout.unregister("sticker")` removes one, and packages
add outlines through the `svgwriter.callout` entry-point group (see [Write an extension](extending/packages.md)).

### Pointing at an element

`target=` points the tail at another element. The tip stops the theme's `callout.target_gap` (4 in
`default`) short of what the target draws, on the way from the bubble toward the target's middle: the outline
of a shape (a circle, a diamond, a star, a rounded or turned rectangle, scaled and turned as it is drawn), the
shapes inside a group, the box of a text turned with it. Without `tail=` the tail leaves the side of the
bubble facing the target. When either one moves, the tail is drawn again the next time the document is saved,
shown or measured, inside layouts too; a tail aimed at a target takes no room in a layout that holds the
callout.

```python
import svgwriter as svg

doc = svg.Document(380, 240, theme="default")
gem = doc.polygon([(290, 30), (340, 95), (290, 160), (240, 95)], fill="#c4b5fd", stroke="#4c1d95")
seal = doc.paths.star(90, 175, 36, fill="#fde68a", stroke="#92400e").rotate(12)
badge = doc.text("NEW", x=300, y=215, font_size=22, font_weight="bold").rotate(-10)
note = svg.Callout("A diamond: the tail meets its edge", width=120, target=gem, stroke="#475569")
doc.add(note).left_of(gem, gap=80, align="top")
doc.add(svg.Callout("A star", target=seal, stroke="#475569")).right_of(seal, gap=30, align="top")
doc.add(svg.Callout("Text", target=badge, shape="round", stroke="#475569")).left_of(badge, gap=60)
doc
```

A saved file links the callout to its target's id (assigning a target gives it one when it has none), so
the reopened callout points at the same element and follows it. A clone follows the same target, or the
target's copy when both are cloned together (`group.clone()` of a group holding the two).

## Changes re-lay the group out

Layout is lazy. Nothing is computed while you build or edit: a group arranges itself when it or one of its
children is measured (`bbox`, `place(...)`, `align(...)`) and before any output. Setting `gap`,
`padding`, `width`, `align_items`, `justify_content`, the columns, or changing a child (its text, its size,
a new child) all show on the next read.

```python
import svgwriter as svg

label = svg.text("OK", font_size=14)
button = svg.HStack(label, padding=(6, 12), fill="box")
print(button.bbox.width)
label.text_content = "Continue"
print(button.bbox.width)
button
```

Stacks nest freely: a grid in a card, a row of buttons in a panel. Arranging the outermost group arranges
everything inside it, each group once.

Since nothing is remembered between reads, each read lays the tree out again. Reading many children in a
loop (`[key.bbox for key in keys]`) therefore costs one layout per child; wrap the loop in
`svg.ops.settled(...)` to lay out once and reuse it while you read (don't change the tree inside it).
A group's own `bbox`, `visual_bbox` and outline already do this for their children. `layout.settle()`
places the children at once, for code that reads a child's `matrix` directly.

```python
import svgwriter as svg

grid = svg.Grid(*(svg.rect(0, 0, 10, 10) for _ in range(200)), columns=20, gap=2)
with svg.ops.settled(grid):
    corners = [(key.bbox.x, key.bbox.y) for key in grid]
print(corners[21])                             # (12.0, 12.0)
grid
```

A clone of a layout is a live layout too: changing its gap re-lays out the copy only.

## Shadows, glows and strokes take room

Children are measured by their `visual_bbox`: the geometric `bbox` grown by half the stroke width,
markers and filter effects such as drop shadows, glows and blurs (clipped to the filter region). A card
with a shadow therefore keeps its shadow clear of the next card. Pass `sizing="geometry"` to lay out
by the bare geometry instead, letting effects overlap neighbors.

```python
import svgwriter as svg

card = svg.rect(0, 0, 60, 30, rx=4, fill="white")
card.filter = svg.filters.drop_shadow(dx=3, dy=3, blur=1)
row = svg.HStack(card, svg.rect(0, 0, 60, 30, rx=4, fill="white"), gap=8)
print(card.bbox, card.visual_bbox)
print(row[1].bbox.x)                                     # 73: after the shadow, not at 68
tight = svg.HStack(card.clone(), svg.rect(0, 0, 60, 30), gap=8, sizing="geometry")
svg.show(row, tight)
```

### Effects and layout size

Because effects take room, an effect on a child grows the group around it: a glow on a key's legend makes
the key taller and wider by the glow's reach. Two rules keep sized things at their size:

- A group with a box, or a fixed `width` or `height` (on that axis), counts as its own box in its
  parent. Its children's glows and shadows paint outside it without moving its neighbors, so a row of
  keycaps stays evenly spaced however much the legends glow.
- Inside a group, `sizing="geometry"` lays the children out by their geometry, so the effect paints over
  the padding instead of pushing it out. Use it on the key itself to keep the glow from growing the key.

A content-sized group without a box still grows by its children's effects.

```python
import svgwriter as svg

def glowing_key(label: str, sizing: svg.types.SizingMode = "visual") -> svg.VStack:
    legend = svg.text(label, font_size=12)
    legend.filter = svg.filters.glow(radius=3)
    return svg.VStack(legend, padding=6, align="center", fill="box", sizing=sizing)

grown, kept = glowing_key("A"), glowing_key("A", sizing="geometry")
print(round(grown.bbox.height, 1))                           # 37.4: grown by the glow
print(round(kept.bbox.height, 1))                            # 25.4: the text and padding only

def cap(**size):
    face = svg.rect(0, 0, 20, 20, fill="white")
    face.filter = svg.filters.glow(radius=3)
    return svg.VStack(face, sizing="geometry", **size)

loose, even = svg.HStack(cap(), cap(), gap=2), svg.HStack(cap(width=20), cap(width=20), gap=2)
print(loose.bbox.width)                                      # 66: room for both glows
print(even.bbox.width)                                       # 42: the glows paint over the gap
svg.show(grown, kept, loose, even)
```

## Text sizes

Text is measured by its line box: the advance width of its characters, shaped like the renderer shapes
them, and the font's ascent and descent. Labels of one font size have one height whatever their letters,
so a row of `"7"` and `"-"` keys lines up. Labels of different sizes in a row line up by their baselines
with `align="baseline"`, as a price and its unit do:

```python
import svgwriter as svg

pricing = svg.HStack(svg.text("$19", font_size=32, font_weight="bold"),
                     svg.text("per month", font_size=12).as_role("caption"), gap=6, align="baseline")
print(pricing[0].baseline_left.y == pricing[1].baseline_left.y)
pricing
```

`"baseline"` is for rows only: on a `VStack` it raises a `ValueError` saying to use an `HStack`. A child
without text counts its bottom edge as its baseline. Fonts and how text is measured are in {doc}`fonts`.

## Units

Lengths are numbers of user units or lengths with units: `"2mm"`, `svg.mm(2)`, `"0.5in"`. In a document
whose `viewBox` counts in a physical unit, as `svg.Document(size="a4")` does in millimeters, lengths with
units convert to that unit, so `gap=svg.mm(2)` is two millimeters on paper, as it is for attributes
and path tools ({doc}`units`).

```python
import svgwriter as svg

doc = svg.Document(size="a6-landscape")
panel = doc.add(svg.VStack(doc.rect(0, 0, 40, 10), doc.rect(0, 0, 40, 10), gap=svg.mm(3), padding="5mm"))
print(panel.bbox)
doc
```

## Layout order and drawing order

A layout keeps the layout order of its children (its `slots`) apart from their drawing order.
`to_front()`, `to_back()`, `bring_forward()`, `send_backward()`, `swap()` and `sort()` change only which
child paints over which; nothing moves. `layout.reorder(child, index)` changes the place in the layout and
leaves the drawing order alone. It works for stacks and grids.

```python
import svgwriter as svg

a, b, c = (svg.rect(0, 0, 20, 20, fill=color) for color in ("tomato", "gold", "teal"))
row = svg.HStack(a, b, c, gap=4)
a.to_front()                 # a now paints over b and c, still first in the row
row.reorder(c, 0)            # c goes first in the row, still painted between b and a
print([round(child.bbox.x) for child in row.slots])
row
```

## Figures, graphs, pictures and documents

Layouts take whatever `doc.add` takes: matplotlib figures, networkx graphs, numpy arrays and PIL images,
objects with `_repr_svg_`, and other documents, which nest as vectors at their page size
({doc}`python-objects`):

```python
import numpy as np
import svgwriter as svg

badge = svg.Document(40, 40)
badge += svg.circle(20, 20, 18, fill="tomato")
row = svg.HStack(badge, np.linspace(0, 1, 60).reshape(3, 20), gap=8, align="center")
print([child.tag for child in row])
svg.show(badge, row)
```

A nested `<svg>` is placed by its `x` and `y` (SVG 1.1 gives it no transform) and measured by its
viewport. When pixels are wanted instead, `doc.to_image(scale=2)` is a picture of the page, sized to
the page in user units.

To scale one drawing into a box without a layout, `el.fit(box)` keeps the aspect and centers it
(`mode="cover"` fills the box, `mode="fill"` stretches; `at="top_left"` and the other point names line it
up). The box is a `BBox`, an element (its box) or a `(width, height)` size at the origin:

```python
import svgwriter as svg

page = svg.Document(120, 70)
box = svg.BBox(5, 5, 60, 60)
page.rect(box.x, box.y, box.width, box.height, fill="none", stroke="gray", stroke_dasharray=3)
logo = page.group(svg.circle(0, 0, 30), svg.rect(20, -10, 80, 20), fill="teal")   # hangs off the corner
page
```

Fitted into the dashed box, it shrinks to the box's width and sits centered in it:

```python
logo.fit(box)
print(logo.bbox)
page
```

## Seeing the boxes

`layout.debug()` returns an overlay of the layout and every layout inside it: content boxes in blue,
padding in green, the gaps between children in pink, each outline in red with its type and size.
Hovering an area in a browser names it and its size. The overlay is a new group in the layout's parent
coordinates, attached nowhere: add it to look, remove it to hide it. It never goes into the layout, so
nothing of it is saved unless you add it to the document yourself.

```python
import svgwriter as svg

doc = svg.Document()
card = doc.add(svg.VStack(svg.text("Inbox", font_size=14),
                          svg.HStack(svg.rect(0, 0, 30, 20), svg.rect(0, 0, 40, 20), gap=8),
                          gap=6, padding=12, fill="white", stroke="#d4d4d8"))
view = doc.add(card.debug())      # look
view.remove()                     # and hide again before saving
quiet = card.debug(labels=False)  # areas only, no text
svg.show(doc, view, quiet)
```

The overlay is a snapshot: take a new one after changing the layout. For the outlines of plain shapes,
`doc.wireframe(bounds=True)` draws every shape's box ([See your drawing](show.md#seeing-the-geometry)).

## Your own layout

A layout of your own subclasses `svg.Layout` and defines `arrange(children, width, height)`: place the
flowing children (pinned ones are left out) in the content box with `self.put(child, x=x, y=y)`, measure them
with `self.box_of(child)`, and return the content's width and height. `width` and `height` are the content
box's size when the layout's own size fixes it, else None. The padding, the box, size limits and pins come
with `svg.Layout`, and the layout saves and reopens as itself; `@svg.component` also lists it
({doc}`components`). A subclass without `arrange()` raises a `TypeError` naming the class when it is made.

```python
import svgwriter as svg


class Staircase(svg.Layout):
    def arrange(self, children, width, height):
        x = y = 0.0
        for child in children:
            box = self.box_of(child)
            self.put(child, x=x, y=y)
            x, y = x + box.width, y + box.height
        return x, y


steps = Staircase(*(svg.rect(0, 0, 20, 10, fill="teal") for _ in range(4)), padding=4, fill="surface")
print(steps.bbox)
steps
```

## Output and export

A layout writes `<g transform="...">` groups and sized rects: no CSS layout and no `foreignObject`. Read
back with `Document.open` or `Document.from_string`, svgwriter's layouts come back as live layouts
([components](components.md#function-components)); other programs, and `Document.open(path, plain=True)`, see
plain groups. PDF, PowerPoint, PNG and every other [format](export.md) draw the same positions as the SVG.

## When a layout complains

| Message | Fix |
| --- | --- |
| `ValueError: unknown align 'middle'; choose one of start, center, end, stretch, baseline` | use one of the names listed; each option's message lists its own |
| `ValueError: align='baseline' lines up the text of a row: use it on an HStack` | baseline alignment is for rows |
| `ValueError: padding is one length, (vertical, horizontal) or (top, right, bottom, left), not 3 values` | give one, two or four lengths |
| `TypeError: Grid.__init__() missing 1 required keyword-only argument: 'columns'` | a grid needs `columns=` |
| `ValueError: <rect> is not a child of this grid` | add the child to the grid before `span()` |
| `ValueError: <rect> belongs to another element; remove it there first, or pin a clone()` | `pin` takes a child of this layout or a free element |
| `ValueError: unknown point 'topright'; did you mean 'top_right'?` | point names are `"top_right"` (or `"top-right"`); a name close to none lists them all |
| `UnknownNameError: unknown callout 'blob'; it is one of ...` | a name from `svg.callouts.list()`, or register the outline |
| `LayoutOverflowWarning: HStack overflows its width: ...` | see [Sizing children](#sizing-children) |
| `TypeError: Staircase can't be made: it doesn't define arrange()` | define `arrange(self, children, width, height)` |

The [layout reference](../reference/layout.md) lists every class, argument and attribute.
