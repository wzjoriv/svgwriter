"""``svgwriter theme check|keys|explain``."""

from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner

from svgwriter.tools.cli import app


def test_check_reports_every_problem(tmp_path: Path) -> None:
    bad = tmp_path / "bad.toml"
    bad.write_text('[palette]\nprimary = "#ff"\naccent = "{palette.primary}"\n', encoding="utf-8")
    good = tmp_path / "good.toml"
    good.write_text('extends = "paper"\n[dimensions]\nradius = 4\n', encoding="utf-8")
    result = CliRunner().invoke(app, ["theme", "check", str(bad), str(good)])
    assert result.exit_code == 1
    assert f"{bad}: palette.primary: invalid hex color: '#ff'" in result.output
    assert f"{bad}: palette.accent: uses palette.primary, which has an error" in result.output
    assert f"{good}: ok" in result.output


def test_check_passes_good_files(tmp_path: Path) -> None:
    good = tmp_path / "good.toml"
    good.write_text('extends = "paper"\n', encoding="utf-8")
    assert CliRunner().invoke(app, ["theme", "check", str(good)]).exit_code == 0


def test_keys_lists_written_and_resolved_values() -> None:
    result = CliRunner().invoke(app, ["theme", "keys", "paper", "--prefix", "dimensions.code.radius"])
    assert result.exit_code == 0
    assert result.output.strip() == "dimensions.code.radius = ={dimensions.radius} - 2 = 6  (library/code)"


def test_keys_of_a_side() -> None:
    light = CliRunner().invoke(app, ["theme", "keys", "paper", "--prefix", "palette.background"]).output
    dark = CliRunner().invoke(app, ["theme", "keys", "paper", "--prefix", "palette.background",
                                    "--color-scheme", "dark"]).output
    assert light != dark


def test_explain_and_its_errors() -> None:
    result = CliRunner().invoke(app, ["theme", "explain", "default", "dimensions.code.radius"])
    assert result.exit_code == 0 and "  dimensions.radius = 8  (default)" in result.output
    wrong = CliRunner().invoke(app, ["theme", "explain", "default", "dimensions.code.radiuss"])
    assert wrong.exit_code != 0 and "did you mean" in wrong.output
    removed = CliRunner().invoke(app, ["theme", "keys", "noir"])
    assert removed.exit_code != 0 and "theme='paper', color_scheme='dark'" in removed.output
