"""The repository root holds only the project's own files; drawings written by a stray run don't get committed."""

import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = {
    ".gitattributes", ".github", ".gitignore", "LICENSE", "README.md", "demos", "docs", "plugins",
    "pyproject.toml", "scripts", "svgwriter", "tests", "tutorial",
}


def test_root_holds_only_project_files():
    try:
        listed = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a git checkout")
    top = {line.split("/", 1)[0] for line in listed.splitlines() if line}
    assert top <= ALLOWED, f"unexpected files in the repository root: {sorted(top - ALLOWED)}"
