# API policy

The rules every public name follows. They describe the precedent the code already has, so new names comply
on arrival.

## Naming

- **Words.** Full English words; abbreviations only where they are the established spelling (`bbox`, `rgb`,
  `id`, `svg`, `pptx`, `dpi`, `url`, `iri`). `snake_case` for functions, methods, properties and modules,
  `PascalCase` for classes, `UPPER_CASE` for constants. Common spellings stay short (`svg.mm`, `el.t`).
- **Property or method.** A property for a side-effect-free value with no arguments (`length`, `bbox`,
  `position`); a method for anything that takes arguments or may fail (`rasterize()`, `stroked()`). A
  property may do real work when it is cached and invalidated on change (`exact_bbox`).
- **Coordinates.** Properties and probes work in parent coordinates (`bbox`, `position`, `at`); the `local_`
  prefix means the element's own coordinates. Geometry attributes (`cx`, `width`) are always local.
- **Boxes.** Every box is named `[space_][kind_]bbox`. Space: none is the parent's coordinates, `local_` the
  element's own coordinates before its transform. Kind: none is the geometry, `visual_` what is painted
  (stroke, markers, filter effects), `exact_` the tight outline from the curves. All four (`bbox`,
  `local_bbox`, `visual_bbox`, `exact_bbox`) are properties, kept per element until anything changes;
  `svg.ops.exact_bbox(item)` is the function form. Text adds `local_visible_bbox` (own coordinates, only characters not hidden), cached the same way.
- **Collections.** Plural module names for catalogues (`svg.paths`, `svg.gradients`, `svg.themes`); inside
  them, don't repeat the module name (`svg.graphs.draw`, not `draw_graph`).
- **Preset names** name the look, so adjectives are fine (`"dashed"`, `"rounded"`).

## Mutating or returning a new object

Most methods return a new element and leave the original untouched, like `numpy.round` or `str.strip`.
A closed, documented set mutates in place and returns `self` for chaining:

- transforms: `translate`, `rotate`, `scale`, `skew`, `flip_x`, `flip_y`, `apply`, `reset`;
- placement: `place`, `align`, the `anchor` and `position` setters;
- drawing order: `to_front`, `to_back`, `bring_forward`, `send_backward`, `swap`, `group.sort`;
- attribute and style setters: `set`, `update`, `add_class`, `as_role`, `effect`, `clip`, `unclip`;
- path drawing on `Path` and `PathBuilder`: `move_to`, `line_to`, `curve_to`, `quad_to`, `arc_to`, `close`;
- in-place operators (`+=`, `|=`, ...).

Adding a method to this set is a policy decision, not a naming choice.

Methods that return a new element are named as follows:

- **The plain verb**: `roughen`, `taper`, `round_corners`, `simplify`, `dash`, `stamp`, `union`, `clone`.
- **The past participle only where the plain verb is already an attribute name**: `stroked` (`stroke` is the
  paint attribute), `transformed` (`transform` is the attribute). A value type's method may mirror such an
  element or ops name when it means the same thing (`PathData.transformed`).
- **`with_<field>()`** is the copy-with-change spelling for immutable values.
- **Adjectives are not verb results.** Names such as `faded`, `frosted`, `embossed`, `computed`, `specified`
  and `registered` describe a state, so the verb rule does not apply to them.
- **`to_<type>()`** converts to another type (`to_path`, `to_image`, `to_matrix`).
- **`as_<type>(value)`** is a module-level coercion that returns the value unchanged when it already has the
  type (`as_color`, `as_transform`), like `np.asarray`. `el.as_role` is the one method with the prefix.
- **`from_<x>()`** classmethods are alternative constructors (`Rect.from_corners`, `Matrix.from_array`).

An element method and its `svg.ops` function share one name and meaning (`el.stroked()` and
`svg.ops.stroked(item)`); ops take the item first and return path data or arrays.

## Positions along a path

`*_at(t)` takes a 0 to 1 fraction and `*_at_length(d)` a distance in user units; every probe has both
forms. The point probe has an empty prefix: `at(t)` and `at_length(d)`, next to `tangent_at` and `normal_at`.

## Inputs and keywords

- Flexible inputs are typed with the aliases in `svg.types` (`PointLike`, `ColorLike`, `LengthLike`, ...);
  where the result type depends on the input form, `typing.overload` sets say so.
- Never `*args` for coordinates; `*args` is for repeated values such as dash intervals. Lengths accept
  numbers (user units) or unit values (`3 * svg.mm`); angles are in degrees.
- Options are keyword-only. Keyword names are SVG/CSS attribute names in snake_case (`stroke_width`), and
  dashed spellings are accepted where precedent exists. Choice strings are `Literal` types and accept `-`
  or `_`. A Python-keyword clash takes a trailing underscore (`class_`, `in_`).

## Extending

Every extension point is a `Registry` reached as `svg.registry.<kind>`, with the entry-point group
`svgwriter.<kind>`. Register with `@svg.registry.<kind>` or `svg.registry.<kind>(item, name=...)`; formats
register by subclassing `Format`, and components (`svg.registry.component`) with `@svg.component` on an
element class or a function (any element subclass still saves and reopens as itself, unlisted). There are no ad-hoc `register_x` functions. The plural catalogues
(`svg.filters`, `svg.effects`, `svg.themes`, ...) are for browsing, registries for extending. See
{doc}`../explanation/architecture`.

## Aliases and renames

Aliases exist only for spellings users will genuinely expect (`svg.circle` for `svg.Circle`, `copy` for
`clone`), never to keep an old name alive.

Before 3.0 a breaking rename is allowed only when a name breaks this policy, it happens outright with no
alias, and it is listed in the release notes. From 3.0:

- The default is additive change: new functions, new keyword-only parameters with defaults, new preset kinds
  and entries, new formats.
- A rename keeps the old name for one minor release with a `DeprecationWarning` naming the new one, then
  removes it. Input-spelling aliases (`-` and `_`, unit spellings) are always allowed.
- A breaking change in a minor release needs a clear reason (a policy violation found late, a real UX
  problem, a bug in the API shape) and is listed in the release notes. Bigger reshapes wait for 4.0.
- Names starting with `_` are private and may change at any time.
