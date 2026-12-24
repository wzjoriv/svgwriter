# Project presets

A project preset is a starter folder that `svgwriter new --preset NAME` copies, so a team can start every
design from its own layout, theme and components; see {doc}`../projects` for what a project holds and the
presets that come built in. Register a folder with `svg.Project.Preset(name, description, folder)`, and
`extends=` lays it over another preset, so the folder holds only what differs:

```python
from pathlib import Path

import svgwriter as svg

folder = Path("badge-preset")
folder.mkdir(exist_ok=True)
(folder / "svgwriter.toml").write_text('[project]\nname = "{{ project_name }}"\nsize = "icon"\n'
                                       '[outputs]\nformats = ["svg", "png"]\n', encoding="utf-8")
(folder / "README.md").write_text("# {{ project_name }}\n\nStarted from the {{ preset }} preset.\n", encoding="utf-8")
svg.registry.project_preset.register(svg.Project.Preset("badge", "A 512 x 512 app icon", folder, extends="blank"))

badge = svg.Project.new("my-badge", preset="badge")      # svgwriter new my-badge --preset badge
print(sorted(path.name for path in badge.root.iterdir()))
print((badge.root / "README.md").read_text(encoding="utf-8"))
svg.registry.project_preset.unregister("badge")
```

The new project gets the `blank` preset's files (`main.py`, `theme.toml`, `components/`, ...) with the
badge's `svgwriter.toml` and `README.md` over them. In a preset folder:

- a `-tpl` suffix is dropped from file names (`main.py-tpl` becomes `main.py`), so templates are not
  importable modules while they sit in your package;
- a `dot-` prefix becomes a dot (`dot-gitignore` becomes `.gitignore`), so packaging tools keep the file;
- `{{ project_name }}` and `{{ preset }}` are replaced in text files.

The description is the line `svgwriter presets` and `svgwriter new --help` show. Registering checks that the
folder exists and that `extends` names a registered preset; a misspelled name in `svgwriter new` or
`svg.Project.new` raises `svg.errors.ProjectError` with the closest names. `svg.Project.presets.list()` lists
every preset and `svg.Project.presets.get(name)` gives one, with its `directory` and `extends`.

A package ships presets through the `svgwriter.project_preset` entry-point group, naming a `Preset` whose
folder is inside the package (see {doc}`packages`):

```toml
[project.entry-points."svgwriter.project_preset"]
badge = "my_presets:BADGE"     # BADGE = svg.Project.Preset("badge", "...", Path(__file__).parent / "badge")
```
