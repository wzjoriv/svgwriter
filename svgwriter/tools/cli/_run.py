"""
``run``: run a svgwriter script the way an app plugin does, write the drawing it made and report the outcome.
"""

from __future__ import annotations

import base64
import contextlib
import io
import json
import linecache
import os
import sys
import time
import traceback
import types
import warnings
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import click

from ... import formats
from ..._internal._pictured import REDIRECT
from ...document import Document
from ..show import show
from ._constants import (
    EXIT_ERROR,
    EXIT_FAILURE,
    JSON_INDENT,
    RUN_DRAWING,
    RUN_FORMAT,
    RUN_NAME,
    RUN_POLL_SECONDS,
    RUN_SCHEMA,
    RUN_STDIN_NAME,
    STANDARD_STREAM,
)

__all__ = ["add_run_command", "run_script", "split_target"]


def split_target(target: str) -> tuple[str, str | None]:
    """The script and the name after its last ``:``, when that name is an identifier.

    Parameters
    ----------
    target : str
        ``SCRIPT`` or ``SCRIPT:NAME``; ``-`` is standard input.

    Returns
    -------
    tuple of (str, str or None)
        The script path (or ``-``) and the name, None when not given.

    Examples
    --------
    >>> from svgwriter.tools.cli._run import split_target
    >>> split_target("card.py:main"), split_target("-:poster"), split_target(r"C:\\art\\card.py")
    (('card.py', 'main'), ('-', 'poster'), ('C:\\\\art\\\\card.py', None))
    """
    head, separator, name = target.rpartition(":")
    if separator and name.isidentifier() and (head == STANDARD_STREAM or len(head) > 1):
        return head, name
    return target, None


class _Failure(Exception):
    """A run that stopped: the report's ``error`` and the exit status."""

    def __init__(self, error: dict[str, Any], status: int) -> None:
        super().__init__(error["message"])
        self.error = error
        self.status = status


def _column(source_line: str, offset: int | None) -> int | None:
    """1-based character column from a 0-based UTF-8 byte *offset* into *source_line*.

    Without an offset (Python 3.10 tracebacks have none) the column is the line's first character.
    """
    if offset is None:
        stripped = source_line.lstrip()
        return len(source_line) - len(stripped) + 1 if stripped else None
    return len(source_line.encode("utf-8")[:offset].decode("utf-8", errors="ignore")) + 1


def _describe(error: BaseException, filename: str | None) -> dict[str, Any]:
    """The report's ``error`` for *error*, located at the innermost line of the script *filename*."""
    file = line = column = None
    shown = error.__traceback__
    if isinstance(error, SyntaxError) and error.filename == filename:
        file, line, column = filename, error.lineno, error.offset
        message = error.msg
        text = "".join(traceback.format_exception_only(type(error), error))
    else:
        message = str(error)
        while shown is not None and shown.tb_frame.f_code.co_filename != filename:
            shown = shown.tb_next
        frames = [frame for frame in traceback.extract_tb(error.__traceback__) if frame.filename == filename]
        if frames:
            last = frames[-1]
            file, line = filename, last.lineno
            column = _column(linecache.getline(last.filename, line or 0), getattr(last, "colno", None))
        if shown is None and isinstance(error, OSError):
            text = "".join(traceback.format_exception_only(type(error), error))
        else:
            text = "".join(traceback.format_exception(type(error), error, shown or error.__traceback__))
    return {"type": type(error).__name__, "message": message, "file": file, "line": line, "column": column,
            "traceback": text}


def _script_frame(filename: str) -> types.FrameType | None:
    frame = sys._getframe(1)
    while frame is not None and frame.f_code.co_filename != filename:
        frame = frame.f_back  # type: ignore[assignment]
    return frame


@contextlib.contextmanager
def _caught_warnings(filename: str, into: dict[tuple[Any, ...], dict[str, Any]]) -> Iterator[None]:
    """Keep each distinct warning in *into*, with the line of *filename* that led to it."""

    def keep(message: Warning | str, category: type[Warning], *_: Any, **__: Any) -> None:
        frame = _script_frame(filename)
        found = {"type": category.__name__, "message": str(message),
                 "file": filename if frame else None, "line": frame.f_lineno if frame else None}
        into.setdefault(tuple(found.values()), found)

    with warnings.catch_warnings():
        warnings.simplefilter("always")
        warnings.showwarning = keep
        yield


@contextlib.contextmanager
def _script_scope(filename: str, source: str, path: Path | None) -> Iterator[None]:
    """``sys.argv``, ``sys.path`` and the line cache as for ``python SCRIPT``; the script's own modules forgotten after.

    The script's modules are imported without writing bytecode, so an edit in the same second as the last run
    (same size and mtime) is never served from a stale cache, and no ``__pycache__`` is left beside the script.
    """
    import importlib

    folder = (path.parent if path else Path.cwd()).resolve()
    argv, before, bytecode = sys.argv, set(sys.modules), sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    importlib.invalidate_caches()
    cached = filename in linecache.cache
    sys.argv = [filename]
    sys.path.insert(0, str(folder))
    if path is None:
        linecache.cache[filename] = (len(source), None, source.splitlines(keepends=True), filename)
    try:
        yield
    finally:
        sys.argv = argv
        sys.dont_write_bytecode = bytecode
        with contextlib.suppress(ValueError):
            sys.path.remove(str(folder))
        if path is None and not cached:
            linecache.cache.pop(filename, None)
        for name in set(sys.modules) - before:
            file = getattr(sys.modules[name], "__file__", None)
            if file and Path(file).resolve().is_relative_to(folder):
                del sys.modules[name]


def _drawing(namespace: dict[str, Any], name: str | None, shown: list[Document], filename: str) -> Document:
    if name is not None:
        if name not in namespace:
            raise LookupError(f"{filename} defines no {name!r}")
        value = namespace[name]
        if callable(value) and not isinstance(value, Document):
            value = value()
    elif RUN_DRAWING in namespace:
        value = namespace[RUN_DRAWING]
    elif shown:
        return shown[-1]
    else:
        raise LookupError(f"{filename} defines no {RUN_DRAWING!r} and shows nothing; set doc = svg.Document(...), "
                          f"call show(), or name the drawing as SCRIPT:NAME (code under "
                          f"'if __name__ == \"__main__\":' does not run)")
    pictured: list[Document] = []
    show(value, viewer=pictured.append)
    return pictured[0]


def _format_of(target: str, format: str | None) -> str:
    if format is not None:
        return format
    if target != STANDARD_STREAM:
        exporter = formats.writer(target)
        if exporter is not None:
            return exporter.name
    return RUN_FORMAT


def _write(doc: Document, targets: Sequence[str], format: str | None, embed: bool) -> list[dict[str, Any]]:
    """Export *doc* to every target, all in memory first so a failed export writes nothing."""
    encoded = []
    for target in targets:
        chosen = _format_of(target, format)
        data = doc.export(chosen)
        encoded.append((target, chosen, data.encode("utf-8") if isinstance(data, str) else data,
                        isinstance(data, str)))
    outputs = []
    for target, chosen, data, text in encoded:
        entry: dict[str, Any] = {"path": target, "format": chosen, "bytes": len(data)}
        if target != STANDARD_STREAM:
            Path(target).write_bytes(data)
        elif embed:
            entry["encoding"] = "utf-8" if text else "base64"
            entry["data"] = data.decode("utf-8") if text else base64.b64encode(data).decode("ascii")
        else:
            sys.stdout.buffer.write(data)
            sys.stdout.buffer.flush()
        outputs.append(entry)
    return outputs


def _read(script: str) -> tuple[str, str, Path | None]:
    if script == STANDARD_STREAM:
        return sys.stdin.read(), RUN_STDIN_NAME, None
    path = Path(script)
    return path.read_text(encoding="utf-8"), str(path), path


def run_script(target: str, outputs: Sequence[str] = (STANDARD_STREAM,), format: str | None = None, *,
               embed: bool = False) -> tuple[int, dict[str, Any]]:
    """Run a script, write the drawing it made to *outputs* and report what happened.

    The script runs as a module named ``__svgwriter_run__`` (so code under
    ``if __name__ == "__main__":`` stays out) with its folder first on ``sys.path``. The drawing
    is the name after ``SCRIPT:``, called when it is a function; otherwise the module-level ``doc``;
    otherwise the last picture the script showed. ``show()`` keeps pictures instead of opening them.

    Parameters
    ----------
    target : str
        ``SCRIPT`` or ``SCRIPT:NAME``; ``-`` reads the script from standard input.
    outputs : sequence of str, optional
        Files to write, each in the format of its extension; ``-`` is standard output. Defaults to standard
        output.
    format : str, optional
        The exporter for every output. Defaults to None, which follows each extension, SVG for ``-``.
    embed : bool, optional
        Put what goes to ``-`` in the report (``data``, with its ``encoding``) instead of writing it.
        Defaults to False.

    Returns
    -------
    tuple of (int, dict)
        The exit status (0, 1 when the script or the export fails, 2 when the script cannot be read or an
        output cannot be written) and the report: ``schema``, ``ok``, ``script``, ``outputs``,
        ``warnings``, ``stdout`` and, when not ok, ``error``.

    Examples
    --------
    >>> import io, sys
    >>> from svgwriter.tools.cli._run import run_script
    >>> sys.stdin = io.StringIO("import svgwriter as svg\\ndoc = svg.Document(10, 10)\\nx = 1 / 0\\n")
    >>> status, report = run_script("-", embed=True)
    >>> sys.stdin = sys.__stdin__
    >>> status, report["ok"], report["error"]["type"], report["error"]["line"]
    (1, False, 'ZeroDivisionError', 3)
    """
    script, name = split_target(target)
    caught: dict[tuple[Any, ...], dict[str, Any]] = {}
    printed = io.StringIO()
    report: dict[str, Any] = {"schema": RUN_SCHEMA, "ok": False, "script": script, "outputs": []}
    try:
        try:
            source, filename, path = _read(script)
        except (OSError, UnicodeDecodeError) as error:
            raise _Failure(_describe(error, None), EXIT_ERROR) from None
        report["script"] = filename
        shown: list[Document] = []
        namespace: dict[str, Any] = {"__name__": RUN_NAME, "__file__": filename, "__builtins__": __builtins__}
        token = REDIRECT.set(shown.append)
        try:
            with _script_scope(filename, source, path), _caught_warnings(filename, caught):
                try:
                    with contextlib.redirect_stdout(printed):
                        exec(compile(source, filename, "exec"), namespace)
                        doc = _drawing(namespace, name, shown, filename)
                except Exception as error:
                    raise _Failure(_describe(error, filename), EXIT_FAILURE) from None
                try:
                    report["outputs"] = _write(doc, outputs, format, embed)
                except OSError as error:
                    raise _Failure(_describe(error, None), EXIT_ERROR) from None
                except Exception as error:
                    raise _Failure(_describe(error, None), EXIT_FAILURE) from None
        finally:
            REDIRECT.reset(token)
    except _Failure as failure:
        report["error"] = failure.error
        status = failure.status
    else:
        report["ok"] = True
        status = 0
    report["warnings"] = list(caught.values())
    report["stdout"] = printed.getvalue()
    return status, report


def _where(entry: dict[str, Any]) -> str:
    parts = [str(part) for part in (entry["file"], entry["line"], entry.get("column")) if part is not None]
    return ":".join(parts) + ": " if parts else ""


def _tell(report: dict[str, Any], as_json: bool, watching: bool) -> None:
    if as_json:
        click.echo(json.dumps(report, indent=None if watching else JSON_INDENT, ensure_ascii=False))
        return
    if report["stdout"]:
        click.echo(report["stdout"], nl=False, err=True)
    for entry in report["warnings"]:
        click.echo(f"{_where(entry)}Warning: {entry['message']}", err=True)
    if not report["ok"]:
        error = report["error"]
        click.secho(f"svgwriter: error: {_where(error)}{error['type']}: {error['message']}", fg="red", err=True)
        shown = linecache.getline(error["file"], error["line"]).strip() if error["file"] and error["line"] else ""
        if shown:
            click.echo(f"    {shown}", err=True)
        return
    for entry in report["outputs"]:
        if entry["path"] != STANDARD_STREAM:
            click.echo(entry["path"])


def _modified(script: str) -> float:
    try:
        return os.stat(script).st_mtime
    except OSError:
        return 0.0


@click.command(context_settings={"ignore_unknown_options": True})
@click.argument("target", metavar="SCRIPT")
@click.option("-o", "--out", "--output", "outputs", multiple=True,
              help="file to write, its extension picks the format; - is stdout (repeat for more; default: -)")
@click.option("-f", "--format", "format",
              help=f"exporter for every output (default: from the extension, {RUN_FORMAT} for -)")
@click.option("--json", "as_json", is_flag=True,
              help="print a JSON report on stdout; the drawing for - goes inside it")
@click.option("--watch", is_flag=True, help="run again each time the script is saved (Ctrl+C stops)")
def run(target: str, outputs: tuple[str, ...], format: str | None, as_json: bool, watch: bool) -> None:
    """Run a svgwriter script and write the drawing it made.

    SCRIPT is a Python file, or - for standard input; SCRIPT:NAME takes the drawing from NAME (called
    when it is a function). Otherwise the drawing is the module-level doc, else the last picture the
    script showed. The script runs with __name__ set to "__svgwriter_run__", so code under
    `if __name__ == "__main__":` is skipped; show() calls keep the picture instead of opening it.
    """
    script, _ = split_target(target)
    targets = outputs or (STANDARD_STREAM,)
    if sum(path == STANDARD_STREAM for path in targets) > 1:
        raise click.BadParameter("standard output (-) can be written once", param_hint="-o")
    if format is not None and format not in formats.writers():
        raise click.BadParameter(f"no exporter {format!r}; svgwriter writes {', '.join(formats.writers())}",
                                 param_hint="--format")
    if watch and script == STANDARD_STREAM:
        raise click.UsageError("--watch needs a script file, not standard input")
    status, report = run_script(target, targets, format, embed=as_json)
    _tell(report, as_json, watch)
    if not watch:
        if status:
            raise click.exceptions.Exit(status)
        return
    seen = _modified(script)
    try:
        while True:
            time.sleep(RUN_POLL_SECONDS)
            if _modified(script) != seen:
                seen = _modified(script)
                _tell(run_script(target, targets, format, embed=as_json)[1], as_json, watch)
    except KeyboardInterrupt:
        return


def add_run_command(app: click.Group) -> None:
    """Register ``run``.

    Parameters
    ----------
    app : click.Group
        The command line application.

    Examples
    --------
    >>> from svgwriter.tools.cli import app
    >>> "run" in app.commands
    True
    """
    app.add_command(run)
