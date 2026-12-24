# Export and import

Save a drawing in another format by giving the file name: the extension picks the format, and keywords
after it are that format's options. `Document.open` reads a file back the same way:

```python
import svgwriter as svg

doc = svg.Document(120, 80)
box = doc.rect(10, 10, 100, 60, rx=8, fill="gold", stroke="black")
doc.text("svgwriter", font_size=16, text_anchor="middle").place(box.bbox.center)

doc.save("figure.svg")
doc.save("figure.png", scale=2)               # options of the format: twice the pixels
doc.save("figure.pdf")
doc.save("figure.tex", standalone=True)
data = doc.export("eps")                      # the file's bytes or text, without writing a file
again = svg.Document.open("figure.svg")
print(svg.formats.writers(), svg.formats.readers())
again
```

`save(path, format="pdf")` names the format when the extension does not, and `doc.export(name)` returns
what `save` would write. `svg.formats.writers()` and `svg.formats.readers()` list the format names, and
`svg.formats.get("png").option_names()` the options of one ({doc}`../reference/formats`). Every format
also takes `seconds=`, which exports an animated drawing as it looks at that time, and in a browser page
`await doc.save_async(path)` saves with the same formats and options without blocking the page. The table says
what each format is for and which options it takes; the sections after it go through the options that
need more than a line.

| Format | Extension(s) | Export | Import | Notes |
|---|---|:---:|:---:|---|
| SVG | `.svg` | ✓ | ✓ | the native format; ids, links, `<style>`, animation and [Inkscape data](inkscape.md) kept; `pretty`, `precision`, `plain` and the other [SVG options](#svg-files); import takes `strictness`, `plain`, `theme`; `cutter=` writes a file for cutting machines ([Cutting machines](#cutting-machines)) |
| SVGZ | `.svgz` | ✓ | ✓ | gzip-compressed SVG |
| Sprite | `.sprite.svg` | ✓ | ✓ | a list of documents as `<symbol>` elements of one SVG, each named by its root `id` or `names=`, for `<use href="icons.sprite.svg#home"/>`; an id inside a symbol that another symbol already uses is renamed, its references with it; opening one gives its first icon, `open_all` every icon (`page=` picks one), each with its `id`; an SVG whose root holds only named symbols is recognized as a sprite, and a sprite saved as plain `.svg` opens as the SVG sheet |
| PNG | `.png` `.apng` | ✓ | ✓ | `scale`, `dpi`, `pixels`, `padding`, `background`, `icc`; text becomes pixels; the resolution, title and description are written in; import is an `<image>` at the stated physical size, with the title and description |
| JPEG | `.jpg` `.jpeg` | ✓ | ✓ | `quality`, `icc`, `dpi` (written in); import is an `<image>` at the stated physical size, embedded as the file's own bytes until edited |
| WebP | `.webp` | ✓ | ✓ | `quality`; import is an `<image>` |
| BMP | `.bmp` | ✓ | ✓ | the resolution is written in; import is an `<image>` at the stated physical size |
| GIF (incl. animated) | `.gif` | ✓ | ✓ | animated automatically when the drawing has SMIL animation (`fps`, `duration`, `loop`: how many times it plays, 0 forever; `processes` draws frames in parallel, `None` on every CPU; no ffmpeg); import is one `<image>` per frame shown in turn (`frame=` reads one) |
| APNG | `.png` `.apng` | ✓ | ✓ | `animate=True` (implied by `.apng`) plays the SMIL animation; import is one `<image>` per frame shown in turn (`frame=` reads one) |
| Animated WebP | `.webp` | ✓ | ✓ | `animate=True`; import is one `<image>` per frame shown in turn (`frame=` reads one) |
| PNM (PPM / PGM) | `.ppm` `.pgm` `.pnm` | ✓ | ✓ | the `pnm` format; PGM when the drawing is gray; import also reads `.pbm` |
| TIFF | `.tif` `.tiff` | ✓ | ✓ | lossless RGBA with the `dpi`, title and description written in; a list of documents gives one page each; `icc=` with a CMYK profile writes CMYK, with `intent=`; import reads 8-bit gray, RGB, RGBA and CMYK (uncompressed, PackBits or deflate) as an `<image>` in sRGB through its embedded profile (CMYK kept as ink), `page=` (`page=None` reads every page) |
| ICO | `.ico` | ✓ | ✓ | PNG entries at `sizes=`, `padding=`; import takes the largest image |
| ICNS | `.icns` | ✓ | ✓ | standard and Retina sizes; import takes the largest image |
| PDF | `.pdf` | ✓ | ✓ | vector (skia); text kept as text, in an embedded font subset; `title`, `author` set the file's metadata; import reads paths, images, clips, text and shadings, `page=`; the document's `<title>` and `<desc>` become the PDF title and subject, both ways; links stay clickable; a list of documents gives one page each (`page=None` reads all); `icc=` with a CMYK profile writes a CMYK print file, `intent=` chooses the rendering intent and `standard="pdf/x-4"` makes a PDF/X-4 file ([Printing](print-and-color.md#printing)); `units_per_inch` |
| EMF | `.emf` | ✓ | — | Windows enhanced metafile for Office, LibreOffice and other Windows programs: GDI outlines with solid fills, lines, caps, joins and dashes, text as text, pictures alpha-blended at their opacity (turned or clipped ones drawn upright); no transparency (translucent shapes written opaque, reported) and gradients as their average color and text outlines dropped (both reported); `fallback=`, `dpi=` |
| EPS / PostScript | `.eps` `.ps` | ✓ | ✓ | text kept as text (ASCII in standard fonts); clips kept as PostScript clips; the `<title>` as `%%Title`; no transparency; import is a small PostScript interpreter |
| TikZ | `.tikz` `.tex` | ✓ | ✓ | `.tikz` is a `tikzpicture` to `\input`; `.tex` (or `standalone=True`) a compilable document; text kept as `\node`; clips kept as `\clip` scopes; import reads `\draw`, `\fill`, `\clip`, nodes, grids, shadings, `\foreach` |
| DXF | `.dxf` | ✓ | ✓ | CAD drawing in mm: circles, polylines, dashes as line types, `text=True` for editable text; one DXF layer per `svg.Layer` (else per color); import reads lines, polylines, arcs, circles, ellipses, splines, fills, text, blocks, colors, line types and layers |
| HPGL | `.hpgl` `.plt` | ✓ | ✓ | pen plotters and cutters, one pen per layer (else per color), `pens` |
| G-code | `.gcode` `.nc` `.ngc` | ✓ | ✓ | `mode="mill"` or `"laser"`, `feed`, `cut_z` and `travel_z` (mill depths), `power` (laser), `tolerance`; one pass per layer, `feeds`, `powers` |
| FCM | `.fcm` | ✓ | ✓ | Brother ScanNCut cut files: the lines of cut and draw layers (every outline without a cut layer), each element a piece, curves kept; `mat="12x12"` or `"12x24"`; import puts the pieces on `Cut` and `Draw` layers (`unit_mm=1` for millimeters) ([Cutting machines](#cutting-machines)) |
| Excalidraw | `.excalidraw` | ✓ | ✓ | native rectangles, ellipses and diamonds, connectors as arrows bound to their shapes with arrowheads and labels, text, images, groups and links; import reads them back, bound arrows as connectors, frames as clipped groups (also `.json`); `seed` fixes the random seeds Excalidraw stores ([Excalidraw](diagrams.md#excalidraw)) |
| draw.io | `.drawio` `.drawio.svg` `.drawio.png` | ✓ | ✓ | editable cells: rectangles, ellipses and diamonds stay native, other outlines become stencils that keep their curves, connectors become edges glued to their shapes with their labels, element ids the cell ids, centered text becomes the shape's label; groups, layers, links, one page per document (`page=None` reads all); `.drawio.svg` and `.drawio.png` are pictures that carry the diagram; `compressed=True`, `container=` (`"xml"`, `"svg"`, `"png"` or `"clipboard"`) when the extension does not say; import reads draw.io's shapes, stencils, edges with waypoints, labels, groups and compressed pages (also `.dio`) ([draw.io](diagrams.md#drawio)) |
| GeoJSON | `.geojson` | ✓ | ✓ | each top-level element a Feature with its id and `data-*` properties (`flip`, `scale`, `tolerance`, `indent`); import draws geometries, Features and FeatureCollections (`flip`, `scale`, `radius`); no shapely needed |
| WKT | `.wkt` | ✓ | ✓ | well-known text of every shape as one geometry (`flip`, `scale`, `tolerance`); import reads WKT and EWKT, dropping Z and M |
| HTML | `.html` `.htm` | ✓ | ✓ | standalone page with the SVG inline (text kept as text), `css=`, `handlers=`; an `svg.Model3D` turns with the mouse (`view3d="model"` makes every `View3D` one); import reads the first inline `<svg>` (nested ones included), with the SVG reader's options |
| PowerPoint | `.pptx` | ✓ | ✓ | needs `pysvgwriter[office]`; editable shapes and text boxes both ways, `slide=` on import; text kept as text; a list of documents gives one slide each (`slide=None` reads all); `svg.latex` formulas become editable equations; an `svg.Model3D` is a 3D model, both ways (`view3d="model"` makes every `View3D` one) |
| Word | `.docx` | ✓ | ✓ | needs `pysvgwriter[office]`; editable shapes, pictures and text boxes out; import lays out paragraphs, headings, lists and styled runs as `<text>` with pictures in flow; `svg.latex` formulas become editable equations; an `svg.Model3D` is a 3D model, both ways |
| Excel | `.xlsx` | ✓ | ✓ | needs `pysvgwriter[office]`; editable shapes, text boxes and pictures on the first sheet, anchored at A1; import reads a sheet's shapes by their cell anchors, `sheet=` |
| Markdown | `.md` `.markdown` | — | ✓ | headings, lists, code and bold become `<text>` |
| Plain text | `.txt` `.text` | — | ✓ | one `<text>` per line |
| Graphviz DOT | `.dot` `.gv` | ✓ | ✓ | import laid out by Graphviz (`dot`, or `SVGWRITER_DOT`; `engine="neato"` and the other layout programs, `timeout`); export writes the shapes joined by connectors as a digraph: nodes with their labels, outlines, colors and places (`pos`, for `neato -n`), edges with labels, arrowheads and dashes, groups as clusters ([diagram languages](diagrams.md#diagrams)) |
| Mermaid | `.mmd` `.mermaid` | ✓ | ✓ | flowcharts need no tool (built-in parser and layout); other diagrams use `mmdc` (`SVGWRITER_MMDC`; `theme`, `timeout`); export writes a flowchart of the shapes joined by connectors, with node shapes, colors (`style`), edge labels, arrowheads and dashes, groups as subgraphs |
| PlantUML | `.puml` `.plantuml` | — | ✓ | drawn by `plantuml` |
| D2 | `.d2` | ✓ | ✓ | import drawn by `d2`; export writes the shapes joined by connectors: shapes, colors, edge labels, arrowheads and dashes, groups as containers |
| LaTeX math | `svg.latex(...)` | — | ✓ | formulas as glyph outlines: TeX (`latex` + `dvisvgm`), else Ziamath (`pysvgwriter[math]`), else matplotlib mathtext |
| Video | `.mp4` `.webm` `.mov` `.m4v` | ✓ | ✓ | needs a video backend (ffmpeg, PyAV, or WebCodecs in the browser; [Choosing a video backend](scenes-and-video.md#choosing-a-video-backend)): `doc.save("x.mp4")` and `to_video()` render the animation (`encoder=` picks the backend), `svg.Document.open` reads a video as a drawing holding it as an `svg.Video` (`start`, `autoplay`, `loop`, `muted`), `svg.video.Footage` reads frames back; an `svg.Video` in a drawing plays in SVG, HTML and PowerPoint and shows its poster in stills ([Video in a drawing](scenes-and-video.md#video-in-a-drawing)) |

Filters and masks have no shape in TikZ, EPS, PowerPoint, Word, Excalidraw, draw.io and the polyline formats, which
work from a flattened copy of the drawing; [Pictures where an effect has no shape](#pictures-where-an-effect-has-no-shape)
says what each does with them (`fallback=`, `dpi=`). Word, PowerPoint and Excel need the `office` extra, and a
format whose extra is missing raises an `ImportError` naming the `pip install` command.

## What an export reports

Whatever a format cannot keep is reported once per export, as one `svg.errors.ExportLossWarning` that
groups and counts it. Here a PNG drops a hover state and a link:

```python
import warnings

card = svg.Document(120, 60)
tile = card.rect(10, 10, 50, 40, fill="teal")
tile.interact.hover(fill="gold")
card.link(svg.Text("Docs", font_size=14), href="https://example.com").right_of(tile, gap=10)
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    card.save("card.png")
print(caught[0].message)       # png: 1 hover interaction dropped (resting state); 1 link dropped
card
```

Hover interactions survive only in SVG and HTML; every other format shows the resting state and says so.
SMIL animation survives in SVG, HTML, PowerPoint (as slide effects) and animated GIF, APNG and WebP;
links survive in SVG, HTML, PDF, PowerPoint, Excalidraw and draw.io. Other formats draw the document as written
(`seconds=` picks a frame instead) and report the animations and links they dropped; the
[table below](#what-each-format-keeps) goes feature by feature.
A loss that is there by design can be named instead, so the warning keeps reporting anything else:

```python
with svg.formats.expect_losses("hover", "links"):
    card.save("card.png")          # no warning: both losses were expected
card
```

A name matches the start of a loss's description by whole words, ignoring case (`"animations"` covers
"animations dropped" and "animations started by an event ..."). A [project](projects.md#expected-losses)
names the same per format with `expected_losses`, and
`warnings.filterwarnings("ignore", category=svg.errors.ExportLossWarning)` silences every report.

The other mistakes stop before anything is written or read:

| Mistake | Error |
| --- | --- |
| a misspelled option | `TypeError: png has no write option 'dpii'; did you mean 'dpi'? (png write options: scale, pixels, ...)` |
| a value out of range | `ValueError: png: dpi must be at least 1, not -1` |
| an extension no format writes | `svg.errors.UnknownNameError: no format can write 'x.abc' (svg.formats.writers() lists them)`; pass `format=` |
| writing a read-only format | `UnknownNameError: the markdown format is read-only: no format can write 'x.md' ...` |
| a list of documents to a one-page format | `ValueError: the png format holds one document; ... multi-page format: drawio, pdf, pptx, sprite, tiff` |
| a format whose extra is missing | `ImportError` naming the install command, such as `pip install "pysvgwriter[office]"` |

## SVG files

`save("figure.svg")`, `doc.to_string()` and `export("svg")` take the same options, which
{class}`~svgwriter.formats.io.SerializeOptions` collects (pass one as `options=` to reuse it):

| Option | Default | Does |
| --- | --- | --- |
| `pretty` | `True` | indent and break lines; `False` writes one line |
| `indent` | two spaces | one level of indentation |
| `precision` | `4` | most decimals written for a number |
| `compact_paths` | `False` | path data in its shortest form |
| `xml_declaration` | `True` | the `<?xml ...?>` line |
| `doctype` | `False` | the SVG 1.1 `<!DOCTYPE>` |
| `encoding` | `"utf-8"` | the encoding declared and written |
| `namespaces` | SVG and XLink | namespace declarations on the root; other prefixes in use are added |
| `plain` | `False` | standard SVG only (below) |
| `reopen` | `True` | the `svgwriter:` data that reopens [components](components.md) as objects |
| `cutter` | `None` | a file for a cutting machine's app ([Cutting machines](#cutting-machines)) |

```python no-picture
small = doc.to_string(pretty=False, precision=2, xml_declaration=False)
print(len(doc.to_string()), "->", len(small), "characters")
print(small[:90])
```

An SVG written by svgwriter keeps `inkscape:` and `sodipodi:` data (layers, labels, guides) so Inkscape
reads it back as it was. For a file that goes to a browser, a CMS or a tool that rejects foreign markup,
pass `plain=True`:

```python
doc = svg.Document(100, 50)
with doc.layer("Shapes"):
    doc.rect(10, 10, 30, 20)
doc.save("figure.svg")                  # <g inkscape:groupmode="layer" inkscape:label="Shapes">
doc.save("figure-plain.svg", plain=True)  # <g>, with no inkscape or sodipodi namespace
doc
```

Plain output leaves out every element and attribute outside the standard SVG, XLink and XML namespaces,
together with their `xmlns:` declarations: Inkscape and Sodipodi data, and any other namespace a parsed file
or a later svgwriter version adds. `id`, `class`, `data-*`, `xlink:href` and `xml:space` stay. Layers
remain ordinary groups, so the drawing looks the same; components are written as the shapes they draw.

Reading SVG takes three options. `strictness=` says what to do with elements and attributes svgwriter does
not know: `svg.types.Strictness.LENIENT` (the default) keeps them quietly as generic elements, `WARN` keeps
them with a warning each, and `STRICT` raises `svg.errors.SvgParseError` at the first one. `plain=True` opens
components as the plain elements they draw, and `theme=` restyles the drawing with another theme:

```python
markup = '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20"><blink/><rect width="20" height="20"/></svg>'
try:
    svg.Document.from_string(markup, strictness=svg.types.Strictness.STRICT)
except svg.errors.SvgParseError as error:
    print(error)                                   # unknown SVG element <blink>
svg.Document.from_string(markup)                   # lenient: <blink> kept, the square drawn
```

## Page sizes

`size=` names a canvas instead of a width and height. Paper and card sizes keep their real units, so the
`viewBox` counts in millimeters or inches and plain numbers inside are millimeters or inches; screen sizes
are pixels. `dpi=` on raster exports then gives the real size in pixels:

```python
poster = svg.Document(size="a4")                     # 210 x 297 mm; coordinates are millimeters
poster.rect(10, 10, 190, 277, fill="none", stroke="black", stroke_width=0.5)
band = poster.rect(20, 20, 170, 40, fill="steelblue")
poster.text("Poster", font_size=20, text_anchor="middle", fill="white").place(band.bbox.center)
poster.save("poster.png", dpi=150)                   # 1241 x 1755 pixels
wide = svg.Document(size="a4-landscape")             # any name turns with -landscape or -portrait
wide.rect(20, 20, 257, 40, fill="tomato")
slide = svg.Document(size="slide-16:9")              # 1280 x 720, PowerPoint's default slide size
slide.rect(80, 80, 1120, 160, fill="teal")
typed = svg.Document(size=svg.sizes.letter.landscape)  # svg.sizes.<name> is a PageSize (width, height, units)
typed.rect(0.5, 0.5, 10, 1.5, fill="gold")
svg.registry.size("poster-50x70", "50cm", "70cm")         # your own, also svg.sizes.poster_50x70
print(svg.registry.size.list()[:6], svg.sizes.poster_50x70.landscape)
svg.registry.size.unregister("poster-50x70")
svg.show(poster, wide, slide, typed)
```

`svg.sizes.<name>` gives a `PageSize` for every registered size with the name turned into an identifier
(`svg.sizes.slide_16_9`, `svg.sizes.instagram_story`), so an editor completes it; `.landscape` and `.portrait`
turn it. `Document(size=...)`, `Scene.size` and a project's `size` take a name or a `PageSize`.
`svg.sizes.list()` lists them, as above; `svg.registry.size.unregister(name)` removes yours, and packages ship sizes
through the `svgwriter.size` entry-point group (see [Write an extension](extending/packages.md)).

| Kind | Names |
|---|---|
| Paper (mm) | `a0` to `a7`, `b4`, `b5`, `business-card-eu`, `envelope-dl`, `envelope-c5` |
| Paper (in) | `letter`, `legal`, `tabloid`, `executive`, `half-letter`, `business-card`, `postcard`, `envelope-10` |
| Photos and posters (in) | `photo-4x6`, `photo-5x7`, `photo-8x10`, `poster-18x24`, `poster-24x36` |
| Slides and video (px) | `slide-16:9`, `slide-4:3`, `video-480p`, `video-720p`, `video-1080p`, `video-1440p`, `video-4k`, `youtube-thumbnail` |
| Social images (px) | `instagram-post`, `instagram-portrait`, `instagram-story`, `og-image`, `youtube-banner`, `facebook-cover`, `x-post`, `x-header`, `linkedin-post`, `linkedin-banner`, `pinterest-pin` |
| Web ads (px) | `ad-leaderboard` (728 x 90), `ad-rectangle` (300 x 250), `ad-skyscraper` (160 x 600), `ad-mobile-banner` (320 x 50) |
| Devices (px) | `phone` (360 x 760), `tablet` (820 x 1180), `laptop` (1440 x 900), `desktop` (1280 x 800), the default screens of `svg.mockups.Phone`, `Tablet`, `Laptop` and `Browser` |
| Icons (px) | `favicon` (32), `apple-touch-icon` (180), `android-icon` (192), `icon` (512), `app-store-icon` (1024) |

`svgwriter sizes` lists them with their dimensions, `Scene` subclasses take the same names
(`size = "instagram-story"`), and [project files](projects.md) use them for `size`.

## Pages and slides

PDF, PowerPoint, TIFF, draw.io and icon sprites hold several drawings. `svg.Document.save_all(documents,
path)` writes one page, slide or icon per document (`svg.Document.export_all(documents, "pdf")` returns the
bytes instead), and `Document.open_all` reads them all back as a list:

```python
cover = svg.Document(160, 90)
cover.rect(0, 0, 160, 90, fill="navy")
cover.text("Results", font_size=20, text_anchor="middle", fill="white").align(cover)
body = svg.Document(120, 80)
body.rect(10, 10, 100, 60, rx=8, fill="seagreen")
svg.Document.save_all([cover, body], "report.pdf")            # two pages, each its own size
svg.Document.save_all([cover, body], "deck.pptx")             # two slides
pages = svg.Document.open_all("report.pdf")                   # [Document, Document]
second = svg.Document.open("deck.pptx", slide=1)              # one slide, counted from 0
svg.show(cover, body, second)
```

A PDF page takes the size of its document. A PowerPoint deck has one slide size, so it fits the
widest and the tallest drawing, and smaller drawings are centered on their slides. An icon sprite
(`svg.Document.save_all(icons, "icons.sprite.svg")`) holds one `<symbol>` per drawing, named by its root `id`
or by `names=["home", ...]`. Every id in it is unique: an id inside one icon that a symbol's name or another
icon uses becomes `<id>-2`, and the `url(#...)`, `href`, timing and `aria-*` references inside that icon follow.
Saving one document to a multi-page format writes a single page; the other formats hold one drawing and
raise `ValueError` for a list, naming the formats that take several. `Document.open` reads one page (`page=`,
`slide=` for PowerPoint, `sheet=` for Excel) and `Document.open_all` reads every page, or wraps a
single-page file in a list of one.

Physical sizes, `dpi=` and `units_per_inch=` are in [Print and color](print-and-color.md);
diagram files (Graphviz, Mermaid, PlantUML, D2, LaTeX math) are in [Diagrams and graphs](diagrams.md), and
PowerPoint, Word and Excel files in [PowerPoint, Word and Excel](office.md).

## HTML pages

`doc.save("page.html")` writes a standalone page with the drawing inline, its text kept as text. The SVG
stays static: `css=` adds a stylesheet to the page and `handlers=` attaches JavaScript to elements by id,
`title=` names the page and `background=` colors it (white by default):

```python
badge = svg.Document(120, 60)
badge.circle(60, 30, 20, fill="teal", id="logo")
badge.save("page.html", title="Demo", background="#f8fafc", css="#logo:hover { opacity: 0.7 }",
           handlers={"logo": {"click": "this.style.fill = 'tomato'"}})
svg.Document.open("page.html")       # the first inline <svg> of the page
```

Each [`svg.Model3D`](3d.md#models-on-the-page) on the page turns when the reader drags it and zooms with
the wheel, drawn with WebGL by a script in the page (no download); the drawing shows where WebGL is missing.
`view3d="model"` does the same for every `scene3d.View3D`.

Opening an HTML file reads its first inline `<svg>`, nested ones included, with the SVG reader's options.
Hover states and SMIL animation of the drawing itself play in the page as they do in the SVG; for
interactive pages with controls, see {doc}`widgets`.

## Opening files: how the format is chosen

Every readable format recognizes its own data from the first bytes: magic numbers for binary files (PNG,
JPEG, GIF, WebP, BMP, TIFF, PNM, ICO, ICNS, PDF, PostScript, the ZIP parts of PowerPoint and Word) and
the header for text (an `<svg>` root, gzipped too; an HTML page; Excalidraw JSON; a draw.io `<mxfile>` or its clipboard text; DXF sections; HPGL and
G-code commands; TikZ; the first keyword of Mermaid, DOT and PlantUML). So the extension is a hint, not a
requirement:

```python
data = doc.export("pdf")
svg.formats.detect(data).name                         # 'pdf'; None when nothing recognizes the data
again = svg.Document.from_string(data)                # no format needed for bytes or text
chart = svg.Document.from_string("flowchart LR\n  A --> B")   # Mermaid, from its first keyword
svg.show(again, chart)
```

`Document.open(path)` and `Document.open_all` choose like this:

1. `format=` given: that format, no questions asked.
2. No extension, or one no format reads: the format the content shows; when none recognizes it, a
   `ValueError` (`svg.errors.UnknownNameError`) quotes the first bytes and lists the readers.
3. A known extension whose format recognizes the content, or content no format recognizes: the
   extension's format.
4. A known extension but content of another format (a PNG saved as `figure.svg`): the content wins, with
   a `UserWarning` naming both, since a renamed file is more likely than content that lies.

`Document.from_string(data)` without a format detects the same way and reads unrecognized markup as SVG,
so SVG parse errors stay as they were; other unrecognized text raises. `svg.formats.detect(data)` returns the
format, or `None` when nothing recognizes the content.

Formats are asked by `priority`, highest first: binary signatures (100); markup and structured text
(SVG, HTML, Excalidraw, draw.io, DXF: 80); TikZ (60); Mermaid, DOT, PlantUML, HPGL and G-code (40); D2 (-10, a weak
heuristic: only shape and `->` connection lines); Markdown (-100, a `#` heading first, the fallback when
nothing else matches). Plain text is never detected; read it with `format="text"`. One overlap is by
design: a D2 file that opens with a `#` comment also looks like Markdown, and D2 wins.

## What each format keeps

Checked by exporting a small drawing for each feature to every format that also reads, reading it back
and comparing (`tests/formats/test_kept_features.py`). "shapes" means the effect is drawn into plain
outlines, which look the same but are no longer the effect itself; "reported" means the export says so
in its `ExportLossWarning`.

| feature | SVG, HTML | PNG and other rasters | PDF | EPS | TikZ | PowerPoint | Word | Excel | Excalidraw | draw.io | DXF, HPGL, G-code |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| solid fill | yes | yes | yes | yes | yes | yes | yes | picture | yes | yes | outline only |
| linear, radial gradient | yes | yes | yes | yes (`shfill`) | yes (shading) | yes (radial approximate) | yes (radial approximate) | picture | average color (reported) | two colors along a side, or radial (more stops and slanted ones reported) | no |
| pattern | yes | yes | yes | shapes | shapes | shapes | shapes | picture | shapes | shapes | outlines |
| stroke width | yes | yes | yes | yes | yes | yes | yes | picture | yes | yes | no |
| dashes | yes | yes | shapes | yes | yes | yes | yes | picture | dashed or dotted style (other patterns reported) | yes | DXF line types |
| caps, joins | yes | yes | yes | yes | yes | yes | yes | picture | round | draw.io's own | no |
| fill, stroke opacity | yes | yes | yes | opaque (reported) | yes | yes | yes | picture | one per element | yes | no |
| group opacity | yes | yes | yes | opaque (reported) | per shape | per shape | per shape | picture | per element | per shape | no |
| clipping | yes | yes | yes | yes (`clip`), both ways | yes (`\clip`), both ways | shapes | shapes | picture | shapes | shapes | shapes |
| masks | yes | yes | yes (pixels), read back as masks | picture (one-bit mask, edges blended onto white) | skipped (reported) | picture | picture | picture | picture | picture | skipped (reported) |
| filters | yes | yes | yes (pixels) | picture (one-bit mask, edges blended onto white) | skipped (reported) | picture | picture | picture | picture | picture | skipped (reported) |
| text | text | pixels | text or outlines | text or outlines | text | text boxes | text boxes | picture | text, regular face (bold and italic reported) | text and shape labels | outlines; DXF text with `text=True` |
| images | yes | yes | yes | yes | skipped | pictures | pictures | picture | yes | yes | skipped (reported) |
| transforms | yes | yes | yes | applied | applied | applied | applied | picture | applied | applied | applied |
| markers | yes | shapes | shapes | shapes | shapes | shapes | shapes | picture | arrowheads on connectors and arrows, shapes elsewhere | arrowheads on connectors, shapes elsewhere | outlines |
| LaTeX formulas | outlines | pixels | outlines | outlines | outlines | equations | equations | picture | outlines | outlines | outlines |
| 3D models (`svg.Model3D`) | faces; HTML turns it (WebGL) | pixels | faces | faces | faces | 3D model, both ways | 3D model, both ways | picture | faces | faces | outlines |
| SMIL animation | yes | as written (reported); animated GIF, APNG, WebP play it | as written (reported) | as written (reported) | as written (reported) | slide effects, both ways | as written (reported) | as written (reported) | as written (reported) | as written (reported) | as written (reported) |
| layers (`svg.Layer`) | yes | drawn (hidden ones hidden) | optional content groups, both ways | drawn flat | drawn flat | drawn flat | drawn flat | picture | kept in each element's `customData`, locked ones locked, both ways | draw.io layers, both ways | DXF, HPGL and G-code layers, both ways |
| links | yes | no (reported) | yes, both ways | no (reported) | no (reported) | on shapes, both ways | no (reported) | no (reported) | yes, both ways | yes, both ways | no (reported) |
| page size | yes | in pixels | yes | yes | yes | slide size | height (width ends at the drawing) | picture | yes | yes | yes |

"as written" is the drawing without its animation, as `rasterize` draws it; `seconds=` exports the frame at
that time instead, and `.mp4`, `.webm` and `.mov` (or `doc.to_video()`) render it as video.

Reading back gives each format's own view of the drawing: SVG, SVGZ and HTML give the same elements;
PDF, EPS, PowerPoint, Word and Excalidraw give `<path>` outlines with their paints, `<text>`, `<image>`,
gradients and (PDF) clip paths, patterns, masks and layers, on the same page in pixels (a page in millimeters comes back
96 px per inch, the same physical size); DXF, HPGL and G-code give stroked outlines on the page they
record; draw.io gives rectangles, ellipses and paths, `<text>`, `<image>` and connectors glued to their
shapes; rasters give one `<image>` at the physical size the file states, one per frame for an animation. Reading a file and writing it
again in the same format gives the same drawing.

PowerPoint keeps SMIL as slide effects; the table of what carries over is under
[Slide effects](office.md#slide-effects).

PowerPoint and Word place pictures by their bounding box, so a rotated or skewed image comes out upright, and
group opacity is multiplied into each shape's own transparency. A radial gradient becomes a
PowerPoint path gradient centered on the gradient's center, which matches circles and differs on
ellipses. Excalidraw writes outlines it has no shape for as `line` elements, with Excalidraw's own dash
patterns; its elements have no holes, so the inside of a ring or of a letter such as "o" comes out filled,
and the export reports it.

## Pictures where an effect has no shape

TikZ, EPS, PowerPoint, Word, Excalidraw, draw.io and the polyline formats work from a flattened copy of the
drawing: transforms, clipping, patterns and markers are worked into the shapes themselves. Masks and
filters cannot be. PowerPoint, Word, Excalidraw, draw.io and EPS draw an element with a filter or mask as a
picture of how it looks, placed over the element's painted area (a drop shadow's picture is larger than
its shape); everything else stays editable. `save(..., fallback="drop")` keeps those elements as shapes
without the effect instead, exactly as before, and `dpi=` sets the pictures' resolution (192 by default).
Text stays editable text, so a filter on text (a neon glow) is dropped.

- **Excalidraw** embeds each picture as an image element with its file.
- **draw.io** embeds each picture as an image cell.
- **EPS** writes it as a masked image (PostScript level 3). PostScript has no transparency, so pixels
  under half opaque, such as most of a soft shadow, are left out, and what lies beneath shows through.
- **TikZ**, **DXF**, **HPGL** and **G-code** cannot hold pictures, so they keep the shapes without the
  effect and the report says so: `dxf: 1 filter dropped; 1 mask dropped (this format cannot hold
  pictures to draw them)`.
- **PDF** draws filters and masks itself, as pixels where needed, so it needs no fallback.

`el.to_image(scale=...)` turns any element into a picture by hand.

The export's `ExportLossWarning` counts the pictures and dropped text effects, for example `pptx: 1 element
with filters or masks drawn as an image (fallback='drop' keeps it as shapes)`.

```python
card = svg.Document(width=200, height=100)
card.rect(10, 10, 80, 50, rx=8, fill="teal", filter=svg.filters.drop_shadow())
# card.save("card.pptx")                   # the shadowed card becomes a picture
# card.save("card.pptx", fallback="drop")  # an editable card without its shadow
card
```

## CAD, plotters and machines

DXF, HPGL and G-code write every outline as a polyline in millimeters (96 user units per inch, `unit_mm`
to change it), with curves cut into segments no more than `tolerance` mm off. Group the drawing into
`svg.Layer`s and each format keeps them:

```python
import svgwriter as svg

doc = svg.Document("200mm", "100mm")
cut = doc.add(svg.Layer(label="Cut"))
cut.rect(10, 10, 300, 200, fill="none", stroke="red")
engrave = doc.add(svg.Layer(label="Engrave"))
engrave.text("Hello", x=40, y=120, font_size=48)
doc.add(svg.Layer(svg.Rect(0, 0, 755, 377, fill="none", stroke="#ccc"), label="Guides", visible=False))

doc.save("panel.dxf")
doc.save("panel.gcode", mode="laser", powers={"Engrave": 300, "Cut": 1000})
doc.save("panel.hpgl", pens={"Engrave": 2})
doc
```

**DXF.** Each layer becomes a DXF layer of the same name with its shapes on it, in their own colors.
Hidden layers are kept but switched off and frozen, locked layers are locked, and shapes outside every
layer go on layer `0`. A layer inside a layer is named `Outer$Inner`, since DXF does not allow `/` in a
layer name. Reading a DXF file gives each layer back as an `svg.Layer` (nested again for `Outer$Inner`)
with its visibility and lock; layer `0` and layers named by a hex color stay plain paths. A document
without layers writes one DXF layer per color, named by its hex code.

Circles stay DXF circles, dashed strokes get a line type of their dash pattern, and `text=True` writes
text as DXF `TEXT` that stays editable in a CAD program (by default text is drawn as its outlines, exact
everywhere and ready for a cutter). Reading a DXF file from a CAD program draws lines, polylines (with
their arcs and widths), circles, arcs, ellipses, splines, `SOLID` and hatch fills, `TEXT` and `MTEXT`, and
block references (`INSERT`, and the blocks dimensions draw) placed, scaled and turned, each in its true
color, color index or layer color, with its line type's dashes and its line weight. Entities it cannot
draw (points, 3D solids, images) are named in the reading's report: `reading dxf: 1 DXF entity skipped: POINT`.

**HPGL and G-code.** Each layer is one pass, in the order the layers are first drawn, and hidden layers
are left out, so hiding a layer is how you keep guides off the machine. HPGL selects pen 1 for the first
layer, pen 2 for the second and so on, after a `CO"name"` comment; `pens={"name": number}` picks the pen of
a layer. G-code opens each
pass with a `(layer name)` comment and takes `feeds={"name": mm_per_min}` and, with `mode="laser"`,
`powers={"name": power}` per layer; other layers use `feed` and `power`. These options name layers as
`"Outer/Inner"` for a layer in a layer and `"0"` for shapes outside every layer. Reading HPGL or G-code back
puts each pass in an `svg.Layer` again. Without layers HPGL takes one pen per color and G-code one pass
over everything.

## Cutting machines

Craft cutters (Cricut, Silhouette, Brother ScanNCut) import SVG through their apps, which want a plain file
at its real size. Put each piece's cut line on a layer with `operation="cut"` (pen lines on one with
`operation="draw"`), then save with `cutter=`:

```python
import svgwriter as svg

doc = svg.Document(100 * svg.mm, 60 * svg.mm)
with doc.layer("Art"):
    badge = doc.circle(30, 30, 18, fill="white")
    face = doc.circle(30, 28, 11, fill="tomato", stroke="navy", stroke_width=0.8)
    doc.text("Hi", font_size=4, font_weight="bold", fill="navy").below(face, gap=1)
with doc.layer("Cut", operation="cut"):
    doc.add(badge.copy().update(fill="none", stroke="magenta"))

doc.save("badge-print.svg", cutter="print-then-cut")   # art grouped with its cut line, for print then cut
doc.save("badge-cut.svg", cutter="cut-only")            # the cut lines alone, for cutting vinyl or card
doc
```

The layer's operation is saved with the drawing (`svgwriter:operation`), so a reopened file keeps it, and
PDF writes the cut layer as a layer of its own, the way print shops take a `CutContour` layer.

What the cutter file holds:

- **Real size.** `width` and `height` are in millimeters for a metric document and in inches otherwise
  (96 user units per inch, as drawn), so Cricut Design Space and Silhouette Studio import it at the size
  you drew instead of guessing pixels per inch.
- **Plain filled paths only.** Text is outlined, strokes become filled outlines of the same width,
  patterns their tiles, clipping is worked into the shapes, and a gradient becomes its average color
  (reported): cutter apps take no fonts, CSS classes, gradients, patterns or clip paths.
- **`"print-then-cut"`** writes one group per piece, `id="piece-1"`, `"piece-2"`, ...: its cut path first,
  filled white (`id="cut-1"`, ...), then the art printed on it. A cut line inside another (a hole) belongs
  to the same piece. Art belongs to the smallest piece whose box holds it; art that reaches past its cut
  line is trimmed to it, and art on no piece (a sheet's title) is left out, each reported. In Cricut
  Design Space select a piece's group and choose Flatten: the piece becomes one printable image whose
  outline, the white cut path, is the cut. Design Space prints pieces up to 9.25 x 6.75 in; larger ones
  are reported.
- **`"cut-only"`** keeps the cut lines alone, closed ones filled black (even-odd, so holes show) and open
  ones stroked, then the draw lines in a group `id="draw"`. A document without a cut layer cuts every
  shape's outline.
- **Effects.** Print-then-cut art with a filter or mask is drawn as a picture at `dpi=` (300 by default)
  so it prints as it looks; Cricut Design Space refuses SVG files with pictures, so the export reports each
  one, and `fallback="drop"` keeps the shapes without the effect instead.
- Animation, hovers and links are left out and reported, as in any still format.

Registration marks are the cutter app's job: it adds them when it prints the page. The same options go to
`doc.to_string(cutter=...)` and `svg.io.SerializeOptions(cutter=...)`.

**Brother ScanNCut.** `doc.save("badge.fcm")` writes the machine's own FCM file: the lines of the cut layers
cut (and of draw layers drawn with the pen), each element one piece the machine moves as a unit, its curves
kept as curves, the page's top-left corner on the mat's. Without a cut layer every outline is written and the
machine is told it may cut or draw it. The mat is the 12 x 12 in one when the page fits it, else the
12 x 24 in one (`mat=` picks one); a page larger than the mat raises `ValueError`. Opening an FCM file gives
its pieces back as paths on `Cut` and `Draw` layers, the size of the file's cut area, in CSS pixels like the
other plotter files; `svg.Document.open("badge.fcm", unit_mm=1)` gives a document in millimeters.

## Text stays text

Every format that can hold text keeps it as text, so it can be selected, searched and edited. Where
a format cannot hold some text exactly, that text is drawn as its glyph outlines, which look the
same but are shapes. Only raster formats turn text into pixels.

| format | kept as text | drawn as outlines |
| --- | --- | --- |
| SVG, SVGZ, HTML | everything | nothing |
| PDF | plain-colored text in scripts that need no shaper (Latin, Greek, Cyrillic, CJK, ...), in an embedded font subset | gradient or pattern paint, filters, masks, shaped scripts (Devanagari, Arabic, ...) |
| TikZ | plain-colored, unstroked text in the characters LaTeX sets with its standard fonts (Latin letters with accents, common punctuation, `€`), as `\node` with size, family kind (serif, sans, monospace; a named font in a trailing `% font-family:` comment, read back), weight, style, color, opacity and rotation | stroked, decorated or gradient-painted text, other scripts (Greek, CJK, ...), filters and masks |
| EPS | ASCII text in Helvetica, Times or Courier, filled and stroked | other characters, decorated or gradient-painted text |
| PowerPoint | everything, as text boxes with font, size, weight, style, color, opacity and rotation | nothing |
| Excalidraw | everything, as text elements with size, color, opacity and rotation (Helvetica, Cascadia or Virgil); a text centered on a shape, or a connector's label, bound to it | nothing |
| draw.io | everything, as text cells with font, size, weight, style, color, opacity and rotation; a text centered on a shape as its label | nothing |

Pass `text=False` to `pdf`, `tikz` or `eps` to get exact outlines everywhere, for example when the
reader of the file may lack the fonts:

```python
memo = svg.Document(160, 50)
memo.rect(0, 0, 160, 50, fill="lavender")
memo.text("Selectable text", x=80, y=30, font_size=16, text_anchor="middle", fill="indigo")
memo.save("memo.pdf")                  # selectable text
memo.save("memo.pdf", text=False)      # glyph outlines only
memo.save("memo.tex")
memo
```

PDF, EPS and TikZ read back as filled and stroked `<path>` elements with solid colors or gradients,
stroke width, dashes, caps, joins and opacity, in user units with y pointing down (see
[Physical size](print-and-color.md#physical-size)). The PDF reader scans for objects (a
broken xref table does not matter), inflates `/FlateDecode` streams, follows Form XObjects and `gs`
alpha, and reads page 1 unless you pass `page=`. Images, clipping paths and text come in as
`<image>`, `clip-path` and `<text>`, and link annotations as `<a>` around what they cover. Text is decoded through the font's `/ToUnicode` map, which most
PDF writers embed. Glyphs placed one at a time are joined back into words, and the font family
comes from the font's name. Axial and radial shadings become gradients and tiling patterns become
`<pattern>`. Colors keep their space where the file names one: a spot ink (`Separation` or `DeviceN`)
whose alternate is an ICC profile listing the same inks comes back as a color in that profile, so a spot
color saved to PDF reopens as the same `svg.Color`; other spot inks are shown through their tint
transform. CMYK images come back as CMYK pixels, in their ICC profile when they have one. The EPS reader is a small PostScript interpreter. It handles paths, `arc`, painting,
colors, line styles, `gsave`/`grestore`, transforms, `image`/`colorimage`, `clip`, `shfill`, `show` and
`charpath` with `findfont`, and procedures and dictionaries with `def`. It honors `%%BoundingBox` and `%%Title` and ignores
operators it does not know. The TikZ reader takes `\draw`, `\fill`, `\filldraw` and `\path` with
`--`, `.. controls ..`, `cycle`, `rectangle`, `circle` and `grid`. It also reads colors from `\definecolor`
and xcolor mixes, the common line options, shadings (`top color`, `inner color` and the like), nodes (with shapes and names), `\tikzset` styles,
`scope`, `\clip` and `\foreach`. Other macros are not expanded. CMYK colors (`setcmykcolor`, `DeviceCMYK`,
xcolor's `cmyk` model) come back as ink, `svg.Color([c, m, y, k], space="cmyk")`, so they show and print as the
ink colors svgwriter writes.

A TikZ file svgwriter wrote reads back with the same drawing: every shape (rectangles, rounded corners,
circles, ellipses, lines, polylines, polygons, paths with curves and arcs) comes back as a `<path>` with the
same outline, transforms already applied, and the same fill and stroke color, opacity, width, caps, joins,
miter limit, dash pattern and dash offset. Markers come back as the shapes they draw; clip paths (on a shape,
a group or a nested `<svg>` viewport) are written as `\clip` scopes and come back as `clip-path`. Text
comes back as `<text>` at the same baseline start (a centered or end-anchored line keeps its place, as
`text-anchor="start"`), with its size, serif/sans/mono family, weight, style, color, opacity and rotation,
one `<text>` per line, in its place in the paint order. Text LaTeX cannot set as it looks (stroked, decorated,
painted with a gradient, or in other scripts) is written as its glyph outlines, so the file always compiles
and looks the same. Two- and three-color gradients come back as gradients. Sizes in `mm` and other units
come back at the same physical size, counted in pixels. Writing the read-back drawing gives the same TikZ text.

What does not come back: element ids, classes and the group structure (the drawing is flat), images, filters
and masks, the overlap of a group's opacity (each shape gets it on its own), and gradients
with more than three colors, uneven stops, a moved focus (TikZ shadings have two or three evenly spaced
colors) or translucent stops (shadings are opaque). The export's `ExportLossWarning` lists each of these, apart from ids, classes and groups, which do
not change the picture.

```python
page = svg.Document.open("memo.pdf", page=0)
picture = svg.Document.open("memo.tex")
svg.show(page, picture)
```

## Logos and app icons

Keep a logo as a Python function with variants and generate every asset from it. Output is deterministic,
so regenerating and comparing bytes tells whether checked-in assets are stale.

```python
import svgwriter as svg

def logo(theme: svg.Theme | str = "default", color_scheme: str | None = None) -> svg.Document:
    chosen = svg.Theme.of(theme)
    palette = (chosen if color_scheme is None else chosen.side(color_scheme)).palette
    doc = svg.Document(root=svg.Svg(view_box=(-50, -50, 100, 100)))
    doc.rect(-50, -50, 100, 100, rx=22, fill=palette.primary)
    doc.path(fill="none", stroke=palette.on_primary, stroke_width=12).move_to(-22, 18).line_to(0, -24).line_to(22, 18)
    return doc

light = logo()
for size in (16, 32, 64, 256):
    light.save(f"logo-{size}.png", pixels=size, padding=4)
light.save("favicon.ico", sizes=(16, 32, 48))
light.save("logo.icns")
logo(color_scheme="dark").save("logo-dark.svg")
light
```

Variants are themes and their sides ([Themes](themes.md)): `logo(color_scheme="dark")`, `logo("mono")`, or any
`svg.themes.get("default").replace(palette={...})`. `tutorial/12_capstone/02_logo/logo.py` in the repository is a complete version with light, dark and mono variants and the full
asset set.

As a project, `svgwriter new brand --preset logo` starts the same idea: `logo(doc)` draws the mark once, and
`svgwriter build` writes the SVG, PNGs at 16, 32, 180, 192 and 512 pixels, the favicon `.ico`, the macOS
`.icns` and a web app manifest colored from `theme.toml` (see [Projects](projects.md#presets)).
`svgwriter new set --preset icons` does the same for an icon set: one SVG per icon and a sprite.

## Your own formats

A format is a class: the class line declares its name, extensions and MIME type, and `write`, `read` or
both say what it does. Creating the class registers it, so `doc.save`, `doc.export`, `svg.Document.open`,
`svg.Document.from_string`, detection and the clipboard use it at once. Its options are checked like the
built-in ones, and a package can ship it through the `svgwriter.format` entry-point group.
[Formats, converters and renderers](extending/formats.md) builds one format through all of these, with the
class line's every keyword.
