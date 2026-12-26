# Registries

Everything svgwriter looks up by name lives in a registry, `svg.registry.<kind>`: formats, themes,
components, filters, effects and the rest. The built-in entries and yours sit side by side, so an entry you
add shows up everywhere a built-in one does, by its name. The {doc}`extending guides <../guides/extending/index>`
walk through writing entries of each kind; this page is the map.

## List what is there

Every registry has `list()`, built-in names first, and `get(name)`:

```python
import svgwriter as svg

print(svg.registry.theme.list()[:3])
print(len(svg.registry.format.list()), "formats")
print(svg.registry.filter.get("glow"))
```

The catalogs you browse (`svg.themes`, `svg.formats`, `svg.filters`, `svg.effects`, `svg.components`,
...) look entries up in the same registries, so `svg.themes.list()` and `svg.registry.theme.list()` agree.
`svg.registry.list()` names every kind, and `getattr(svg.registry, kind)` is the registry of a kind held in a variable. From the command line,
`svgwriter shapes`, `svgwriter sizes` and `svgwriter presets` list three of them ({doc}`cli`).

## Add an entry

| Call | Does |
| --- | --- |
| `@registry.register`, `@registry.register(name=..., replace=True)`, `registry.register(item)` | adds an entry, under its own name unless `name=` is given (`@registry` alone works too) |
| `registry.list()` | every name, built-in ones first |
| `registry.get(name)` | the entry; an unknown name raises `svg.errors.UnknownNameError` suggesting the closest names and what adds one |
| `registry.unregister(name)` | removes an entry you added; a built-in you replaced comes back |

```python
@svg.registry.effect
def ember(element: svg.Element, *, color: str = "#f97316") -> None:
    element.filter = svg.filters.glow(3, color=color)


svg.Document(60, 60).circle(30, 30, 20).effect.ember()
svg.registry.effect.unregister("ember")
```

A taken name raises `ValueError` naming the function or module that owns it, built-ins included;
`replace=True` replaces one on purpose. `svg.errors.UnknownNameError` is a `KeyError` and a `ValueError`, and every lookup raises it with one
message, whether by call or attribute; read as an attribute it is the `svg.errors.UnknownMemberError` subclass,
also an `AttributeError`, so `hasattr` works while a property that looks a name up never hides the error:
`el.effect.neonn` and `el.effect("neonn")` both say
`unknown effect 'neonn'; did you mean 'neon'? (svg.registry.effect adds one)`.

A package adds entries for everyone who installs it through entry points in the group
`svgwriter.<kind>`; see {doc}`../guides/extending/packages`. The kind is singular on purpose, matching
`svg.registry.<kind>` (`svgwriter.theme`, `svgwriter.format`), while the catalogs you browse are plural
(`svg.themes`, `svg.formats`).

## Every registry

The kinds come in four groups, and `svg.registry.list(tag)` lists one (`svg.registry.list("presets")`);
access stays flat (`svg.registry.gradient`). The Guide column links to the section that shows each registry in use.

**Components** (`"components"`): things that reopen as themselves.

| Registry | An entry is | Shows up in | Guide |
| --- | --- | --- | --- |
| `svg.registry.component` | an element class or function saved with its arguments and rebuilt on opening (`@svg.component`) | `svg.components`, the mockups (`svg.mockups.Phone`, `Tablet`, `Laptop`, `Browser`, `Window`, `Editor`, `Terminal`), `svg.CodeBlock`, reopened files | [Components from packages](../guides/components.md#components-from-packages), [Mockups of your own](../guides/mockups.md#saving-and-your-own-mockups) |
| `svg.registry.icon` | a function drawing on the 24-unit grid, returning its parts by name (`filled=` for a solid variant) | `svg.icon(name)`, `svg.icons` | [Your own icon](../guides/icons.md#your-own-icon) |

**Presets** (`"presets"`): ready-made pieces and looks.

| Registry | An entry is | Shows up in | Guide |
| --- | --- | --- | --- |
| `svg.registry.shape` | a function returning an element | `svg.registry.shape.get(name)`, `svgwriter shapes`, `svgwriter draw` | [Shapes](../guides/paths.md#several-shapes-in-one-path) |
| `svg.registry.callout` | `outline(box, tail, radius)` returning a path | `svg.Callout(shape=name)`, `svg.paths.callout(shape=name)`, `svg.callouts` | [Callouts](../guides/layout.md#callouts) |
| `svg.registry.pattern` | a function returning an `svg.Pattern` | `svg.patterns.<name>()`, `fill=` | [Your own pattern](../guides/presets.md#your-own-pattern) |
| `svg.registry.gradient` | a function returning a gradient | `svg.gradients.<name>()`, `fill=` | [Your own gradient](../guides/presets.md#your-own-gradient) |
| `svg.registry.marker` | a function returning an `svg.Marker` | `svg.markers.<name>()`, `marker_end=` | [Your own marker](../guides/presets.md#your-own-marker) |
| `svg.registry.colormap` | an `svg.colors.Colormap`: colors at stops, blended in a color space (`svg.registry.colormap(colormap, name=)`); the built-in colormaps (`viridis`, `turbo`, ...) | `svg.batch.colormap(name, values)`, `svg.charts.ColorBar`, `svg.charts.Scatter(colormap=)`, `svg.gradients.blend(colormap)`; `svg.colors.colormaps` | [Colormaps](../guides/colors.md#colormaps) |
| `svg.registry.size` | a page size (`svg.registry.size(name, width, height)`) | `Document(size=name)`, `svg.sizes`, `svgwriter sizes` | [Page sizes](../guides/export.md#page-sizes) |
| `svg.registry.theme` | an `svg.Theme` | `Document(theme=name)`, `svg.themes` | [Your own theme](../guides/custom-themes.md#your-own-theme) |
| `svg.registry.shape3d` | a function returning a 3D mesh (`box`, `sphere`, `plane`, `surface`, `prism`, `extrude`, `text`, `cylinder`, `cone`, `pyramid`, `torus`, `capsule`) | `svg.scene3d.<name>()`, saved views, `svg.shapes3d` | [Meshes](../guides/3d.md#meshes) |
| `svg.registry.material` | a material class (`flat`, `lambert`), or a function returning a material (`clay`, `plastic`, `glass`...) | `material="name"` on meshes, saved views, `svg.scene3d.materials` | [Materials](../guides/3d.md#materials) |
| `svg.registry.project_preset` | an `svg.Project.Preset` starter folder | `svgwriter new --preset`, `svg.Project.presets` | [Presets](../guides/projects.md#presets) |

**Effects** (`"effects"`): what changes, moves and blends them.

| Registry | An entry is | Shows up in | Guide |
| --- | --- | --- | --- |
| `svg.registry.filter` | a function returning an `svg.Filter` | `svg.filters.<name>()`, `filter=` | [Your own filter](../guides/filters.md#your-own-filter) |
| `svg.registry.effect` | `f(element, *, option=default)` styling any element | `el.effect.<name>()`, `el.effect(name)`, `svg.effects` | [Your own effect](../guides/presets.md#your-own-effect) |
| `svg.registry.path_effect` | `f(data, *, option=default) -> PathData`; `fills=True` for outlines to fill, `sample={...}` for its preview | `el.path_effect(name)`, `svg.path_effects` | [Path effects](../guides/paths.md#path-effects) |
| `svg.registry.animation` | a keyframe animation `f(motion, *, option=default) -> Motion`, or with `per_frame=True` a per-frame one `f(element, seconds, *, option=default)` | `el.animate.<name>()`, `svg.animations` | [Presets of your own](../guides/animation.md#presets-of-your-own) |
| `svg.registry.event` | an `svg.types.Event`: a name and the SVG 1.1 event it starts on (`svg.registry.event(name, svg_event="mousedown")`) | `el.animate.on(name)`, `svg.events` | [Started by a click or hover](../guides/animation.md#started-by-a-click-or-hover) |
| `svg.registry.interaction` | `f(element, *, option=default)` making an element respond to the pointer | `el.interact.<name>()`, `svg.interactions` | [Started by a click or hover](../guides/animation.md#started-by-a-click-or-hover) |
| `svg.registry.interpolator` | `f(a, b, t) -> value` for a `kind=` (a class) or `attribute=` (names) | `svg.ops.interpolate`, `el.animate.tween`, morphs, `svg.interpolators` | [Tweening and morphing](../guides/animation.md#tweening-and-morphing) |

**Platform** (`"platform"`): files, objects, fonts, color, rendering and video.

| Registry | An entry is | Shows up in | Guide |
| --- | --- | --- | --- |
| `svg.registry.format` | an `svg.formats.Format` subclass (the class line registers it) | `doc.save("x.ext")`, `Document.open`, `svg.formats` | [Your own formats](../guides/export.md#your-own-formats) |
| `svg.registry.mesh_format` | an `svg.scene3d.MeshFormat` subclass: a 3D model file format with its extensions, `recognizes`, `read` and `write` (`@svg.registry.mesh_format(name=)`); the built-in `glb`, `gltf`, `obj`, `stl`, `ply` and `off` | `svg.scene3d.load(path)`, `node.save(path)`, `node.export(name)`, `svg.scene3d.formats` | [Model files](../guides/3d.md#model-files) |
| `svg.registry.converter` | an `svg.formats.Converter` subclass, for Python objects you don't own | `doc.add(obj)`, `svg.Document.from_object(obj)`, `doc.to_object(name)`, `doc.draw_on(target)`, `svg.converters` | [Your own classes](../guides/python-objects.md#your-own-classes) |
| `svg.registry.renderer` | `f(document, seconds)` returning PNG bytes or an RGBA array | `svgwriter animate --renderer`, `svg.renderers` | [Renderers](../guides/extending/formats.md#renderers) |
| `svg.registry.renderer3d` | `f(job)` turning an `svg.scene3d.renderers.RenderJob` (world, camera, size, options) into an `svg.scene3d.renderers.RenderResult` (the view's children); the built-in `vector` and `raster` | `View3D(renderer=name)`, saved views, `svg.scene3d.renderers` | [Renderers](../guides/3d.md#renderers) |
| `svg.registry.video_backend` | an `svg.video.VideoBackend`: a way to write frames into video files, read them back, or both, for the suffixes it names (`svg.registry.video_backend.register(backend)`); the built-in `ffmpeg`, `pyav`, `webcodecs` and `builtin` | every `encoder=` and `decoder=`: `doc.save("x.mp4")`, `to_video()`, `svg.video.Footage`; `svg.video.backends`, `svgwriter doctor` | [Choosing a video backend](../guides/scenes-and-video.md#choosing-a-video-backend) |
| `svg.registry.clipboard_format` | an `svg.clipboard.ClipboardFormat`: a MIME type and its names on Windows, macOS and Linux, filled by the Format with that MIME type, by a Format in another envelope (`format=`, `options=`, `wrap=`, `unwrap=`) or by a writer and reader of its own (`write=`, `read=`); `platforms=()` for entries written only when named, such as the Excalidraw and draw.io data that share the plain-text slot | `svg.clipboard.copy`, `clip.to(T)`, `svg.clipboard.known` | [Clipboard entries](../guides/extending/formats.md#the-clipboard) |
| `svg.registry.font` | font families from files, folders or bytes (`svg.registry.font(path, name=None)`); `DejaVu Sans` is built in | `font_family=`; measuring, outlines and PNG, PDF and EPS text; `svg.fonts` | [Registering fonts by name](../guides/text.md#registering-fonts-by-name) |
| `svg.registry.color_space` | an `svg.types.ColorSpaceDefinition`: conversions to and from CIE XYZ (D65) and channel names (`svg.registry.color_space(name, to_xyz=, from_xyz=, channels=)`), or a 3-channel ICC profile (`profile=`) | every `space=`: `Color(..., space=)`, `color.to(name)`, `mix`, `tint`, `shade`, `convert_array`; `svg.colors.spaces` | [Your own color spaces and profiles](../guides/colors.md#your-own-color-spaces-and-profiles) |
| `svg.registry.profile` | an ICC profile: a path, bytes or `lcms2.Profile`, read on first use (`svg.registry.profile(name, profile)`) | every `profile=` and `icc=`: `Color(..., profile=)`, `color.to(profile=)`, `doc.save(..., icc=)`, PDF/X output intents; `svg.colors.profiles` | [Your own color spaces and profiles](../guides/colors.md#your-own-color-spaces-and-profiles) |

Each registry's entry-point group is `svgwriter.<kind>`, singular like `svg.registry.<kind>` (`svgwriter.theme`, `svgwriter.format`, ...).
Component names from a package start with the package's import name (`avatar.face`); fonts take a path,
paths, or a function returning them. The {doc}`API reference <../reference/registry>` documents `Registry`
and every decorator.

## Adding a built-in

A built-in entry is registered like yours, in a module of svgwriter: everything an svgwriter module
registers while it is imported counts as built in. Each registry remembers the module that registered each
built-in (`registry.origins`), and a taken name's error names it.

1. Write the entry beside the others of its kind (the table below), with the house docstring and an example.
2. Put its default numbers in the package's `_constants.py`.
3. For kinds reached as attributes (`el.effect.<name>`, `el.animate.<name>`, `el.interact.<name>`), add its
   typed stand-in in `svgwriter/model/elements/_accessors.py`, so editors complete it.
4. The registry's tests run over every entry; add a test of its own when it does something new.
5. Galleries and `swatches()` list it by themselves; name it in its guide when it needs words.
6. Renaming a built-in adds the old name to `registry.renamed`, so the unknown-name error names the new one.

Examples in these docs and the tests register names a built-in is unlikely to take (`ember` above); when a
new built-in wants a name an example uses, rename the example.

Where the built-ins of each registry are written, read from the registries when these docs were built:

```{registry-sources}
```
