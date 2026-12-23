# Frames

`svg.frames` draws a device or a window around a drawing, for app mockups, screenshots in a landing page,
slides that show a product and code in a talk:

| Frame | Draws |
| --- | --- |
| `svg.frames.phone` | a phone with a camera pill, a status bar and a home indicator |
| `svg.frames.tablet` | a tablet with an even bezel, a camera and a status bar |
| `svg.frames.laptop` | a laptop's open lid over its base |
| `svg.frames.browser` | a browser window with tabs and an address |
| `svg.frames.window` | a desktop app window with a title bar |
| `svg.frames.editor` | a code editor with file tabs, a file list and a status bar |
| `svg.frames.terminal` | a terminal with commands and their output |

`svg.CodeBlock` is the highlighted code the editor shows, and works on its own too ([Code blocks](#code-blocks)).

```python
import svgwriter as svg

screen = svg.VStack(
    svg.text("Inbox", font_size=28, font_weight="bold"),
    svg.text("3 new messages", font_size=15).as_role("caption"),
    width=360, height=760, padding=(72, 24), gap=6,
)
doc = svg.Document(420, 820)
doc.add(svg.frames.phone(screen)).translate(16, 16)
```

Each factory returns a `DeviceFrame`, a group like any other: move it, scale it, put it in a layout. A frame
wraps one piece of content in fixed decoration, where a layout arranges several children
([Shapes, icons, frames and components](components.md#shapes-icons-frames-and-components)).
Every frame takes `shadow=`, an elevation level (1 for a card, 3 for an overlay) that lifts it off the page.

## Fitting the content

The content is drawn at any size and fitted to the screen the way `element.fit` does it: by default whole,
keeping its shape, lined up with the top. `fit="cover"` fills the screen and crops what is outside it, and
`fit="fill"` stretches. Either way the content is clipped to the screen's rounded corners, so a full-bleed
background follows them.

The phone's status bar and home indicator draw over the content, as on a real screen: leave the top 52 units
(34 with `notch=False`) and the bottom 20 free, or turn them off with `status=False`. A string sets the time
the status bar shows:

```python
doc = svg.Document(760, 640)
photo = svg.rect(0, 0, 300, 600, fill=svg.gradients.blend("#1e3a8a", "#38bdf8", angle=90))
doc.add(svg.frames.phone(photo, (300, 600), color_scheme="dark", status="7:30")).translate(10, 10)
doc.add(svg.frames.phone(photo.clone(), (300, 600), notch=False, radius=18)).translate(380, 10)
```

`screen=` is the screen's size: a pair in user units, a `PageSize` or a size name (`"phone"`, the default, is
360 x 760 like `svg.Document(size="phone")`; `"phone-landscape"` turns it), and `radius=` is its corner radius
(13% of the shorter side by default).

## Tablets and laptops

`svg.frames.tablet` is a tablet with an even bezel and a camera in it, the status bar of the phone (without the
pill) and a home indicator; its screen defaults to `"tablet"`, 820 x 1180, and `"tablet-landscape"` turns it.
`svg.frames.laptop` puts the screen in a laptop's lid, over a base that reaches a little past the lid on both
sides; its screen defaults to `"laptop"`, 1440 x 900. A frame is content like any other, so a browser goes on
the laptop's screen:

```python
page = svg.VStack(svg.text("Dashboard", font_size=40, font_weight="bold"), width=1440, height=806, padding=60)
site = svg.frames.browser(page, (1440, 806), url="https://example.org/dashboard")
pad = svg.frames.tablet(svg.rect(0, 0, 820, 1180, fill="#e0f2fe"), shadow=1)
doc = svg.Document()
doc.add(svg.HStack(svg.frames.laptop(site, fit="fill", shadow=2), pad, gap=80, align="end"))
doc.fit_to_content(padding=40)
```

## Browser windows

`size=` is the page area, under the tabs and the toolbar: a pair, a `PageSize` or a size name (`"desktop"`, the
default, is 1280 x 800). `url=` fills the address field: an `https://`
address shows a lock and drops the scheme, and the host is drawn darker than the path. `tabs=` lists the
open tabs, the first one active; without it the window buttons move into the toolbar. `radius=` rounds the
window's corners (12 by default) and `shadow=` lifts it.

```python
page = svg.VStack(
    svg.text("Ship faster", font_size=48, font_weight="bold"),
    svg.text("Everything your team needs, in one place.", font_size=20).as_role("caption"),
    width=960, height=540, padding=80, gap=12,
)
doc = svg.Document(1000, 680)
window = doc.add(svg.frames.browser(page, (960, 540), url="https://example.org/pricing",
                                    tabs=["Pricing", "Docs", "Blog"])).translate(20, 20)
```

## App windows

`svg.frames.window` is a desktop window: a title bar with the window buttons and an optional `title=` over the
content. Without a `size=` the content area is the content's own size, so a layout shows as it is; with one
the content is fitted to it (`fit=None` keeps its size at the top left). `chrome=` picks the buttons: `"mac"`
draws three round ones at the left with the title centered, `"windows"` minimize, maximize and close glyphs at
the right with the title at the left, and `"plain"` none. The buttons are generic mockup shapes.

```python
def settings(theme: str) -> svg.VStack:
    rows = [svg.HStack(svg.text(name, font_size=15), svg.Spacer(), svg.text(value, font_size=15).as_role("caption"),
                       width=380) for name, value in (("Theme", theme), ("Font size", "14"), ("Autosave", "On"))]
    return svg.VStack(*rows, padding=24, gap=14, width=428)

doc = svg.Document()
doc.add(svg.HStack(svg.frames.window(settings("Light"), title="Settings", shadow=1),
                   svg.frames.window(settings("Dark"), title="Settings", chrome="windows", color_scheme="dark",
                                     shadow=1),
                   gap=40))
doc.fit_to_content(padding=30)
```

`radius=` rounds the corners (10 by default), and `color_scheme="dark"` draws the window and its content in
the dark side of the theme ([Colors and dark frames](#colors-and-dark-frames)).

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
`padding=`, `line_height=`, `tab_size=` and `corner_radius=` the spacing, `background=False` drops the box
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

A block with `color_scheme="dark"`, or inside a dark frame, takes these roles from the dark side of the theme.
The token colors start from the palette (`primary`, `success`, `warning`, ...) and lean toward the
foreground, so they read on the background and the surface.

## Code editors

`svg.frames.editor(code)` shows code in a code editor window: the title bar, a strip of file tabs (`tabs=`, the
first one active), the code with line numbers, and a status bar with the language and the encoding. The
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
doc.add(svg.frames.editor(code, tabs=["fibonacci.py", "README.md"], files=["src/", "  fibonacci.py", "tests/",
                                                                      "  test_fibonacci.py", "README.md"],
                          activity=True, highlight=5, title="numbers", color_scheme="dark",
                          shadow=2))
doc.fit_to_content(padding=30)
```

Without a `size=` the code area fits the code (at least 480 x 200); with one, longer code is clipped.
`line_numbers=`, `highlight=` and `status=` (a list of items, or `False` for no bar) set the rest. Any drawing
works as the content too, shown at its own size; pass a `CodeBlock` for full control of the code.

## Terminals

`svg.frames.terminal(session)` is a terminal window. Lines starting with `prompt=` (`"$ "` by default) are
commands, the prompt in the `code.prompt` role, and the rest is output; a block cursor follows the last line
(`cursor=False` drops it). A terminal is dark by default (`color_scheme="dark"`); `color_scheme="auto"` follows the theme
around it:

```python
session = "$ python greet.py --name frames\nHi frames!\n$ ls\ngreet.py  notes.md\n$ "
doc = svg.Document()
doc.add(svg.HStack(svg.frames.terminal(session, title="shell"),
                   svg.frames.terminal(session, title="shell", color_scheme="auto", chrome="plain", font_size=13),
                   gap=30))
doc.fit_to_content(padding=30)
```

## Pointing into the screen

`frame.screen` is the screen itself, a child of the frame, so its points and box place other elements on it
wherever the frame goes, and callouts can point at it:

```python
doc = svg.Document(640, 860)
phone = doc.add(svg.frames.phone(svg.rect(0, 0, 360, 760, fill="#f1f5f9"))).translate(30, 30)
badge = doc.add(svg.circle(0, 0, 14, fill="crimson"))
badge.place(phone.screen.top_right + (-24, 72))
note = doc.add(svg.Callout("New this week", target=phone.screen, width=150, stroke="#94a3b8")).translate(470, 360)
print(phone.screen.width, phone.display is not None)
```

`frame.display` is the content as it was given; its fitting is on the group around it.

## Colors and dark frames

The frames take their colors from the theme's `frame.*` roles, so a theme restyles them:

| Role | Paints |
| --- | --- |
| `frame.bezel` | the phone's, tablet's and laptop's body (the theme's `surface`) |
| `frame.camera` | the devices' front glass and the phone's camera pill |
| `frame.screen` | the screen behind the content |
| `frame.status` | the phone's status bar and home indicator (text and icons) |
| `frame.chrome` | the browser's strip of tabs, the windows' title bars and the editor's bars |
| `frame.toolbar` | the active tab and the toolbar |
| `frame.field` | the address field |
| `frame.text`, `frame.icon` | the address and tab titles, and the buttons and muted text |
| `frame.control`, `frame.edge` | the window buttons and dividers, and the window's outline |
| `frame.sidebar`, `frame.selection` | the editor's file list and its selected file |
| `frame.accent` | the editor's active tab line and activity marker |

`color_scheme="dark"` draws the frame and its content in the dark side of the theme (see
[Part of a drawing in another theme](themes.md#part-of-a-drawing-in-another-theme)): a dark body with light
status text, and on the screen the content's roles take the dark theme and unstyled text draws light. On a
`light` page that side is the built-in `dark` theme; pair your theme with `dark=` to choose it:

```python
app = svg.VStack(svg.text("Inbox", font_size=28, font_weight="bold"),
                 svg.text("3 new messages").as_role("caption"), width=360, height=760, padding=(72, 24), gap=6)
doc = svg.Document(420, 820)
doc.theme = svg.themes.get("light").replace(dark={"palette": {"background": "#0c111b", "foreground": "#f2f3f5",
                                                              "surface": "#1b1d22", "primary": "#7dd3fc"}})
doc.color_scheme = "light"                     # the page stays light; the phone shows the dark side
doc.add(svg.frames.phone(app, color_scheme="dark")).translate(16, 16)
```

`color_scheme="light"` keeps a frame light on a dark page.

The status bar draws its signal, network and battery from the icon catalog (`devices.signal`, `devices.wifi`,
`devices.battery`), and the toolbar its buttons and lock ({doc}`icons`).

## Saving and your own frames

Every frame is a component (`frames.phone`, `frames.editor`, ...): a saved file keeps the arguments, with
the content as part of the drawing, and opening it gives the frame back. `svg.components.list("frames")` lists
them. A frame of your own is a function or class registered with `@svg.component` ({doc}`components`):

```python
@svg.component("studio.watch", category="frames")
def watch(content: svg.Element, size: float = 180) -> svg.Group:
    body = svg.rect(-14, -14, size + 28, size + 28, rx=size * 0.3).as_role("frame.bezel")
    face = svg.Group(content.fit(svg.BBox(0, 0, size, size), mode="cover"))
    face.clip(svg.rect(0, 0, size, size, rx=size * 0.24))
    return svg.Group(body, face, color_scheme="dark")

doc = svg.Document(240, 240)
doc.add(watch(svg.rect(0, 0, 10, 10, fill="teal"))).translate(30, 30)
print(svg.components.list("frames"))
svg.registry.component.unregister("studio.watch")
```
