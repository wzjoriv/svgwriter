# Extending svgwriter

Everything you can add to svgwriter lives in one place, `svg.registry.<kind>`, and every registry works
the same way:

| Call | Does |
| --- | --- |
| `@registry.register`, `@registry.register(name=..., replace=True)`, `registry.register(item)` | adds an entry, under its own name unless `name=` is given |
| `registry.list()` | every name, built-in ones first |
| `registry.get(name)` | the entry; an unknown name raises `svg.errors.UnknownNameError` suggesting the closest names and what adds one |
| `registry.unregister(name)` | removes an entry you added; a built-in you replaced comes back |

A taken name raises `ValueError` naming the function or module that owns it, built-ins included;
`replace=True` replaces one on purpose. `svg.errors.UnknownNameError` is a `KeyError`, a `ValueError` and an
`AttributeError`, and every lookup raises it with one message, whether by call or attribute:
`el.effect.neonn` and `el.effect("neonn")` both say
`unknown effect 'neonn'; did you mean 'neon'? (svg.registry.effect adds one)`.

| Registry | Entries | Entry-point group |
| --- | --- | --- |
| `svg.registry.animation` | `f(motion, *, option=default) -> Motion`, reached as `el.animate.<name>` | `svgwriter.animation` |
| `svg.registry.behavior` | `f(element, seconds, *, option=default)`, run by a scene before every frame | `svgwriter.behavior` |
| `svg.registry.shape` | functions returning an element (`svgwriter shapes`) | `svgwriter.shape` |
| `svg.registry.size` | page sizes for `Document(size=...)` | `svgwriter.size` |
| `svg.registry.pattern`, `filter`, `gradient`, `marker` | functions returning that definition, joining `svg.patterns` and the others | `svgwriter.pattern`, ... |
| `svg.registry.effect` | `f(element, *, option=default)` styling any element (`el.effect.<name>()`, `el.effect(name)`) | `svgwriter.effect` |
| `svg.registry.interaction` | `f(element, *, option=default)` making an element respond to the pointer (`el.interact.<name>()`) | `svgwriter.interaction` |
| `svg.registry.path_effect` | `f(data, *, option=default) -> PathData` (`el.path_effect(name)`); `fills=True` for outlines to fill | `svgwriter.path_effect` |
| `svg.registry.event` | events starting animations (`el.animate.on(name)`): `svg.registry.event(name, svg="mousedown")` with the SVG 1.1 event it starts on | `svgwriter.event` (an `svg.registry.Event`) |
| `svg.registry.converter` | `svg.Converter` subclasses: Python objects out (`doc.to(name)`), in (`doc.add(obj)`, `svg.Document.from_object(obj)`) and live targets drawn on (`doc.draw_on(target)`) | `svgwriter.converter` |
| `svg.registry.interpolator` | `f(a, b, t) -> value` for a `kind=` or `attribute=`, used by `svg.interpolate`, tweens and morphs | `svgwriter.interpolator` |
| `svg.registry.font` | font families from files, folders or bytes (`svg.registry.font(path, name=None)`), used by measuring, outlines and PNG, PDF and EPS text | `svgwriter.font` (a path, paths, or a function returning them) |
| `svg.registry.theme` | `svg.Theme` instances, joining `svg.themes` | `svgwriter.theme` |
| `svg.registry.format` | `svg.Format` subclasses (one instance each; the class line registers it), joining `svg.formats` | `svgwriter.format` |
| `svg.registry.renderer` | `f(document, seconds)` returning PNG bytes or an RGBA array, joining `svg.renderers` | `svgwriter.renderer` |
| `svg.registry.project_preset` | `svg.project.Preset` starter folders (`svgwriter new --preset`), joining `svg.project.presets` | `svgwriter.project_preset` |
| `svg.registry.command` | click commands for the `svgwriter` command line | `svgwriter.command` |
| `svg.registry.component` | element subclasses and functions saved with their arguments and rebuilt on opening (`@svg.component`; every subclass joins when defined), joining `svg.components` ([components](components.md)) | `svgwriter.component` (names start with the package's import name: `avatar.face`) |

`svg.registry.KINDS` maps each preset kind to its registry. The catalogues (what you browse: `svg.themes`, `svg.formats`,
`svg.renderers`, `svg.project.presets`, `svg.patterns`, ...) look entries up, built-in and registered alike;
adding one always goes through its registry, `svg.registry.<kind>`.

To ship entries as a pip-installable package, see [Write an extension](extensions.md): a template layout,
the entry points for each kind, a test, and the naming rules.

Type your entries with `svg.types`, which names every input form the API accepts (`svg.types.PointLike`, `svg.types.ColorLike`, `svg.types.LengthLike`, ...), so a preset that forwards to svgwriter takes exactly what svgwriter takes.

## Presets

```python
import svgwriter as svg


@svg.registry.animation
def rise(motion: svg.Motion, *, height: float = 8, dur: float = 1) -> svg.Motion:
    return motion.move_by(0, -height, dur / 2).move_by(0, height, dur / 2, begin=dur / 2)


@svg.registry.behavior
def drift(element: svg.Element, seconds: float, *, speed: float = 20) -> None:
    element.matrix = element.home.matrix
    element.translate(speed * seconds, 0)


@svg.registry.shape(name="badge")
def round_badge(cx: float, cy: float, r: float, **kwargs) -> svg.Circle:
    return svg.Circle(cx, cy, r, **kwargs)


svg.registry.size("poster-50x70", "50cm", "70cm")


@svg.registry.pattern
def bricks(*, size: float = 12, color: str = "firebrick") -> svg.Pattern:
    mortar = svg.rect(0, 0, size, size / 2, fill=color, stroke="white")
    return svg.Pattern(mortar, width=size, height=size / 2, pattern_units="userSpaceOnUse")


@svg.registry.effect
def ember(element: svg.Element, *, color: str = "#f97316") -> None:
    element.fill = svg.gradients.blend("#fde68a", color, "#7f1d1d", angle=-90)
    element.filter = svg.filters.glow(3, color=color)


print(svg.Document(size="poster-50x70").root.get("width"))   # the size preset, by name
doc = svg.Document(100, 60)
doc.add(svg.registry.shape.get("badge")(30, 30, 25, fill=svg.patterns.bricks())).effect("ember")
doc[0].animate.rise(height=2)
print(svg.registry.effect.list())


@svg.registry.interaction
def glow(element: svg.Element, *, color: str = "gold") -> None:
    element.interact.hover(stroke=color, stroke_width=3)


doc[0].interact.glow(color="orange")


@svg.registry.interpolator(attribute="opacity")
def stepped_opacity(a: float, b: float, t: float) -> float:
    return round(a + (b - a) * t, 1)


faint, solid = svg.circle(10, 10, 5, opacity=0.1), svg.circle(10, 10, 5, opacity=0.9)
print(svg.interpolate(faint, solid, 0.33).get("opacity"))   # blended with stepped_opacity

[brand] = svg.registry.font(svg.Typeface("serif").faces[0].data, name="Brand Serif")
doc.text("Brand", x=5, y=55, font_family=brand)       # measured, outlined and rendered with the file

for kind, name in [("font", "Brand Serif"), ("animation", "rise"), ("behavior", "drift"), ("shape", "badge"), ("size", "poster-50x70"),
                   ("pattern", "bricks"), ("effect", "ember"), ("interaction", "glow"),
                   ("interpolator", "stepped_opacity")]:
    svg.registry.KINDS[kind].unregister(name)            # tests and notebooks can clean up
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

A plugin format that reads can also recognize its files, so `Document.open` finds it without the
extension and `Document.from_string` without `format=`. `svg.formats.detect` asks every readable format,
plugins included, in descending `priority`:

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

## Converters

Formats deal in files and bytes; converters deal in live Python objects. Override `to` to make an object
(`doc.to(name)`), and `reads` with `read` to take one in (`doc.add(obj)`, `svg.Document.from_object(obj)`);
yours are asked before the built-in ones:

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

## Events

Custom events register by name with the SVG 1.1 event they start on; see
[Animation](animation.md#started-by-a-click-or-hover).

```python
svg.registry.event("longpress", svg="mousedown")
doc[0].animate.on("longpress").fade_out()
svg.registry.event.unregister("longpress")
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

## Command-line commands

```python
import click


@svg.registry.command
@click.command(help="Say hello.")
def hello() -> None:
    click.echo("hello from a plugin")


# svgwriter hello
svg.registry.command.unregister("hello")
```

## Shipping a plugin package

A package registers entries for everyone who installs it through entry points in its `pyproject.toml`.
Each entry names an object: importing a module whose decorators or class definitions register
themselves is enough (as for presets and formats), and an object that is not registered yet is
registered under the entry's name (as for themes, renderers, project presets and commands).

```toml
[project.entry-points."svgwriter.effect"]
ember = "svgwriter_ember.effects:ember"

[project.entry-points."svgwriter.theme"]
brand = "svgwriter_brand:BRAND"

[project.entry-points."svgwriter.format"]
count = "svgwriter_count:Count"

[project.entry-points."svgwriter.renderer"]
flat = "svgwriter_flat:flat"

[project.entry-points."svgwriter.project_preset"]
badge = "svgwriter_badge:BADGE"

[project.entry-points."svgwriter.command"]
hello = "svgwriter_hello:hello"
```

Entry points load the first time a registry is listed or asked for a name it does not have, so they
cost nothing until then, and a built-in lookup such as `svg.themes.get("dark")` never loads them. A plugin
that fails to import is reported once as a `RuntimeWarning` naming the entry point, and the rest of
svgwriter keeps working.
