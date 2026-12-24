# Working with Inkscape files

Drawings saved by Inkscape open as ordinary documents and save back with everything Inkscape stores
alongside the SVG: layers, object names, editable stars and arcs, connectors, guides, path effects and
export settings. Layers, guides, connectors and names are general svgwriter features that every document
has ([Layers](documents.md#layers), [Guides](documents.md#guides), [Connectors](documents.md#connectors));
SVG files store them the way Inkscape does. The `inkscape:` and `sodipodi:` attributes keep their prefixes, declared once on the
root, so the file reads the same in Inkscape after svgwriter has edited it.

```python
import svgwriter as svg

INKSCAPE_FILE = """<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="100mm" viewBox="0 0 200 100"
     xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"
     xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd">
  <sodipodi:namedview inkscape:document-units="mm">
    <sodipodi:guide position="20,100" orientation="1,0" inkscape:label="margin"/>
  </sodipodi:namedview>
  <g inkscape:groupmode="layer" inkscape:label="Shapes">
    <path id="star" inkscape:label="Logo" sodipodi:type="star" sodipodi:sides="5" sodipodi:cx="150"
          sodipodi:cy="50" sodipodi:r1="20" sodipodi:r2="10" sodipodi:arg1="-1.5707963"
          sodipodi:arg2="-0.9424778" inkscape:flatsided="false" inkscape:rounded="0" fill="gold" stroke="darkorange" stroke-width="2"
          d="M150 30 L155.9 41.9 L169 43.8 L159.5 53.1 L161.8 66.2 L150 60 L138.2 66.2 L140.5 53.1 L131 43.8 L144.1 41.9 Z"/>
    <rect id="box" x="90" y="20" width="20" height="10" fill="teal"/>
  </g>
</svg>"""
with open("drawing.svg", "w", encoding="utf-8") as handle:
    handle.write(INKSCAPE_FILE)

doc = svg.Document.open("drawing.svg")
doc["Logo"].rotate(15)                 # found by its Inkscape label
print(list(doc.layers), doc.guides[0])
shapes = doc.layers["Shapes"]          # an svg.Layer: name, visible and locked
shapes.locked = True                   # sodipodi:insensitive, as Inkscape's lock
doc.save("drawing.svg")                # still an Inkscape drawing
doc
```

## Labels as names

Inkscape names objects with `inkscape:label` (the name in its Objects panel). `element.label` reads and
sets it, and `doc["name"]` looks for an id first and then for a label, so names chosen in Inkscape work
in code. A label shared by several elements raises `KeyError`; give those elements ids instead.

```python
import svgwriter as svg

doc = svg.Document(100, 100)
sun = doc.circle(50, 50, 20, fill="gold")
sun.label = "Sun"
print(doc["Sun"] is sun, "Sun" in doc)
doc
```

## Rotation centers

When an object's rotation center was moved in Inkscape (`inkscape:transform-center-x` and `-y`), it
becomes the element's {attr}`~svgwriter.model.elements.Transformable.anchor`, so `rotate`, `scale` and
animations turn around the same point. Writing an Inkscape document stores the anchor back for Inkscape.
Inkscape keeps the center as an offset from the middle of the bounding box, in user units with y pointing
up; svgwriter converts both ways.

```python
import svgwriter as svg

doc = svg.Document(200, 100)
with doc.layer("Parts"):
    doc.rect(60, 40, 80, 20, fill="#ccc")                # the arm before it turns, as a ghost
    arm = doc.rect(60, 40, 80, 20, fill="tomato", anchor=(60, 50))     # pivot on the left edge
print('inkscape:transform-center-x="-40"' in doc.to_string())   # True
arm.rotate(30)                                          # turns around the same point
doc
```

## Stars, polygons and arcs

Inkscape draws stars, polygons, ellipses and pie slices as paths with their parameters alongside
(`sodipodi:type="star"` or `"arc"`). These are svgwriter's own
[shapes that keep their parameters](../reference/paths.md#shapes-that-keep-their-parameters): opening a
file reads them as `svg.paths.Star` and `svg.paths.Arc`, the way layers open as `svg.Layer` and connectors as
`svg.Connector`, and the parameters are saved back so they stay editable with Inkscape's tools.

```python
import svgwriter as svg

doc = svg.Document.open("drawing.svg")
star = doc["Logo"]                      # a svg.paths.Star
star.tips = 6                          # redrawn, still an Inkscape star
doc.save("drawing.svg")
doc
```

A path that carries the parameters but was built some other way (`svg.Path(..., attributes={"sodipodi:type":
"star", ...})`, or parsed by another tool) becomes one with `svg.paths.parametric(path)`.

## Export hints

Export hints are what Inkscape alone remembers about exporting. An
{class}`~svgwriter.formats.inkscape.ExportHints` holds three: `dpi`, the bitmap resolution
(`inkscape:export-xdpi`); `filename`, where Inkscape last exported; and `units`, the unit its rulers show.
`export_hints(doc)` reads them and `set_export_hints(doc, hints)` stores them; they live in
`svgwriter.formats.inkscape`, with the other Inkscape-only settings. Raster exports
(`doc.save("a.png")`, JPEG, WebP, BMP) use the stored resolution when no `scale`, `dpi` or `pixels` is
given.

```python
import svgwriter as svg
from svgwriter.formats.inkscape import ExportHints, export_hints, set_export_hints

doc = svg.Document(100, 50)
doc.rect(5, 5, 90, 40, rx=6, fill="seagreen")
doc.text("200 x 100 px", font_size=10, text_anchor="middle", fill="white").align(doc)
set_export_hints(doc, ExportHints(dpi=192, units="mm"))
doc.save("preview.png")                  # 200 x 100 pixels
print(export_hints(doc))
doc
```

## Kept as they are

Path effects (`inkscape:path-effect`, `inkscape:original-d` and the `<inkscape:path-effect>` definitions),
`sodipodi:namedview` settings (`svgwriter.formats.inkscape.namedview(doc.root)` returns the element), metadata (`rdf:`, `cc:`, `dc:`) and attributes of any other namespace are
kept untouched, with the prefixes the file declared. svgwriter draws a path effect's result (`d`), which is
what Inkscape saved.

## svgwriter inside other apps

svgwriter also runs inside drawing applications, so code, themes and exporters are a menu item away. Each
app gets a thin adapter that speaks its extension protocol; the actions themselves live in
{mod}`svgwriter.tools.host`, the same for every app: load the drawing the app hands over, run code on it,
save it through svgwriter, apply a theme, and give the drawing back, with errors worded for the app's
error dialog ({class}`~svgwriter.errors.HostError`). Inkscape is the first app; others can follow with
an adapter of their own.

```python
from svgwriter.tools import host

doc = host.load(b'<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50"><rect id="box" width="40" height="20"/></svg>')
host.run_code('doc["box"].rotate(10)\ndoc.circle(70, 25, 10, fill="gold")', doc, host.selected(doc, ["box"]))
host.apply_theme(doc, "paper", role="accent", selection=host.selected(doc, ["box"]), color_scheme="dark")
host.save(doc, "from-host.png", options="dpi=192")
doc
```

`host.save` takes the exporter's options as the text an app's dialog holds (`"dpi=192, background=white"`,
read by `host.parse_options`), `host.write(doc)` gives the drawing back to the app as SVG bytes on standard
output, and `with host.reported_warnings():` collects warnings such as a missing font family and lists each
once at the end, for the app's message box. {doc}`../reference/host` documents each function.

### Apps that run svgwriter as a program

An app whose own Python cannot hold svgwriter (an editor, Krita, GIMP) runs the user's Python instead:
`python -m svgwriter run SCRIPT --json`, with the script as a file or on standard input (`-`). The
command runs the script, takes its `doc` (or `SCRIPT:NAME`, or the last picture it showed), and prints
one JSON object: on success `{"ok": true, "outputs": [...], "warnings": [...]}` with the SVG in
`outputs[0]["data"]`, otherwise `{"ok": false, "error": {"type", "message", "file", "line", "column",
"traceback"}}` with the line and column in the user's script, ready to mark in the editor. Add `-o
drawing.png` (or `-f png`) for another format, and `--watch` to get a new report each time the file is
saved. [The command line reference](../development/cli.md#run) lists every key and exit status.

```console
$ python -m svgwriter run card.py --json -f png
```

### Inkscape

The `plugins/inkscape` folder of the repository (also attached to each release as
`svgwriter-inkscape.zip`) adds four effects under **Extensions > svgwriter**:

- **Run svgwriter Code** runs Python on the open drawing: `doc` is the drawing as a `Document`, `svg` the
  module, `selection` the selected objects. Write ordinary svgwriter code, such as
  `doc["title"].animate.typewriter(duration=2)`, loops and functions; the result appears on the canvas, and
  Live preview shows it before you apply it. Errors appear with the failing line. The box runs Python with
  your permissions, so run only code you trust.
- **Save with svgwriter** saves the drawing to any format svgwriter writes: PDF, PNG, JPEG, WebP, GIF,
  TIFF, video, HTML, PowerPoint (with animations), Word, Excel, TikZ, EPS, DXF, HPGL, G-code, icons or
  Excalidraw.
- **Apply svgwriter Theme** styles objects that carry svgwriter roles with a built-in theme (its light or dark
  side, or following the viewer) or a `theme.toml`, and can give the selection a role first.
- **Insert svgwriter Icon** adds one of the built-in icons ({doc}`icons`) in a chosen size and color,
  centered on the selection or the page.

Animations added from the code box are stored as SMIL in the drawing: Inkscape shows the first frame,
keeps them when it saves, and the exporters play them (PowerPoint, GIF, HTML, APNG). Text is measured with
svgwriter's font fallback, so generic families (`sans-serif`, `serif`, `monospace`) resolve to fonts
installed on Windows, macOS or Linux, and a missing family falls back with a warning rather than an error.

To install, copy the folder's `.inx` and `.py` files into a folder inside Inkscape's user extensions
folder (shown under **Edit > Preferences > System**) and restart Inkscape. The extensions need a Python
with svgwriter: either set Inkscape's `python-interpreter` preference to one, or set the
`SVGWRITER_PYTHON` environment variable so only the svgwriter extensions use it
(`host.interpreter()` prints the Python svgwriter runs in). The folder's `README.md` has the details for
each system.
