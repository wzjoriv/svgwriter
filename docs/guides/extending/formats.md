# Formats, converters and renderers

```python
import svgwriter as svg

doc = svg.Document(120, 60)
doc.rect(10, 10, 100, 40, rx=6)
doc
```

## Formats

```python
class Count(svg.formats.Format, name="count", extensions=(".count",), binary=False):
    """The number of top-level elements."""

    def write(self, document, **options):
        return str(len(document))


doc.save("figure.count")
svg.registry.format.unregister("count")
```

See [Export and import](../export.md#your-own-formats) for reading, multi-page formats and lookups.

A format that reads can also recognize its files, so `Document.open` finds it without the extension and
`Document.from_string` without `format=`. `svg.formats.detect` asks every readable format, plugins
included, in descending `priority`:

```python
class Tally(svg.formats.Format, name="tally", extensions=(".tally",), priority=50):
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
doc
```

A **converter** covers what `__svgwriter__` cannot: types you don't own (matplotlib figures, PIL images,
networkx graphs, ...), objects made from a document (`doc.to_object(name)`), and live targets drawn on
(`doc.draw_on(target)`). Override `reads` with `read` to take an object in, `to` to make one:

```python
class Swatch:
    def __init__(self, color):
        self.color = color


@svg.registry.converter(name="swatch")
class SwatchConverter(svg.formats.Converter):
    def reads(self, item):
        return isinstance(item, Swatch)

    def read(self, item):
        return svg.rect(0, 0, 20, 20, fill=item.color)

    def to(self, document):
        return Swatch(document.root.get("fill", "none"))


doc.add(Swatch("gold"))
svg.registry.converter.unregister("swatch")
doc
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
class PlotterConverter(svg.formats.Converter):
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
    return document.snapshot(seconds).export("png")


# svgwriter animate scene.py --renderer flat
print("flat" in svg.renderers.list())
svg.registry.renderer.unregister("flat")
```

Packages ship renderers through the `svgwriter.renderer` entry-point group (see {doc}`packages`).

