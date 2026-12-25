import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
README = ROOT / "README.md"
DOCS = "https://wzjoriv.github.io/vecscript/stable/"
LESSON = re.compile(re.escape(DOCS) + r"tutorial/([^/)\s]+)/([^/)\s]+)/")
DEMO = re.compile(r"https://github\.com/wzjoriv/vecscript/tree/main/demos/([\w-]+)")


def _text() -> str:
    return README.read_text(encoding="utf-8")


def test_readme_lesson_links_name_existing_lessons() -> None:
    found = LESSON.findall(_text())
    assert found
    missing = [f"{module}/{lesson}" for module, lesson in found
               if not (ROOT / "tutorial" / module / lesson / "README.md").exists()]
    assert not missing


def test_readme_demo_tiles_open_every_demo_folder() -> None:
    found = set(DEMO.findall(_text()))
    demos = {path.name for path in (ROOT / "demos").iterdir() if (path / "README.md").is_file()}
    assert found == demos


def test_readme_links_to_the_docs_not_notebooks() -> None:
    assert not re.search(r"github\.com/wzjoriv/vecscript/blob/main/(tutorial|demos)/", _text())
