from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from importlib import metadata
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[3]
PLUGIN = ROOT / "plugins" / "inkscape"
DRAWING = Path(__file__).parent / "data" / "drawing.svg"
SVG = "{http://www.w3.org/2000/svg}"
INX = "{http://www.inkscape.org/namespace/inkscape/extension}"
SKIPPED_FORMATS = {"svg", "svgz"}


def run(script: str, *arguments: str, drawing: Path = DRAWING) -> subprocess.CompletedProcess[bytes]:
    env = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("SVGWRITER_PYTHON", None)
    return subprocess.run([sys.executable, str(PLUGIN / script), *arguments, str(drawing)], capture_output=True,
                          env=env, check=False, timeout=120)


def element(output: bytes, element_id: str) -> ET.Element:
    root = ET.fromstring(output)
    return next(node for node in root.iter() if node.get("id") == element_id)


def choices(inx: str, param: str) -> list[str]:
    root = ET.parse(PLUGIN / inx).getroot()
    return [option.get("value", "") for option in root.iterfind(f".//{INX}param[@name='{param}']/{INX}option")]


def test_inx_files_are_wellformed() -> None:
    names = sorted(path.name for path in PLUGIN.glob("*.inx"))
    assert names == ["svgwriter_export.inx", "svgwriter_icon.inx", "svgwriter_script.inx", "svgwriter_theme.inx"]
    for path in PLUGIN.glob("*.inx"):
        root = ET.parse(path).getroot()
        command = root.find(f".//{INX}command")
        assert command is not None and command.text is not None
        script = (PLUGIN / command.text).read_text(encoding="utf-8")
        for param in root.iter(f"{INX}param"):
            if param.get("type") != "notebook":
                assert f'"--{param.get("name")}"' in script, (path.name, param.get("name"))


class TestChoices:
    def test_export_lists_every_writer(self) -> None:
        import svgwriter as svg

        assert set(choices("svgwriter_export.inx", "format")) == {"auto", *svg.formats.writers()} - SKIPPED_FORMATS

    def test_theme_lists_every_theme(self) -> None:
        import svgwriter as svg

        assert sorted(choices("svgwriter_theme.inx", "theme")) == sorted(svg.themes.list())

    def test_roles_exist_in_every_theme(self) -> None:
        import svgwriter as svg

        roles = choices("svgwriter_theme.inx", "role")
        assert roles[0] == ""
        for name in svg.themes.list():
            assert set(roles[1:]) <= set(svg.themes.get(name).roles), name

    def test_icon_lists_every_icon(self) -> None:
        import svgwriter as svg

        assert choices("svgwriter_icon.inx", "name") == [name for name in svg.icons.list() if "." in name], \
            "run: python scripts/dev.py svgwriter inkscape-menus write"


class TestScript:
    def test_code_edits_the_drawing(self) -> None:
        code = 'doc["Logo"].rotate(30)\\nfor item in selection:\\n    item.label = "picked"'
        result = run("svgwriter_script.py", f"--code={code}", "--id=box")
        assert result.returncode == 0, result.stderr
        assert element(result.stdout, "star").get("transform", "").startswith("rotate(30")
        assert element(result.stdout, "box").get("{http://www.inkscape.org/namespaces/inkscape}label") == "picked"
        assert b"ns0:" not in result.stdout

    def test_ordinary_scripts_and_animation(self, tmp_path: Path) -> None:
        script = tmp_path / "title.py"
        script.write_text(
            'doc.text("Hello", x=20, y=20, id="title", font_size=8)\n'
            'doc["title"].animate.typewriter(duration=2)\n'
            "def ring(count):\n"
            "    for k in range(count):\n"
            "        doc.circle(100 + 30 * math.cos(k), 50 + 30 * math.sin(k), 2)\n"
            "ring(4)\n", encoding="utf-8")
        result = run("svgwriter_script.py", f"--script={script}")
        assert result.returncode == 0, result.stderr
        root = ET.fromstring(result.stdout)
        assert root.find(f".//{SVG}set") is not None
        assert len(root.findall(f".//{SVG}circle")) == 4

    def test_missing_font_family_warns(self) -> None:
        code = 'label = doc.text("Hi", x=0, y=10, font_family="Zz No Such Family")\\nassert not label.bbox.empty'
        result = run("svgwriter_script.py", f"--code={code}")
        assert result.returncode == 0, result.stderr
        assert b"Zz No Such Family" in result.stdout
        assert b"Warning:" in result.stderr and b"not found" in result.stderr

    def test_error_reports_line(self) -> None:
        result = run("svgwriter_script.py", '--code=x = 1\\ndoc["nothing"]')
        assert result.returncode == 1
        assert b"Line 2" in result.stderr and b"KeyError" in result.stderr

    def test_syntax_error_reports_line(self) -> None:
        result = run("svgwriter_script.py", "--code=x = (")
        assert result.returncode == 1 and b"Line 1" in result.stderr


class TestExport:
    @pytest.mark.parametrize("extension", ["tikz", "gcode"])
    def test_formats(self, tmp_path: Path, extension: str) -> None:
        target = tmp_path / f"out.{extension}"
        result = run("svgwriter_export.py", f"--file={target}")
        assert result.returncode == 0, result.stderr
        assert target.stat().st_size > 0 and ET.fromstring(result.stdout) is not None

    def test_options_and_format(self, tmp_path: Path) -> None:
        target = tmp_path / "picture.bin"
        result = run("svgwriter_export.py", f"--file={target}", "--format=png", "--options=dpi=48")
        assert result.returncode == 0, result.stderr
        assert int.from_bytes(target.read_bytes()[16:20], "big") == 378

    def test_unknown_extension(self, tmp_path: Path) -> None:
        result = run("svgwriter_export.py", f"--file={tmp_path / 'a.xyz'}")
        assert result.returncode == 1 and b"could not save" in result.stderr

    def test_no_file(self) -> None:
        result = run("svgwriter_export.py", "--format=pdf")
        assert result.returncode == 1 and b"Save as" in result.stderr

    def test_wrong_option_lists_the_names(self, tmp_path: Path) -> None:
        result = run("svgwriter_export.py", f"--file={tmp_path / 'a.png'}", "--options=bogus=1")
        assert result.returncode == 1 and b"dpi" in result.stderr


class TestTheme:
    def test_role_and_theme(self) -> None:
        result = run("svgwriter_theme.py", "--theme=default", "--color-scheme=dark", "--role=accent", "--id=box")
        assert result.returncode == 0, result.stderr
        assert element(result.stdout, "box").get("class") == "role-accent"
        assert b".role-accent" in result.stdout

    def test_no_role_keeps_roles(self) -> None:
        result = run("svgwriter_theme.py", "--theme=sketch", "--role=", "--id=box")
        assert result.returncode == 0, result.stderr
        assert element(result.stdout, "box").get("class") is None

    def test_unknown_role(self) -> None:
        result = run("svgwriter_theme.py", "--role=nope", "--id=box")
        assert result.returncode == 1 and b"no role 'nope'" in result.stderr


class TestIcon:
    def test_centered_on_selection(self) -> None:
        result = run("svgwriter_icon.py", "--name=weather.rain", "--size=20", "--color=4278190335", "--filled=true",
                     "--id=box")
        assert result.returncode == 0, result.stderr
        icon = next(node for node in ET.fromstring(result.stdout).iter(f"{SVG}g")
                    if node.get("{http://www.inkscape.org/namespaces/inkscape}label") == "weather.rain")
        assert icon.get("transform") == "translate(90 15)"
        assert icon.get("color") == "#ff0000" and icon.get("opacity") is None

    def test_centered_on_page(self, tmp_path: Path) -> None:
        drawing = tmp_path / "page.svg"
        drawing.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 60"/>', encoding="utf-8")
        result = run("svgwriter_icon.py", "--name=ui.bell", "--color=255", "--filled=false", drawing=drawing)
        assert result.returncode == 0, result.stderr
        icon = ET.fromstring(result.stdout).find(f"{SVG}g")
        assert icon is not None and icon.get("transform") == "translate(38 18)"

    def test_translucent_color(self) -> None:
        result = run("svgwriter_icon.py", "--name=ui.bell", "--color=0x00ff0080")
        assert result.returncode == 0, result.stderr
        assert b'opacity="0.502"' in result.stdout

    @pytest.mark.parametrize(("arguments", "message"), [(("--name=nope",), b"nope"), (("--size=0",), b"Size")])
    def test_errors(self, arguments: tuple[str, ...], message: bytes) -> None:
        result = run("svgwriter_icon.py", *arguments)
        assert result.returncode == 1 and message in result.stderr


def test_missing_svgwriter_explains_the_fix(tmp_path: Path) -> None:
    env = {key: value for key, value in os.environ.items() if key not in {"PYTHONPATH", "SVGWRITER_PYTHON"}}
    result = subprocess.run([sys.executable, "-S", str(PLUGIN / "svgwriter_script.py"), str(DRAWING)],
                            capture_output=True, env=env, cwd=tmp_path, check=False, timeout=120)
    assert result.returncode == 1
    assert b"SVGWRITER_PYTHON" in result.stderr and b"pysvgwriter" in result.stderr


def test_relaunches_with_svgwriter_python(tmp_path: Path) -> None:
    env = {key: value for key, value in os.environ.items() if key not in {"PYTHONPATH", "SVGWRITER_RELAUNCHED"}}
    env["SVGWRITER_PYTHON"] = sys.executable
    result = subprocess.run([sys.executable, "-S", str(PLUGIN / "svgwriter_script.py"), "--code=doc.circle(1, 1, 1)",
                             str(DRAWING)], capture_output=True, env=env, cwd=tmp_path, check=False, timeout=120)
    assert result.returncode == 0, result.stderr
    assert ET.fromstring(result.stdout).find(f".//{SVG}circle") is not None


def _extension() -> ModuleType:
    spec = importlib.util.spec_from_file_location("_svgwriter_extension_test", PLUGIN / "svgwriter_extension.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_requirements_of_this_install_are_found() -> None:
    assert _extension().missing_requirements() == []


def test_missing_requirements_name_the_packages(monkeypatch: pytest.MonkeyPatch) -> None:
    extension = _extension()
    monkeypatch.setattr(metadata, "requires", lambda name: ["numpy>=1.24", "surely-not-installed-pkg>=1",
                                                            'python-pptx>=1.0; extra == "office"'])
    assert extension.missing_requirements() == ["surely-not-installed-pkg"]


def test_missing_requirements_relaunch_with_svgwriter_python(monkeypatch: pytest.MonkeyPatch) -> None:
    extension = _extension()
    calls: list[list[str]] = []
    monkeypatch.setattr(extension, "missing_requirements", lambda: ["numpy"])
    monkeypatch.setattr(extension.subprocess, "run",
                        lambda command, **_: calls.append(command) or subprocess.CompletedProcess(command, 0))
    monkeypatch.setenv("SVGWRITER_PYTHON", sys.executable)
    monkeypatch.delenv("SVGWRITER_RELAUNCHED", raising=False)
    with pytest.raises(SystemExit) as stopped:
        extension.require_svgwriter()
    assert stopped.value.code == 0 and calls and calls[0][0] == sys.executable


def test_missing_requirements_explain_the_fix(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    extension = _extension()
    monkeypatch.setattr(extension, "missing_requirements", lambda: ["numpy", "uharfbuzz"])
    monkeypatch.delenv("SVGWRITER_PYTHON", raising=False)
    with pytest.raises(SystemExit):
        extension.require_svgwriter()
    message = capsys.readouterr().err
    assert "numpy, uharfbuzz" in message and "pip install --upgrade pysvgwriter" in message
