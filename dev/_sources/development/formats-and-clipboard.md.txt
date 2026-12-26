# Formats, detection and the clipboard

Files, uploads, drag and drop and the clipboard all move the same thing: bytes in some format. vecscript
handles them with one pipeline, so a format written once (built in or from a package) is opened, saved,
recognized, uploaded, copied and pasted the same way.

## One format, everywhere

A {class}`~vecscript.formats.Format` is the only place that knows a file format. Its class line declares what
the rest of vecscript needs to find it:

| Declared | Used by |
| --- | --- |
| `name=` | `doc.export("png")`, `vs.formats.get("png")`, `format=` arguments |
| `extensions=`, `read_extensions=` | `doc.save("a.png")`, `vs.Document.open("a.png")`, `vs.formats.writer(path)` |
| `mime=`, `mimes=` | `vs.formats.get(mime="image/png")`, the clipboard, uploads, the preview servers' `Content-Type` |
| `recognizes(data)` | `vs.formats.detect`, opening a file with no or the wrong extension, pasting shared slots |
| `write`, `read` | every way out and every way in |

`mime` is the type the format is known by; `mimes` lists aliases (`image/x-icon` for ICO,
`image/x-inkscape-svg` for SVG), found the same way.

```python
import vecscript as vs

png = vs.formats.get(mime="image/png")
print(png.name, png.mimes)  # png ('image/png', 'image/apng')
print(vs.formats.get(mime="image/x-icon").name)  # ico
```

## Recognition

`vs.formats.detect(data, *, name=None, mime=None)` answers which format some bytes are, weighing three clues
in order of trust, or returns None; `vs.formats.identify` makes the same choice and raises instead:

1. **The content.** Every readable format is asked `recognizes(data)`, highest `priority` first, so a binary
   signature (PNG, PDF, ZIP) beats markup, and markup beats the loose heuristics of diagram languages.
2. **The MIME type**, when the bytes came with one (a clipboard slot, an upload, an HTTP response).
3. **The extension** of *name*, when the bytes came from a file.

Content wins because it is the hardest to get wrong: a file renamed from `.png` to `.jpg`, an upload labelled
`application/octet-stream`, or a `.json` that holds an Excalidraw scene rather than GeoJSON all still open as
what they are. `vs.Document.open` follows the extension when the content agrees or says nothing, and warns
when the content belongs to another format.

```python
doc = vs.Document(40, 20)
doc.rect(0, 0, 40, 20, fill="teal")
data = doc.export("png")
print(vs.formats.identify(data, name="photo.jpg", mime="image/jpeg").name)  # png
print(vs.formats.identify(b"plain words", name="notes.md").name)  # markdown
doc
```

The same call serves `vs.Document.open`, `vs.Document.from_string`, pasting, files dropped on a preview
and files picked in a browser page.

## The clipboard is transport

A clipboard holds several representations of one copy, each in a *slot* whose name depends on the system:
PNG is `PNG` and `CF_DIBV5` on Windows, `public.png` on macOS and `image/png` on Linux and in the browser. A
{class}`~vecscript.tools.clipboard.ClipboardFormat` entry records only that transport: the MIME type, the slot
names per system, a `rank` (richest first) and `platforms`, the systems `copy` writes it on by default.

Copying runs each entry's writer and puts the bytes in its slots. Pasting goes the other way: slot, then MIME
type, then the Format (or the entry's own reader), then `read`. A slot several entries share, like the
plain-text slot Excalidraw and draw.io data travel in, is listed under the highest-ranked entry, and its
bytes are recognized as above, so plain text stays text and a copied diagram comes back as a drawing.

```python
vs.clipboard.copy(doc, formats=["image/png", "text/plain"])
clip = vs.clipboard.paste()
print(list(clip))  # ['image/png', 'text/plain']
clip.to(vs.Image)
```

A format with a MIME type travels under that type even with no entry, so a package's format copies and
pastes on its own; an entry adds what the system needs beyond it.

### Three kinds of entries

| Kind | Example | The entry holds |
| --- | --- | --- |
| A format's own bytes | SVG, PNG, JPEG, TIFF, GIF, WebP, PDF, EMF | slot names only; the Format writes and reads |
| The same data in another envelope | Excalidraw's `{"type": "excalidraw/clipboard", ...}` around its scene; draw.io's URL-encoded model; Inkscape's SVG slot | `format=` (the Format's MIME type), `options=` for its writer, `wrap=` and `unwrap=` |
| Content with no file format | `text/html` (an `<img>` for mail), `text/plain`, the Office drawing data | its own `write=` and `read=` |

The second kind keeps the conversion in one place: the clipboard variant reuses the Format's writer and reader
and only changes the wrapping. [Formats of your own](../guides/extending/formats.md#the-clipboard) builds all
three on one example format.

## Where to look

| Task | Page |
| --- | --- |
| Write a format, recognize its files, put it on the clipboard | {doc}`../guides/extending/formats` |
| What each built-in format keeps | {doc}`../guides/export` |
| Copy and paste | {doc}`../guides/clipboard` |
| Every registry | {doc}`registries` |
