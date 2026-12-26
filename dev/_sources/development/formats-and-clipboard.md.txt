# Formats, detection and the clipboard

Files, uploads, drag and drop and the clipboard all move the same thing: bytes in some format. vecscript
handles them with one pipeline, so a format written once (built in or from a package) is opened, saved,
recognized, uploaded, copied and pasted the same way:

- **out:** a document → the format's `write` → bytes → a file, a download, or the clipboard's *slots* (the
  named places a clipboard keeps each version of one copy);
- **in:** bytes from a file, an upload or a slot → recognition picks the format → its `read` → a document or an
  image.

## One format, everywhere

A {class}`~vecscript.formats.Format` is the only place that knows a file format. Its class line declares what
the rest of vecscript needs to find it:

| Declared | Used by |
| --- | --- |
| `name=` | `doc.export("png")`, `vs.formats.get("png")`, `format=` arguments |
| `extensions=`, `read_extensions=` | `doc.save("a.png")`, `vs.Document.open("a.png")`, `vs.formats.writer(path)` |
| `mime=`, `mimes=` | `vs.formats.get(mime="image/png")`, the clipboard, uploads, the preview servers' `Content-Type` |
| `recognizes(data)`, `priority=` | `vs.formats.detect`: opening a file with no or the wrong extension, pasting a slot several formats share |
| `write`, `read` | every way out and every way in |

`mime` is the type the format is known by; `mimes` is every type it answers to, `mime` first, so an alias
(`image/x-icon` for ICO, `image/x-inkscape-svg` for SVG) finds it too.

```python
import vecscript as vs

png = vs.formats.get(mime="image/png")
print(png.name, png.mimes)
print(vs.formats.get(mime="image/x-icon").name)
```

## Recognition

`vs.formats.detect(data, *, name=None, mime=None)` answers which format some bytes are, weighing three clues
in order of trust:

1. **The content.** Every readable format is asked `recognizes(data)`, highest `priority` first, so a binary
   signature (PNG, PDF, ZIP) beats markup, and markup beats the loose heuristics of diagram languages.
2. **The MIME type**, when the bytes came with one (a clipboard slot, an upload, an HTTP response).
3. **The extension** of *name*, when the bytes came from a file.

The first clue that names a readable format decides, so when the content says nothing, the MIME type wins over
the extension. Plain text is never recognized from content, since any bytes could be text: it needs
`mime="text/plain"`, a `.txt` name or `format="text"`.

Content goes first because it is the hardest to get wrong: a file renamed from `.png` to `.jpg`, an upload
labelled `application/octet-stream`, or a `.json` that holds an Excalidraw scene rather than GeoJSON all still
open as what they are. `vs.Document.open` follows the extension when the content agrees or says nothing, and
warns when the content belongs to another format.

When no clue names a format, `detect` returns None and `vs.formats.identify`, the same choice for code that
expects an answer, raises {class}`~vecscript.errors.UnknownNameError` listing the formats `format=` accepts.

```python
doc = vs.Document(40, 20)
doc.rect(0, 0, 40, 20, fill="teal")
data = doc.export("png")
print(vs.formats.identify(data, name="photo.jpg", mime="image/jpeg").name)
print(vs.formats.identify(b"plain words", name="notes.md").name)
doc
```

The PNG bytes open as PNG whatever their name and label say; the words carry no signature, so the `.md`
extension decides. The same call serves `vs.Document.open`, `vs.Document.from_string`, pasting, files dropped
on a preview and files picked in a browser page.

## The clipboard is transport

A clipboard holds several versions of one copy, each in a slot whose name depends on the system: PNG is `PNG`
and `CF_DIBV5` on Windows, `public.png` on macOS and `image/png` on Linux and in the browser. The Format
already knows how to write and read the bytes; the clipboard only needs to know where they go.

So a format with a MIME type copies and pastes with no extra code, a package's format included: it travels in
the slot named by its MIME type. A {class}`~vecscript.tools.clipboard.ClipboardFormat` entry adds what a
system needs beyond that: the slot names per system, a `rank` and `platforms`, the systems `copy` writes it on
by default. The rank orders entries from the one that keeps the most (editable vectors) through pictures to
plain text, and pasting converts the highest-ranked version that can become what you ask for.

- **Copying** writes each chosen format and puts its bytes in its slots.
- **Pasting** reads the slots on offer, maps each to its format by MIME type, and reads the richest one. Some
  applications put their own data in the plain-text slot (Excalidraw and draw.io do); its bytes go through
  recognition, so plain text stays text and a copied diagram comes back as a drawing.

```python
vs.clipboard.copy(doc, formats=["image/png", "text/plain"])
clip = vs.clipboard.paste()
print(list(clip))
clip.to(vs.Image)
```

This block uses the system clipboard, so it replaces what you had copied. `text/plain` carries the drawing's
SVG markup, which a text editor shows and vecscript reads back. `paste()` returns a
{class}`~vecscript.tools.clipboard.Clip`: every format on offer, read only when asked, by `clip[mime]` for the
raw bytes or `clip.to(type)` for the richest version that converts.

### Three kinds of entries

| Kind | Example | The entry holds |
| --- | --- | --- |
| A format's own bytes | SVG, PNG, JPEG, TIFF, GIF, WebP, PDF, EMF | slot names only; the Format writes and reads |
| The same data in another envelope | Excalidraw's JSON around its scene<br>draw.io's URL-encoded model<br>Inkscape's SVG slot | `format=` (the Format's MIME type), `options=` for its writer, `wrap=` and `unwrap=` |
| Content with no file format | `text/html` (an `<img>` for mail)<br>`text/plain`<br>the Office drawing data | its own `write=` and `read=` |

The second kind keeps the conversion in one place: the clipboard version reuses the Format's writer and reader
and only changes the wrapping. [Formats of your own](../guides/extending/formats.md#the-clipboard) builds all
three on one example format.

## Where to look

| Task | Page |
| --- | --- |
| Write a format, recognize its files, put it on the clipboard | {doc}`../guides/extending/formats` |
| What each built-in format keeps | {doc}`../guides/export` |
| Copy and paste | {doc}`../guides/clipboard` |
| Every registry | {doc}`registries` |
