# svgwriter plugins

This folder holds the adapters that bring svgwriter into other applications. Each plugin is a thin layer in
its own folder, `plugins/<application>/`, that runs svgwriter code, saves through svgwriter formats or applies
themes inside the host. A folder appears only when its first file does, so everything listed under Planned
below has no folder yet.

## Available

- **[Inkscape](inkscape/README.md)** (1.2 or newer): four effects under **Extensions > svgwriter**. *Run
  svgwriter Code* runs Python on the open drawing, *Save with svgwriter* saves it to PowerPoint, Word, PDF,
  TikZ and the other svgwriter formats, *Apply svgwriter Theme* styles objects that carry svgwriter roles, and *Insert svgwriter Icon* places
  any icon from `svg.icons`.

## Planned

Listed in the order they are meant to be built.

1. **VS Code extension.** Preview svgwriter scripts and documents beside the editor, run a file and show its
   SVG, browse components and themes. VS Code extensions are TypeScript packages that can open webview panels,
   so the extension would run the user's own Python as a subprocess and show the SVG it writes.
2. **Office add-in (PowerPoint first, then Word).** Insert a live svgwriter drawing into a slide or page and
   re-run its code later to edit it. Office add-ins are web apps built on Office.js and cannot run native
   Python, so this needs svgwriter running in the browser (Pyodide) or a small local helper.
3. **Krita.** Run svgwriter code and insert the result as a vector layer, from a docker panel.
4. **GIMP 3.** Run svgwriter code and insert the result as a layer.
5. **Blender**, after the 3D work reaches lighting and materials. Run svgwriter code from a text block, feed
   the SVG to Blender's own SVG importer, and later export a 3D scene view through svgwriter formats.

Not ranked yet: Joplin (render `svgwriter` code blocks in notes) and LibreOffice (insert drawings into Writer
and Impress).

### Prerequisite: a script runner

VS Code, Krita, GIMP and Blender all need to run a svgwriter script outside their own process and get back
the drawing or the reason it failed. The `svgwriter` command line has part of this today:

- `svgwriter build` writes the outputs of a design project, `svgwriter draw` writes a registered shape as SVG,
  `svgwriter render` rasterizes an SVG file to PNG, and `svgwriter doctor --json` reports the machine's
  capabilities as JSON.
- Missing: a command that runs an arbitrary svgwriter script (or code from stdin), writes the SVG to a file
  or stdout, and reports errors, with file and line, as JSON. That command is the first piece of shared
  groundwork for the plugins above. The Office add-in additionally needs the Pyodide bundle.

## Host notes

How each host loads Python or script plug-ins, as far as it has been checked.

**Krita** (checked on a local Krita 5 install):

- Python plug-ins live in `share/krita/pykrita/`. Each plug-in is a `kritapykrita_<name>.desktop` file
  (for example `kritapykrita_exportlayers.desktop`, with `ServiceTypes=Krita/PythonPlugin` and
  `X-KDE-Library=exportlayers`) next to a folder `<name>/` that is a Python package.
- The package's `__init__.py` registers the plug-in, as in `exportlayers/__init__.py`, and
  `exportlayers/exportlayers.py` subclasses `krita.Extension` and implements `createActions(window)`.
  Docker panels use `DockWidgetFactory` (seen in `batch_exporter/batch_exporter.py`).
- `lib/krita-python-libs/PyKrita/krita.pyi` documents the API, `kritapykrita.dll` is the loader, and a
  `krita_script_starter` plug-in ships for creating new ones. Krita bundles its own Python (`python/`),
  so the plan is to call the user's Python with svgwriter installed as a subprocess.

**GIMP 3** (checked on a local GIMP 3.2 install):

- Python plug-ins live in `lib/gimp/3.0/plug-ins/<name>/<name>.py`, run through the interpreter declared in
  `lib/gimp/3.0/interpreters/pygimp_win.interp` (`python=python.exe`, GIMP's bundled Python 3.14).
- A plug-in imports `gi`, calls `gi.require_version('Gimp', '3.0')`, subclasses `Gimp.PlugIn`, implements
  `do_query_procedures` and `do_create_procedure` (building a `Gimp.ImageProcedure` with menu path and
  arguments), and ends with `Gimp.main(Class.__gtype__, sys.argv)`. `GimpUi` provides the dialogs. This is
  what `foggify/foggify.py` does.
- GIMP's bundled Python is separate from the user's, so the plug-in would call the user's Python as a
  subprocess.

**VS Code and Office** (described from general knowledge, not checked here): VS Code extensions are
TypeScript or JavaScript packages declared by a `package.json` manifest. Office add-ins are web pages
declared by an XML or JSON manifest that call the Office.js API.
