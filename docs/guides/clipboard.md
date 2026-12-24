# Copy and paste through the clipboard

`svg.clipboard.copy(drawing)` puts a drawing on the system clipboard so you can paste it straight into
PowerPoint, Word, Inkscape, a browser or a chat; `svg.clipboard.paste()` reads back whatever another
application copied.

```python
import svgwriter as svg

doc = svg.Document(200, 120)
doc.rect(10, 10, 80, 50, rx=6, fill="tomato")
doc.circle(150, 60, 30, fill="teal")
doc.text("Hello", x=20, y=100)

svg.clipboard.copy(doc)
# ['image/svg+xml', 'application/x-office-drawing', 'image/png', 'text/html', 'text/plain']
doc
```

## Copying

`copy` takes a document, an element (an image included), a list of elements (copied as one group), anything
{meth}`Document.from_object <svgwriter.Document.from_object>` reads (a matplotlib figure, a pixel array), or
a `str`. It writes every format that fits at once, and each application pastes its favorite:

| Format | Written as | Pastes as |
| --- | --- | --- |
| `image/svg+xml` | the SVG markup | a vector picture in Office, Inkscape, Figma and browsers |
| `application/x-office-drawing` | Office drawing data (Windows `Art::GVML ClipFormat`), from the PowerPoint export | editable shapes, text boxes and pictures in PowerPoint and Word |
| `application/pdf` | the PDF export (macOS) | a vector picture in Keynote, Pages and Preview |
| `image/png` | the PNG export (also `CF_DIBV5` on Windows) | a picture anywhere |
| `text/html` | an `<img>` holding the PNG | a picture in mail and rich-text editors |
| `text/plain` | the SVG markup (a `str` as itself) | text in editors and terminals |

Some applications paste their own shapes only from their own data. Those formats are opt-in: `copy`
writes them only when you name them, since they travel in the same system slot as plain text (or as
SVG) and copying them by default would replace it:

| Format | Written as | Pastes as |
| --- | --- | --- |
| `application/vnd.excalidraw.clipboard+json` | Excalidraw's clipboard JSON (`"type": "excalidraw/clipboard"`), from the Excalidraw export, in the text slot | Excalidraw shapes, text and images |
| `application/vnd.jgraph.mxfile` | draw.io's clipboard text (a URL-encoded `<mxGraphModel>`), from the draw.io export, in the text slot | draw.io cells: shapes, connectors glued to them, labels |
| `image/x-inkscape-svg` | the SVG markup, under Inkscape's own name (`org.inkscape.svg` on macOS) | Inkscape objects (Inkscape also pastes plain `image/svg+xml`) |
| `image/emf` | the EMF export, as a Windows metafile (`CF_ENHMETAFILE`; `image/x-emf` on Linux) | a vector picture in Windows programs that take metafiles (LibreOffice, older Office, Inkscape) |

```python
svg.clipboard.copy(doc, formats=["application/vnd.excalidraw.clipboard+json"])  # then paste in Excalidraw
svg.clipboard.copy(doc, formats=["application/vnd.jgraph.mxfile"])              # then paste in draw.io
```

Copy them on their own: Excalidraw and draw.io paste a picture first whenever the clipboard has one, and
two formats that share a slot can't go together (`copy` raises `ClipboardError` naming both). Pasting goes
the other way without asking: what Excalidraw or draw.io copied arrives as text, and `clip.to(svg.Document)`
recognizes it and reads their shapes.

Pick formats with `formats=`, a list of MIME types; the order does not matter, since they are always
written richest first:

```python
svg.clipboard.copy(doc, formats=["image/png"])          # a picture only
svg.clipboard.copy("plain words")                       # text only
```

The Office drawing data needs the `office` extra ({doc}`../start/extras`); without it `copy` leaves that
format out. On Linux the clipboard programs hold one format per copy, so there the richest one fitting goes
on (SVG for a drawing).

## Pasting

`paste()` returns a {class}`~svgwriter.tools.clipboard.Clip`: every format on offer, raw, nothing converted
and nothing read until you ask. Formats svgwriter does not know are there too, under the system's name.

```python
svg.clipboard.copy(doc)      # or copy something in another application
clip = svg.clipboard.paste()
clip                         # in a notebook: the format table beside a thumbnail
clip.formats                 # [ClipItem(mime='image/svg+xml', name='image/svg+xml', size=694), ...]
"image/png" in clip          # True
clip["image/png"]            # the raw PNG bytes (read once, then reused)
clip.as_dict()               # {'image/svg+xml': 694, 'image/png': 3645, ...}
```

`clip.to(T)` converts the richest format that can become `T`, so a drawing copied from Inkscape,
Excalidraw, draw.io or PowerPoint comes back as a document and a screenshot as an image:

```python
drawing = clip.to(svg.Document)                         # SVG, then PDF, PNG, ..., then text it recognizes
photo = clip.to(svg.Image)                              # PNG, JPEG, TIFF, GIF, a Windows bitmap
words = clip.to(str)                                    # text
picture = clip.to(svg.Document, mime="image/png")       # this format only
svg.show(drawing, photo, picture)
```

When nothing on offer converts, the error lists each format and what it can become. A `Clip` is a snapshot:
if the clipboard changes before a format is read, reading it raises `svg.errors.ClipboardError`; paste
again. `svg.clipboard.clear()` empties the clipboard.

## Platforms

| System | Needs |
| --- | --- |
| Windows | nothing |
| macOS | the `clipboard` extra (`pip install "pysvgwriter[clipboard]"`, pyobjc) |
| Linux | `wl-clipboard` (Wayland) or `xclip` (X11), found at runtime |
| Browser (Pyodide) | a page served over HTTPS or from `localhost`; paste with `await svg.clipboard.paste_async()` |

Without a display (a server, a container, `SVGWRITER_HEADLESS` set) every call raises
`svg.errors.ClipboardError` at once rather than waiting.

### In the browser

In a Pyodide page the clipboard is the page's own (`navigator.clipboard`). Browsers let a page copy only
while it handles a click or key press, so call `copy` from one; it writes PNG, HTML and text, and SVG where
the browser takes it. Pasting waits for the page, so await it:

```python
clip = await svg.clipboard.paste_async()
drawing = clip.to(svg.Document)
drawing
```

The browser may ask the user to allow pasting first (a permission prompt in Chrome and Edge, a "Paste"
button in Firefox and Safari); `paste_async` waits for the answer and raises `svg.errors.ClipboardError` if
pasting is refused. It reads every format at once, so the `Clip` it returns reads and converts without
waiting again. The plain `paste()` works only where Pyodide can wait synchronously (code run with
`pyodide.runPythonAsync` in a browser with JavaScript Promise Integration) and otherwise raises, naming
`paste_async`. A Web Worker has no clipboard, nor does a page served over plain HTTP from another host.

## Formats of your own

`svg.clipboard.known` lists the formats, richest first; show it in a notebook for a table of what each
becomes and where `copy` writes it. Register another with `svg.registry.clipboard_format`, keyed by MIME
type: its names on each system, a writer taking a `Document` or a `str` (return None when it does not fit),
converters from the raw bytes, and a rank.

```python
import json

svg.registry.clipboard_format(
    "application/vnd.example.shapes+json",
    write=lambda source: json.dumps({"svg": source.to_string()}).encode() if isinstance(source, svg.Document) else None,
    converts={svg.Document: lambda data: svg.Document.from_string(json.loads(data)["svg"])},
    rank=95,
)
```

Names default to the MIME type on Windows (a registered clipboard format) and Linux; give `macos=` the
uniform type identifiers for macOS, and `platforms=` to limit where `copy` writes it (formats are read
wherever their names appear). `opt_in=True` makes `copy` write it only when named in `formats=`; a format
that shares system names with another should be opt-in, and on paste the shared name is listed under the
format that is not. Packages register formats through the `svgwriter.clipboard_format` entry-point
group, whose object is a `ClipboardFormat`.
