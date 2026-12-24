# Device and window mockups

`svg.mockups` draws a device or a window around a drawing, for app mockups, screenshots in a landing page,
slides that show a product and code in a talk:

| Mockup | Tag | Draws |
| --- | --- | --- |
| `svg.mockups.Phone` | device | a phone with a camera, a status bar and a home indicator, in five shapes |
| `svg.mockups.Tablet` | device | a tablet with an even bezel, a camera and a status bar |
| `svg.mockups.Laptop` | device | a laptop's open lid over its base |
| `svg.mockups.Browser` | window | a browser window with tabs and an address |
| `svg.mockups.Window` | window | a desktop app window with a title bar |
| `svg.mockups.Editor` | window | a code editor with file tabs, a file list and a status bar |
| `svg.mockups.Terminal` | window | a terminal with commands and their output |

`svg.CodeBlock` is the highlighted code the editor shows, and works on its own too ([Code blocks](#code-blocks)).

```python
import svgwriter as svg

screen = svg.VStack(
    svg.text("Inbox", font_size=28, font_weight="bold"),
    svg.text("3 new messages", font_size=15).as_role("caption"),
    width=360, height=760, padding=(72, 24), gap=6,
)
doc = svg.Document(420, 820)
phone = doc.add(svg.mockups.Phone(screen)).translate(16, 16)
phone.status = "10:10"                         # setting a parameter draws the phone again
doc
```

Every mockup is a `svg.mockups.Mockup`, a layout with one content slot: move it, scale it, put it in a stack
or a grid. It wraps one piece of content in fixed decoration, where a layout arranges several children
([Shapes, icons, mockups and components](components.md#shapes-icons-mockups-and-components)). Each takes the
same four keywords: `size=` (the screen), `fit=`, `corner_radius=` and `shadow=`, a theme elevation token
(`"card"`, `"raised"`, `"overlay"`) or a level (1 for a card, 3 for an overlay) that lifts it off the page.
Every parameter is an attribute too, and setting one draws the mockup again.

## Fitting the content

The content is drawn at any size and fitted to the screen the way `element.fit` does it: by default
(`fit="contain"`) whole, keeping its shape, lined up with the top. `fit="cover"` fills the screen and crops
what is outside it, `fit="fill"` stretches, and `fit="none"` keeps the content's size at the top left. Either
way the content is clipped to the screen's rounded corners, so a full-bleed background follows them. The
fitting follows the content: when it changes size, or `mockup.content = other` swaps it, the mockup fits it
again.

`size=` is the screen's size: a pair in user units, a `PageSize` or a size name (`"phone"`, the default, is
360 x 760 like `svg.Document(size="phone")`; `"phone-landscape"` turns it), and `corner_radius=` is its corner
radius (13% of the shorter side by default on a phone).

## Phone shapes

`shape=` picks the phone: `"island"` (the default) has a camera pill at the top center, `"notch"` a notch cut
into the top edge, `"punch_hole"` a round camera hole, `"foldable"` an unfolded foldable with a fold down the
middle (680 x 760) and `"flip"` an open flip phone with a fold across (360 x 860); `shape=None` draws no
camera. The status bar and home indicator draw over the content, as on a real screen: leave the top 52 units
(44 beside a notch, 34 for the other shapes) and the bottom 20 free, or turn them off with `status=False`. A
string sets the time the status bar shows:

```python
photo = svg.rect(0, 0, 300, 600, fill=svg.gradients.blend("#1e3a8a", "#38bdf8", angle=90))
phones = [svg.mockups.Phone(photo.clone(), (300, 600), shape=shape, status="7:30")
          for shape in ("island", "notch", "punch_hole")]
doc = svg.Document()
doc.add(svg.HStack(*phones, svg.mockups.Phone(photo.clone(), shape="flip", fit="cover"),
                   gap=40, align="end", color_scheme="dark"))
doc.fit_to_content(padding=20)
```

## Tablets and laptops

`svg.mockups.Tablet` is a tablet with an even bezel and a camera in it, the status bar of the phone and a
home indicator; its screen defaults to `"tablet"`, 820 x 1180, and `"tablet-landscape"` turns it.
`svg.mockups.Laptop` puts the screen in a laptop's lid, over a base that reaches a little past the lid on both
sides; its screen defaults to `"laptop"`, 1440 x 900. A mockup is content like any other, so a browser goes on
the laptop's screen:

```python
page = svg.VStack(svg.text("Dashboard", font_size=40, font_weight="bold"), width=1440, height=806, padding=60)
site = svg.mockups.Browser(page, (1440, 806), address="https://example.org/dashboard")
pad = svg.mockups.Tablet(svg.rect(0, 0, 820, 1180, fill="#e0f2fe"), shadow=1)
doc = svg.Document()
doc.add(svg.HStack(svg.mockups.Laptop(site, fit="fill", shadow=2), pad, gap=80, align="end"))
doc.fit_to_content(padding=40)
```

## Browser windows

`size=` is the page area, under the tabs and the toolbar: a pair, a `PageSize` or a size name (`"desktop"`, the
default, is 1280 x 800). `address=` fills the address field: an `https://` address shows a lock and drops the
scheme, and the host is drawn darker than the path. `tabs=` lists the open tabs, the first one active; without
it the window buttons move into the toolbar. `corner_radius=` rounds the window's corners (12 by default).

```python
page = svg.VStack(
    svg.text("Ship faster", font_size=48, font_weight="bold"),
    svg.text("Everything your team needs, in one place.", font_size=20).as_role("caption"),
    width=960, height=540, padding=80, gap=12,
)
doc = svg.Document(1000, 680)
window = doc.add(svg.mockups.Browser(page, (960, 540), address="https://example.org/pricing",
                                     tabs=["Pricing", "Docs", "Blog"])).translate(20, 20)
window.tabs = ["Pricing", "Docs"]
doc
```

## App windows

`svg.mockups.Window` is a desktop window: a title bar with the window buttons and an optional `title=` over the
content. Without a `size=` the content area is the content's own size, so a layout shows as it is; with one
the content is fitted to it. `chrome=` picks the buttons: `"mac"` draws three round ones at the left with the
title centered, `"windows"` minimize, maximize and close glyphs at the right with the title at the left, and
`"plain"` none. The buttons are generic mockup shapes.

```python
def settings(theme: str) -> svg.VStack:
    rows = [svg.HStack(svg.text(name, font_size=15), svg.Spacer(), svg.text(value, font_size=15).as_role("caption"),
                       width=380) for name, value in (("Theme", theme), ("Font size", "14"), ("Autosave", "On"))]
    return svg.VStack(*rows, padding=24, gap=14, width=428)

doc = svg.Document()
doc.add(svg.HStack(svg.mockups.Window(settings("Light"), title="Settings", shadow="card"),
                   svg.mockups.Window(settings("Dark"), title="Settings", chrome="windows", color_scheme="dark",
                                      shadow="card"),
                   gap=40))
doc.fit_to_content(padding=30)
```

`corner_radius=` rounds the corners (10 by default), and `color_scheme="dark"` draws the window and its content
in the dark side of the theme ([Colors and dark mockups](#colors-and-dark-mockups)).

## Code blocks

`svg.CodeBlock(code)` draws source code as real text: each line is a `<text>` with its spaces kept and a
`<tspan>` per highlighted run, in the theme's monospace font. `language=` is a Pygments name or alias
(`"python"`, the default, `"js"`, `"rust"`, `"bash"`, `"diff"`, ...; `None` or `"text"` for plain code),
`line_numbers=True` numbers the lines from `start=`, and `highlight=` marks lines with a band:

```python
source = '''from dataclasses import dataclass

@dataclass
class Point:
    x: float = 0.0  # across
    y: float = 0.0

    def moved(self, dx: float) -> "Point":
        return Point(self.x + dx, self.y)'''
doc = svg.Document()
doc.add(svg.VStack(svg.CodeBlock(source, line_numbers=True, highlight=[8, 9]),
                   svg.CodeBlock("$ pip install pysvgwriter\nInstalled pysvgwriter", language=None, prompt="$ ",
                                 color_scheme="dark"),
                   gap=20, align="start"))
doc.fit_to_content(padding=20)
```

Highlighting needs Pygments, the `code` extra (`pip install "pysvgwriter[code]"`). Without it the code is drawn
plain in the text color, and naming a language warns once. `prompt=` makes the code a terminal session: lines
starting with the prompt are commands and the others output. `font_size=` and `font_family=` set the font,
`padding=`, `line_height=`, `tab_size=` (4) and `corner_radius=` the spacing, `min_width=` the narrowest box
(for a column of blocks of one width), `background=False` drops the box
and `color_scheme="dark"` draws the block in the dark side of the theme whatever is around it. The block is a
component (`code_block`): setting a parameter (`block.code = new`) draws it again, and a saved file reopens
it.

The colors are theme roles, so `doc.theme = svg.themes.get("dracula")` restyles the code too:

| Role | Paints |
| --- | --- |
| `code` | the text and its font (the theme's `monospace`) |
| `code.keyword`, `code.type`, `code.function`, `code.decorator` | keywords, classes and types, function and built-in names, decorators |
| `code.string`, `code.number`, `code.constant` | strings, numbers, `True` / `None` and other constants |
| `code.comment`, `code.operator`, `code.punctuation` | comments (italic), operators, brackets and commas |
| `code.inserted`, `code.deleted`, `code.error` | the lines of a diff, and errors |
| `code.prompt`, `code.output` | a session's prompts and output |
| `code.gutter`, `code.highlight`, `code.background` | the line numbers, the highlighted lines' band and the box |

A block with `color_scheme="dark"`, or inside a dark mockup, takes these roles from the dark side of the theme.
The token colors start from the palette (`primary`, `success`, `warning`, ...) and lean toward the
foreground, so they read on the background and the surface.

## Code editors

`svg.mockups.Editor(code)` shows code in a code editor window: the title bar, a strip of file tabs (`tabs=`,
the first one active), the code with line numbers, and a status bar with the language and the encoding. The
language comes from `language=`, else from the first tab's file name. `files=` adds a file list at the left
(two leading spaces indent an entry, a trailing `/` makes a folder; the active tab's file is selected) and
`activity=True` a column of icons beside it:

```python
code = '''def fibonacci(n: int) -> list[int]:
    """The first n Fibonacci numbers."""
    numbers = [0, 1]
    while len(numbers) < n:
        numbers.append(numbers[-1] + numbers[-2])
    return numbers[:n]'''
doc = svg.Document()
editor = doc.add(svg.mockups.Editor(code, tabs=["fibonacci.py", "README.md"],
                                    files=["src/", "  fibonacci.py", "tests/", "  test_fibonacci.py", "README.md"],
                                    activity=True, highlight=5, title="numbers", color_scheme="dark", shadow=2))
editor.highlight = [4, 5]
doc.fit_to_content(padding=30)
```

Without a `size=` the code area fits the code (at least 480 x 200); with one, longer code is clipped.
`line_numbers=`, `highlight=` and `status=` (a list of items, or `False` for no bar) set the rest. Any drawing
works as the content too, shown at its own size; pass a `CodeBlock` for full control of the code.

## Terminals

`svg.mockups.Terminal(session)` is a terminal window. Lines starting with `prompt=` (`"$ "` by default) are
commands, the prompt in the `code.prompt` role, and the rest is output; a block cursor follows the last line
(`cursor=False` drops it). A terminal is dark by default (its `color_scheme` starts as `"dark"`);
`color_scheme="auto"` follows the theme around it:

```python
session = "$ python greet.py --name mockups\nHi mockups!\n$ ls\ngreet.py  notes.md\n$ "
doc = svg.Document()
doc.add(svg.HStack(svg.mockups.Terminal(session, title="shell"),
                   svg.mockups.Terminal(session, title="shell", color_scheme="auto", chrome="plain", font_size=13),
                   gap=30))
doc.fit_to_content(padding=30)
```

## Pointing into the screen

`mockup.screen` is the screen itself, a part of the mockup, so its points and box place other elements on it
wherever the mockup goes, and callouts can point at it:

```python
doc = svg.Document(640, 860)
phone = doc.add(svg.mockups.Phone(svg.rect(0, 0, 360, 760, fill="#f1f5f9"))).translate(30, 30)
badge = doc.add(svg.circle(0, 0, 14, fill="crimson"))
badge.place(phone.screen.top_right + (-24, 72))
note = doc.add(svg.Callout("New this week", target=phone.screen, width=150, stroke="#94a3b8"))
note.right_of(phone, gap=40)                  # the tail turns to the screen wherever the note goes
print(phone.screen.width, phone.content is not None)
doc
```

`mockup.content` is the content as it was given; its fitting is on the group around it. A
[`Callout`](layout.md#callouts) with `target=` keeps its tail on the element it names.

## Parts

`mockup.parts` names the pieces of the frame (`phone.parts.bezel`, `browser.parts.address_bar`,
`window.parts.title`, ...); `list(mockup.parts)` lists them and each class's reference names them all. An edit
to a part is kept when the mockup draws again and saved with the file, and `mockup.parts.reset("bezel")`
drops it:

```python
phone = svg.mockups.Phone(shape="notch")
phone.parts.bezel.fill = "#334155"
phone.parts.status_bar.opacity = 0.6
phone.shape = "punch_hole"                    # drawn again; the edits stay
print(list(phone.parts))
phone
```

`fill=` and `stroke=` paint a box the size of the mockup behind it (`mockup.box`), as on any layout. Asking for
a part the mockup does not have raises an `AttributeError` listing the ones it has; each phone shape has its
own camera part (`island`, `notch`, `punch_hole`, ...). The `parts=` keyword takes the edits as data
(`parts={"bezel": {"fill": "#334155"}}`), the way a saved file records them.

## Colors and dark mockups

The mockups take their colors from the theme's `mockup.*` roles, so a theme restyles them:

| Role | Paints |
| --- | --- |
| `mockup.bezel` | the phone's, tablet's and laptop's body (the theme's `surface`) |
| `mockup.camera` | the devices' front glass and the phone's camera |
| `mockup.screen` | the screen behind the content |
| `mockup.status` | the phone's status bar and home indicator (text and icons) |
| `mockup.chrome` | the browser's strip of tabs, the windows' title bars and the editor's bars |
| `mockup.toolbar` | the active tab and the toolbar |
| `mockup.field` | the address field |
| `mockup.text`, `mockup.icon` | the address and tab titles, and the buttons and muted text |
| `mockup.control`, `mockup.edge` | the window buttons, the phone's fold and the dividers, and the window's outline |
| `mockup.sidebar`, `mockup.selection` | the editor's file list and its selected file |
| `mockup.accent` | the editor's active tab line and activity marker |

`color_scheme="dark"` draws the mockup and its content in the dark side of the theme (see
[Part of a drawing in another theme](themes.md#part-of-a-drawing-in-another-theme)): a dark body with light
status text, and on the screen the content's roles take the dark side and unstyled text draws light. On a
`default` page that side is Default Dark; give your theme a `dark=` side to choose it:

```python
app = svg.VStack(svg.text("Inbox", font_size=28, font_weight="bold"),
                 svg.text("3 new messages").as_role("caption"), width=360, height=760, padding=(72, 24), gap=6)
doc = svg.Document(420, 820)
doc.theme = svg.themes.get("default").replace(dark={"palette": {"background": "#0c111b", "foreground": "#f2f3f5",
                                                              "surface": "#1b1d22", "primary": "#7dd3fc"}})
doc.color_scheme = "light"                     # the page stays light; the phone shows the dark side
doc.add(svg.mockups.Phone(app, color_scheme="dark")).translate(16, 16)
doc
```

`color_scheme="light"` keeps a mockup light on a dark page.

The status bar draws its signal, network and battery from the icon catalog (`devices.signal`, `devices.wifi`,
`devices.battery`), and the toolbar its buttons and lock ({doc}`icons`).

## Saving and your own mockups

Every mockup is a component (`mockups.phone`, `mockups.editor`, ...): a saved file keeps the parameters and
the edits of the parts, with the content as part of the drawing, and opening it gives the mockup back.
`svg.mockups.list()` lists them, and `svg.mockups.list("device")` or `svg.mockups.list("window")` one kind.

A mockup of your own subclasses `svg.mockups.Mockup`: `insets()` gives the room around the screen (top, right,
bottom, left) and `decorate(box)` returns the named parts, drawn in order around the screen's `box`;
`self.view(box)` is the clipped screen with the content fitted in it. Register it with `@svg.component` to
save and reopen it ({doc}`components`):

```python
@svg.component("studio.watch", category="mockups", tags=("device",))
class Watch(svg.mockups.Mockup):
    def __init__(self, content: svg.Element | None = None, size: tuple[float, float] = (180, 180), **kwargs):
        super().__init__(content, size, fit="cover", **kwargs)

    def insets(self) -> tuple[float, float, float, float]:
        return (14, 14, 14, 14)

    def decorate(self, box: svg.BBox) -> dict[str, svg.Element]:
        body = svg.rect(0, 0, box.right + 14, box.bottom + 14, rx=box.width * 0.3).as_role("mockup.bezel")
        return {"bezel": body, "view": self.view(box, radius=box.width * 0.24)}

doc = svg.Document(240, 240)
watch = doc.add(Watch(svg.rect(0, 0, 10, 10, fill="teal"), color_scheme="dark")).translate(30, 30)
print(svg.mockups.list("device"), list(watch.parts))
svg.registry.component.unregister("studio.watch")
doc
```

## When a mockup complains

| Message | Fix |
| --- | --- |
| `ValueError: unknown phone shape 'round': use 'island', 'notch', 'punch_hole', 'foldable', 'flip' or None` | one of the [phone shapes](#phone-shapes) |
| `ValueError: unknown window chrome 'linux': use 'mac', 'windows', 'plain'` | one of the three |
| `ValueError: fit is "contain", "cover", "fill" or "none" ..., got 'stretch'` | see [Fitting the content](#fitting-the-content) |
| `UnknownNameError: unknown size 'watch'; ...` | a `(width, height)` pair, a `PageSize` or a registered size name |
| `ValueError: a mockup's shadow is 'card', 'raised', 'overlay', a level of 0 or more, or None; got 'huge'` | an elevation token or a level |
| `UnknownNameError: no highlighter for the language 'pythn': ...` | a Pygments name or alias, or `"text"` |

The [mockups reference](../reference/components.md#mockups) lists every class and its parts, and
[code blocks](../reference/components.md#code-blocks) every `CodeBlock` option. Mockups export like any
drawing; the screen's rounded corners are a clip, and [What each format keeps](export.md#what-each-format-keeps)
says how each format draws clipping and the shadows.
