# Formats, converters and renderers

A format of your own works everywhere vecscript reads and writes: `doc.save`, `vs.Document.open`,
`vs.Document.from_string`, detection, the clipboard. This page builds one small format, a JSON file of circles
and rectangles, and takes it through each of those; {doc}`../../development/formats-and-clipboard` explains how
the pieces fit.

## Formats

A format is a class. The class line declares its name, extensions and MIME type, `write` turns a document into
the file and `read` turns the file back into a document; creating the class registers it:

```python
import json

import vecscript as vs

KEYS = {"circle": ("cx", "cy", "r"), "rect": ("x", "y", "width", "height")}
"""The numbers each kind of shape keeps."""


class Shapes(vs.formats.Format, name="shapes", extensions=(".shapes.json",),
             mime="application/vnd.example.shapes+json", binary=False, limits={"indent": (0, 8)}):
    """Circles and rectangles as JSON."""

    def write(self, document, *, indent=None):
        shapes = []
        for element in document:
            if element.tag not in KEYS:
                vs.formats.report_loss(f"<{element.tag}> dropped", f"<{element.tag}> elements dropped")
                continue
            shape = {"kind": element.tag, **{key: float(element.get(key, 0)) for key in KEYS[element.tag]}}
            shapes.append({**shape, "fill": str(element.get("fill", "black"))})
        size = {"width": float(document.root.width), "height": float(document.root.height)}
        return json.dumps({"type": "shapes", "version": 1, **size, "shapes": shapes}, indent=indent)

    def read(self, data):
        scene = json.loads(data)
        out = vs.Document(scene["width"], scene["height"])
        for shape in scene["shapes"]:
            make = vs.circle if shape["kind"] == "circle" else vs.rect
            out.add(make(*(shape[key] for key in KEYS[shape["kind"]]), fill=shape["fill"]))
        return out

    def recognizes(self, data):
        head = data[:200].replace(b" ", b"")
        return head.startswith(b"{") and b'"type":"shapes"' in head


badge = vs.Document(120, 60)
badge.rect(10, 10, 100, 40, fill="gold")
badge.circle(35, 30, 12, fill="teal")
badge.save("badge.shapes.json")
vs.Document.open("badge.shapes.json")
```

`binary=False` says `write` returns a `str`; a format whose files are bytes (a picture, a ZIP) leaves the
default `binary=True` and returns `bytes`. `read` always receives bytes. A format may define only `write`
(like EMF) or only `read` (like Markdown); using the missing half raises an error that says so by name.

The writer keeps circles and rectangles and reports anything else with `vs.formats.report_loss`; the notes of
one export join its single `vs.errors.ExportLossWarning`, as the built-in formats report theirs:

```python
import warnings

badge.text("Gold", x=60, y=56)
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    badge.save("badge.shapes.json")
print(caught[0].message)  # shapes: 1 <text> dropped
badge
```

### Options

A format's options are the keyword-only parameters of its `write` and `read`, here `indent`. Every call
checks them before anything runs: a misspelled name raises `TypeError` with the closest match, and
`limits=` in the class line bounds a value with a closed range `(low, high)` (`None` for no bound) or a tuple
of allowed strings:

```python
print(vs.formats.get("shapes").option_names())      # ('indent',)
print(badge.export("shapes", indent=2)[:40])
for wrong in ({"indnet": 2}, {"indent": 20}):
    try:
        badge.export("shapes", **wrong)
    except (TypeError, ValueError) as error:
        print(type(error).__name__, error)
```

A method that takes `**options` passes them on to code of its own; name what it passes in the class line
with `write_options=` and `read_options=`, as names or as `"package.module:function"` references whose
keyword-only parameters count (imported on the first check). A method that takes `**options` and declares
nothing accepts any option unchecked. `option_names("read")` lists the read options.

### The class line

Everything else a format declares goes in its class line:

| Keyword | Default | Says |
| --- | --- | --- |
| `name` | none | the format name, as `format=` and `doc.export(name)` take it; a class line without one makes a base class for formats that share code |
| `extensions` | `()` | extensions that choose the format for reading and writing; one of several parts (`.sprite.svg`, `.shapes.json`) wins over its last part |
| `read_extensions` | `()` | extensions it only reads: the `svg` format also reads `.svgz`, Excalidraw also reads `.json` |
| `mime`, `mimes` | none | its MIME type and any others it is known by, for `vs.formats.get(mime=)`, detection and the clipboard |
| `binary` | `True` | `write` returns `bytes`; `False` for `str` |
| `raster` | `False` | `read` gives a picture, so a pasted clip becomes an `vs.Image` |
| `multipage`, `page_option` | `False`, `"page"` | `write` also takes a list of documents, one page each, and `read` returns a list when the page option is `None`; `Document.save_all` and `open_all` use it |
| `interactive`, `animated`, `links` | `False` | the file keeps hover states, SMIL animation, links; otherwise an export reports them dropped |
| `timed` | `False` | the format holds only time-based media (video), so a still document needs a `duration` |
| `extension_options` | `{}` | options an extension implies: `{".tex": {"standalone": True}}` |
| `priority` | `0` | the order `recognizes` is asked in (below) |
| `write_options`, `read_options`, `limits` | none | the options above |
| `replace` | `False` | replace a format registered under the name, a built-in one included |

Two class attributes help when options change: `renamed_options` maps an old option name to its new one
(using the old name raises a `TypeError` naming the new), and `refused_options` maps an option the format
knows but cannot honor to the reason (`{"icc": "cannot embed an ICC profile; use png, jpeg or tiff"}`), which
raises a `ValueError` saying why instead of calling it a typo. `vs.formats.writer(path)` and
`vs.formats.reader(path)` find a format by name, extension or file path, the way `save` and `open` do.

### Recognizing its files

`recognizes(data)` looks at the head of the bytes and answers whether they are this format's. With it,
`vs.formats.detect` finds the format from the content alone, which matters when an extension is shared: a
plain `.json` file opens as shapes only when it is one, and an Excalidraw scene saved as `.json` still opens as
Excalidraw. Readable formats are asked in descending `priority=` (0 by default; built-in binary signatures use
100):

```python
data = open("badge.shapes.json", "rb").read()
open("copy.json", "wb").write(data)
print(vs.formats.identify(data, name="copy.json").name)  # shapes
print(vs.formats.identify(b'{"type": "excalidraw", "elements": []}', name="copy.json").name)  # excalidraw
vs.Document.open("copy.json")
```

`identify(data, name=, mime=)` weighs the content first, then the MIME type, then the extension, and raises
when none of them decides (`vs.formats.detect` returns None instead). The MIME type finds the format too:

```python
print(vs.formats.get(mime="application/vnd.example.shapes+json").name)  # shapes
print(vs.formats.identify(b"{}", mime="application/vnd.example.shapes+json").name)  # shapes
```

## The clipboard

A format with a MIME type copies and pastes with no more code: `vs.clipboard.copy` writes it through `write`,
and pasting reads it back through `read`. It travels under its MIME type, which is its clipboard name on Linux,
in the browser and between Python programs on Windows:

```python
vs.clipboard.copy(badge, formats=["application/vnd.example.shapes+json"])
clip = vs.clipboard.paste()
print(list(clip))  # ['application/vnd.example.shapes+json']
clip.to(vs.Document)
```

A clipboard entry says where else the data travels. Each one is transport: a MIME type, its names on
Windows, macOS and Linux, a `rank` (richest first) and `platforms`, the systems `copy` writes it on by default
(`()`: only when named in `formats=`). What fills it comes in three kinds.

**A format's own bytes.** The entry names only the slots; the Format with its MIME type writes and reads them.
The built-in SVG, PNG, JPEG, TIFF, GIF, WebP, PDF and EMF entries are this kind:

```python
vs.registry.clipboard_format("application/vnd.example.shapes+json", windows=("Example Shapes",),
                              macos=("com.example.shapes",), platforms=())
print(vs.clipboard.known.get("application/vnd.example.shapes+json").target)  # <format shapes .shapes.json (read/write)>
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


text = vs.clipboard.known.get("text/plain")
vs.registry.clipboard_format("application/vnd.example.shapes.clipboard+json", windows=text.windows,
                              macos=text.macos, linux=text.linux, format="application/vnd.example.shapes+json",
                              wrap=wrap, unwrap=unwrap, platforms=())
vs.clipboard.copy(badge, formats=["application/vnd.example.shapes.clipboard+json"])
clip = vs.clipboard.paste()
print(list(clip), clip.to(str)[:28])  # ['text/plain'] {"type": "shapes/clipboard",
clip.to(vs.Document)
```

A slot several entries share is listed under the highest-ranked one (here `text/plain`); pasting finds the
format inside it, trying each variant's `unwrap` before `vs.formats.detect`, so plain text stays text and
the shapes come back as a drawing.

**Content with no file format.** HTML for mail, plain text and the Office drawing data have no Format behind
them; their entries carry a `write` (and a `read`) of their own:

```python
vs.registry.clipboard_format("text/x-shape-count", write=lambda source: str(len(source)).encode(),
                              read=lambda data: int(data))
vs.clipboard.copy(badge, formats=["text/x-shape-count"])
print(vs.clipboard.paste().to(int))  # 3
```

A package ships formats through the `vecscript.format` entry-point group and clipboard entries through
`vecscript.clipboard_format`, whose object is a `ClipboardFormat` (see {doc}`packages`):

```toml
[project.entry-points."vecscript.format"]
shapes = "example_shapes:Shapes"

[project.entry-points."vecscript.clipboard_format"]
shapes-clipboard = "example_shapes:CLIPBOARD"
```

Plugins and tests can clean up: `unregister` takes the name back.

```python
for mime in ("application/vnd.example.shapes+json", "application/vnd.example.shapes.clipboard+json",
             "text/x-shape-count"):
    vs.registry.clipboard_format.unregister(mime)
vs.registry.format.unregister("shapes")
print("shapes" in vs.formats.list())  # False
```

## Drawing your own objects, and converters

Formats deal in files and bytes; the next two deal in live Python objects, and
{doc}`../python-objects` shows the built-in ones in use.

```python
doc = vs.Document(120, 60)
doc.rect(10, 10, 100, 40, rx=6, fill="lavender")
doc
```

A class you write draws itself: give it `__vecscript__()`, returning an element, a document or anything
else `doc.add` takes, and `doc.add(obj)` and `vs.Document.from_object(obj)` use it. No registry is
involved:

```python
class Sticker:
    def __init__(self, color):
        self.color = color

    def __vecscript__(self):
        return vs.circle(10, 10, 8, fill=self.color)


doc.add(Sticker("tomato"))
doc
```

A **converter** covers what `__vecscript__` cannot: types you don't own (matplotlib figures, PIL images,
networkx graphs, ...), objects made from a document (`doc.to_object(name)`), and live targets drawn on
(`doc.draw_on(target)`). Override `reads` with `read` to take an object in, `to` to make one:

```python
class Swatch:
    def __init__(self, color):
        self.color = color


@vs.registry.converter(name="swatch")
class SwatchConverter(vs.formats.Converter):
    def reads(self, item):
        return isinstance(item, Swatch)

    def read(self, item):
        return vs.rect(0, 0, 20, 20, fill=item.color)

    def to(self, document):
        return Swatch(str(document.find(vs.Rect).fill))


doc.add(Swatch("gold")).place(doc[0].bbox.center)
print(doc.to_object("swatch").color)      # lavender: the first rectangle's fill
vs.registry.converter.unregister("swatch")
doc
```

`doc.add(obj)` looks in this order: an element is added as it is; an object whose class has
`__vecscript__` is drawn by it; a document is nested in a `<g>`; anything else goes to the first converter
that `reads` it, yours newest first, then the built-in ones (`graph`, `numpy`, `matplotlib`, `pil`, `skia`,
`shapely`, `ipython`). So an object's own `__vecscript__` always wins, and a converter is the fallback for
types that have none.

Override `draws_on` with `draw_on` to add a target to `doc.draw_on(target, **options)`; the first converter
whose `draws_on` accepts the target draws on it, and its options are yours to choose:

```python
class Plotter:
    def __init__(self):
        self.pages = []


@vs.registry.converter(name="plotter")
class PlotterConverter(vs.formats.Converter):
    def draws_on(self, target):
        return isinstance(target, Plotter)

    def draw_on(self, document, target, *, pen=1):
        target.pages.append((document.to_string(), pen))
        return len(target.pages)


plotter = Plotter()
print(doc.draw_on(plotter, pen=2), plotter.pages[0][1])   # 1 2: one page, drawn with pen 2
vs.registry.converter.unregister("plotter")
```

## Renderers

A renderer draws one frame of an animation as pixels: `renderer(document, seconds)` returns PNG bytes or
an RGBA array. Video exports (`doc.save("clip.mp4", renderer="flat")`, `doc.to_video(renderer=...)`) and
`vecscript animate --renderer` use it in place of the built-in `raster`, for example to draw frames with a
renderer of your own or to post-process each one:

```python
@vs.registry.renderer(name="flat")
def flat(document: vs.Document, seconds: float) -> bytes:
    return document.snapshot(seconds).export("png")


# vecscript animate scene.py --renderer flat
print("flat" in vs.renderers.list())
vs.registry.renderer.unregister("flat")
```

Packages ship renderers through the `vecscript.renderer` entry-point group (see {doc}`packages`).

