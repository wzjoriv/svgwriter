# Extending svgwriter

Everything you can add to svgwriter lives in one place, `svg.registry.<kind>`: a look for any element, an
animation, a theme, a file format. You register a function or object under a name, and it shows up where
the built-in ones do, by that name. To ship your entries as a pip-installable package, see
[Write an extension](extensions.md).

## Your first entry: an effect

An effect styles any element. Register a function of the element and its options, and every element has
it as `el.effect.<name>()`:

```python
import svgwriter as svg


@svg.registry.effect
def ember(element: svg.Element, *, color: str = "#f97316") -> None:
    element.fill = svg.gradients.blend("#fde68a", color, "#7f1d1d", angle=-90)
    element.filter = svg.filters.glow(3, color=color)


doc = svg.Document(100, 60)
doc.circle(50, 30, 20).effect.ember(color="#dc2626")
print("ember" in svg.registry.effect.list())
svg.registry.effect.unregister("ember")          # tests and notebooks can clean up
```

The first positional parameter is what the entry works on, and every option is keyword-only with a
default; svgwriter checks this when the function is decorated, so a mistake shows up at once. Type your
entries with `svg.types`, which names every input form the API accepts (`svg.types.PointLike`,
`svg.types.ColorLike`, `svg.types.LengthLike`, ...), so an entry that forwards to svgwriter takes exactly
what svgwriter takes.

## How every registry works

| Call | Does |
| --- | --- |
| `@registry.register`, `@registry.register(name=..., replace=True)`, `registry.register(item)` | adds an entry, under its own name unless `name=` is given (`@registry` alone works too) |
| `registry.list()` | every name, built-in ones first |
| `registry.get(name)` | the entry; an unknown name raises `svg.errors.UnknownNameError` suggesting the closest names and what adds one |
| `registry.unregister(name)` | removes an entry you added; a built-in you replaced comes back |

A taken name raises `ValueError` naming the function or module that owns it, built-ins included;
`replace=True` replaces one on purpose. `svg.errors.UnknownNameError` is a `KeyError`, a `ValueError` and an
`AttributeError`, and every lookup raises it with one message, whether by call or attribute:
`el.effect.neonn` and `el.effect("neonn")` both say
`unknown effect 'neonn'; did you mean 'neon'? (svg.registry.effect adds one)`.

The catalogues you browse (`svg.effects`, `svg.patterns`, `svg.themes`, `svg.formats`, ...) look entries
up, built-in and registered alike; adding one always goes through `svg.registry.<kind>`.
`getattr(svg.registry, kind)` is the registry of a kind held in a variable.

## The registries

Each table gives the registry, what one entry is, where it shows up, and the
[entry-point group](#shipping-a-plugin-package) a package adds it through.

**Drawing**: things to draw and ways to dress them.

| Registry | An entry is | Shows up in | Entry-point group |
| --- | --- | --- | --- |
| `svg.registry.shape` | a function returning an element | `svg.registry.shape.get(name)`, `svgwriter shapes`, `svgwriter draw` | `svgwriter.shape` |
| `svg.registry.component` | an element class or function saved with its arguments and rebuilt on opening (`@svg.component`) | `svg.components` ([components](components.md)) | `svgwriter.component` (names start with the package's import name: `avatar.face`) |
| `svg.registry.pattern` | a function returning an `svg.Pattern` | `svg.patterns.<name>()`, `fill=` | `svgwriter.pattern` |
| `svg.registry.gradient` | a function returning a gradient | `svg.gradients.<name>()`, `fill=` | `svgwriter.gradient` |
| `svg.registry.marker` | a function returning an `svg.Marker` | `svg.markers.<name>()`, `marker_end=` | `svgwriter.marker` |
| `svg.registry.filter` | a function returning an `svg.Filter` | `svg.filters.<name>()`, `filter=` | `svgwriter.filter` |
| `svg.registry.effect` | `f(element, *, option=default)` styling any element | `el.effect.<name>()`, `el.effect(name)`, `svg.effects` | `svgwriter.effect` |
| `svg.registry.path_effect` | `f(data, *, option=default) -> PathData`; `fills=True` for outlines to fill | `el.path_effect(name)`, `svg.path_effects` | `svgwriter.path_effect` |

**Motion**: what moves, what starts it, and how values blend.

| Registry | An entry is | Shows up in | Entry-point group |
| --- | --- | --- | --- |
| `svg.registry.animation` | a keyframe animation `f(motion, *, option=default) -> Motion`, or with `per_frame=True` a per-frame one `f(element, seconds, *, option=default)` | `el.animate.<name>()` | `svgwriter.animation` |
| `svg.registry.event` | an `svg.registry.Event`: a name and the SVG 1.1 event it starts on (`svg.registry.event(name, svg="mousedown")`) | `el.animate.on(name)` | `svgwriter.event` |
| `svg.registry.interaction` | `f(element, *, option=default)` making an element respond to the pointer | `el.interact.<name>()`, `svg.interactions` | `svgwriter.interaction` |
| `svg.registry.interpolator` | `f(a, b, t) -> value` for a `kind=` (a class) or `attribute=` (names) | `svg.interpolate`, `el.animate.tween`, morphs | `svgwriter.interpolator` |

**Style**: the look of a whole document.

| Registry | An entry is | Shows up in | Entry-point group |
| --- | --- | --- | --- |
| `svg.registry.theme` | an `svg.Theme` | `Document(theme=name)`, `svg.themes` | `svgwriter.theme` |
| `svg.registry.font` | font families from files, folders or bytes (`svg.registry.font(path, name=None)`) | `font_family=`; measuring, outlines and PNG, PDF and EPS text; `svg.fonts` | `svgwriter.font` (a path, paths, or a function returning them) |
| `svg.registry.size` | a page size (`svg.registry.size(name, width, height)`) | `Document(size=name)`, `svg.sizes`, `svgwriter sizes` | `svgwriter.size` |

**Input and output**: files, Python objects and frames.

| Registry | An entry is | Shows up in | Entry-point group |
| --- | --- | --- | --- |
| `svg.registry.format` | an `svg.Format` subclass (the class line registers it) | `doc.save("x.ext")`, `Document.open`, `svg.formats` | `svgwriter.format` |
| `svg.registry.converter` | an `svg.Converter` subclass, for Python objects you don't own | `doc.add(obj)`, `svg.Document.from_object(obj)`, `doc.to(name)`, `doc.draw_on(target)` | `svgwriter.converter` |
| `svg.registry.renderer` | `f(document, seconds)` returning PNG bytes or an RGBA array | `svgwriter animate --renderer`, `svg.renderers` | `svgwriter.renderer` |

**Tools**

| Registry | An entry is | Shows up in | Entry-point group |
| --- | --- | --- | --- |
| `svg.registry.project_preset` | an `svg.project.Preset` starter folder | `svgwriter new --preset`, `svg.project.presets` | `svgwriter.project_preset` |

**Colour**

The two colour registries live beside the named colours, under `svg.colors`
([colours guide](colors-and-images.md#your-own-colour-spaces-and-profiles)).

| Registry | An entry is | Shows up in | Entry-point group |
| --- | --- | --- | --- |
| `svg.colors.spaces` | an `svg.colors.Space`: conversions to and from CIE XYZ (D65) and channel names (`svg.colors.spaces(name, to_xyz=, from_xyz=, channels=)`) | every `space=`: `Color(..., space=)`, `color.to(name)`, `mix`, `tint`, `shade`, `convert_array` | `svgwriter.color_space` |
| `svg.colors.profiles` | an ICC profile: a path, bytes or `lcms2.Profile`, read on first use (`svg.colors.profiles.add(name, profile)`) | every `profile=` and `icc=`: `Color(..., profile=)`, `color.to(profile=)`, `doc.save(..., icc=)`, PDF/X output intents | `svgwriter.profile` |

## Presets

Shapes, sizes, patterns, interactions and fonts register the same way as the effect above:

```python
@svg.registry.shape(name="badge")
def round_badge(cx: float, cy: float, r: float, **kwargs) -> svg.Circle:
    return svg.Circle(cx, cy, r, **kwargs)


svg.registry.size("poster-50x70", "50cm", "70cm")


@svg.registry.pattern
def bricks(*, size: float = 12, color: str = "firebrick") -> svg.Pattern:
    mortar = svg.rect(0, 0, size, size / 2, fill=color, stroke="white")
    return svg.Pattern(mortar, width=size, height=size / 2, pattern_units="userSpaceOnUse")


@svg.registry.interaction
def glow(element: svg.Element, *, color: str = "gold") -> None:
    element.interact.hover(stroke=color, stroke_width=3)


print(svg.Document(size="poster-50x70").root.get("width"))   # the size, by name
doc = svg.Document(100, 60)
badge = doc.add(svg.registry.shape.get("badge")(30, 30, 25, fill=svg.patterns.bricks()))
badge.interact.glow(color="orange")

[brand] = svg.registry.font(svg.Typeface("serif").faces[0].data, name="Brand Serif")
doc.text("Brand", x=5, y=55, font_family=brand)       # measured, outlined and rendered with the file

for kind, name in [("shape", "badge"), ("size", "poster-50x70"), ("pattern", "bricks"),
                   ("interaction", "glow"), ("font", "Brand Serif")]:
    getattr(svg.registry, kind).unregister(name)
```

## Animations

`svg.registry.animation` holds two kinds of animation, both reached as `el.animate.<name>()` and sharing
one set of names, one `list()` and one unknown-name error.

A **keyframe animation** takes the element's `svg.Motion` and returns it. It writes SMIL, so it plays in
any browser:

```python
@svg.registry.animation
def rise(motion: svg.Motion, *, height: float = 8, dur: float = 1) -> svg.Motion:
    return motion.move_by(0, -height, dur / 2).move_by(0, height, dur / 2, begin=dur / 2)


dot = svg.circle(10, 10, 4)
dot.animate.rise(height=2).fade_out(begin=1)
```

A **per-frame animation** (`per_frame=True`) is Python that a scene runs before every frame, with the
element and the time in seconds. Start from `element.home`, the element as it was when attached, so each
frame is computed afresh. Saving the scene as SVG or PowerPoint bakes it into keyframes; see
[Scenes and video](scenes-and-video.md#per-frame-animations):

```python
@svg.registry.animation(per_frame=True)
def drift(element: svg.Element, seconds: float, *, speed: float = 20) -> None:
    element.matrix = element.home.matrix
    element.translate(speed * seconds, 0)


class Drifting(svg.Scene):
    width, height, duration = 100, 40, 2.0

    def build(self, doc):
        doc.circle(10, 20, 6).animate.drift(speed=30)


print(Drifting().bake().at(1.0).root.find(svg.Circle).bbox.x)   # moved 30 to the right
print({"rise", "drift", "fade_in", "wiggle"} <= set(svg.registry.animation.list()))
svg.registry.animation.unregister("rise")
svg.registry.animation.unregister("drift")
```

The decorator marks the function with `drift.per_frame = True`; a package that ships a per-frame
animation through the `svgwriter.animation` entry-point group sets that attribute itself.

## Events

Custom events register by name with the SVG 1.1 event they start on; see
[Animation](animation.md#started-by-a-click-or-hover).

```python
svg.registry.event("longpress", svg="mousedown")
doc[0].animate.on("longpress").fade_out()
svg.registry.event.unregister("longpress")
```

## Interpolators

Tweens, morphs, `svg.interpolate` and baked scenes blend two values with an interpolator. svgwriter knows
numbers, points, colors, matrices and path data; register one for a value type of your own with `kind=`
(a class, whose instances match), or for one attribute with `attribute=`. Yours are tried before the
built-in ones:

```python
class Temperature:
    def __init__(self, celsius: float) -> None:
        self.celsius = celsius

    def __repr__(self) -> str:
        return f"Temperature({self.celsius})"


@svg.registry.interpolator(kind=Temperature)
def temperature(a: Temperature, b: Temperature, t: float) -> Temperature:
    return Temperature(a.celsius + (b.celsius - a.celsius) * t)


print(svg.interpolate(Temperature(10), Temperature(30), 0.25))   # Temperature(15.0)


@svg.registry.interpolator(attribute="opacity")
def stepped_opacity(a: float, b: float, t: float) -> float:
    return round(a + (b - a) * t, 1)


faint, solid = svg.circle(10, 10, 5, opacity=0.1), svg.circle(10, 10, 5, opacity=0.9)
print(svg.interpolate(faint, solid, 0.33).get("opacity"))   # blended with stepped_opacity
svg.registry.interpolator.unregister("temperature")
svg.registry.interpolator.unregister("stepped_opacity")
```

## Themes

```python
brand = svg.themes.get("light").replace(name="brand", palette={"primary": "#ff6600"})
svg.registry.theme(brand)
doc = svg.Document(120, 60, theme="brand")
doc.rect(10, 10, 100, 40, rx=6).as_role("box")          # the brand's primary colour, by role
doc.text("Brand", x=60, y=36, text_anchor="middle", font_size=20).as_role("title")
svg.registry.theme.unregister("brand")
```

## Formats

```python
class Count(svg.Format, name="count", extensions=(".count",), binary=False):
    """The number of top-level elements."""

    def write(self, document, **options):
        return str(len(document))


doc.save("figure.count")
svg.registry.format.unregister("count")
```

See [Export and import](export.md#your-own-formats) for reading, multi-page formats and lookups.

A format that reads can also recognize its files, so `Document.open` finds it without the extension and
`Document.from_string` without `format=`. `svg.formats.detect` asks every readable format, plugins
included, in descending `priority`:

```python
class Tally(svg.Format, name="tally", extensions=(".tally",), priority=50):
    def recognizes(self, data):
        return data.startswith(b"TALLY ")

    def read(self, data, **options):
        out = svg.Document(100, 20)
        for index in range(int(data.split()[1])):
            out.rect(index * 10, 0, 8, 20)
        return out


assert svg.formats.detect(b"TALLY 3").name == "tally"
svg.registry.format.unregister("tally")
```

## Drawing your own objects, and converters

Formats deal in files and bytes; the next two deal in live Python objects.

A class you write draws itself: give it `__svgwriter__()`, returning an element, a document or anything
else `doc.add` takes, and `doc.add(obj)` and `svg.Document.from_object(obj)` use it. No registry is
involved:

```python
class Sticker:
    def __init__(self, color):
        self.color = color

    def __svgwriter__(self):
        return svg.circle(10, 10, 8, fill=self.color)


doc.add(Sticker("tomato"))
```

A **converter** covers what `__svgwriter__` cannot: types you don't own (matplotlib figures, PIL images,
networkx graphs, ...), objects made from a document (`doc.to(name)`), and live targets drawn on
(`doc.draw_on(target)`). Override `reads` with `read` to take an object in, `to` to make one:

```python
class Swatch:
    def __init__(self, color):
        self.color = color


@svg.registry.converter(name="swatch")
class SwatchConverter(svg.Converter):
    def reads(self, item):
        return isinstance(item, Swatch)

    def read(self, item):
        return svg.rect(0, 0, 20, 20, fill=item.color)

    def to(self, document):
        return Swatch(document.root.get("fill", "none"))


doc.add(Swatch("gold"))
svg.registry.converter.unregister("swatch")
```

`doc.add(obj)` looks in this order: an element is added as it is; an object whose class has
`__svgwriter__` is drawn by it; a document is nested in a `<g>`; anything else goes to the first converter
that `reads` it, yours newest first, then the built-in ones (`graph`, `numpy`, `matplotlib`, `pil`, `skia`,
`shapely`, `ipython`). So an object's own `__svgwriter__` always wins, and a converter is the fallback for
types that have none.

Override `draws_on` with `draw_on` to add a target to `doc.draw_on(target, **options)`; the first converter
whose `draws_on` accepts the target draws on it, and its options are yours to choose:

```python
class Plotter:
    def __init__(self):
        self.pages = []


@svg.registry.converter(name="plotter")
class PlotterConverter(svg.Converter):
    def draws_on(self, target):
        return isinstance(target, Plotter)

    def draw_on(self, document, target, *, pen=1):
        target.pages.append((document.to_string(), pen))
        return len(target.pages)


plotter = Plotter()
doc.draw_on(plotter, pen=2)
svg.registry.converter.unregister("plotter")
```

## Renderers

```python
@svg.registry.renderer(name="flat")
def flat(document: svg.Document, seconds: float) -> bytes:
    return document.at(seconds).export("png")


# svgwriter animate scene.py --renderer flat
svg.registry.renderer.unregister("flat")
```

## Project presets

```python
from pathlib import Path

folder = Path("badge-preset")
folder.mkdir(exist_ok=True)
(folder / "README.md").write_text("# {{ project_name }}\n", encoding="utf-8")
svg.registry.project_preset.register(svg.project.Preset("badge", "A round badge", folder, extends="blank"))
print("badge" in svg.project.presets.list())
svg.registry.project_preset.unregister("badge")
```

## Shipping a plugin package

A package registers entries for everyone who installs it through entry points in its `pyproject.toml`,
one group per registry, `svgwriter.<kind>`. Each entry names an object: importing a module whose
decorators or class definitions register themselves is enough (as for presets and formats), and an
object that is not registered yet is registered under the entry's name (as for themes, renderers and
project presets). [Write an extension](extensions.md) walks through a whole package: its layout, the
entry points, a test and the naming rules.

```toml
[project.entry-points."svgwriter.effect"]
ember = "svgwriter_ember.effects:ember"

[project.entry-points."svgwriter.animation"]
drift = "svgwriter_ember.motion:drift"     # per-frame: the function sets drift.per_frame = True

[project.entry-points."svgwriter.theme"]
brand = "svgwriter_brand:BRAND"

[project.entry-points."svgwriter.format"]
count = "svgwriter_count:Count"

[project.entry-points."svgwriter.renderer"]
flat = "svgwriter_flat:flat"

[project.entry-points."svgwriter.project_preset"]
badge = "svgwriter_badge:BADGE"
```

Entry points load the first time a registry is listed or asked for a name it does not have, so they
cost nothing until then, and a built-in lookup such as `svg.themes.get("dark")` never loads them. A plugin
that fails to import is reported once as a `RuntimeWarning` naming the entry point, and the rest of
svgwriter keeps working.

A package with a command line of its own ships it as its own console script
(`[project.scripts]`); the `svgwriter` command keeps to svgwriter's commands.
