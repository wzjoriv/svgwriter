# Effects

You will build: a story sentence whose words smoke, shine, blow, burn and snow while staying text, gooey
blobs, hand-drawn outlines and an effect of your own.

Run it from this folder with ``python effects.py``, or open ``effects.ipynb``; the SVGs play in the notebook.

```python
import svgwriter as svg
```

`text[a:b].effect("fire")` puts an animated effect on some words of a line; they stay real text.

```python
LINES = ("...into the cold night, and Smoke curled around his Metal scales.",
         "A bitter Wind carried sparks across the Snow plains...")
WORDS = {"Smoke": "smoke", "Metal": "metal", "Wind": "wind", "sparks": "fire", "Snow": "snow"}

sentence = svg.Document(940, 150)
sentence.rect(0, 0, 940, 150, fill="#0f172a")
line = None
for words in LINES:
    previous, line = line, sentence.text(words, font_size=28, fill="#e2e8f0", font_family="Georgia, serif")
    if previous is None:
        line.update(x=30, y=62)
    else:
        line.below(previous, gap=18, align="left")
    for word, effect in WORDS.items():
        if word in words:
            start = words.index(word)
            line[start:start + len(word)].effect(effect)
sentence.save("07_sentence.svg")
sentence.save("07_sentence.gif")
sentence
```

<p align="center"><img src="outputs/03-1.png" alt="Figure 1 of Effects" width="480"></p>

The same effects work on shapes: a row of stars, each 32 units right of the one before.

```python
shapes = svg.Document(500, 110)
frame = shapes.rect(0, 0, 500, 110, fill="#0f172a")
star = None
for effect in ("fire", "ice", "metal", "neon", "glitch"):
    previous, star = star, shapes.add(svg.paths.star(0, 0, 34, tips=5))
    if previous is None:
        star.align(frame, "center_left", offset=(16, 0))
    else:
        star.right_of(previous, gap=32)
    star.effect(effect)
shapes.save("07_shapes.svg")
shapes
```

<p align="center"><img src="outputs/05-1.png" alt="Figure 2 of Effects" width="480"></p>

Effects are looks that combine several things at once: `glass`, `embossed_metal`, `sticker`, `retro_print`,
`spotlight_sweep`, `hologram`, `crt`, `paper_cutout` and `rainbow` each set a gradient or pattern, a stroke, a
filter made of filter presets and a small animation.
Any filter also works as an effect of the same name: `el.effect.glow(4)` is `el.filter = svg.filters.glow(4)`.

```python
LOOKS = (None, "glass", "embossed_metal", "sticker", "retro_print", "spotlight_sweep", "hologram", "crt",
         "paper_cutout", "rainbow")


def sample(look: str | None) -> svg.VStack:
    """A card wearing *look*, with the look's name 14 units under it."""
    card = svg.rect(width=180, height=100, rx=14, fill="#0ea5e9")
    if look:
        card.effect(look)
    label = svg.text(look.replace("_", " ") if look else "plain", font_size=18, font_weight="bold", fill="white")
    label.effect.drop_shadow(1, 1, blur=1)
    return svg.VStack(card, label, gap=14, align="center", sizing="geometry")


grid = svg.Grid(*(sample(look) for look in LOOKS), columns=4, gap=20, padding=20, sizing="geometry",
                fill=svg.gradients.blend("#1e1b4b", "#4c1d95", "#0e7490", angle=20))
looks = svg.Document(grid.bbox.width, grid.bbox.height)  # the grid's size: glows may spill, the page does not grow
looks += grid
looks.save("07_looks.svg")
looks.save("07_looks.gif")
looks
```

<p align="center"><img src="outputs/07-1.png" alt="Figure 3 of Effects" width="480"></p>

`svg.filters.goo` melts shapes that come close: two drops stretch a bridge before they part.

```python
goo = svg.Document(240, 120)
goo.rect(0, 0, 240, 120, fill="#f8fafc")
with goo.group(fill="#7c3aed") as blobs:
    goo.circle(120, 60, 26)
    for shift in (-70, 70):
        drop = goo.circle(120, 60, 18)
        drop.animate.translate(shift, 0, duration=1.5).translate(-shift, 0, duration=1.5, begin=1.5)
blobs.filter = svg.filters.goo(10)
goo.save("07_goo.svg")
goo.save("07_goo.gif")
goo
```

<p align="center"><img src="outputs/09-1.png" alt="Figure 4 of Effects" width="240"></p>

Path effects reshape an outline into a new path: `roughen(6, 2)` redraws it in 6-unit pieces that wobble up
to 2 units, `dash(6, 4)` cuts it into 6-unit dashes with 4-unit gaps, and `taper(1, 8, 1)` makes a brush
stroke 1 unit wide at the ends and 8 in the middle.

```python
strokes = svg.Document(420, 110)
strokes.rect(0, 0, 420, 110, fill="#f8fafc")
star = svg.paths.star(70, 55, 40, tips=5, fill="none", stroke="#1e3a8a", stroke_width=2)
strokes += star.roughen(6, 2)
strokes += svg.paths.heart(210, 55, 80, fill="none", stroke="#be123c", stroke_width=2).dash(6, 4)
wave = svg.path("M300 70 C330 20 360 100 400 40", fill="#0f766e")
strokes += wave.taper(1, 8, 1)
strokes.save("07_strokes.svg")
strokes
```

<p align="center"><img src="outputs/11-1.svg" alt="Figure 5 of Effects" width="420"></p>

Make your own: `@svg.registry.effect` registers a function by name, and it works like the built-in ones.
(`@svg.registry.pattern`, `filter`, `gradient` and `marker` do the same.)

```python
@svg.registry.effect
def ember(element: svg.Element, *, color: str = "#f97316") -> None:
    """Glowing coals: the fire gradient without the flames."""
    element.fill = svg.gradients.blend("#fde68a", color, "#7f1d1d", angle=-90)
    element.filter = svg.filters.glow(3, color=color)


embers = svg.Document(320, 60)
embers.rect(0, 0, 320, 60, fill="#111827")
title = embers.text("still warm", x=20, y=42, font_size=32, font_weight="bold", fill="#e2e8f0")
title[6:].effect("ember")
embers.save("07_ember.svg")
embers
```

<p align="center"><img src="outputs/13-1.png" alt="Figure 6 of Effects" width="320"></p>

Next: [4.8 Project: photo poster](../08_project_photo_poster/) puts this module together in a photo
poster.
