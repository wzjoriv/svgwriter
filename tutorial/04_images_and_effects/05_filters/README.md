# Filters

You will build: a "Play" button with a soft shadow and a neon glow on a paper-textured background.

Run it from this folder with ``python filters.py``, or open ``filters.ipynb``.

```python
import svgwriter as svg
```

A plain button to start with, in the middle of the page and 8 units above it, with its label centered on it.

```python
WIDTH, HEIGHT = 360, 220
FONT = "Arial, Helvetica, sans-serif"
doc = svg.Document(WIDTH, HEIGHT)
background = doc.rect(0, 0, WIDTH, HEIGHT, fill="#f1f5f9")
button = doc.rect(width=180, height=64, rx=32, fill="#4f46e5").align(background, offset=(0, -8))
label = doc.text("Play", font_size=26, font_weight="bold", font_family=FONT, fill="white")
label.center = button.center
doc
```

<p align="center"><img src="outputs/03-1.svg" alt="Figure 1 of Filters" width="360"></p>

Ready-made filters live in `svg.filters`. A drop shadow lifts the button off the page.

```python
button.filter = svg.filters.drop_shadow(0, 6, blur=6, color="#1e1b4b", opacity=0.4)
doc
```

<p align="center"><img src="outputs/05-1.png" alt="Figure 2 of Filters" width="360"></p>

A glow makes the label shine.

```python
label.filter = svg.filters.glow(3, color="#a5b4fc")
doc
```

<p align="center"><img src="outputs/07-1.png" alt="Figure 3 of Filters" width="360"></p>

Other ready-made filters work the same way: here `long_shadow`, the flat-design shadow, on a "NEW" sticker at
the button's corner. A short shadow in a see-through dark tint reads as depth on any color under it.

```python
badge = doc.circle(20, fill="#f59e0b", stroke="white", stroke_width=2.5)
badge.align(button, "center", to="top_right", offset=(-12, 2))
badge.filter = svg.filters.long_shadow(length=8, color="#1e1b4b", opacity=0.25)
doc.text("NEW", font_size=10, font_weight="bold", font_family=FONT, fill="#451a03").center = badge.center
doc
```

<p align="center"><img src="outputs/09-1.png" alt="Figure 4 of Filters" width="360"></p>

## Building your own

A `Filter` chains small steps. Noise (`FeTurbulence`) turned gray (`FeColorMatrix`) makes a paper texture
for the background.

```python
noise = svg.elements.FeTurbulence(0.04, 4, seed=7, type=svg.types.TurbulenceType.FRACTAL_NOISE)
paper = svg.Filter(noise, svg.elements.FeColorMatrix.saturate(0), x=0, y=0, width="100%", height="100%")
background.update(filter=paper, opacity=0.3)
doc
```

<p align="center"><img src="outputs/11-1.png" alt="Figure 5 of Filters" width="360"></p>

Each step can take an earlier step as its input (`in_`). Here the shape's blurred outline is lit like a bump
(`FeSpecularLighting`), the light is kept inside the shape and added to its color: a shiny ball.

```python
bump = svg.elements.FeGaussianBlur(4, in_=svg.types.StandardInput.SOURCE_ALPHA)
light = svg.elements.FeSpecularLighting(svg.elements.FePointLight(-50, -100, 200), in_=bump, surface_scale=5,
                               specular_constant=0.8, specular_exponent=20, lighting_color="white")
shine = svg.elements.FeComposite(svg.types.CompositeOperator.IN, in_=light, in2=svg.types.StandardInput.SOURCE_ALPHA)
lit = svg.elements.FeComposite(svg.types.CompositeOperator.ARITHMETIC, in_=svg.types.StandardInput.SOURCE_GRAPHIC, in2=shine,
                      k1=0, k2=1, k3=1, k4=0)
doc.circle(50, 170, 30, fill="darkorange", filter=svg.Filter(bump, light, shine, lit))
doc
```

<p align="center"><img src="outputs/13-1.png" alt="Figure 6 of Filters" width="360"></p>

Save it. Next: [4.6 Presets](../06_presets/) shows every ready-made pattern, gradient, filter and marker.

```python
doc.save("05_filters.svg")
```
