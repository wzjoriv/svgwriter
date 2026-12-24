# Formats, converters and renderers

A format of your own works everywhere svgwriter reads and writes: `doc.save`, `svg.Document.open`,
`svg.Document.from_string`, detection, the clipboard. This page builds one small format, a JSON file of circles
and rectangles, and takes it through each of those; {doc}`../../development/formats-and-clipboard` explains how
the pieces fit.

## Formats

A format is a class. The class line declares its name, extensions and MIME type, `write` turns a document into
the file and `read` turns the file back into a document; creating the class registers it:

```python
import json

import svgwriter as svg

KEYS = {"circle": ("cx", "cy", "r"), "rect": ("x", "y", "width", "height")}
"""The numbers each kind of shape keeps."""


class Shapes(svg.formats.Format, name="shapes", extensions=(".shapes.json",),
             mime="application/vnd.example.shapes+json", binary=False):
    """Circles and rectangles as JSON."""

    def write(self, document, **options):
        shapes = []
        for element in document:
            if element.tag not in KEYS:
                svg.formats.report_loss(f"<{element.tag}> dropped", f"<{element.tag}> elements dropped")
                continue
            shape = {"kind": element.tag, **{key: float(element.get(key, 0)) for key in KEYS[element.tag]}}
            shapes.append({**shape, "fill": str(element.get("fill", "black"))})
        size = {"width": float(document.root.width), "height": float(document.root.height)}
        return json.dumps({"type": "shapes", "version": 1, **size, "shapes": shapes})

    def read(self, data, **options):
        scene = json.loads(data)
        out = svg.Document(scene["width"], scene["height"])
        for shape in scene["shapes"]:
            make = svg.circle if shape["kind"] == "circle" else svg.rect
            out.add(make(*(shape[key] for key in KEYS[shape["kind"]]), fill=shape["fill"]))
        return out

    def recognizes(self, data):
        head = data[:200].replace(b" ", b"")
        return head.startswith(b"{") and b'"type":"shapes"' in head


badge = svg.Document(120, 60)
badge.rect(10, 10, 100, 40, fill="gold")
badge.circle(35, 30, 12, fill="teal")
badge.save("badge.shapes.json")
svg.Document.open("badge.shapes.json")
```

`binary=False` says `write` returns a `str`; a format whose files are bytes (a picture, a ZIP) leaves the
default `binary=True` and returns `bytes`. `read` always receives bytes.

The writer keeps circles and rectangles and reports anything else with `svg.formats.report_loss`; the notes of
one export join its single `svg.errors.ExportLossWarning`, as the built-in formats report theirs:

```python
import warnings

badge.text("Gold", x=60, y=56)
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    badge.save("badge.shapes.json")
print(caught[0].message)  # shapes: 1 <text> dropped
badge
```

[Export and import](../export.md#your-own-formats) covers options, multi-page formats and lookups by name and
extension.

### Recognizing its files

`recognizes(data)` looks at the head of the bytes and answers whether they are this format's. With it,
`svg.formats.detect` finds the format from the content alone, which matters when an extension is shared: a
plain `.json` file opens as shapes only when it is one, and an Excalidraw scene saved as `.json` still opens as
Excalidraw. Readable formats are asked in descending `priority=` (0 by default; built-in binary signatures use
100):

```python
data = open("badge.shapes.json", "rb").read()
open("copy.json", "wb").write(data)
print(svg.formats.detect(data, name="copy.json").name)  # shapes
print(svg.formats.detect(b'{"type": "excalidraw", "elements": []}', name="copy.json").name)  # excalidraw
svg.Document.open("copy.json")
```

`detect(data, name=, mime=)` weighs the content first, then the MIME type, then the extension. The MIME type
finds the format too:

```python
print(svg.formats.get(mime="application/vnd.example.shapes+json").name)  # shapes
print(svg.formats.detect(b"{}", mime="application/vnd.example.shapes+json").name)  # shapes
```

## The clipboard

A format with a MIME type copies and pastes with no more code: `svg.clipboard.copy` writes it through `write`,
and pasting reads it back through `read`. It travels under its MIME type, which is its clipboard name on Linux,
in the browser and between Python programs on Windows:

```python
svg.clipboard.copy(badge, formats=["application/vnd.example.shapes+json"])
clip = svg.clipboard.paste()
print(list(clip))  # ['application/vnd.example.shapes+json']
clip.to(svg.Document)
```

A clipboard entry says where else the data travels. Each one is transport: a MIME type, its names on
Windows, macOS and Linux, a `rank` (richest first) and `platforms`, the systems `copy` writes it on by default
(`()`: only when named in `formats=`). What fills it comes in three kinds.

**A format's own bytes.** The entry names only the slots; the Format with its MIME type writes and reads them.
The built-in SVG, PNG, JPEG, TIFF, GIF, WebP, PDF and EMF entries are this kind:

```python
svg.registry.clipboard_format("application/vnd.example.shapes+json", windows=("Example Shapes",),
                              macos=("com.example.shapes",), platforms=())
print(svg.clipboard.known.get("application/vnd.example.shapes+json").target.name)  # shapes
```

**The same data in another envelope.** Some applications put a format on the clipboard wrapped differently
from its file: Excalidraw copies `{"type": "excalidraw/clipboard", "elements": ...}` rather than its
`.excalidraw` scene, and draw.io a URL-encoded model. The entry names the Format with `format=` and gives a
`wrap` and `unwrap` around its bytes, so the conversion stays in one place (`options=` passes write options
too). Here shapes travel as text, `{"type": "shapes/clipboard", ...}`, in the plain-text slot:

```python
def wrap(data):
    scene = json.loads(data)
    return json.dumps({**scene, "type": "shapes/clipboard"}).encode()


def unwrap(data):
    scene = json.loads(data)
    if scene.get("type") != "shapes/clipboard":
        raise ValueError("not shapes")
    return json.dumps({**scene, "type": "shapes"}).encode()


text = svg.clipboard.known.get("text/plain")
svg.registry.clipboard_format("application/vnd.example.shapes.clipboard+json", windows=text.windows,
                              macos=text.macos, linux=text.linux, format="application/vnd.example.shapes+json",
                              wrap=wrap, unwrap=unwrap, platforms=())
svg.clipboard.copy(badge, formats=["application/vnd.example.shapes.clipboard+json"])
clip = svg.clipboard.paste()
print(list(clip), clip.to(str)[:28])  # ['text/plain'] {"type": "shapes/clipboard",
clip.to(svg.Document)
```

A slot several entries share is listed under the highest-ranked one (here `text/plain`); pasting finds the
format inside it, trying each variant's `unwrap` before `svg.formats.detect`, so plain text stays text and
the shapes come back as a drawing.

**Content with no file format.** HTML for mail, plain text and the Office drawing data have no Format behind
them; their entries carry a `write` (and a `read`) of their own:

```python
svg.registry.clipboard_format("text/x-shape-count", write=lambda source: str(len(source)).encode(),
                              read=lambda data: int(data))
svg.clipboard.copy(badge, formats=["text/x-shape-count"])
print(svg.clipboard.paste().to(int))  # 3
```

A package ships formats through the `svgwriter.format` entry-point group and clipboard entries through
`svgwriter.clipboard_format`, whose object is a `ClipboardFormat` (see {doc}`packages`):

```toml
[project.entry-points."svgwriter.format"]
shapes = "example_shapes:Shapes"

[project.entry-points."svgwriter.clipboard_format"]
shapes-clipboard = "example_shapes:CLIPBOARD"
```

Plugins and tests can clean up: `unregister` takes the name back.

```python
for mime in ("application/vnd.example.shapes+json", "application/vnd.example.shapes.clipboard+json",
             "text/x-shape-count"):
    svg.registry.clipboard_format.unregister(mime)
svg.registry.format.unregister("shapes")
print("shapes" in svg.formats.list())  # False
```

## Drawing your own objects, and converters

Formats deal in files and bytes; the next two deal in live Python objects.

```python
doc = svg.Document(120, 60)
doc.rect(10, 10, 100, 40, rx=6)
doc
```

```python
doc = svg.Document(120, 60)
doc.rect(10, 10, 100, 40, rx=6)
doc
```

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

