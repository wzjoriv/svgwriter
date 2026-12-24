"""
Diagram languages: Graphviz DOT, Mermaid, PlantUML and D2 drawn by their own tools, and DOT, Mermaid and D2
written from the shapes and connectors of a drawing.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

from ...._internal._constants import DOT, MERMAID
from ...._internal._errors import DiagramToolError
from ...._internal._platform import find_executable, layouts_hint
from ...._internal._tools import find_tool, run_tool, svg_document
from ..._constants import (
    BLOCK_COMMENT_RE,
    D2_LINE_RE,
    D2_SNIFF_LINES,
    DOT_RE,
    FRONT_MATTER_RE,
    MERMAID_DIRECTED,
    MERMAID_DIRECTIONS,
    MERMAID_KEYWORDS,
    PLANTUML_RE,
    PRIORITY_DIAGRAM,
    PRIORITY_WEAK,
)
from ..._format import Format
from ..._sniff import code_lines, text_head
from ._constants import GRAPHVIZ_ENGINES_RE, MERMAID_CONFIG

if TYPE_CHECKING:
    from ....document import Document

__all__ = ["read_d2", "read_dot", "read_mermaid", "read_plantuml"]


def read_dot(data: bytes, *, engine: str = DOT, timeout: float | None = None) -> Document:
    """A Graphviz graph laid out and drawn by Graphviz, as a document.

    Parameters
    ----------
    data : bytes
        DOT source.
    engine : str, optional
        Graphviz layout program (``dot``, ``neato``, ``fdp``, ``circo``, ...).
        Defaults to ``"dot"``.
    timeout : float, optional
        Seconds the tool may run. Defaults to None: ``SVGWRITER_TOOL_TIMEOUT``, else 60.

    Returns
    -------
    Document
        The drawing as native SVG elements, ready to edit or export.

    Raises
    ------
    DiagramToolError
        If Graphviz is not installed, lacks the *engine* (the message lists the engines it has and how to
        add the others), rejects the graph, or runs past the timeout.

    Notes
    -----
    The executable comes from ``SVGWRITER_DOT`` or ``PATH``; for another
    engine it is looked up next to it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> # doc = svg.Document.open("graph.dot"); doc.save("graph.pdf")
    """
    executable = find_tool(DOT)
    if engine != DOT:
        executable = str(Path(executable).with_name(Path(executable).name.replace(DOT, engine, 1)))
    try:
        return svg_document(run_tool([executable, "-Tsvg"], data, timeout=timeout))
    except DiagramToolError as error:
        lacking = GRAPHVIZ_ENGINES_RE.search(str(error))
        if lacking is None:
            raise
        found = ", ".join(lacking.group(1).split()) or "none"
        raise DiagramToolError(f"this Graphviz has no {engine!r} layout engine (it has: {found}); "
                               f"{layouts_hint()}") from error


def read_mermaid(data: bytes, *, theme: str = "default", timeout: float | None = None) -> Document:
    """A Mermaid diagram drawn by the Mermaid CLI, as a document.

    Parameters
    ----------
    data : bytes
        Mermaid source.
    theme : str, optional
        Mermaid theme (``default``, ``neutral``, ``dark``, ``forest``). Defaults to ``"default"``.
    timeout : float, optional
        Seconds the tool may run. Defaults to None: ``SVGWRITER_TOOL_TIMEOUT``, else 60.

    Returns
    -------
    Document
        The drawing as native SVG elements.

    Raises
    ------
    DiagramToolError
        If ``mmdc`` is not installed, rejects the diagram, or runs past the timeout.

    Notes
    -----
    Labels are requested as SVG text rather than HTML, so they render and
    convert like any other text. Without ``mmdc``, flowcharts (``graph`` /
    ``flowchart``) are parsed and laid out by svgwriter itself; other
    diagram kinds need the CLI.

    Examples
    --------
    >>> import svgwriter as svg
    >>> # doc = svg.Document.open("flow.mmd", timeout=180); doc.save("flow.png")
    """
    if not find_executable(MERMAID):
        from ._mermaid import flowchart_document

        try:
            return flowchart_document(data.decode("utf-8-sig"))
        except ValueError:
            pass
    executable = find_tool(MERMAID)
    with tempfile.TemporaryDirectory() as folder:
        source, target, config = (Path(folder) / name for name in ("in.mmd", "out.svg", "config.json"))
        source.write_bytes(data)
        config.write_text(json.dumps(MERMAID_CONFIG), encoding="utf-8")
        run_tool([executable, "-i", str(source), "-o", str(target), "-t", theme, "-c", str(config), "-q"],
                 timeout=timeout)
        return svg_document(target.read_bytes())


def read_plantuml(data: bytes, *, timeout: float | None = None) -> Document:
    """A PlantUML diagram drawn by PlantUML (``plantuml -tsvg -pipe``), as a document.

    Parameters
    ----------
    data : bytes
        PlantUML source.
    timeout : float, optional
        Seconds the tool may run. Defaults to None: ``SVGWRITER_TOOL_TIMEOUT``, else 60.

    Returns
    -------
    Document
        The drawing as native SVG elements.

    Raises
    ------
    DiagramToolError
        If ``plantuml`` is missing, rejects the diagram, or runs past the timeout.
    """
    return svg_document(run_tool([find_tool("plantuml"), "-tsvg", "-pipe"], data, timeout=timeout))


def read_d2(data: bytes, *, timeout: float | None = None) -> Document:
    """A D2 diagram drawn by D2, as a document.

    Parameters
    ----------
    data : bytes
        D2 source.
    timeout : float, optional
        Seconds the tool may run. Defaults to None: ``SVGWRITER_TOOL_TIMEOUT``, else 60.

    Returns
    -------
    Document
        The drawing as native SVG elements.

    Raises
    ------
    DiagramToolError
        If ``d2`` is missing, rejects the diagram, or runs past the timeout.
    """
    executable = find_tool("d2")
    with tempfile.TemporaryDirectory() as folder:
        source, target = Path(folder) / "in.d2", Path(folder) / "out.svg"
        source.write_bytes(data)
        run_tool([executable, str(source), str(target)], timeout=timeout)
        return svg_document(target.read_bytes())


def _one(document: Document | list[Document]) -> Document:
    if isinstance(document, list):
        raise TypeError("diagram languages write one document, not a list")
    return document


class DotFormat(Format, name="dot", mime="text/vnd.graphviz", extensions=(".dot", ".gv"), binary=False, priority=PRIORITY_DIAGRAM):
    def write(self, document: Document) -> str:
        """Graphviz DOT of the shapes joined by connectors: nodes at their places, edges, clusters."""
        from ._write import to_dot

        return to_dot(_one(document))

    def read(self, data: bytes, *, engine: str = DOT, timeout: float | None = None) -> Document:
        """A Graphviz graph laid out and drawn by Graphviz, as a document."""
        return read_dot(data, engine=engine, timeout=timeout)

    def recognizes(self, data: bytes) -> bool:
        """A ``graph`` or ``digraph`` header opening a brace, after comments."""
        text = text_head(data)
        if text is None:
            return False
        code = "\n".join(code_lines(BLOCK_COMMENT_RE.sub("", text), ("//", "#")))
        return DOT_RE.match(code) is not None


class MermaidFormat(Format, name="mermaid", mime="text/vnd.mermaid", extensions=(".mmd", ".mermaid"), binary=False, priority=PRIORITY_DIAGRAM):
    def write(self, document: Document) -> str:
        """A Mermaid flowchart of the shapes joined by connectors, with their labels, shapes and colors."""
        from ._write import to_mermaid

        return to_mermaid(_one(document))

    def read(self, data: bytes, *, theme: str = "default", timeout: float | None = None) -> Document:
        """A Mermaid diagram drawn by the Mermaid CLI, as a document."""
        return read_mermaid(data, theme=theme, timeout=timeout)

    def recognizes(self, data: bytes) -> bool:
        """A diagram keyword (``flowchart``, ``sequenceDiagram``, ...) as the first word, after front matter."""
        text = text_head(data)
        if text is None:
            return False
        lines = code_lines(FRONT_MATTER_RE.sub("", text), ("%%",))
        words = lines[0].split() if lines else []
        if not words or words[0].lower().rstrip(":;") not in MERMAID_KEYWORDS:
            return False
        if words[0].lower() in MERMAID_DIRECTED:
            return len(words) == 1 or words[1].rstrip(";").upper() in MERMAID_DIRECTIONS
        return "{" not in lines[0]


class PlantumlFormat(Format, name="plantuml", mime="text/x-plantuml", extensions=(".puml", ".plantuml"), priority=PRIORITY_DIAGRAM):
    def read(self, data: bytes, *, timeout: float | None = None) -> Document:
        """A PlantUML diagram drawn by PlantUML (``plantuml -tsvg -pipe``), as a document."""
        return read_plantuml(data, timeout=timeout)

    def recognizes(self, data: bytes) -> bool:
        """An ``@startuml`` (or other ``@start...``) first line."""
        text = text_head(data)
        lines = code_lines(text, ("'",)) if text is not None else []
        return bool(lines) and PLANTUML_RE.match(lines[0]) is not None


class D2Format(Format, name="d2", mime="text/vnd.d2", extensions=(".d2",), binary=False, priority=PRIORITY_WEAK):
    def write(self, document: Document) -> str:
        """A D2 diagram of the shapes joined by connectors, with their labels, shapes and colors."""
        from ._write import to_d2

        return to_d2(_one(document))

    def read(self, data: bytes, *, timeout: float | None = None) -> Document:
        """A D2 diagram drawn by D2, as a document."""
        return read_d2(data, timeout=timeout)

    def recognizes(self, data: bytes) -> bool:
        """Only shape and connection lines (``a -> b: label``), with at least one connection; a weak heuristic."""
        text = text_head(data)
        if text is None:
            return False
        lines = code_lines(text, ("#",))
        if not lines or not any("->" in line or "<-" in line for line in lines):
            return False
        if lines[0].split()[0].lower() in MERMAID_KEYWORDS or any("-->" in line for line in lines):
            return False
        return all(D2_LINE_RE.match(line) for line in lines[:D2_SNIFF_LINES])
