# Registries

Everything vecscript looks up by name lives in a registry, `vs.registry.<kind>`: formats, themes,
components, filters, effects and the rest. The built-in entries and yours sit side by side, so an entry you
add shows up everywhere a built-in one does, by its name. The {doc}`extending guides <../guides/extending/index>`
walk through writing entries of each kind; this page is the map.

## List what is there

Every registry has `list()`, built-in names first, and `get(name)`:

```python
import vecscript as vs

print(vs.registry.theme.list()[:3])
print(len(vs.registry.format.list()), "formats")
print(vs.registry.filter.get("glow"))
```

The catalogs you browse (`vs.themes`, `vs.formats`, `vs.filters`, `vs.effects`, `vs.components`,
...) look entries up in the same registries, so `vs.themes.list()` and `vs.registry.theme.list()` agree.
`vs.registry.list()` names every kind, and `getattr(vs.registry, kind)` is the registry of a kind held in a variable. From the command line,
`vecscript shapes`, `vecscript sizes` and `vecscript presets` list three of them ({doc}`cli`).

## Add an entry

| Call | Does |
| --- | --- |
| `@registry.register`, `@registry.register(name=..., replace=True)`, `registry.register(item)` | adds an entry, under its own name unless `name=` is given (`@registry` alone works too) |
| `registry.list()` | every name, built-in ones first |
| `registry.get(name)` | the entry; an unknown name raises `vs.errors.UnknownNameError` suggesting the closest names and what adds one |
| `registry.unregister(name)` | removes an entry you added; a built-in you replaced comes back |

```python
@vs.registry.effect
def ember(element: vs.Element, *, color: str = "#f97316") -> None:
    element.filter = vs.filters.glow(3, color=color)


vs.Document(60, 60).circle(30, 30, 20).effect.ember()
vs.registry.effect.unregister("ember")
```

A taken name raises `ValueError` naming the function or module that owns it, built-ins included;
`replace=True` replaces one on purpose. `vs.errors.UnknownNameError` is a `KeyError` and a `ValueError`, and every lookup raises it with one
message, whether by call or attribute; read as an attribute it is the `vs.errors.UnknownMemberError` subclass,
also an `AttributeError`, so `hasattr` works while a property that looks a name up never hides the error:
`el.effect.neonn` and `el.effect("neonn")` both say
`unknown effect 'neonn'; did you mean 'neon'? (vs.registry.effect adds one)`.

A package adds entries for everyone who installs it through entry points in the group
`vecscript.<kind>`; see {doc}`../guides/extending/packages`. The kind is singular on purpose, matching
`vs.registry.<kind>` (`vecscript.theme`, `vecscript.format`), while the catalogs you browse are plural
(`vs.themes`, `vs.formats`).

## Every registry

The kinds come in four groups, and `vs.registry.list(tag)` lists one (`vs.registry.list("presets")`);
access stays flat (`vs.registry.gradient`). The Guide column links to the section that shows each registry in use.

**Components** (`"components"`): things that reopen as themselves.

| Registry | An entry is | Shows up in | Guide |
| --- | --- | --- | --- |
| `vs.registry.component` | an element class or function saved with its arguments and rebuilt on opening (`@vs.component`) | `vs.components`, the mockups (`vs.mockups.Phone`, `Tablet`, `Laptop`, `Browser`, `Window`, `Editor`, `Terminal`), `vs.CodeBlock`, reopened files | [Components from packages](../guides/components.md#components-from-packages), [Mockups of your own](../guides/mockups.md#saving-and-your-own-mockups) |
| `vs.registry.icon` | a function drawing on the 24-unit grid, returning its parts by name (`filled=` for a solid variant) | `vs.icon(name)`, `vs.icons` | [Your own icon](../guides/icons.md#your-own-icon) |

**Presets** (`"presets"`): ready-made pieces and looks.

| Registry | An entry is | Shows up in | Guide |
| --- | --- | --- | --- |
| `vs.registry.shape` | a function returning an element | `vs.registry.shape.get(name)`, `vecscript shapes`, `vecscript draw` | [Shapes](../guides/paths.md#several-shapes-in-one-path) |
| `vs.registry.callout` | `outline(box, tail, radius)` returning a path | `vs.Callout(shape=name)`, `vs.paths.callout(shape=name)`, `vs.callouts` | [Callouts](../guides/layout.md#callouts) |
| `vs.registry.pattern` | a function returning an `vs.Pattern` | `vs.patterns.<name>()`, `fill=` | [Your own pattern](../guides/presets.md#your-own-pattern) |
| `vs.registry.gradient` | a function returning a gradient | `vs.gradients.<name>()`, `fill=` | [Your own gradient](../guides/presets.md#your-own-gradient) |
| `vs.registry.marker` | a function returning an `vs.Marker` | `vs.markers.<name>()`, `marker_end=` | [Your own marker](../guides/presets.md#your-own-marker) |
| `vs.registry.colormap` | an `vs.colors.Colormap`: colors at stops, blended in a color space (`vs.registry.colormap(colormap, name=)`); the built-in colormaps (`viridis`, `turbo`, ...) | `vs.batch.colormap(name, values)`, `vs.charts.ColorBar`, `vs.charts.Scatter(colormap=)`, `vs.gradients.blend(colormap)`; `vs.colors.colormaps` | [Colormaps](../guides/colors.md#colormaps) |
| `vs.registry.size` | a page size (`vs.registry.size(name, width, height)`) | `Document(size=name)`, `vs.sizes`, `vecscript sizes` | [Page sizes](../guides/export.md#page-sizes) |
| `vs.registry.theme` | an `vs.Theme` | `Document(theme=name)`, `vs.themes` | [Your own theme](../guides/custom-themes.md#your-own-theme) |
| `vs.registry.shape3d` | a function returning a 3D mesh (`box`, `sphere`, `plane`, `surface`, `prism`, `extrude`, `text`, `cylinder`, `cone`, `pyramid`, `torus`, `capsule`) | `vs.scene3d.<name>()`, saved views, `vs.shapes3d` | [Meshes](../guides/3d.md#meshes) |
| `vs.registry.material` | a material class (`flat`, `lambert`), or a function returning a material (`clay`, `plastic`, `glass`...) | `material="name"` on meshes, saved views, `vs.scene3d.materials` | [Materials](../guides/3d.md#materials) |
| `vs.registry.project_preset` | an `vs.Project.Preset` starter folder | `vecscript new --preset`, `vs.Project.presets` | [Presets](../guides/projects.md#presets) |

**Effects** (`"effects"`): what changes, moves and blends them.

| Registry | An entry is | Shows up in | Guide |
| --- | --- | --- | --- |
| `vs.registry.filter` | a function returning an `vs.Filter` | `vs.filters.<name>()`, `filter=` | [Your own filter](../guides/filters.md#your-own-filter) |
| `vs.registry.effect` | `f(element, *, option=default)` styling any element | `el.effect.<name>()`, `el.effect(name)`, `vs.effects` | [Your own effect](../guides/presets.md#your-own-effect) |
| `vs.registry.path_effect` | `f(data, *, option=default) -> PathData`; `fills=True` for outlines to fill, `sample={...}` for its preview | `el.path_effect(name)`, `vs.path_effects` | [Path effects](../guides/paths.md#path-effects) |
| `vs.registry.animation` | a keyframe animation `f(motion, *, option=default) -> Motion`, or with `per_frame=True` a per-frame one `f(element, seconds, *, option=default)` | `el.animate.<name>()`, `vs.animations` | [Presets of your own](../guides/animation.md#presets-of-your-own) |
| `vs.registry.event` | an `vs.types.Event`: a name and the SVG 1.1 event it starts on (`vs.registry.event(name, svg_event="mousedown")`) | `el.animate.on(name)`, `vs.events` | [Started by a click or hover](../guides/animation.md#started-by-a-click-or-hover) |
| `vs.registry.interaction` | `f(element, *, option=default)` making an element respond to the pointer | `el.interact.<name>()`, `vs.interactions` | [Started by a click or hover](../guides/animation.md#started-by-a-click-or-hover) |
| `vs.registry.interpolator` | `f(a, b, t) -> value` for a `kind=` (a class) or `attribute=` (names) | `vs.ops.interpolate`, `el.animate.tween`, morphs, `vs.interpolators` | [Tweening and morphing](../guides/animation.md#tweening-and-morphing) |

**Platform** (`"platform"`): files, objects, fonts, color, rendering and video.

| Registry | An entry is | Shows up in | Guide |
| --- | --- | --- | --- |
| `vs.registry.format` | an `vs.formats.Format` subclass (the class line registers it) | `doc.save("x.ext")`, `Document.open`, `vs.formats` | [Your own formats](../guides/export.md#your-own-formats) |
| `vs.registry.map_provider` | a `vs.geo.MapProvider` subclass: a source of map data with its `attribution` and `download` (`@vs.registry.map_provider(name=)`); the built-in `osm` (OpenStreetMap through osmnx) | `vs.geo.place(query, provider=)`, `vs.geo.fetch(query, provider=)`, `vs.geo.providers` | [Other map providers](../guides/maps.md#other-map-providers) |
| `vs.registry.mesh_format` | an `vs.scene3d.MeshFormat` subclass: a 3D model file format with its extensions, `recognizes`, `read` and `write` (`@vs.registry.mesh_format(name=)`); the built-in `glb`, `gltf`, `obj`, `stl`, `ply` and `off` | `vs.scene3d.load(path)`, `node.save(path)`, `node.export(name)`, `vs.scene3d.formats` | [Model files](../guides/3d.md#model-files) |
| `vs.registry.converter` | an `vs.formats.Converter` subclass, for Python objects you don't own | `doc.add(obj)`, `vs.Document.from_object(obj)`, `doc.to_object(name)`, `doc.draw_on(target)`, `vs.converters` | [Your own classes](../guides/python-objects.md#your-own-classes) |
| `vs.registry.renderer` | `f(document, seconds)` returning PNG bytes or an RGBA array | `vecscript animate --renderer`, `vs.renderers` | [Renderers](../guides/extending/formats.md#renderers) |
| `vs.registry.renderer3d` | `f(job)` turning an `vs.scene3d.renderers.RenderJob` (world, camera, size, options) into an `vs.scene3d.renderers.RenderResult` (the view's children); the built-in `vector` and `raster` | `View3D(renderer=name)`, saved views, `vs.scene3d.renderers` | [Renderers](../guides/3d.md#renderers) |
| `vs.registry.video_backend` | an `vs.video.VideoBackend`: a way to write frames into video files, read them back, or both, for the suffixes it names (`vs.registry.video_backend.register(backend)`); the built-in `ffmpeg`, `pyav`, `webcodecs` and `builtin` | every `encoder=` and `decoder=`: `doc.save("x.mp4")`, `to_video()`, `vs.video.Footage`; `vs.video.backends`, `vecscript doctor` | [Choosing a video backend](../guides/scenes-and-video.md#choosing-a-video-backend) |
| `vs.registry.clipboard_format` | an `vs.clipboard.ClipboardFormat`: a MIME type and its names on Windows, macOS and Linux, filled by the Format with that MIME type, by a Format in another envelope (`format=`, `options=`, `wrap=`, `unwrap=`) or by a writer and reader of its own (`write=`, `read=`); `platforms=()` for entries written only when named, such as the Excalidraw and draw.io data that share the plain-text slot | `vs.clipboard.copy`, `clip.to(T)`, `vs.clipboard.known` | [Clipboard entries](../guides/extending/formats.md#the-clipboard) |
| `vs.registry.font` | font families from files, folders or bytes (`vs.registry.font(path, name=None)`); `DejaVu Sans` is built in | `font_family=`; measuring, outlines and PNG, PDF and EPS text; `vs.fonts` | [Registering fonts by name](../guides/text.md#registering-fonts-by-name) |
| `vs.registry.color_space` | an `vs.types.ColorSpaceDefinition`: conversions to and from CIE XYZ (D65) and channel names (`vs.registry.color_space(name, to_xyz=, from_xyz=, channels=)`), or a 3-channel ICC profile (`profile=`) | every `space=`: `Color(..., space=)`, `color.to(name)`, `mix`, `tint`, `shade`, `convert_array`; `vs.colors.spaces` | [Your own color spaces and profiles](../guides/colors.md#your-own-color-spaces-and-profiles) |
| `vs.registry.profile` | an ICC profile: a path, bytes or `lcms2.Profile`, read on first use (`vs.registry.profile(name, profile)`) | every `profile=` and `icc=`: `Color(..., profile=)`, `color.to(profile=)`, `doc.save(..., icc=)`, PDF/X output intents; `vs.colors.profiles` | [Your own color spaces and profiles](../guides/colors.md#your-own-color-spaces-and-profiles) |

Each registry's entry-point group is `vecscript.<kind>`, singular like `vs.registry.<kind>` (`vecscript.theme`, `vecscript.format`, ...).
Component names from a package start with the package's import name (`avatar.face`); fonts take a path,
paths, or a function returning them. The {doc}`API reference <../reference/registry>` documents `Registry`
and every decorator.

## Adding a built-in

A built-in entry is registered like yours, in a module of vecscript: everything a vecscript module
registers while it is imported counts as built in. Each registry remembers the module that registered each
built-in (`registry.origins`), and a taken name's error names it.

1. Write the entry beside the others of its kind (the table below), with the house docstring and an example.
2. Put its default numbers in the package's `_constants.py`.
3. For kinds reached as attributes (`el.effect.<name>`, `el.animate.<name>`, `el.interact.<name>`), add its
   typed stand-in in `vecscript/model/elements/_accessors.py`, so editors complete it.
4. The registry's tests run over every entry; add a test of its own when it does something new.
5. Galleries and `swatches()` list it by themselves; name it in its guide when it needs words.
6. Renaming a built-in adds the old name to `registry.renamed`, so the unknown-name error names the new one.

Examples in these docs and the tests register names a built-in is unlikely to take (`ember` above); when a
new built-in wants a name an example uses, rename the example.

Where the built-ins of each registry are written, read from the registries when these docs were built:

```{registry-sources}
```
