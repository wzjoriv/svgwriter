import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
README = ROOT / "README.md"
DOCS = "https://wzjoriv.github.io/svgwriter/stable/"
LESSON = re.compile(re.escape(DOCS) + r"tutorial/([^/)\s]+)/([^/)\s]+)/")
DEMO = re.compile(re.escape(DOCS) + r"demos\.html#([\w-]+)")


def _text() -> str:
    return README.read_text(encoding="utf-8")


def test_readme_lesson_links_name_existing_lessons() -> None:
    found = LESSON.findall(_text())
    assert found
    missing = [f"{module}/{lesson}" for module, lesson in found
               if not (ROOT / "tutorial" / module / lesson / "README.md").exists()]
    assert not missing


def test_readme_demo_links_name_anchored_demos() -> None:
    found = set(DEMO.findall(_text()))
    assert found
    labels = set(re.findall(r"^\(([\w-]+)\)=$", (ROOT / "docs" / "demos.md").read_text(encoding="utf-8"), re.M))
    assert found <= labels
    assert all((ROOT / "demos" / name).is_dir() for name in found)


def test_readme_links_to_the_docs_not_notebooks() -> None:
    assert not re.search(r"github\.com/wzjoriv/svgwriter/blob/main/(tutorial|demos)/", _text())
