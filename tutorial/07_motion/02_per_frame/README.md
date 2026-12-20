# Per-frame animations

You will build: a workshop of turning gears, a wobbling sign and a counter, written once in Python and saved
as an SVG that plays in any browser.

Run it from this folder with ``python per_frame.py``, or open ``per_frame.ipynb``.

```python
import svgwriter as svg
```

A per-frame animation is a function that sets up a shape for a given time; a scene runs it before every
frame. `@svg.registry.animation(per_frame=True)` gives it a name, so any shape can use it as
`shape.animate.turn()`, beside the ready-made animations. `element.home` is the shape as it started.

```python
INK = "#1f2937"
PAPER = "#f8fafc"
STEEL = "#64748b"
BRASS = "#d97706"


@svg.registry.animation(per_frame=True)
def turn(element: svg.types.Drawable, seconds: float, *, speed: float = 90.0) -> None:
    """Turn about the anchor at *speed* degrees per second."""
    element.matrix = element.home.matrix
    element.rotate(speed * seconds)
```

The scene gives each shape its animation in `build`: the gears turn, and the sign uses the built-in
`wiggle`. `step` still runs on every frame for anything else, here a clock showing the time.

```python
class Workshop(svg.video.Scene):
    width, height, fps, duration = 320, 180, 24, 2.0

    def build(self, doc: svg.Document) -> None:
        doc.rect(0, 0, self.width, self.height, fill=PAPER)
        big = doc.add(svg.paths.gear(110, 90, 50, fill=STEEL))
        big.animate.turn(speed=90)
        small = doc.add(svg.paths.gear(185, 72, 28, fill=STEEL))
        small.animate.turn(speed=-160)
        sign = doc.rect(244, 40, 32, 32, rx=6, fill=BRASS)
        sign.animate.wiggle(angle=12, period=0.4)
        self.clock = doc.text("0.0 s", x=260, y=140, font_size=24, fill=INK, text_anchor="middle",
                              font_family="Arial, Helvetica, sans-serif")

    def step(self, seconds: float) -> None:
        self.clock.text_content = f"{seconds:.1f} s"


workshop = Workshop()
workshop
```

<p align="center"><img src="outputs/05-1.svg" alt="Figure 1 of Per-frame animations" width="320"></p>

`bake()` turns the Python motion into animation a browser can play on its own, and saving the scene
as `.svg` or `.pptx` does the same. Next: [7.3 Scenes and video](../03_scenes/) moves shapes frame by frame
and renders video.

```python
baked = workshop.bake()
baked.snapshot(1.0)
```

<p align="center"><img src="outputs/07-1.svg" alt="Figure 2 of Per-frame animations" width="320"></p>

```python
if __name__ == "__main__":
    workshop.save("02_workshop.svg")
    workshop.save("02_workshop.pptx")
```
