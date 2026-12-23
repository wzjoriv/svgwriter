"""
The actions every host adapter offers: load a drawing, run code on it, save it, theme it, give it back.
"""

from __future__ import annotations

import ast
import math
import sys
import traceback
import warnings
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import IO, TYPE_CHECKING, Any

from ..._internal._errors import HostError
from ._constants import CODE_NAME, OPTION_SEPARATORS

if TYPE_CHECKING:
    from ...document import Document
    from ...model.elements.core import Element
    from ...model.theme import Theme

__all__ = ["apply_theme", "interpreter", "load", "parse_options", "reported_warnings", "run_code", "save",
           "selected", "write"]


def interpreter() -> str:
    """The Python running svgwriter now: the one to give an app that lacks svgwriter.

    Returns
    -------
    str
        The interpreter's path, for an app's Python setting or the ``SVGWRITER_PYTHON`` variable.

    Examples
    --------
    >>> from svgwriter.tools import host
    >>> import sys
    >>> host.interpreter() == sys.executable
    True
    """
    return sys.executable


def load(source: str | Path | bytes | IO[bytes] | None = None) -> Document:
    """The drawing an app hands over, as a :class:`~svgwriter.Document`.

    Parameters
    ----------
    source : str, Path, bytes or binary stream, optional
        A file path, the SVG bytes, or a stream. Defaults to None, standard input.

    Returns
    -------
    Document
        The drawing.

    Raises
    ------
    HostError
        If the file is missing or is not SVG.

    Examples
    --------
    >>> from svgwriter.tools import host
    >>> host.load(b'<svg xmlns="http://www.w3.org/2000/svg" width="5" height="5"/>').width
    5.0
    """
    from ...document import Document

    try:
        if source is None:
            data = sys.stdin.buffer.read()
        elif isinstance(source, bytes):
            data = source
        elif isinstance(source, str | Path):
            data = Path(source).expanduser().read_bytes()
        else:
            data = source.read()
        return Document.from_string(data)
    except (OSError, ValueError) as error:
        raise HostError(f"could not read the drawing: {error}") from error


def selected(doc: Document, ids: Iterable[str]) -> list[Element]:
    """The elements an app had selected, in selection order; ids it cannot find are skipped.

    Parameters
    ----------
    doc : Document
        The drawing.
    ids : iterable of str
        Element ids, as the app reports them.

    Returns
    -------
    list of Element
        The selected elements.

    Examples
    --------
    >>> from svgwriter.tools import host
    >>> doc = host.load(b'<svg xmlns="http://www.w3.org/2000/svg"><rect id="a"/></svg>')
    >>> [element.id for element in host.selected(doc, ["a", "gone"])]
    ['a']
    """
    return [element for element in (doc.get_element_by_id(name) for name in ids) if element is not None]


def _report(error: BaseException, source: str, name: str) -> str:
    """*error* as one message, led by the line of *source* that raised it."""
    lines = source.splitlines()
    frames = [frame for frame in traceback.extract_tb(error.__traceback__) if frame.filename == name]
    if isinstance(error, SyntaxError) and error.filename == name:
        number = error.lineno or 0
    elif frames:
        number = frames[-1].lineno or 0
    else:
        number = 0
    text = "".join(traceback.format_exception_only(type(error), error)).strip()
    if 0 < number <= len(lines):
        return f"Line {number}: {lines[number - 1].strip()}\n{text}"
    return text


def run_code(source: str, doc: Document, selection: Iterable[Element] = (), *, name: str = CODE_NAME) -> None:
    """Run Python *source* on a drawing, as a script would.

    The code sees ``doc`` (the drawing), ``svg`` (the svgwriter module),
    ``selection`` (a list of elements) and ``math``. It runs with the same access
    to the computer as the app that called it.

    Parameters
    ----------
    source : str
        The code.
    doc : Document
        The drawing; the code edits it in place.
    selection : iterable of Element, optional
        The app's selection. Defaults to none.
    name : str, optional
        The file name shown in tracebacks; a script's path when it came from a file.
        Defaults to ``"<svgwriter code>"``.

    Raises
    ------
    HostError
        If the code raises; the message names the line that raised and the error.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.tools import host
    >>> doc = host.load(b'<svg xmlns="http://www.w3.org/2000/svg"/>')
    >>> host.run_code("doc.circle(5, 5, 2)", doc)
    >>> try:
    ...     host.run_code("x = 1\\nx.nothing", doc)
    ... except svg.errors.HostError as error:
    ...     print(str(error).splitlines()[0])
    Line 2: x.nothing
    """
    import svgwriter

    namespace = {"__name__": "__svgwriter__", "doc": doc, "svg": svgwriter, "selection": list(selection),
                 "math": math}
    try:
        exec(compile(source, name, "exec"), namespace)
    except Exception as error:
        raise HostError(_report(error, source, name)) from error


def parse_options(text: str) -> dict[str, Any]:
    """Exporter options from ``name=value`` pairs separated by commas or lines.

    Values are Python literals (``300``, ``True``, ``"mm"``); anything else is kept as text.

    Parameters
    ----------
    text : str
        The pairs, as typed into an app's dialog.

    Returns
    -------
    dict
        Options by name.

    Raises
    ------
    HostError
        If a pair has no ``=``.

    Examples
    --------
    >>> from svgwriter.tools import host
    >>> host.parse_options("dpi=300, units=mm\\nanimate=True")
    {'dpi': 300, 'units': 'mm', 'animate': True}
    """
    options: dict[str, Any] = {}
    for separator in OPTION_SEPARATORS[1:]:
        text = text.replace(separator, OPTION_SEPARATORS[0])
    for item in filter(None, (part.strip() for part in text.split(OPTION_SEPARATORS[0]))):
        name, equals, value = item.partition("=")
        if not equals:
            raise HostError(f"option {item!r} needs the form name=value")
        try:
            options[name.strip()] = ast.literal_eval(value.strip())
        except (ValueError, SyntaxError):
            options[name.strip()] = value.strip()
    return options


def save(doc: Document, target: str | Path, *, format: str | None = None, options: str | dict[str, Any] = "") -> Path:
    """Save a drawing through svgwriter to any format it writes.

    Parameters
    ----------
    doc : Document
        The drawing; it is not changed.
    target : str or Path
        Where to write; ``~`` is expanded.
    format : str, optional
        An exporter name. Defaults to None, which follows the file extension.
    options : str or dict, optional
        Exporter options, as a dict or as text for :func:`parse_options`. Defaults to none.

    Returns
    -------
    Path
        The file written.

    Raises
    ------
    HostError
        If no target is given, an option is malformed or the export fails.

    Examples
    --------
    >>> import tempfile, pathlib
    >>> from svgwriter.tools import host
    >>> doc = host.load(b'<svg xmlns="http://www.w3.org/2000/svg" width="4" height="4"/>')
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     host.save(doc, pathlib.Path(folder) / "a.png", options="dpi=192").stat().st_size > 0
    True
    """
    if not str(target):
        raise HostError("choose a file to save to")
    path = Path(target).expanduser()
    chosen = parse_options(options) if isinstance(options, str) else dict(options)
    try:
        doc.save(path, format=format, **chosen)
    except (ValueError, TypeError, OSError, ImportError) as error:
        raise HostError(f"could not save {path}: {error}") from error
    return path


def apply_theme(doc: Document, theme: str | Path | Theme = "default", *, role: str | None = None,
                selection: Iterable[Element] = (), color_scheme: str | None = None) -> Theme:
    """Style a drawing with a theme; optionally give the selection a role first.

    Parameters
    ----------
    doc : Document
        The drawing; elements with roles (``role-*`` classes) take the theme's colors and fonts.
    theme : str, Path or Theme, optional
        A built-in theme name, a ``theme.toml`` path or a theme. Defaults to ``"default"``.
    role : str, optional
        A role for every element of `selection`. Defaults to None.
    selection : iterable of Element, optional
        The elements to give `role`. Defaults to none.
    color_scheme : {"light", "dark", "auto"}, optional
        The side of the theme the drawing shows, as :attr:`Document.color_scheme
        <svgwriter.Document.color_scheme>`; ``"auto"`` follows the viewer. Defaults to None, the theme as it is.

    Returns
    -------
    Theme
        The theme applied.

    Raises
    ------
    HostError
        If the theme cannot be loaded or has no such role.

    Examples
    --------
    >>> from svgwriter.tools import host
    >>> doc = host.load(b'<svg xmlns="http://www.w3.org/2000/svg"><rect id="a"/></svg>')
    >>> host.apply_theme(doc, "dracula", role="accent", selection=host.selected(doc, ["a"])).name
    'dracula'
    >>> doc["a"].get("class")
    'role-accent'
    >>> host.apply_theme(doc, "paper", color_scheme="dark").side("dark").label
    'Noir'
    """
    from ...model.theme import Theme

    try:
        if isinstance(theme, Path) or isinstance(theme, str) and theme.endswith(".toml"):
            chosen = Theme.open(Path(theme).expanduser())
        else:
            chosen = Theme.of(theme)
    except (ValueError, OSError, KeyError) as error:
        raise HostError(f"could not load the theme: {error}") from error
    if role:
        if role not in chosen.roles:
            raise HostError(f"theme {chosen.name!r} has no role {role!r}; it has {', '.join(chosen.roles)}")
        for element in selection:
            element.as_role(role)
    try:
        doc.color_scheme = color_scheme
    except ValueError as error:
        raise HostError(str(error)) from error
    doc.theme = chosen
    return chosen


def write(doc: Document, stream: IO[bytes] | None = None) -> None:
    """Give a drawing back to the app as SVG bytes.

    Parameters
    ----------
    doc : Document
        The drawing.
    stream : binary stream, optional
        Where to write. Defaults to None, standard output.

    Examples
    --------
    >>> import io
    >>> from svgwriter.tools import host
    >>> buffer = io.BytesIO()
    >>> host.write(host.load(b'<svg xmlns="http://www.w3.org/2000/svg"/>'), buffer)
    >>> buffer.getvalue().startswith(b"<?xml")
    True
    """
    target = stream if stream is not None else sys.stdout.buffer
    target.write(doc.to_string().encode("utf-8"))
    target.flush()


@contextmanager
def reported_warnings(stream: IO[str] | None = None) -> Iterator[None]:
    """Collect warnings (a missing font family, ...) and list each once afterwards.

    Warnings never stop the action: svgwriter falls back (a missing family resolves
    to an installed font) and the drawing is still returned.

    Parameters
    ----------
    stream : text stream, optional
        Where to list them, one ``Warning: ...`` line each. Defaults to None, standard error.

    Examples
    --------
    >>> import io, warnings
    >>> from svgwriter.tools import host
    >>> out = io.StringIO()
    >>> with host.reported_warnings(out):
    ...     warnings.warn("font not found")
    ...     warnings.warn("font not found")
    >>> out.getvalue()
    'Warning: font not found\\n'
    """
    target = stream if stream is not None else sys.stderr
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            yield
        finally:
            for message in dict.fromkeys(f"Warning: {warning.message}" for warning in caught):
                target.write(message + "\n")
