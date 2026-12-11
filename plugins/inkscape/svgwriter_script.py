"""Inkscape effect: run Python code on the open drawing with svgwriter.

The code sees ``doc`` (the drawing as a ``svgwriter.Document``), ``svg`` (the
svgwriter module), ``selection`` (the selected elements) and ``math``; the
drawing is written back to Inkscape when it finishes. Errors are reported with
the line number of the code that raised them.
"""

from __future__ import annotations

from pathlib import Path

from svgwriter_extension import fail, multiline, parser, run

__all__ = ["main"]


def main(argv: list[str] | None = None) -> None:
    """Read the drawing, run the code from ``--code`` or ``--script`` and print the result."""
    from svgwriter.tools import host

    arguments = parser("Run svgwriter code on an Inkscape drawing.")
    arguments.add_argument("--code", default="", help="Python code (Inkscape escapes newlines as \\n)")
    arguments.add_argument("--script", default="", help="a .py file to run instead of --code")
    options, _ = arguments.parse_known_args(argv)
    doc = host.load(options.input_file)
    if options.script:
        script = Path(options.script)
        if not script.is_file():
            fail(f"script not found: {script}")
        host.run_code(script.read_text(encoding="utf-8"), doc, host.selected(doc, options.ids), name=str(script))
    else:
        host.run_code(multiline(options.code), doc, host.selected(doc, options.ids))
    host.write(doc)


if __name__ == "__main__":
    run(main)
