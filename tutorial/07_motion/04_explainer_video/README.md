# Make a short explainer video

You will build: a six-second video that explains the Pythagorean theorem, with shapes that draw themselves,
captions that change on cue and a progress bar, then a cut of its ending and a thumbnail made from a frame.

Run it from this folder with ``python explainer_video.py``, or open ``explainer_video.ipynb``. Rendering the
video needs ffmpeg.

```python
import svgwriter as svg
```

A video is a scene from lesson 7.3. The story comes first: what each caption says, and when.

```python
WIDTH, HEIGHT = 320, 180
PAPER, INK, ACCENT, SOFT = "#f8fafc", "#1f2937", "#0ea5e9", "#bae6fd"
FONT = "Arial, Helvetica, sans-serif"
STORY = [
    (0.0, "A right triangle has two short sides, a and b."),
    (2.0, "Build a square on each side."),
    (4.0, "The two small squares fill the big one."),
]
FADE = 0.3
```

`build` draws everything once. The triangle draws itself, its sides get their letters, and the squares and
the formula fade in on cue: ready-made animations, each with a `begin` time. Their corners come from
the triangle's three points.

```python
A, B, C = (110, 110), (146, 110), (110, 83)


class Explainer(svg.Scene):
    width, height = WIDTH, HEIGHT
    fps = 12
    duration = 6.0

    def build(self, doc: svg.Document) -> None:
        doc.rect(0, 0, WIDTH, HEIGHT, fill=PAPER)
        squares = [
            doc.polygon([A, B, (146, 146), (110, 146)]),
            doc.polygon([A, C, (83, 83), (83, 110)]),
            doc.polygon([C, B, (173, 83), (137, 56)]),
        ]
        for step, square in enumerate(squares):
            square.update(fill=SOFT, stroke=ACCENT, stroke_width=1.5)
            square.animate.fade_in(0.6, begin=2 + 0.4 * step)
        doc.polygon([A, B, C], fill="none", stroke=INK, stroke_width=2.5).animate.draw(1.2)
        for letter, x, y in (("a", 100, 100), ("b", 128, 124), ("c", 132, 92)):
            doc.text(letter, x=x, y=y, font_size=12, font_family=FONT, fill=INK).animate.fade_in(0.4, begin=1.2)
        formula = doc.text("a² + b² = c²", x=240, y=96, font_size=22, font_family=FONT, fill=INK, text_anchor="middle")
        formula.animate.fade_in(0.8, begin=4.4)
        self.captions = [doc.text(words, x=WIDTH / 2, y=160, font_size=12, font_family=FONT, fill=INK,
                                  text_anchor="middle") for _, words in STORY]
        self.progress = doc.rect(0, HEIGHT - 4, 0, 4, fill=ACCENT)

    def update(self, seconds: float) -> None:
        ends = [start for start, _ in STORY[1:]] + [self.duration + FADE]
        for caption, (start, _), end in zip(self.captions, STORY, ends, strict=True):
            shown = min(seconds - start, end - seconds) / FADE
            caption.opacity = round(max(0.0, min(1.0, shown)), 3)
        self.progress.width = WIDTH * seconds / self.duration


explainer = Explainer()
explainer
```

<p align="center"><img src="outputs/05-1.svg" alt="Output of cell 5" width="320"></p>

`update` is the Python half: it fades each caption in and out around its time in `STORY` and grows the
progress bar. `explainer.at(seconds)` shows one moment, with both halves applied.

```python
explainer.at(4.8)
```

<p align="center"><img src="outputs/07-1.svg" alt="Output of cell 7" width="320"></p>

## Render the video

`to_video()` draws every frame and encodes them with ffmpeg. It gives back `svg.Footage`: the video,
frame by frame. Rendering is remembered, so asking again for the same scene returns at once; change a
colour or a caption and it renders anew. Shown on its own in a notebook, `video` plays.

```python
video = explainer.to_video()
len(video), video.duration
```

```text
(72, 6.0)
```

Each frame is an image. `video[i]` is frame `i`, and `video.at(seconds)` the frame shown at that time.

```python
video.at(3.0)
```

<p align="center"><img src="outputs/11-1.png" alt="Output of cell 11" width="324"></p>

## Cut it

`video.span(4, 6)` is the last two seconds and `video[::2]` every other frame. Both are views: nothing is
copied or encoded until you save one with `.save("ending.mp4")`.

```python
ending = video.span(4, 6)
len(ending), ending.duration
```

```text
(24, 2.0)
```

## A thumbnail from a frame

`svg.Video` places footage in a drawing like an image, showing the frame at `time`. Here it is the
finished diagram, under a title band.

```python
thumbnail = svg.Document(WIDTH, HEIGHT)
thumbnail.add(svg.Video(video, time=5.5))
thumbnail.rect(0, 0, WIDTH, 40, fill=INK, opacity=0.85)
thumbnail.text("Pythagoras in 6 seconds", x=WIDTH / 2, y=27, font_size=18, font_family=FONT, fill=PAPER,
               text_anchor="middle")
thumbnail
```

<p align="center"><img src="outputs/15-1.png" alt="Output of cell 15" width="320"></p>

`explainer.save("explainer.mp4")` writes the video (`.webm`, `.mov` and `.gif` too); it is already
rendered, so it is copied out at once. `svg.video.clear_cache()` forgets the rendered videos.
Next: [7.5 Project: animated title](../05_project_animated_title/) puts this module together in
an animated title.

```python
if __name__ == "__main__":
    explainer.save("04_explainer.svg")
    thumbnail.save("04_thumbnail.svg")
    explainer.save("04_explainer.mp4")
```
