# Write an extension

An extension is an ordinary Python package that adds components, themes, effects, formats or any other
registry entry to vecscript. Once it is installed with pip, its entries show up in vecscript without an
import: each one is announced through an entry point in the `vecscript.<kind>` group, and vecscript loads
it the first time the name is needed.

## Layout

The package folder sits at the top of the project, next to `pyproject.toml`, the way vecscript itself is
laid out:

```text
vecscript-avatar/
├── pyproject.toml
├── avatar/
│   ├── __init__.py
│   ├── parts.py        # components
│   ├── looks.py        # a theme and an effect
│   └── formats.py      # a file format
└── tests/
    └── test_plugin.py
```

## The code

```python
# avatar/parts.py
import vecscript as vs


@vs.component("avatar.face", category="avatar", preview={"mood": "happy"})
def face(mood: str = "happy", color: str = "#fcd34d") -> vs.Group:
    """A round face; *mood* is ``"happy"`` or ``"sad"``."""
    smile = "M-8 4 Q0 12 8 4" if mood == "happy" else "M-8 8 Q0 0 8 8"
    return vs.group(vs.circle(0, 0, 20, fill=color),
                     vs.circle(-7, -5, 2.5), vs.circle(7, -5, 2.5),
                     vs.path(smile, fill="none", stroke="black", stroke_width=2))


@vs.component("avatar.badge", category="avatar", preview={"name": "Ada"})
class Badge(vs.Group):
    name: str = "Ada"

    def draw(self):
        return vs.VStack(face(), vs.TextBlock(self.name), gap=4)
```

```python
# avatar/looks.py
import vecscript as vs

theme = vs.themes.get("default").replace(name="avatar", palette={"primary": "#f59e0b"})


def blush(element: vs.Element, *, color: str = "#fda4af") -> None:
    element.filter = vs.filters.glow(2, color=color)
```

```python
# avatar/formats.py
import vecscript as vs


class Faces(vs.formats.Format, name="faces", extensions=(".faces",), binary=False):
    """One line per face: its mood."""

    def write(self, document, **options):
        return "\n".join(str(element.get("data-mood", "happy")) for element in document)
```

## Entry points

Each entry names what to load, `"module:attribute"`, or just the module for kinds that register as their
module is imported (formats register when their class is defined):

```toml
# pyproject.toml
[project]
name = "vecscript-avatar"
version = "0.1.0"
dependencies = ["vecscript"]

[build-system]
requires = ["setuptools>=64"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
include = ["avatar*"]

[project.entry-points."vecscript.component"]
"avatar.face" = "avatar.parts:face"
"avatar.badge" = "avatar.parts:Badge"

[project.entry-points."vecscript.theme"]
avatar = "avatar.looks:theme"

[project.entry-points."vecscript.effect"]
blush = "avatar.looks:blush"

[project.entry-points."vecscript.format"]
faces = "avatar.formats"
```

A function or object an entry point names is registered under the entry point's name when loading it
registered nothing; a module that registers its own entries (decorated components, `Format` classes) is
just imported. The other kinds (`shape`, `pattern`, `filter`, `animation`, `renderer`, ...) work the same
way; {doc}`../../development/registries` lists every registry, and each one's group is
`vecscript.<kind>`.

## When entries load

Entry points load the first time a registry is listed or asked for a name it does not have, so they
cost nothing until then, and a built-in lookup such as `vs.themes.get("default").dark` never loads them. A plugin
that fails to import is reported once as a `RuntimeWarning` naming the entry point, and the rest of
vecscript keeps working.

A package with a command line of its own ships it as its own console script
(`[project.scripts]`); the `vecscript` command keeps to vecscript's commands.

## A test

Check that the installed package's entries load through vecscript, the way a user meets them, and that a
component survives a save:

```python
# tests/test_plugin.py
import vecscript as vs


def test_components_load():
    assert {"avatar.face", "avatar.badge"} <= set(vs.components.list("avatar"))
    face = vs.components.get("avatar.face")
    doc = vs.Document(60, 60)
    doc.add(face("sad")).translate(30, 30)
    again = vs.Document.from_string(doc.to_string())
    assert again.to_string() == doc.to_string()


def test_theme_and_effect_load():
    assert "avatar" in vs.themes and "blush" in vs.registry.effect.list()
```

Run it after `pip install -e .`, so the entry points are installed.

## Naming rules

- **Components** are saved in files under their name, so names from packages must not clash: every
  component name an entry point brings in starts with the package's import name and a dot (`avatar.face`,
  `avatar.badge`). A name without the prefix is skipped with a warning. Leaving the name out also works:
  the module path (`avatar.parts.face`) already starts with the prefix. Once files are saved with a name,
  keep it: renaming opens older files as plain SVG.
- **Themes, effects, shapes and other presets** are used as attributes (`el.effect.blush()`), so their
  names are short identifiers. Pick distinctive ones; a name another package or vecscript already uses is
  not replaced, and loading it warns naming the owner.
- **Formats** are named by their class line; give them their own extensions.
- **The package** is named for what it adds (`vecscript-avatar` on PyPI, `avatar` to import).

When a file uses components from a package that is not installed, it still opens: every component draws as
the plain SVG it saved, and a `vs.errors.ComponentWarning` names the missing package.
