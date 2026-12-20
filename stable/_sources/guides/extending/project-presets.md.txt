# Project presets

A project preset is a starter folder that `svgwriter new --preset NAME` copies; see
{doc}`../projects` for what a project holds.

```python
from pathlib import Path

import svgwriter as svg

folder = Path("badge-preset")
folder.mkdir(exist_ok=True)
(folder / "README.md").write_text("# {{ project_name }}\n", encoding="utf-8")
svg.registry.project_preset.register(svg.Project.Preset("badge", "A round badge", folder, extends="blank"))
print("badge" in svg.Project.presets.list())
svg.registry.project_preset.unregister("badge")
```

