# Solar System lesson

![The Solar System lesson demo's output](../../docs/_static/demos/solar-system-lesson.gif)

A five-slide classroom lesson on the Solar System, written as `Scene` classes:

1. **Title**: "The Solar System" and the lesson's three goals, fading in one by one, beside a Sun rising from
   the slide's edge with the outer planets on its rings.
2. **Eight planets**: the orbits drawn to scale (Neptune's reaches the right margin, a scale bar shows 5 AU)
   while each planet circles the Sun, its name riding along.
3. **The planets in 3D**: the same Solar System tipped towards the class, the planets as shaded spheres
   moving on their rings, distances on a square-root scale so the inner planets keep room.
4. **700× wider**: the Sun beside Betelgeuse to scale: one Sun is a 2-pixel dot, a row of 100 of them is
   counted on a rolling counter, and the star's edge still spans more than the slide.
5. **Quiz**: three numbered question cards; each answer appears when its card is clicked.

What it shows:

- `svg.video.Scene` classes in a `scenes/` package on a shared base, `LessonSlide` (`scenes/base.py`), which holds
  the size, frame rate, starry background (`components/sky.py`), heading and `speed`, so each slide only draws
  its content.
- Relative placement: every slide places its content from the background's named points (`page.bottom_center`,
  `page.center_right`) and the heading (`below(self.header)`); stacks lay out the goals, the quiz cards and the
  counter with its caption, and the planets' names follow their planets with `place(..., keep=True)`.
- A project per-frame animation (`animations/orbit.py`), attached to every planet, and per-frame `step` for the counter.
- 3D with `scene3d` (`components/orrery.py`): the Sun and each planet are `View3D` spheres seen through one
  tilted `OrthographicCamera`; the rings and the planet positions come from `View3D.project`, so moving a planet
  is a plain translation that bakes into the SVG, its label rides along, and a planet passing behind the Sun hides.
- One PowerPoint deck for all scenes (`pptx = { deck = true }` in `svgwriter.toml`): animations become slide
  effects, and the quiz answers use click triggers (`animate.on("click", card)`).
- Baking: the SVG of each slide plays in a browser like the GIF.
- The theme (`theme.toml`): the Sun is the primary color, and Betelgeuse's gradient comes from palette
  entries (`star_surface`, `accent`, `star_core`); `data.py` reads the planet table (`assets/data`, found through the project) and
  `components/counter.py` is the rolling counter.

Controls (`svgwriter preview` shows them as a form): which `scene` to show and a `time scale`.

Open the notebook, [solar-system-lesson.ipynb](solar-system-lesson.ipynb), to see the demo step by step with its pictures; run it to get a panel for the controls.

```console
$ svgwriter preview                # every output, playing
$ svgwriter build                  # output/solar-system-lesson-<Scene>.{svg,gif} and output/solar-system-lesson.pptx
$ svgwriter build --format mp4     # a video per scene; needs ffmpeg
```

PowerPoint needs the office extra: `pip install pysvgwriter[office]`.
