# Device frames

`svg.frames.phone(content)` and `svg.frames.browser(content)` draw a device around a drawing: a phone with a
camera pill, a status bar and a home indicator, or a browser window with tabs and an address. Use them for
app mockups, screenshots in a landing page and slides that show a product.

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

## Browser windows

`size=` is the page area, under the tabs and the toolbar: a pair, a `PageSize` or a size name (`"desktop"`, the
default, is 1280 x 800). `url=` fills the address field: an `https://`
address shows a lock and drops the scheme, and the host is drawn darker than the path. `tabs=` lists the
open tabs, the first one active; without it the window buttons move into the toolbar.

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
| `frame.bezel` | the phone's body (the theme's `surface`) |
| `frame.camera` | the phone's front glass and camera pill |
| `frame.screen` | the screen behind the content |
| `frame.status` | the phone's status bar and home indicator (text and icons) |
| `frame.chrome` | the browser's strip of tabs |
| `frame.toolbar` | the active tab and the toolbar |
| `frame.field` | the address field |
| `frame.text`, `frame.icon` | the address and tab titles, and the buttons and muted text |
| `frame.control`, `frame.edge` | the window buttons and dividers, and the window's outline |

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

The status bar draws its signal, network and battery from the icon catalog (`ui.signal`, `ui.wifi`,
`ui.battery`), and the toolbar its buttons and lock ({doc}`icons`).

## Saving and your own frames

Both frames are components (`frames.phone`, `frames.browser`): a saved file keeps the arguments, with the
content as part of the drawing, and opening it gives the frame back. `svg.components.list("frames")` lists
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
