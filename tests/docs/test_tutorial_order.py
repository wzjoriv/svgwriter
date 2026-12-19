import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TUTORIAL = ROOT / "tutorial"
NEXT = re.compile(r"\bNext: \[[^\]]*\]\(([^)\s]+)\)")
ROW = re.compile(r"^\|\s*\*{0,2}([\d.]+)\*{0,2}\s*\|\s*\*{0,2}\[([^\]]+)\]\(([^)]+)\)\*{0,2}\s*\|", re.M)
DOC_ROW = re.compile(r"^\|\s*\{doc\}`\.\./tutorial/([^/`]+)/index`", re.M)


def _modules() -> list[Path]:
    """The module folders of the course, in order."""
    return sorted(path for path in TUTORIAL.glob("[0-9][0-9]_*") if path.is_dir())


def _lessons(module: Path) -> list[Path]:
    """The lesson folders of *module*, in order."""
    return sorted(path for path in module.glob("[0-9][0-9]_*") if path.is_dir())


def _all_lessons() -> list[Path]:
    """Every lesson folder of the course, in course order."""
    return [lesson for module in _modules() for lesson in _lessons(module)]


def _prose(path: Path) -> str:
    """The text of a README, script or notebook with comment markers removed and whitespace collapsed."""
    if path.suffix == ".ipynb":
        cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
        text = "\n".join("".join(cell["source"]) for cell in cells if cell["cell_type"] == "markdown")
    else:
        text = path.read_text(encoding="utf-8")
        if path.suffix == ".py":
            text = re.sub(r"(?m)^# ?", "", text)
    return re.sub(r"\s+", " ", text)


def _targets(path: Path) -> list[Path]:
    """The lesson folders that the "Next" links in *path* point to."""
    folders = []
    for link in NEXT.findall(_prose(path)):
        target = (path.parent / link.partition("#")[0]).resolve()
        folders.append(target if target.is_dir() else target.parent)
    return folders


def _rows(readme: Path) -> list[tuple[str, str, str]]:
    """The ``(number, title, folder)`` rows of the tables in *readme*."""
    return [
        (number.rstrip("."), title, Path(link.rstrip("/")).name)
        for number, title, link in ROW.findall(readme.read_text(encoding="utf-8"))
    ]


def test_next_links_follow_lesson_order() -> None:
    lessons = _all_lessons()
    followers = [*lessons[1:], None]
    for lesson, following in zip(lessons, followers, strict=True):
        files = [lesson / "README.md", *sorted(lesson.glob("*.py")), *sorted(lesson.glob("*.ipynb"))]
        for path in files:
            found = _targets(path)
            expected = [following.resolve()] if following else []
            assert found == expected, (path.relative_to(ROOT).as_posix(), found, expected)


def test_next_module_links_follow_module_order() -> None:
    modules = _modules()
    followers = [*modules[1:], None]
    for module, following in zip(modules, followers, strict=True):
        found = re.findall(r"Next module: \[[^\]]*\]\(([^)\s]+)\)", _prose(module / "README.md"))
        targets = [(module / link).resolve() for link in found]
        assert targets == ([following.resolve()] if following else []), module.name


def test_course_overview_lists_the_modules_and_lessons() -> None:
    overview = TUTORIAL / "README.md"
    rows = _rows(overview)
    expected = []
    for module in _modules():
        expected.append((str(int(module.name[:2])), module.name))
        expected += [
            (f"{int(module.name[:2])}.{int(lesson.name[:2])}", lesson.name) for lesson in _lessons(module)
        ]
    assert [(number, folder) for number, _, folder in rows] == expected


def test_course_overview_titles_match_module_readmes() -> None:
    rows = {folder: title for _, title, folder in _rows(TUTORIAL / "README.md")}
    for module in _modules():
        heading = (module / "README.md").read_text(encoding="utf-8").splitlines()[0]
        assert heading == f"# Module {int(module.name[:2])}: {rows[module.name]}", module.name
        for _, title, folder in _rows(module / "README.md"):
            assert rows[folder] == title, (module.name, folder)


def test_docs_course_table_lists_every_module() -> None:
    table = (ROOT / "docs" / "start" / "tutorial.md").read_text(encoding="utf-8")
    assert DOC_ROW.findall(table) == [module.name for module in _modules()]


def test_module_readmes_list_their_lessons() -> None:
    for module in _modules():
        rows = _rows(module / "README.md")
        expected = [
            (f"{int(module.name[:2])}.{int(lesson.name[:2])}", lesson.name) for lesson in _lessons(module)
        ]
        assert [(number, folder) for number, _, folder in rows] == expected, module.name
