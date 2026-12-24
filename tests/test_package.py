from __future__ import annotations

import importlib
import os
import pkgutil
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import tomlkit

import svgwriter as svg
from svgwriter.__main__ import main
from svgwriter._internal import _numbers
from svgwriter._internal._ids import IdFactory
from svgwriter._internal._registry import Registry, chainable
from svgwriter._internal._sentinels import MISSING, MissingType

from .conftest import ROOT, wellformed


def test_metadata() -> None:
    assert svg.__author__ == "Josue N Rivera"
    assert svg.__version__.count(".") == 2


def test_all_names_resolve() -> None:
    for module_name in ("svgwriter", "svgwriter.model.elements", "svgwriter.formats.io", "svgwriter.model.attributes", "svgwriter.model.pathdata", "svgwriter.formats.export", "svgwriter.model.transform", "svgwriter.model.color", "svgwriter.library.paths", "svgwriter.model.theme", "svgwriter.model.elements.filters", "svgwriter.model.elements.structure", "svgwriter.model.elements.shapes", "svgwriter._aliases", "svgwriter.ops", "svgwriter.motion.video", "svgwriter.tools.cli", "svgwriter.library.registry", "svgwriter.tools.project", "svgwriter.tools.widgets"):
        module = importlib.import_module(module_name)
        for name in module.__all__:
            assert getattr(module, name) is not None, f"{module_name}.{name}"


def test_lazy_module_getattr() -> None:
    import svgwriter.formats.io as io_pkg

    assert "latex" in dir(svg) and callable(svg.latex)
    assert callable(io_pkg.parse) and callable(io_pkg.parse_file)
    with pytest.raises(AttributeError):
        _ = svg.does_not_exist  # type: ignore[attr-defined]
    with pytest.raises(AttributeError):
        _ = io_pkg.nothing  # type: ignore[attr-defined]


def _bare_import(check: str) -> str:
    code = f"import sys; before = set(sys.modules); import svgwriter; {check}"
    return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout


IMPORT_BUDGET = 360
"""Ceiling on the non-standard-library modules ``import svgwriter`` loads (334 today: no numpy, text, animation,
layout or themes), so heavy imports do not creep back in. Standard-library modules are left out: which of them the
interpreter loads at startup changes between Python versions."""


def test_bare_import_skips_heavy_modules() -> None:
    heavy = ("svgwriter.library.scene3d", "svgwriter.library.math", "svgwriter.library.charts", "svgwriter.ops",
             "svgwriter.motion.video", "svgwriter.tools.widgets", "skia", "numpy", "svgwriter.model.elements.text",
             "svgwriter.model.elements.animation", "svgwriter.model.elements._motion", "svgwriter.model.layout",
             "svgwriter.model.theme", "svgwriter.model.batch", "svgwriter.types", "subprocess",
             "svgwriter.library.geo", "osmnx", "geopandas", "pyproj", "shapely")
    assert _bare_import(f"print([name for name in {heavy!r} if name in sys.modules])").strip() == "[]"


def test_parsing_loads_lazy_element_classes() -> None:
    text = ('<svg xmlns="http://www.w3.org/2000/svg"><text>a<tspan>b</tspan></text>'
            '<animateMotion><mpath/></animateMotion><set/><font-face/></svg>')
    found = _bare_import(f"root = svgwriter.io.parse({text!r}); print([type(e).__name__ for e in root.iter()])")
    assert found.strip() == "['Svg', 'Text', 'TSpan', 'AnimateMotion', 'MPath', 'Set', 'FontFace']"


def test_lazy_tags_name_every_lazy_class() -> None:
    from svgwriter.model.elements.core._constants import LAZY_TAGS

    packages = tuple(set(LAZY_TAGS.values()))
    lazy = {tag: cls.__module__.rpartition(".")[0] for tag, cls in svg.Element.registered().items()
            if cls.__module__.startswith(packages)}
    assert lazy == LAZY_TAGS


def test_import_budget() -> None:
    count = int(_bare_import("print(len([name for name in set(sys.modules) - before "
                             "if name.partition('.')[0] not in sys.stdlib_module_names]))"))
    assert count <= IMPORT_BUDGET, f"import svgwriter loads {count} non-stdlib modules (budget {IMPORT_BUDGET})"


def test_lazy_names_listed_and_resolved() -> None:
    lazy = ("math", "scene3d", "charts", "geo", "graphs", "ops", "video", "Video", "renderers",
            "Typeface", "Project", "widgets", "path_effects", "control", "sweep")
    assert set(lazy) <= set(dir(svg))
    assert all(getattr(svg, name) is not None for name in lazy)
    assert callable(svg.ops.wireframe) and callable(svg.ops.interpolate) and "union" in dir(svg.ops)


@pytest.mark.parametrize(("guess", "hint"), [("parse", "Document.from_string"), ("write", "doc.save"),
                                             ("export", "doc.export"), ("load", "Document.open")])
def test_one_way_in_and_out_hints(guess: str, hint: str) -> None:
    with pytest.raises(AttributeError, match=hint):
        getattr(svg, guess)


def test_sentinel() -> None:
    assert not MISSING
    assert repr(MISSING) == "MISSING"
    assert isinstance(MISSING, MissingType)


def test_registry_and_chainable() -> None:
    reg: Registry[int] = Registry("number")
    reg.register(1, name="one")
    assert reg.get("one") == 1 and list(reg) == ["one"]

    class Counter:
        def __init__(self) -> None:
            self.n = 0

        @chainable
        def bump(self, by: int = 1) -> None:
            self.n += by

    assert Counter().bump().bump(2).n == 3
    assert Counter.bump.__name__ == "bump"


def test_id_factory() -> None:
    ids = IdFactory()
    assert [ids("a"), ids("a"), ids("b")] == ["a1", "a2", "b1"]
    ids.reset()
    assert ids("a") == "a1"


DEVELOPER_EXTRAS = frozenset({"full", "test", "docs", "dev"})
"""Extras for working on svgwriter, or bundles of the others; full leaves these out."""

def test_full_installs_every_user_extra() -> None:
    extras = tomlkit.parse((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["optional-dependencies"]
    bundled = re.fullmatch(r"pysvgwriter\[(.+)\]", str(extras["full"][0]))
    assert bundled is not None and len(extras["full"]) == 1
    assert sorted(bundled.group(1).split(",")) == sorted(set(extras) - DEVELOPER_EXTRAS)


def test_py_typed_marker_ships() -> None:
    assert (ROOT / "svgwriter" / "py.typed").exists()
    assert "py.typed" in (ROOT / "pyproject.toml").read_text(encoding="utf-8")


def test_format_number() -> None:
    assert _numbers.format_number(2.50) == "2.5" and _numbers.format_number(3.0) == "3"


class TestCli:
    def test_shapes_and_elements(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert main(["shapes"]) == 0
        assert "star" in capsys.readouterr().out
        assert main(["elements"]) == 0
        out = capsys.readouterr().out
        assert "shape: circle ellipse line path polygon polyline rect" in out

    @pytest.mark.parametrize("shape", svg.registry.shape.list())
    def test_draw(self, shape: str, capsys: pytest.CaptureFixture[str]) -> None:
        assert main(["draw", shape, "--size", "100"]) == 0
        wellformed(capsys.readouterr().out)

    def test_format_and_info(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        source = tmp_path / "in.svg"
        target = tmp_path / "out.svg"
        assert main(["draw", "star", "-o", str(source)]) == 0
        assert main(["format", str(source), "--compact", "--precision", "1", "-o", str(target)]) == 0
        assert target.read_text(encoding="utf-8").count("\n") == 1
        assert main(["info", str(target)]) == 0
        out = capsys.readouterr().out
        assert "polygon" in out and "svg" in out

    def test_module_entry_point(self) -> None:
        result = subprocess.run([sys.executable, "-m", "svgwriter", "--version"], cwd=ROOT, capture_output=True, text=True, check=True)
        assert svg.__version__ in result.stdout


EXAMPLES = sorted((ROOT / "tutorial").glob("*/*/*.py"))


def test_examples_exist() -> None:
    assert len(EXAMPLES) >= 3


@pytest.mark.parametrize("script", EXAMPLES, ids=lambda script: f"{script.parent.parent.name}/{script.parent.name}")
def test_lesson_folder_holds_only_its_files(script: Path) -> None:
    """A lesson keeps its inputs in assets/ and its pictures in outputs/, beside its script, notebook and README."""
    git = shutil.which("git")
    if git is None or not (ROOT / ".git").exists():
        pytest.skip("needs a git checkout")
    result = subprocess.run([git, "ls-files", "--", "."], cwd=script.parent, capture_output=True, text=True,
                            check=True)
    allowed = {script.name, script.with_suffix(".ipynb").name, "README.md"}
    stray = {name for name in result.stdout.splitlines()
             if name not in allowed and name.split("/")[0] not in ("assets", "outputs")}
    assert not stray, f"{script.parent.name}: move {sorted(stray)} into assets/"


@pytest.mark.slow
@pytest.mark.parametrize("script", EXAMPLES, ids=lambda script: f"{script.parent.parent.name}/{script.parent.name}")
def test_example_runs(script: Path, tmp_path: Path) -> None:
    if "needs ffmpeg" in script.read_text(encoding="utf-8") and shutil.which("ffmpeg") is None:
        pytest.skip("the lesson renders video, which needs ffmpeg")
    env = {**os.environ, "PYTHONPATH": str(ROOT), "SVGWRITER_HEADLESS": "1"}
    work = tmp_path / script.parent.name
    shutil.copytree(script.parent, work, ignore=shutil.ignore_patterns("*.ipynb", "__pycache__"))
    result = subprocess.run([sys.executable, script.name], cwd=work, env=env, capture_output=True, text=True)
    assert result.returncode == 0, f"{script}: {result.stderr}"
    outputs = sorted(work.glob("*.svg"))
    assert outputs, f"{script}: wrote no SVG"
    for output in outputs:
        wellformed(output.read_text(encoding="utf-8"))


DOCTEST_MODULES = sorted(
    info.name for info in pkgutil.walk_packages(svg.__path__, "svgwriter.")
    if not info.name.startswith("svgwriter.__main__")
)


@pytest.mark.parametrize("module_name", DOCTEST_MODULES)
def test_docstring_examples(module_name: str) -> None:
    import doctest

    result = doctest.testmod(importlib.import_module(module_name), optionflags=doctest.ELLIPSIS)
    assert result.failed == 0


@pytest.mark.parametrize(("name", "hint"), [("load", "svg.Document.open(path)"), ("open", "svg.Document.open(path)"),
                                            ("read", "svg.Document.open(path)"), ("save", "doc.save(path)")])
def test_loader_guesses_say_what_to_write(name: str, hint: str) -> None:
    with pytest.raises(AttributeError, match=hint.replace("(", r"\(").replace(")", r"\)")):
        getattr(svg, name)


TOP_LEVEL = """
    A Angle Animate AnimateMotion AnimateTransform BBox Callout Cascade Catalog Circle ClipPath CodeBlock Color
    Connector Defs Desc Document Ease Element Ellipse Filter FontBuilder Grid Group Guide HStack Image Layer
    Layout Length Line LinearGradient Marker Mask Matrix Matrix3D Model3D MPath Overlay PageSize Path PathData Pattern
    Pixels Point Polygon Polyline PreserveAspectRatio Project RadialGradient Rect Set Spacer Stop Style StyleTag
    Svg Symbol TSpan Text TextBlock TextPath Theme Title Transform Typeface Unit Use VStack Video ViewBox a
    angle animate animate_motion animate_transform animations batch callouts capabilities charts circle
    clip_path clipboard cm colors component components control controls converters defs deg desc drawing
    effects elements ellipse em errors events explore filter filters fonts formats geo gradients graphs
    group icon icons image inch interactions interpolators io latex length line linear_gradient marker markers mask
    math mm mockups mpath ops path path_effects paths pattern patterns percent polygon polyline pt px rad radial_gradient
    rect registry renderers scene3d set shapes3d show sizes stop style_tag svg sweep symbol text text_path
    themes title tspan turn types ui units use video widgets
""".split()
"""The public top-level names; a change here is a change to the API (see the naming policy)."""


def test_top_level_names_are_the_snapshot():
    assert dir(svg) == sorted(TOP_LEVEL)
    for name in TOP_LEVEL:
        assert getattr(svg, name) is not None


@pytest.mark.parametrize(("old", "new"), [
    ("FeGaussianBlur", "svg.elements.FeGaussianBlur"), ("AnimateColor", "svg.Animate(attribute_name='fill'"), ("Metadata", "svg.elements.Metadata"), ("BlendMode", "svg.types.BlendMode"),
    ("Scene", "svg.video.Scene"), ("Footage", "svg.video.Footage"), ("Catalogue", "svg.Catalog"),
    ("Registry", "svg.registry.Registry"), ("Format", "svg.formats.Format"), ("color", "svg.Color"),
])
def test_former_top_level_names_name_their_new_home(old, new):
    with pytest.raises(AttributeError, match=re.escape(new)):
        getattr(svg, old)


@pytest.mark.parametrize(("module", "old", "new"), [
    ("colors", "Ramp", "svg.colors.Colormap"), ("colors", "ramps", "svg.colors.colormaps"),
    ("registry", "ramp", "svg.registry.colormap"),
])
def test_former_ramp_names_name_the_colormap(module, old, new):
    with pytest.raises(AttributeError, match=re.escape(new)):
        getattr(getattr(svg, module), old)


def test_messages_name_the_current_spelling_without_history() -> None:
    import pathlib
    import re

    root = pathlib.Path(svg.__file__).parent
    found = [f"{path.relative_to(root)}:{number}" for path in root.rglob("*.py")
             for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
             if re.search(r"\bformerly\b|\(the former ", line)]
    assert not found
