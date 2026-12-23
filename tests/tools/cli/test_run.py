from __future__ import annotations

import base64
import json
import sys
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner

from svgwriter.tools.cli import app, main
from svgwriter.tools.cli._run import run_script, split_target

DRAWING = """import warnings
import svgwriter as svg
doc = svg.Document(40, 40)
doc.circle(20, 20, 10, fill="gold")
print("drawn")
warnings.warn("careful")
if __name__ == "__main__":
    doc.save("never.svg")
"""

REPORT_KEYS = {"schema", "ok", "script", "outputs", "warnings", "stdout"}
ERROR_KEYS = {"type", "message", "file", "line", "column", "traceback"}
WARNING_KEYS = {"type", "message", "file", "line"}


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture
def script(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "card.py"
    path.write_text(DRAWING, encoding="utf-8")
    return path


def _report(runner: CliRunner, *arguments: str, stdin: str | None = None) -> tuple[int, dict[str, Any]]:
    result = runner.invoke(app, ["run", *arguments, "--json"], input=stdin)
    return result.exit_code, json.loads(result.stdout)


def test_success_writes_svg_to_stdout_and_skips_main_guard(runner: CliRunner, script: Path) -> None:
    result = runner.invoke(app, ["run", str(script)])
    assert result.exit_code == 0
    assert result.stdout.startswith("<?xml") and "<circle" in result.stdout
    assert "drawn" in result.stderr and "card.py:6: Warning: careful" in result.stderr
    assert not (script.parent / "never.svg").exists()


def test_json_schema_on_success(runner: CliRunner, script: Path) -> None:
    status, report = _report(runner, str(script))
    assert status == 0
    assert set(report) == REPORT_KEYS
    assert report["schema"] == 1 and report["ok"] is True and report["stdout"] == "drawn\n"
    (output,) = report["outputs"]
    assert set(output) == {"path", "format", "bytes", "encoding", "data"}
    assert output["path"] == "-" and output["format"] == "svg" and output["encoding"] == "utf-8"
    assert output["bytes"] == len(output["data"].encode()) and "<circle" in output["data"]


def test_warning_carries_its_script_line(runner: CliRunner, script: Path) -> None:
    (warning,) = _report(runner, str(script))[1]["warnings"]
    assert set(warning) == WARNING_KEYS
    assert warning == {"type": "UserWarning", "message": "careful", "file": str(script), "line": 6}


def test_svgwriter_warning_maps_to_the_calling_line(runner: CliRunner, script: Path) -> None:
    script.write_text("import warnings\nimport svgwriter as svg\n\ndef helper():\n"
                      "    warnings.warn('deep', stacklevel=3)\n\ndoc = svg.Document(5, 5)\nhelper()\n")
    (warning,) = _report(runner, str(script))[1]["warnings"]
    assert warning["line"] == 5


def test_syntax_error(runner: CliRunner, script: Path) -> None:
    script.write_text("import svgwriter as svg\ndoc = (\n")
    status, report = _report(runner, str(script))
    assert status == 1 and report["ok"] is False and report["outputs"] == []
    error = report["error"]
    assert set(error) == ERROR_KEYS
    assert error["type"] == "SyntaxError" and error["file"] == str(script)
    assert (error["line"], error["column"]) == (2, 7)


def test_runtime_error_maps_to_the_script_line(runner: CliRunner, script: Path) -> None:
    script.write_text("import svgwriter as svg\ndoc = svg.Document(5, 5)\n\ndef draw():\n    return doc.nothing\n\ndraw()\n")
    status, report = _report(runner, str(script))
    error = report["error"]
    assert status == 1
    column = 12 if sys.version_info >= (3, 11) else 5
    assert (error["type"], error["file"], error["line"], error["column"]) == ("AttributeError", str(script), 5, column)
    assert error["traceback"].startswith("Traceback") and "line 7, in <module>" in error["traceback"]


def test_runtime_error_without_json_is_located(runner: CliRunner, script: Path) -> None:
    script.write_text("x = 1\nx.nothing\n")
    result = runner.invoke(app, ["run", str(script)])
    assert result.exit_code == 1
    assert f"{script}:2:1: AttributeError" in result.stderr and "x.nothing" in result.stderr


def test_stdin_script_and_named_function(runner: CliRunner, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    code = "import svgwriter as svg\n\ndef main():\n    return svg.Document(8, 8)\n"
    status, report = _report(runner, "-:main", stdin=code)
    assert status == 0 and report["script"] == "<stdin>" and 'width="8"' in report["outputs"][0]["data"]
    status, report = _report(runner, "-", stdin="import svgwriter as svg\nd = svg.Document(5, 5)\nraise ValueError('no')\n")
    assert status == 1 and report["error"]["file"] == "<stdin>" and report["error"]["line"] == 3


def test_last_shown_picture_is_the_drawing(runner: CliRunner, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    status, report = _report(runner, "-", stdin="import svgwriter as svg\nsvg.circle(5, 5, 4, fill='red').show()\n")
    assert status == 0 and "<circle" in report["outputs"][0]["data"]


def test_missing_drawing_is_a_failure(runner: CliRunner, script: Path) -> None:
    script.write_text("x = 1\n")
    status, report = _report(runner, str(script))
    assert status == 1 and report["error"]["type"] == "LookupError" and "'doc'" in report["error"]["message"]
    status, report = _report(runner, f"{script}:nothing")
    assert status == 1 and "'nothing'" in report["error"]["message"]


@pytest.mark.parametrize(("name", "magic"), [("out.svg", b"<?xml"), ("out.png", b"\x89PNG"), ("out.pdf", b"%PDF"),
                                             ("out.eps", b"%!PS")])
def test_each_output_format_by_extension(runner: CliRunner, script: Path, name: str, magic: bytes) -> None:
    status, report = _report(runner, str(script), "-o", name)
    target = script.parent / name
    assert status == 0 and target.read_bytes().startswith(magic)
    assert report["outputs"] == [{"path": name, "format": name.rsplit(".", 1)[1], "bytes": target.stat().st_size}]


def test_binary_format_to_stdout(runner: CliRunner, script: Path) -> None:
    result = runner.invoke(app, ["run", str(script), "-f", "png"])
    assert result.exit_code == 0 and result.stdout_bytes.startswith(b"\x89PNG")
    output = _report(runner, str(script), "-f", "png")[1]["outputs"][0]
    assert output["encoding"] == "base64" and base64.b64decode(output["data"]).startswith(b"\x89PNG")


def test_several_outputs(runner: CliRunner, script: Path) -> None:
    result = runner.invoke(app, ["run", str(script), "-o", "a.svg", "-o", "b.png"])
    assert result.exit_code == 0 and result.stdout.split() == ["a.svg", "b.png"]


def test_failed_export_writes_nothing(runner: CliRunner, script: Path) -> None:
    status, report = _report(runner, str(script), "-o", "a.svg", "-o", "b.png", "-f", "video")
    assert status == 1 and report["error"]["file"] is None
    assert not (script.parent / "a.svg").exists()


def test_io_errors_exit_2(runner: CliRunner, script: Path) -> None:
    status, report = _report(runner, "missing.py")
    assert status == 2 and report["error"]["type"] == "FileNotFoundError" and report["error"]["line"] is None
    assert _report(runner, str(script), "-o", str(script.parent / "no" / "dir.svg"))[0] == 2


def test_usage_errors(capsys: pytest.CaptureFixture[str], script: Path) -> None:
    assert main(["run", str(script), "-f", "nope"]) == 2
    assert main(["run", str(script), "-o", "-", "-o", "-"]) == 2
    assert main(["run", "-", "--watch"]) == 2
    assert "no exporter 'nope'" in capsys.readouterr().err


def test_script_modules_reload_between_runs(script: Path) -> None:
    helper = script.parent / "helper_mod.py"
    helper.write_text("SIZE = 5\n")
    script.write_text("import svgwriter as svg\nfrom helper_mod import SIZE\ndoc = svg.Document(SIZE, SIZE)\n")
    assert 'width="5"' in run_script(str(script), embed=True)[1]["outputs"][0]["data"]
    helper.write_text("SIZE = 7\n")
    assert 'width="7"' in run_script(str(script), embed=True)[1]["outputs"][0]["data"]


def test_watch_runs_again_on_save(runner: CliRunner, script: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import svgwriter.tools.cli._run as module

    ticks = iter(range(3))

    def sleep(_: float) -> None:
        tick = next(ticks, None)
        if tick is None:
            raise KeyboardInterrupt
        if tick == 1:
            script.write_text(DRAWING.replace("40", "60"))
            stat = script.stat()
            module.os.utime(script, (stat.st_atime, stat.st_mtime + 5))

    monkeypatch.setattr(module.time, "sleep", sleep)
    result = runner.invoke(app, ["run", str(script), "--json", "--watch"])
    lines = result.stdout.splitlines()
    assert result.exit_code == 0 and len(lines) == 2
    assert 'width="60"' in json.loads(lines[1])["outputs"][0]["data"]


def test_split_target() -> None:
    assert split_target("a.py:main") == ("a.py", "main")
    assert split_target("C:/art/a.py") == ("C:/art/a.py", None)
    assert split_target("-") == ("-", None)
