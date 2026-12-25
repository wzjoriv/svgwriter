# Architecture

## Package map

`vecscript/` holds the public face (`__init__`, `document`, `errors`, `aliases`, `types`) and these
subpackages:

| Package | Holds |
|---|---|
| `model/` | The element model: one class per SVG 1.1 element (behaviors as mixins), attributes and the CSS cascade, colors and paints, path data, transforms, units, layout, batches and themes. No file formats, no rendering, no ready-made content. |
| `library/` | Ready-made content and the preset catalogs: `paths`, `gradients`, `patterns`, `filters`, `markers`, `effects`, `interactions`, `path_effects`, `interpolators`, `fonts`, `colors`, `components`, `charts`, `graphs`, `geo`, `math`, `scene3d`, and `registry` (the registration decorators). |
| `ops/` | Operations on existing content: geometry and booleans, measurement, corners, path effects, text outlines, typefaces, rendering and compositing, interpolation. Functions take an item and return data; they do not build documents. |
| `formats/` | Readers and writers: `Format` and the `FORMATS` registry, `io/` (writer, parser, async), `export/` (one private module per format family), `inkscape/`. |
| `motion/` | Animation, scenes and video. |
| `tools/` | The command line (`python -m vecscript`), projects, widgets, the clipboard, `show` and host detection. |
| `_document/` | The `Document` implementation split by concern (building, access, sizing, output, theming, typography, converters); `document.py` is its public face. |
| `_internal/` | Shared private code: registries and presets, rendering helpers, codecs, color math, previews, theme roles. |

**Boundary rule.** A module or package whose name starts with `_` is private to the package that holds
it: only that package and its descendants import it. `vecscript._internal` is the one exception. Each
subpackage can then be reorganized without breaking another. `tests/test_boundaries.py` enforces it.

**Lazy imports.** `import vecscript` loads the element model and the document only. Heavy namespaces
(`vs.ops`, `vs.charts`, `vs.geo`, `vs.graphs`, `vs.math`, `vs.path_effects`, `vs.scene3d`,
`vs.video`, `vs.clipboard`, `vs.widgets`, `vs.icons`, `vs.mockups`, `vs.ui`) and a few names (`vs.Project`, `vs.video.Scene`,
`vs.Typeface`, `vs.latex`) are imported on first use through the module `__getattr__` in
`vecscript/__init__.py` (`_LAZY`); `vs.scene3d` does the same for its own modules. A new heavy namespace
goes there, not in a top-level import.

## Registries

Every extension point is one generic `Registry`: `register` (decorator or call), `get`, `find`, `list`,
"did you mean" errors on unknown names, and plugins loaded lazily from the entry-point group
`vecscript.<kind>`. Each kind is reached as `vs.registry.<kind>`: effect, filter, path_effect, animation
(keyframe and per-frame), shape, size, pattern, gradient, marker, interaction, interpolator, font, event,
converter, format, theme, renderer, project_preset, component, callout, material, shape3d, renderer3d, color_space,
profile, clipboard_format.

A third-party package registers through its entry points the same way the built-ins register, so both are
looked up identically. The plural catalogs (`vs.filters`, `vs.effects`, `vs.themes`, as
`vs.Catalog`) are for browsing what the registries hold. Presets appear on elements as namespaces:
`el.animate.<name>`, `el.interact.<name>`, `el.effect.<name>`, `el.path_effect.<name>`.

## Components

Every subclass of an element class defined outside vecscript is indexed by its import path when the class is
defined (`Element.__init_subclass__`) and records its constructor arguments, so it saves and reopens as itself,
unlisted; `@vs.component` also registers it in `vs.registry.component` (listed, browsable) under its module
path or a short name, and gives it typed parameters, `draw()` and a redraw on set
(`_internal/_component.py`, `_internal/_component_behavior.py`). The SVG writer (`formats/io/_component.py`) turns each one into plain SVG plus
`vecscript:component`, `bases`, `params` and `hash` attributes, after rebuilding the object from the arguments
and comparing the canonical form of both drawings; the parser rebuilds each one from the registry or the class index (never by
importing a module named in the file), checks the fingerprint and the rebuilt drawing, and otherwise keeps
the plain elements. Layout pins, grid spans and cascade turns travel with the children through `CHILD_STATES`; format natives
attach to a class through `vs.registry.component.native`, ready for exporters that write native objects.

## Formats and converters

A **format** is a file format: a `Format` subclass declares its name and extensions and how it reads and
writes a `Document`, and registers in `vs.registry.format` (`FORMATS`). `doc.save(path)` picks the format
from the extension or by sniffing the content. A **converter** moves between a `Document` and a foreign
Python object (a numpy array, a matplotlib figure, a PIL image, a skia picture, a shapely geometry):
`doc.to_object(kind)` and `Document.from_object(obj)` go through `vs.registry.converter`.

## The layout pass

Layout groups (`VStack`, `HStack`, `Grid`, `Overlay`, `TextBlock`) are plain `<g>` elements that move their
children from measured boxes. Arranging is lazy: changing a child, the gap or the size means the group is
laid out again the next time it is measured or written. The output is ordinary groups with transforms, so
every exporter keeps the layout. `vs.ops.settle(root)` arranges once; the context manager
`vs.ops.settled(root)` holds the arrangement while you read boxes.

## Themes and roles

Elements say what they are (`el.as_role("box")`) and a `Theme` says how each role looks. A theme's role
sources (mappings, functions, `{section.name}` references and expressions) are resolved into styles in
`model/theme/_resolve.py`, and the document writes one CSS rule per role in use, so the SVG stays
restylable. Preset shapes carry a role, with attributes the caller passed explicitly kept ahead of it
(`_internal/_roles.py`). Themes register in `vs.registry.theme` and read from or write to TOML and CSS.

## Rendering

Rendering goes through a drawing backend (`_internal/_backend`): skia, a required dependency everywhere but
Pyodide, or CanvasKit in the browser, where skia-python has no build; both speak skia-python's names, so the
drawing code is one. `vs.ops.rasterize` and `el.rasterize()` return
float32 straight-alpha RGBA arrays in 0 to 1, and `vs.ops.encode` writes PNG, JPEG or WebP. skia's SVG
loader draws no text or images and ignores `<style>`, so the render copy bakes CSS into attributes,
replaces each `<text>` with outline paths and paints embedded images itself in paint order.

## The typing gate

The package ships `py.typed` and `.pyi` stubs generated by `dev.py stub generate` (git-ignored; the release
workflow builds the shipped ones). Pyright runs in basic mode as two gates: `typing sources` on a copy
holding only the `.py` files, which may not add errors over a committed baseline, and `typing stubs` on a
copy holding only the `.pyi` files, which may have none. Element constructors are generated from their
attribute groups between `# region generated` markers and kept current by `signatures check`. See
{doc}`the developer tools <../contributing>`.
