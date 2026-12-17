import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)")
IMAGE = re.compile(r"```\{image\} (\S+)")


def _load():
    spec = importlib.util.spec_from_file_location("_tutorial_pages_test", ROOT / "docs" / "_ext" / "tutorial_pages.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_every_lesson_becomes_a_page_with_working_links(tmp_path: Path) -> None:
    tool = _load()
    tool.generate(tmp_path)
    readmes = [path for path in (ROOT / "tutorial").rglob("README.md")
               if not tool.SKIP & set(path.parent.relative_to(ROOT / "tutorial").parts)]
    pages = sorted(tmp_path.rglob("index.md"))
    assert len(pages) == len(readmes)
    for page in pages:
        text = page.read_text(encoding="utf-8")
        assert "<img " not in text, page
        for target in LINK.findall(text):
            if target.startswith(("http", "#")):
                continue
            assert (page.parent / target.partition("#")[0]).exists(), (page, target)
        for image in IMAGE.findall(text):
            assert (page.parent / image).exists(), (page, image)


def test_unchanged_pages_are_not_rewritten(tmp_path: Path) -> None:
    tool = _load()
    tool.generate(tmp_path)
    page = tmp_path / "01_basics" / "index.md"
    before = page.stat().st_mtime_ns
    (tmp_path / "stale.md").write_text("gone", encoding="utf-8")
    tool.generate(tmp_path)
    assert page.stat().st_mtime_ns == before
    assert not (tmp_path / "stale.md").exists()
