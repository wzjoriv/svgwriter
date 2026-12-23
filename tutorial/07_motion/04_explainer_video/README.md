# Make a short explainer video

You will build: a thirty-second video that shows where a sine wave comes from: a title card, a point that
turns on a circle while its height traces the wave, the formula and a closing line, with captions, easing and
crossfades between the parts. Then you cut it, make a thumbnail from one of its frames and play it in a page.

Run it from this folder with ``python explainer_video.py``, or open ``explainer_video.ipynb``. Rendering the
video needs ffmpeg.

```python
import math

import svgwriter as svg
```

## Write the story first

An explainer is a story told on a clock. Before drawing anything, write down each beat: when it starts and
what its caption says. Everything else, from the shapes to the timing of each move, follows this list.

```python
STORY = [
    (4.0, "Take a point on a circle, at an angle θ."),
    (10.0, "Its height above the center is sin θ."),
    (15.0, "Turn the point, and plot its height as you go."),
    (23.0, "That curve is the sine wave."),
]
TITLE_END, OUTRO_START, END = 4.0, 27.0, 31.0
```

## One theme for the whole video

A theme gives the video one palette and one set of fonts (lesson 3.4). A scene takes it as a class
attribute, `theme = svg.themes.get("one").dark` (One Dark), so the text below only says what it is
(`as_role("title")`, `as_role("caption")`) and the theme decides how it looks. The shapes take their colors from the same
palette, so nothing clashes.

```python
THEME = svg.themes.get("one").dark
COLORS = THEME.palette
WIDTH, HEIGHT = 480, 270
CENTER, RADIUS = (118, 132), 62
AXIS_X, AXIS_LENGTH = 212, 236          # where the wave starts, and the width of one full turn
```

## Timing helpers

Moves feel natural when they ease in and out. `svg.Ease("ease-in-out")` is the same curve the ready-made
animations use, as a Python function from 0..1 to 0..1. `progress` turns the clock into an eased share of
one move; `visible` gives the opacity of something shown from `start` to `end`, fading in and out over
`fade` seconds: the crossfade between parts.

```python
EASE = svg.Ease("ease-in-out")


def progress(seconds: float, start: float, end: float) -> float:
    """How far a move from *start* to *end* has got at *seconds*, eased, from 0 to 1."""
    return EASE(min(1.0, max(0.0, (seconds - start) / (end - start))))


def visible(seconds: float, start: float, end: float, fade: float = 0.5) -> float:
    """The opacity of something on screen from *start* to *end*, fading in and out over *fade* seconds."""
    return round(EASE(min(1.0, max(0.0, min(seconds - start, end - seconds) / fade))), 3)


def on_circle(angle: float) -> tuple[float, float]:
    """The point at *angle* (radians) on the circle; y grows downwards on screen."""
    return CENTER[0] + RADIUS * math.cos(angle), CENTER[1] - RADIUS * math.sin(angle)


def on_wave(angle: float) -> tuple[float, float]:
    """The point of the wave at *angle*: one full turn spans the axis."""
    return AXIS_X + AXIS_LENGTH * angle / (2 * math.pi), CENTER[1] - RADIUS * math.sin(angle)
```

## The angle over time

The whole diagram follows one number, the angle of the point. It eases up to 50° in the first beat, rests
while the height is explained, then makes one full turn while the wave is drawn. Writing it as a function of
time keeps every frame independent, so any moment can be shown on its own.

```python
SHOW_ANGLE = math.radians(50)


def angle_at(seconds: float) -> float:
    """The angle of the point at *seconds*."""
    first = SHOW_ANGLE * progress(seconds, 5.5, 8.0)
    turn = (2 * math.pi - SHOW_ANGLE) * progress(seconds, 15.5, 22.5)
    return first + turn
```

## Build the drawing, then move it

`build` draws every part once, each in its own group: the title card, the diagram and the closing card.
Ready-made animations (lesson 7.1) do what needs no Python: the title's underline and the circle draw
themselves at their `begin` times. The formula is real typesetting from `svg.math.latex` (lesson 5.5).

`step` is the Python half (lesson 7.3). It reads the clock, works out the angle and redraws what follows
it: the radius, the arc, the height and the wave so far. The groups and captions fade with `visible`, so
each part crossfades into the next.

```python
class Explainer(svg.video.Scene):
    width, height = WIDTH, HEIGHT
    fps = 20
    duration = END
    theme = THEME

    def build(self, doc: svg.Document) -> None:
        doc.rect(0, 0, WIDTH, HEIGHT).as_role("background")
        self.title_card = self.draw_title(doc)
        self.diagram = self.draw_diagram(doc)
        self.outro = self.draw_outro(doc)
        self.captions = [doc.text(words, x=WIDTH / 2, y=HEIGHT - 22, font_size=14, text_anchor="middle")
                         .as_role("caption") for _, words in STORY]
        doc.rect(0, HEIGHT - 3, WIDTH, 3, fill=COLORS.surface)
        self.progress_bar = doc.rect(0, HEIGHT - 3, 0, 3, fill=COLORS.primary)

    def draw_title(self, doc: svg.Document) -> svg.Group:
        card = doc.group()
        card.text("Where do sine waves", x=WIDTH / 2, y=112, font_size=30, text_anchor="middle").as_role("title")
        card.text("come from?", x=WIDTH / 2, y=148, font_size=30, text_anchor="middle").as_role("title")
        rule = card.line(WIDTH / 2 - 70, 168, WIDTH / 2 + 70, 168, stroke=COLORS.accent, stroke_width=3,
                         stroke_linecap="round")
        rule.animate.draw(1.0, begin=0.6, ease="ease-out")
        card.text("A circle, seen from the side", x=WIDTH / 2, y=196, font_size=14,
                  text_anchor="middle").as_role("subtitle").animate.fade_in(0.8, begin=1.2)
        return card

    def draw_diagram(self, doc: svg.Document) -> svg.Group:
        diagram = doc.group()
        x0, y0 = CENTER
        top, bottom = y0 - RADIUS, y0 + RADIUS
        diagram.line(AXIS_X, y0, AXIS_X + AXIS_LENGTH + 8, y0, stroke=COLORS.border)
        diagram.line(AXIS_X, top - 8, AXIS_X, bottom + 8, stroke=COLORS.border)
        for turns, label in ((0.5, "π"), (1.0, "2π")):
            x = AXIS_X + AXIS_LENGTH * turns
            diagram.line(x, y0 - 4, x, bottom + 8, stroke=COLORS.border, stroke_dasharray=(2, 4))
            diagram.text(label, x=x, y=bottom + 22, font_size=12, text_anchor="middle").as_role("caption")
        diagram.line(x0 - RADIUS - 8, y0, x0 + RADIUS + 8, y0, stroke=COLORS.border)
        circle = diagram.circle(x0, y0, RADIUS, fill="none", stroke=COLORS.muted, stroke_width=1.5)
        circle.animate.draw(1.2, begin=4.4, ease="ease-in-out")
        self.wave = diagram.polyline([on_wave(0)], fill="none", stroke=COLORS.primary, stroke_width=3,
                                     stroke_linecap="round", stroke_linejoin="round")
        self.guide = diagram.line(0, 0, 0, 0, stroke=COLORS.muted, stroke_dasharray=(3, 4))
        self.height_line = diagram.line(0, 0, 0, 0, stroke=COLORS.warning, stroke_width=3, stroke_linecap="round")
        self.radius_line = diagram.line(x0, y0, x0, y0, stroke=COLORS.foreground, stroke_width=2)
        self.arc = diagram.path(d=f"M {x0 + 18} {y0}", fill="none", stroke=COLORS.secondary, stroke_width=2)
        self.theta = diagram.text("θ", x=x0 + 24, y=y0 - 6, font_size=13, fill=COLORS.secondary)
        self.sine_label = diagram.add(svg.math.latex(r"\sin\theta").update(fill=COLORS.warning).scale(1.5))
        self.point = diagram.circle(x0 + RADIUS, y0, 5, fill=COLORS.warning, stroke=COLORS.background,
                                    stroke_width=2)
        self.wave_height = diagram.line(0, 0, 0, 0, stroke=COLORS.warning, stroke_width=3, stroke_linecap="round")
        self.tip = diagram.circle(AXIS_X, y0, 4, fill=COLORS.primary)
        formula = diagram.add(svg.math.latex(r"y = \sin\theta", display=True).update(fill=COLORS.primary))
        formula.scale(2.2).place(AXIS_X + AXIS_LENGTH * 0.72, 40)
        self.formula = formula
        return diagram

    def draw_outro(self, doc: svg.Document) -> svg.Group:
        card = doc.group()
        card.text("A sine wave is a circle,", x=WIDTH / 2, y=118, font_size=26, text_anchor="middle").as_role("title")
        card.text("seen from the side.", x=WIDTH / 2, y=152, font_size=26, text_anchor="middle").as_role("title")
        card.text("Height = sin(angle), plotted over time", x=WIDTH / 2, y=186, font_size=14,
                  text_anchor="middle").as_role("subtitle")
        return card

    def step(self, seconds: float) -> None:
        self.title_card.opacity = visible(seconds, -1, TITLE_END)
        self.diagram.opacity = visible(seconds, TITLE_END - 0.3, OUTRO_START + 0.3)
        self.outro.opacity = visible(seconds, OUTRO_START, END + 1)
        ends = [start for start, _ in STORY[1:]] + [OUTRO_START]
        for caption, (start, _), end in zip(self.captions, STORY, ends, strict=True):
            caption.opacity = visible(seconds, start, end, fade=0.3)
        self.progress_bar.width = WIDTH * seconds / END
        self.draw_angle(seconds)

    def draw_angle(self, seconds: float) -> None:
        angle = angle_at(seconds)
        x0, y0 = CENTER
        px, py = on_circle(angle)
        grown = progress(seconds, 5.0, 5.8)
        self.point.update(cx=px, cy=py, opacity=grown)
        self.radius_line.update(x2=x0 + (px - x0) * grown, y2=y0 + (py - y0) * grown)
        small = 18
        sweep = 1 if angle > math.pi else 0
        ax, ay = x0 + small * math.cos(angle), y0 - small * math.sin(angle)
        self.arc.d = f"M {x0 + small} {y0} A {small} {small} 0 {sweep} 0 {ax:.2f} {ay:.2f}"
        self.arc.opacity = self.theta.opacity = visible(seconds, 6.0, 15.5)
        height = visible(seconds, 10.5, 99)
        self.height_line.update(x1=px, y1=y0, x2=px, y2=y0 + (py - y0) * progress(seconds, 10.5, 11.5),
                                opacity=height)
        self.sine_label.place(px + 26, (y0 + py) / 2)
        self.sine_label.opacity = visible(seconds, 11.3, 15.5)
        tracing = seconds >= 15.5
        self.wave.points = [on_wave(angle * i / 60) for i in range(61)] if tracing else [on_wave(0)]
        tx, ty = on_wave(angle) if tracing else on_wave(0)
        self.tip.update(cx=tx, cy=ty, opacity=visible(seconds, 15.5, 99, fade=0.3))
        self.wave_height.update(x1=tx, y1=y0, x2=tx, y2=ty, opacity=visible(seconds, 15.5, 23, fade=0.3))
        self.guide.update(x1=px, y1=py, x2=tx, y2=ty, opacity=visible(seconds, 15.5, 23, fade=0.3))
        self.formula.opacity = visible(seconds, 23.2, 99, fade=0.8)


explainer = Explainer()
explainer
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 1 of Make a short explainer video" width="480"></p>

`explainer.snapshot(seconds)` shows one moment with both halves applied. Here is each beat in turn: the point at
its angle, its height, the wave half drawn and the finished curve.

```python
beats = svg.Document(WIDTH * 2 + 10, HEIGHT * 2 + 10, theme=THEME)
for index, seconds in enumerate((9.0, 13.0, 19.0, 25.5)):
    beats.add(explainer.snapshot(seconds).root).place(index % 2 * (WIDTH + 10), index // 2 * (HEIGHT + 10),
                                                 at="top_left")
beats
```

<p align="center"><img src="outputs/13-1.svg" alt="Figure 2 of Make a short explainer video" width="480"></p>

## Render the video

`to_video()` draws every frame and encodes them with ffmpeg. It gives back `svg.video.Footage`: the video,
frame by frame. Rendering is remembered, so asking again for the same scene returns at once; change a
color or a caption and it renders anew. Shown on its own in a notebook, `video` plays.

```python
video = explainer.to_video()
len(video), video.duration
```

```text
(620, 31.0)
```

Each frame is an image. `video[i]` is frame `i`, and `video.frame(seconds)` the frame shown at that time.

```python
video.frame(20.0)
```

<p align="center"><img src="outputs/17-1.png" alt="Figure 3 of Make a short explainer video" width="480"></p>

## Cut it

`video.trim(15, 27)` is the part where the wave is drawn, and `video[::2]` every other frame. Both are views:
nothing is copied or encoded until you save one with `.save("wave.mp4")`.

```python
wave_part = video.trim(15, 27)
len(wave_part), wave_part.duration
```

```text
(240, 12.0)
```

## A thumbnail from a frame

`video.frame(25.5)` is the finished diagram as an image. Under a title band it makes a thumbnail.

```python
thumbnail = svg.Document(WIDTH, HEIGHT, theme=THEME)
thumbnail.add(video.frame(25.5))
thumbnail.rect(0, 0, WIDTH, 66, fill=COLORS.background)
thumbnail.text("Sine waves in 30 seconds", x=WIDTH / 2, y=42, font_size=24, text_anchor="middle").as_role("title")
thumbnail
```

<p align="center"><img src="outputs/21-1.png" alt="Figure 4 of Make a short explainer video" width="480"></p>

## Play it inside a drawing

`doc.video(...)` places footage that plays: in a browser the saved SVG or HTML page runs it with the
playback controls asked for, PowerPoint gets it as a movie, and a picture of the page shows the poster,
the frame at `time`. Here the explainer plays on a page with its title beside it.

```python
page = svg.Document(WIDTH + 220, HEIGHT, theme=THEME)
page.rect(0, 0, WIDTH + 220, HEIGHT, fill=COLORS.surface)
player = page.video(video, 0, 0, controls=True, loop=True, time=20.0)
page.text("Sine waves", x=WIDTH + 24, y=110, font_size=26).as_role("title")
page.text("A 30-second explainer", x=WIDTH + 24, y=138, font_size=14).as_role("subtitle")
page
```

<p align="center"><img src="outputs/23-1.png" alt="Figure 5 of Make a short explainer video" width="480"></p>

`explainer.save("explainer.mp4")` writes the video (`.webm`, `.mov` and `.gif` too); it is already
rendered, so it is copied out at once. `svg.video.clear_cache()` forgets the rendered videos.
Next: [7.5 Project: animated title](../05_project_animated_title/) puts this module together in
an animated title.

```python
if __name__ == "__main__":
    thumbnail.save("04_thumbnail.svg")
    page.save("04_page.svg")
    explainer.save("04_explainer.mp4")
```
