# Project: a launch kit

You will build: everything a small app needs on launch day, from one brand hue: a theme and a logo, an icon
set, store screenshots in phones and a landing page in a browser, a 3D hero image, charts of the beta, a promo
GIF and video, a pitch deck and a press sheet, with one slider that restyles all of it, and one
`vecscript build` that writes every file.

The app is Tideline, a made-up habit tracker. Run the lesson from this folder with ``python launch_kit.py``, or
open ``launch_kit.ipynb``. It needs the ``office`` and ``3d`` extras (``pip install "vecscript[office,3d]"``),
and ``widget`` for the slider.

Skills from the whole course: themes of your own (module 3), icons and layout (modules 2 and 6), mockups and
charts (module 11), 3D (module 8), scenes (module 7), PowerPoint and PDF (module 10), sliders (module 9), and
projects, logos and a brand from one hue (this module).

```python
import subprocess
import sys
from collections.abc import Callable

from components import app_screen, beta

import vecscript as vs
from vecscript import scene3d
```

This folder is a project (lesson 12.1). `vecscript.toml` says what to build and names this very file as
the entry: `vecscript build` imports `launch_kit.py` and draws the pages of its `outputs`. `theme.toml`
holds the brand: a name, a tagline and one hue, with every color worked out from that hue as in lesson 12.3.

```toml
[brand]
name = "Tideline"
tagline = "Small habits, steady tides"
hue = 250

[palette]
primary = "=oklch(0.55, 0.15, {brand.hue})"
accent = "=oklch(0.80, 0.14, {brand.hue} + 140)"
```

`vs.Project.current()` is the project around this lesson, and its `theme` is that file, read.
`components/` holds the app's screens and reads the beta numbers from `assets/data/`, so the lesson
only shows the launch kit itself.

```python
kit = vs.Project.current()
BRAND = kit.theme
NAME, TAGLINE, SITE = BRAND.data.brand.name, BRAND.data.brand.tagline, BRAND.data.brand.site
BRAND.palette
```

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of Project: a launch kit" width="357"></p>

Every piece of the kit is a function of a theme. `brand(hue)` is the brand theme at another hue, so the
whole kit can be drawn at any hue. `HUE` is the slider (lesson 9.3) that will pick it; it starts where the
function it controls starts, at `START`, the hue `theme.toml` gives.

```python
START = BRAND.data.brand.hue
HUE = vs.widgets.Slider(0, 360, step=1, format="{:.0f}°")


def brand(hue: float) -> vs.Theme:
    """The brand theme with its colors worked out from *hue* (degrees)."""
    return BRAND.replace(data={"brand": {"hue": hue}})
```

The logo: the sun over two lines of tide on a rounded tile. The first wave sits a little below the tile's
center, the second just under the first, and the sun hangs from the tile's top right corner.

```python
def logo(theme: vs.Theme, size: float = 120) -> vs.Document:
    """The Tideline mark on a rounded tile, *size* wide."""
    palette = theme.palette
    doc = vs.Document(size, size, theme=theme)
    tile = doc.rect(width=size, height=size, rx=size * 0.24, fill=palette.primary)
    wave = vs.paths.wave(0, 0, size * 0.56, amplitude=size * 0.06, wavelength=size * 0.28, fill="none",
                         stroke=palette.on_primary, stroke_width=size * 0.075, stroke_linecap="round")
    first = doc.add(wave)
    first.align(tile, "center", offset=(0, size * 0.1))
    second = doc.add(wave.clone())
    second.below(first, gap=size * 0.08)
    sun = doc.circle(r=size * 0.11, fill=palette.accent)
    sun.align(tile, "center", to="top_right", offset=(-size * 0.3, size * 0.3))
    return doc


logo(BRAND)
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 2 of Project: a launch kit" width="120"></p>

One hue, many brands: the same logo at five hues. Pick one you like and write it into `theme.toml`.

```python
strip = vs.HStack(gap=16)
for hue in (10, 70, 150, 250, 310):
    label = vs.text(f"{hue}°", font_size=13)
    strip.add(vs.VStack(logo(brand(hue), 72), label, gap=8, align="center"))
row = vs.Document(theme=BRAND)
row.add(strip)
row.fit_to_content(padding=12)
```

<p align="center"><img src="outputs/09-1.svg" alt="Figure 3 of Project: a launch kit" width="448"></p>

The icon set: the app's four features, each a built-in icon (lesson 2.6) on a tile of the brand color,
with its name under it.

```python
FEATURES = {"Check in": "ui.check", "Streaks": "social.trophy", "Reminders": "ui.bell", "Insights": "data.line_chart"}


def icons(theme: vs.Theme) -> vs.Document:
    """The feature icons in a row, each on a tile with its name."""
    palette = theme.palette
    row = vs.HStack(gap=28, padding=24, fill=palette.background)
    for name, icon in FEATURES.items():
        symbol = vs.icon(icon, size=36, color=palette.on_primary)
        tile = vs.Overlay(symbol, padding=18, fill=palette.primary, corner_radius=20)
        label = vs.text(name, font_size=14, fill=palette.ink)
        row.add(vs.VStack(tile, label, gap=10, align="center"))
    doc = vs.Document(theme=theme)
    doc.add(row)
    return doc.fit_to_content()


icons(BRAND)
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 4 of Project: a launch kit" width="420"></p>

Store screenshots: the app's two screens (from `components/app.py`) in phones (lesson 11.1's mockups),
each under a line of what it does, on the brand color.

```python
def store(theme: vs.Theme) -> vs.Document:
    """Two store screenshots side by side: a caption over a phone showing one screen of the app."""
    palette = theme.palette
    shots = vs.HStack(gap=24)
    for caption, view in (("Every habit, one tap", "today"), ("See your streaks grow", "insights")):
        title = vs.text(caption, font_size=26, font_weight="bold", fill=palette.on_primary)
        phone = vs.mockups.Phone(app_screen(theme, view))
        shots.add(vs.VStack(title, phone, gap=28, align="center", padding=(40, 32), fill=palette.primary,
                            corner_radius=28))
    doc = vs.Document(theme=theme)
    doc.add(shots)
    return doc.fit_to_content()


store(BRAND)
```

<p align="center"><img src="outputs/13-1.svg" alt="Figure 5 of Project: a launch kit" width="480"></p>

The landing page, in a browser: the name, the tagline and a button on the left, the app in a phone on the
right. A `Spacer` pushes the two apart, so the page lays itself out at any width.

```python
def web(theme: vs.Theme) -> vs.Document:
    """The landing page of the app in a browser window."""
    palette = theme.palette
    words = vs.VStack(
        vs.HStack(logo(theme, 40), vs.text(NAME, font_size=24, font_weight="bold", fill=palette.ink), gap=12,
                  align="center"),
        vs.text(TAGLINE, font_size=40, font_weight="bold", fill=palette.ink),
        vs.text("A calm habit tracker for busy people.", font_size=18, fill=palette.muted),
        vs.HStack(vs.text("Join the beta", font_size=16, font_weight="bold", fill=palette.on_accent),
                  padding=(14, 24), fill=palette.accent, corner_radius=24),
        gap=22)
    phone = vs.mockups.Phone(app_screen(theme), shape="punch_hole").scale(0.62)
    page = vs.HStack(words, vs.Spacer(), phone, width=1040, height=560, padding=(40, 72), align="center",
                     fill=palette.background)
    doc = vs.Document(theme=theme)
    doc.add(vs.mockups.Browser(page, (1040, 560), address=f"https://{SITE}", tabs=[NAME]))
    return doc.fit_to_content(padding=16)


web(BRAND)
```

<p align="center"><img src="outputs/15-1.svg" alt="Figure 6 of Project: a launch kit" width="480"></p>

The hero image is 3D (module 8): one block per habit, as tall as its beta streak, in a row that steps up
toward the sun. The words sit over the view's top left corner.

```python
def hero(theme: vs.Theme, width: float = 640, height: float = 360) -> vs.Document:
    """A 3D picture of the habit streaks under the sun, with the name and the tagline over it."""
    palette = theme.palette
    world = scene3d.World(background=palette.background.hex)
    steps = world.add(scene3d.Stack3D(gap=0.2, align="start"))
    streaks = sorted(beta().habits.values())
    for index, days in enumerate(streaks):
        color = palette.primary.tint(0.45 - index * 0.15)
        steps.add(scene3d.box(0.8, days / 8, 0.8, material=scene3d.Lambert(color.hex)))
    tallest = steps.children[-1].world_bbox
    sun = world.add(scene3d.sphere(0.4, segments=24, rings=12, material=scene3d.Flat(palette.accent.hex)))
    spot = tallest.top_center + (0.2, 1.0, 0)
    sun.translate(spot.x, spot.y, spot.z)
    floor = scene3d.plane(9, 5, material=scene3d.Flat(palette.primary.tint(0.88).hex, double_sided=True))
    world.add(floor).translate(0, steps.bbox.bottom, 0)
    camera = scene3d.PerspectiveCamera(fov=32).orbit(azimuth=24, elevation=16, distance=12, target=(-1.4, 1.6, 0))
    doc = vs.Document(width, height, theme=theme)
    view = doc.add(scene3d.View3D(world, camera, width=width, height=height))
    words = doc.add(vs.VStack(vs.text(NAME, font_size=width / 16, font_weight="bold", fill=palette.ink),
                              vs.text(TAGLINE, font_size=width / 36, fill=palette.muted), gap=width / 64))
    words.align(view, "top_left", offset=(width / 18, width / 18))
    return doc


hero(BRAND)
```

<p align="center"><img src="outputs/17-1.svg" alt="Figure 7 of Project: a launch kit" width="480"></p>

The beta in numbers (lesson 11.2): testers each week as bars, and the share still using the app as a line.
Charts take their colors from the theme, so they follow the brand too.

```python
def results(theme: vs.Theme) -> vs.Document:
    """Two charts of the beta under a title."""
    data = beta()
    testers = vs.charts.Bar(dict(zip(data.weeks, data.testers, strict=True)), highlight=data.weeks[-1], values=True,
                            y_label="Testers", width=360, height=220)
    kept = vs.charts.Line({"still using it (%)": data.kept}, labels=data.weeks, markers=True, width=360, height=220)
    board = vs.VStack(vs.charts.Title("Eight weeks of beta", subtitle=f"{data.testers[-1]} testers, rated {data.rating}"),
                      vs.HStack(testers, kept, gap=32), gap=14, padding=24, fill=theme.palette.background)
    doc = vs.Document(theme=theme)
    doc.add(board)
    return doc.fit_to_content()


results(BRAND)
```

<p align="center"><img src="outputs/19-1.svg" alt="Figure 8 of Project: a launch kit" width="480"></p>

The promo is a scene (lesson 7.3): the logo pops in, the name and the tagline rise under it, then a phone
slides up beside them. `vecscript build` writes it as a GIF and an MP4. The hue is a parameter of the
scene with the `HUE` slider as its control, so the slider reaches the promo too.

```python
@vs.widgets.controls(hue=HUE)
class Promo(vs.video.Scene):
    width, height, fps, duration = 480, 270, 12, 3.5

    def __init__(self, hue: float = START) -> None:
        self.look = brand(hue)
        super().__init__()

    def build(self, doc: vs.Document) -> None:
        palette = self.look.palette
        doc.theme = self.look
        stage = doc.rect(width=self.width, height=self.height, fill=palette.ink)
        mark = doc.add(logo(self.look, 72)).align(stage, "center_left", offset=(48, -40))
        name = doc.text(NAME, font_size=34, font_weight="bold", fill=palette.background).below(mark, gap=14, align="left")
        line = doc.text(TAGLINE, font_size=15, fill=palette.accent).below(name, gap=8, align="left")
        phone = doc.add(vs.mockups.Phone(app_screen(self.look))).scale(0.42)
        phone.align(stage, "bottom_right", offset=(-48, 60))
        mark.animate.pop_in(0.6)
        name.animate.drift_in("bottom", 0.6, begin=0.5)
        line.animate.fade_in(0.6, begin=0.9)
        phone.animate.slide_in("bottom", 0.8, distance=200, begin=1.3)


Promo().snapshot(3.5)
```

<p align="center"><img src="outputs/21-1.svg" alt="Figure 9 of Project: a launch kit" width="480"></p>

The pitch deck: the hero image as its cover, then three slides on one frame. `slide` lays a small label
and a headline out in a column and centers the content in the room left under them, so every slide
places its parts the same way. The slides reuse the pieces above, each scaled to the room it has: a
document goes into a layout as it is, and wrapped in a `vs.Overlay` (a plain box around it) it scales.

```python
SLIDE = (960, 540)


def slide(theme: vs.Theme, label: str, title: str, content: vs.Document, height: float) -> vs.Document:
    """A 16:9 slide: a label and a headline, and *content* scaled to *height* and centered under them."""
    palette = theme.palette
    doc = vs.Document(*SLIDE, theme=theme)
    kicker = vs.text(label.upper(), font_size=14, font_weight="bold", letter_spacing=2, fill=palette.primary)
    headline = vs.text(title, font_size=40, font_weight="bold", fill=palette.ink)
    picture = vs.Overlay(content)
    picture.scale(height / content.view_box.height)
    room = vs.HStack(picture, width="100%", height="100%", justify="center", align="center")
    doc.add(vs.VStack(kicker, headline, room, width=SLIDE[0], height=SLIDE[1], padding=56, gap=18,
                      fill=palette.background))
    return doc


def cover(theme: vs.Theme) -> vs.Document:
    """The first slide: the hero image."""
    return hero(theme, *SLIDE)


def features(theme: vs.Theme) -> vs.Document:
    """The second slide: the icon set."""
    return slide(theme, "What it does", "Four things, done well", icons(theme), 200)


def screens(theme: vs.Theme) -> vs.Document:
    """The third slide: the store screenshots."""
    return slide(theme, "The app", "Built for one tap a day", store(theme), 330)


def traction(theme: vs.Theme) -> vs.Document:
    """The last slide: the beta charts."""
    return slide(theme, "Beta", "People kept coming back", results(theme), 320)


DECK = [cover, features, screens, traction]
grid = vs.Grid(columns=2, gap=12)
for make in DECK:
    small = vs.Overlay(make(BRAND))
    small.scale(0.5)
    grid.add(small)
slides = vs.Document(theme=BRAND)
slides.add(grid)
slides.fit_to_content(padding=12)
```

<p align="center"><img src="outputs/23-1.svg" alt="Figure 10 of Project: a launch kit" width="480"></p>

The press sheet: one A4 page with the hero image, three numbers from the beta, a quote and the charts, for
the PDF. An A4 document measures in millimeters (lesson 10.2), so the sizes here are millimeters too.

```python
def press(theme: vs.Theme) -> vs.Document:
    """A one-page press sheet in A4, measured in millimeters."""
    palette = theme.palette
    data = beta()
    numbers = {f"{data.testers[-1]}": "beta testers", f"{data.kept[-1]}%": "still using it",
               f"{data.rating}": "average rating"}
    chart = results(theme)
    charts = vs.Overlay(chart)
    charts.scale(174 / chart.view_box.width)
    facts = vs.HStack(gap=16)
    for value, label in numbers.items():
        big = vs.text(value, font_size=11, font_weight="bold", fill=palette.primary)
        small = vs.text(label, font_size=3.6, fill=palette.muted)
        facts.add(vs.VStack(big, small, gap=2))
    doc = vs.Document(size="a4", theme=theme)
    doc.add(vs.VStack(
        vs.HStack(logo(theme, 16), vs.text(NAME, font_size=8, font_weight="bold", fill=palette.ink), gap=4,
                  align="center"),
        vs.text("FOR RELEASE ON LAUNCH DAY", font_size=3.2, letter_spacing=0.5, fill=palette.muted),
        hero(theme, 174, 98),
        vs.text(f"{NAME} opens to everyone today", font_size=8.5, font_weight="bold", fill=palette.ink),
        vs.TextBlock(f"{NAME} is a calm habit tracker: one tap checks a habit off, and streaks show how far you "
                     f"have come. After eight weeks of beta it leaves testing with {data.testers[-1]} testers and a "
                     f"rating of {data.rating}.", width=174, font_size=4.2, text_fill=palette.ink),
        facts,
        vs.text(f"\u201c{data.quote}\u201d", font_size=5, font_style="italic", fill=palette.primary),
        charts,
        vs.Spacer(),
        vs.text(f"Press: press@{SITE}", font_size=3.6, fill=palette.muted),
        width=doc.width, height=doc.height, padding=18, gap=6, fill="white"))
    return doc


press(BRAND)
```

<p align="center"><img src="outputs/25-1.svg" alt="Figure 11 of Project: a launch kit" width="480"></p>

One slider for the whole kit. `branded` turns a piece into a page of the project that takes its hue from
the `HUE` slider and draws the piece at it; `vecscript preview` shows one hue slider for every page and the
promo, since they share its name. `outputs` is the entry `vecscript.toml` names: a dict, so every file is
named after its key, and `[outputs.pages]` in `vecscript.toml` gives each its formats: the logo as SVG, PNGs
and a favicon, the slides one PowerPoint deck, the press sheet a PDF and the promo a GIF and an MP4.

```python
def branded(piece: Callable[[vs.Theme], vs.Document]) -> Callable[..., vs.Document]:
    """A page that draws *piece* in the brand theme at the slider's hue."""
    @vs.widgets.controls(hue=HUE)
    def page(doc: vs.Document, hue: float = START) -> vs.Document:
        return piece(brand(hue))
    return page


def sheet(theme: vs.Theme) -> vs.Document:
    """The whole kit on one sheet: logo, icons, hero, store screenshots and landing page."""
    picture = vs.Overlay(hero(theme))
    picture.scale(0.5)
    shots = vs.Overlay(store(theme))
    shots.scale(0.4)
    page = vs.Overlay(web(theme))
    page.scale(0.42)
    top = vs.HStack(logo(theme), icons(theme), picture, gap=24, align="center")
    bottom = vs.HStack(shots, page, gap=24, align="center")
    doc = vs.Document(theme=theme)
    doc.add(vs.VStack(top, bottom, gap=24, padding=24, fill=theme.palette.background))
    return doc.fit_to_content()


def big_logo(theme: vs.Theme) -> vs.Document:
    """The logo at 512 units, for the app icons."""
    return logo(theme, 512)


outputs = {"sheet": branded(sheet), "logo": branded(big_logo), "icons": branded(icons), "store": branded(store),
           "web": branded(web), "hero": branded(hero), "results": branded(results)}
number = 1
for make in DECK:
    outputs[f"slide-{number}"] = branded(make)
    number += 1
outputs["press"] = branded(press)
outputs["promo"] = Promo
view = kit.explore(outputs["sheet"])
view
```

```text
Controls for hue; they appear while the notebook runs.
```

Drag the slider (`pip install "vecscript[widget]"`) and the whole sheet takes the new hue. `view.update`
moves it from code: here to a warm red.

```python
view.update(hue=20)
view.document
```

<p align="center"><img src="outputs/29-1.svg" alt="Figure 12 of Project: a launch kit" width="480"></p>

Build everything. In a terminal, `vecscript build` in this folder does it; here the lesson runs the same
command. The `if` keeps the build, which imports this file, from building again.

```console
$ vecscript build
```

This is the last lesson of the course: the [demos](https://github.com/wzjoriv/vecscript/tree/main/demos) show
whole projects to explore next.

```python
if __name__ == "__main__":
    done = subprocess.run([sys.executable, "-m", "vecscript", "build"], check=True, capture_output=True, text=True)
    print(done.stdout.strip())
    for path in sorted(kit.output.iterdir()):
        print(path.name)
```

```text
output\tideline-sheet.svg
output\tideline-logo.svg
output\tideline-icons.svg
output\tideline-store.svg
output\tideline-web.svg
output\tideline-hero.svg
output\tideline-results.svg
output\tideline-sheet.png
output\tideline-logo-32.png
output\tideline-logo-180.png
output\tideline-logo-512.png
output\tideline-icons.png
output\tideline-store.png
output\tideline-web.png
output\tideline-hero.png
output\tideline-results.png
output\tideline-logo.ico
output\tideline.pptx
output\tideline-press.pdf
output\tideline-promo.gif
output\tideline-promo.mp4
tideline-hero.png
tideline-hero.svg
tideline-icons.png
tideline-icons.svg
tideline-logo-180.png
tideline-logo-32.png
tideline-logo-512.png
tideline-logo.ico
tideline-logo.svg
tideline-press.pdf
tideline-promo.gif
tideline-promo.mp4
tideline-results.png
tideline-results.svg
tideline-sheet.png
tideline-sheet.svg
tideline-store.png
tideline-store.svg
tideline-web.png
... (2 more lines)
```
