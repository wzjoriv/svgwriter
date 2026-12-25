"""
Every internal link in the docs and the repository's READMEs points at a page, file and anchor that exist.

The check reads the Markdown sources, not a build, so it runs in well under a second with no network:

- ``{doc}`` and ``{ref}`` roles and toctree entries name existing pages and labels;
- ``[text](page.md#anchor)`` links and images name existing files, and anchors name a heading of the
  target page (levels 1 to 3, the ones ``myst_heading_anchors`` makes ids for) or a ``(label)=`` target;
- absolute links to the published docs (``https://wzjoriv.github.io/vecscript/stable/...``), as the README
  and the project templates use them, name an existing page and anchor.

Course pages under ``docs/tutorial/`` are made from ``tutorial/**/README.md`` at build time, so links to
them resolve against those READMEs. Absolute links may name a page or anchor that ``redirects`` or
``moved_anchors`` in ``docs/conf.py`` forwards (the README is published and keeps its links across releases);
links inside the docs must name the page itself.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
TUTORIAL = ROOT / "tutorial"
SITE = re.compile(r"https://wzjoriv\.github\.io/vecscript/(?:stable|dev|v\d+\.\d+)/([^\s)\"'<>`]*)")
ANCHOR_LEVELS = 3
"""``myst_heading_anchors`` in ``docs/conf.py``: headings deeper than this get no id."""
BUILTIN_LABELS = {"genindex", "modindex", "py-modindex", "search"}

FENCE = re.compile(r"^(\s*)(`{3,}|~{3,}|:{3,})\s*(\{[\w-]+\})?")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
LABEL = re.compile(r"^\(([\w.:-]+)\)=\s*$")
ROLE = re.compile(r"\{(doc|ref)\}`([^`]*)`")
INLINE_CODE = re.compile(r"(`+)(?:(?!\1).)+\1")
LINK = re.compile(r"!?\[(?:[^\[\]]|\[[^\]]*\])*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
HTML_REF = re.compile(r"<(?:a|img|source)\b[^>]*?\b(?:href|src)=\"([^\"]+)\"")
SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*:", re.I)
TEXT_DIRECTIVES = {"{note}", "{tip}", "{warning}", "{important}", "{seealso}", "{admonition}", "{dropdown}",
                   "{tab-item}", "{tab-set}", "{grid}", "{grid-item}", "{grid-item-card}", "{card}", "{hint}",
                   "{caution}", "{attention}", "{danger}", "{error}", "{versionadded}", "{versionchanged}",
                   "{deprecated}", "{topic}", "{sidebar}", "{rubric}", "{div}", "{container}"}
"""Directives whose body is Markdown, so links inside them count; other fenced blocks are code."""


@dataclass
class Page:
    """What one Markdown file links to and what it can be linked to by."""

    path: Path
    anchors: set[str] = field(default_factory=set)
    labels: set[str] = field(default_factory=set)
    links: list[tuple[int, str, str]] = field(default_factory=list)
    """``(line, kind, target)`` with kind one of ``doc``, ``ref``, ``toctree``, ``link`` and ``site``."""


def github_slug(title: str) -> str:
    """The heading id MyST (and GitHub) give *title*: ``myst_parser.slugs.github_slugify``."""
    return re.sub(r"[^\w\u4e00-\u9fff\- ]", "", title.lower().replace(" ", "-"))


def _heading_text(raw: str) -> str:
    """The plain text of a heading, as MyST joins its text and inline-code pieces."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", raw)
    text = re.sub(r"`+([^`]*)`+", r"\1", text)
    return re.sub(r"(?<![\w\\])[*_]+|[*_]+(?![\w])", "", text)


def parse(path: Path) -> Page:
    """Read *path*: its heading anchors, labels and every link outside code blocks."""
    page = Page(path)
    fence: tuple[str, int] | None = None
    kind = "code"
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        opened = FENCE.match(line)
        if fence is not None:
            char, length = fence
            closing = line.strip()
            if closing and set(closing) == {char} and len(closing) >= length:
                fence = None
                continue
            if kind == "toctree":
                entry = line.strip()
                if entry and not entry.startswith(":") and "*" not in entry and not SCHEME.match(entry):
                    target = re.search(r"<([^>]+)>\s*$", entry)
                    page.links.append((number, "toctree", target[1] if target else entry))
                continue
            if kind == "code":
                continue
        elif opened:
            marker, directive = opened[2], opened[3]
            fence = (marker[0], len(marker))
            if directive == "{toctree}":
                kind = "toctree"
            elif marker[0] == ":" or directive in TEXT_DIRECTIVES:
                kind = "text"
            else:
                kind = "code"
            continue
        if fence is None or kind == "text":
            _read_line(page, number, line)
    return page


def _read_line(page: Page, number: int, line: str) -> None:
    heading = HEADING.match(line)
    if heading and len(heading[1]) <= ANCHOR_LEVELS:
        slug = github_slug(_heading_text(heading[2]))
        if slug:
            unique, count = slug, 1
            while unique in page.anchors:
                unique, count = f"{slug}-{count}", count + 1
            page.anchors.add(unique)
    label = LABEL.match(line)
    if label:
        page.labels.add(label[1])
        page.anchors.add(label[1])
    for role, body in ROLE.findall(line):
        target = re.search(r"<([^>]+)>\s*$", body)
        page.links.append((number, role, (target[1] if target else body).strip()))
    for url in SITE.findall(line):
        page.links.append((number, "site", url))
    plain = INLINE_CODE.sub("", ROLE.sub("", line))
    for target in [*LINK.findall(plain), *HTML_REF.findall(plain)]:
        if not SCHEME.match(target):
            page.links.append((number, "link", target))


def sources() -> list[Path]:
    """The Markdown files whose links are checked."""
    docs = [path for path in DOCS.rglob("*.md")
            if not {"_build", "tutorial"} & set(path.relative_to(DOCS).parts[:1])]
    readmes = [*TUTORIAL.rglob("README.md"), *(ROOT / "demos").rglob("README.md"), *ROOT.glob("*.md"),
               *(ROOT / "plugins").glob("*.md")]
    skip = {"__pycache__", ".ipynb_checkpoints", "output", "outputs", "node_modules"}
    return sorted(path for path in [*docs, *readmes] if not skip & set(path.parts))


@cache
def forwarding() -> dict[str, list[str]]:
    """``redirects`` and ``moved_anchors`` from ``docs/conf.py``: an old page name to the pages that hold its content."""
    found: dict[str, list[str]] = {}
    for node in ast.parse((DOCS / "conf.py").read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(getattr(target, "id", None) in ("redirects", "moved_anchors")
                                               for target in node.targets):
            for old, targets in ast.literal_eval(node.value).items():
                found.setdefault(old, []).extend(entry.partition("#")[0] for entry in targets)
    return found


@cache
def page_of(path: Path) -> Page:
    return parse(path)


@cache
def all_labels() -> frozenset[str]:
    return frozenset(label for path in sources() if path.is_relative_to(DOCS) for label in page_of(path).labels)


def docs_page(name: str) -> Path | None:
    """The source file of the docs page *name* (``guides/themes``), course pages included."""
    name = name.removesuffix("/").removesuffix(".html").removesuffix(".md")
    for suffix in (".md", ".rst", ".ipynb"):
        if (DOCS / f"{name}{suffix}").is_file():
            return DOCS / f"{name}{suffix}"
    if name == "tutorial" or name.startswith("tutorial/"):
        rest = name.removeprefix("tutorial").strip("/").removesuffix("index").strip("/")
        readme = TUTORIAL / rest / "README.md"
        return readme if readme.is_file() else None
    if (DOCS / name / "index.md").is_file():
        return DOCS / name / "index.md"
    return None


def _docname(source: Path, target: str) -> str:
    """*target* as a docs-root page name, from a page at *source*."""
    if target.startswith("/"):
        return target.lstrip("/")
    base = source.parent.relative_to(DOCS)
    parts: list[str] = [*base.parts]
    for part in target.split("/"):
        if part == "..":
            if parts:
                parts.pop()
        elif part not in ("", "."):
            parts.append(part)
    return "/".join(parts)


def _anchor_problem(target: Path, anchor: str) -> str | None:
    if not anchor or target.suffix != ".md":
        return None
    if anchor in page_of(target).anchors:
        return None
    shown = target.relative_to(ROOT).as_posix() if target.is_relative_to(ROOT) else target.name
    return f"no heading or label #{anchor} in {shown}"


def problem(page: Page, kind: str, target: str) -> str | None:
    """Why *target* does not resolve from *page*, or None when it does."""
    source = page.path
    if kind == "ref":
        return None if target in all_labels() | BUILTIN_LABELS else f"no label ({target})="
    if kind == "site":
        path, _, anchor = target.partition("#")
        path = path.split("?")[0]
        if path in ("", "index.html") or path.startswith(("_static/", "_images/", "_modules/")):
            return None
        if path in ("genindex.html", "py-modindex.html", "search.html"):
            return None
        name = (path + "index" if path.endswith("/") else path).removesuffix(".html")
        found = docs_page(name)
        forwarded = [docs_page(other) for other in forwarding().get(name, [])]
        if found is None and not forwarded:
            return f"no docs page for {target}"
        if anchor.startswith("vecscript.") or anchor.startswith("module-"):
            return None
        reasons = [_anchor_problem(candidate, anchor) for candidate in [found, *forwarded] if candidate is not None]
        return None if not reasons or None in reasons else reasons[0]
    if kind in ("doc", "toctree"):
        if not source.is_relative_to(DOCS):
            return None
        name = _docname(source, target)
        return None if docs_page(name) else f"no docs page {name}"
    path, _, anchor = target.partition("#")
    if not path:
        return _anchor_problem(source, anchor)
    if path.startswith("/") and source.is_relative_to(DOCS):
        resolved = (DOCS / path.lstrip("/")).resolve()
    else:
        resolved = (source.parent / path).resolve()
    if resolved.is_dir():
        readme = resolved / "README.md"
        index = resolved / "index.md"
        resolved = readme if readme.is_file() else index if index.is_file() else resolved
    elif not resolved.exists() and source.is_relative_to(DOCS):
        page_path = docs_page(_docname(source, path))
        if page_path is not None:
            resolved = page_path
    if not resolved.exists():
        return f"no file {path}"
    return _anchor_problem(resolved, anchor)


def _external_urls() -> list[tuple[Path, int, str]]:
    """Absolute docs links in the package (project templates, docstrings) and the plugins."""
    found = []
    for path in [*(ROOT / "vecscript").rglob("*.py"), *(ROOT / "vecscript").rglob("*.toml"),
                 *(ROOT / "plugins").rglob("*.py")]:
        text = path.read_text(encoding="utf-8", errors="replace")
        if "wzjoriv.github.io/vecscript/" not in text:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if "wzjoriv.github.io/vecscript/" in line and "/vecscript/ns/" not in line:
                found.append((path, number, line))
    return found


@pytest.mark.parametrize("path", sources(), ids=lambda p: p.relative_to(ROOT).as_posix())
def test_internal_links_resolve(path: Path) -> None:
    page = page_of(path)
    broken = [f"line {number}: {target} ({reason})" for number, kind, target in page.links
              if (reason := problem(page, kind, target))]
    assert not broken, "\n".join(broken)


def test_absolute_docs_links_in_the_package_resolve() -> None:
    broken = []
    for path, number, line in _external_urls():
        targets = SITE.findall(line)
        if not targets:
            broken.append(f"{path.relative_to(ROOT).as_posix()}:{number}: not a /stable/, /dev/ or /vX.Y/ docs URL")
        dummy = Page(DOCS / "index.md")
        for target in targets:
            if reason := problem(dummy, "site", target):
                broken.append(f"{path.relative_to(ROOT).as_posix()}:{number}: {target} ({reason})")
    assert not broken, "\n".join(broken)


def test_the_checker_sees_anchors_labels_and_links(tmp_path: Path) -> None:
    sample = tmp_path / "page.md"
    sample.write_text(
        "# Joining shapes with `+`\n(target)=\n## Twice\n## Twice\n#### Too deep\n"
        "```python\n# not a heading\n[x](nowhere.md)\n```\n"
        "See [it](#twice-1), {doc}`text <other>` and `[code](skipped.md)`.\n"
        "```{note}\n[inside](#target)\n```\n",
        encoding="utf-8",
    )
    page = parse(sample)
    assert page.anchors == {"joining-shapes-with-", "target", "twice", "twice-1"}
    assert page.labels == {"target"}
    assert [(kind, target) for _, kind, target in page.links] == [
        ("doc", "other"), ("link", "#twice-1"), ("link", "#target")]
    assert problem(page, "link", "#twice-1") is None
    assert problem(page, "link", "#too-deep") is not None
