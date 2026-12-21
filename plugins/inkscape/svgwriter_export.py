"""Inkscape effect: save the open drawing through svgwriter to another format.

Any format svgwriter writes works (``pptx`` with animations, ``pdf``, ``tikz``,
``gcode``, animated ``gif``, ``video``, ...). The drawing itself is returned to Inkscape unchanged.
"""

from __future__ import annotations

from svgwriter_extension import fail, multiline, parser, run

__all__ = ["main"]

FROM_EXTENSION = "auto"


def main(argv: list[str] | None = None) -> None:
    """Save the drawing to ``--file`` in ``--format`` and give it back unchanged."""
    from svgwriter.tools import host

    arguments = parser("Save an Inkscape drawing through svgwriter.")
    arguments.add_argument("--file", default="", help="file to write")
    arguments.add_argument("--format", default=FROM_EXTENSION, help="exporter name, or auto for the file extension")
    arguments.add_argument("--options", default="", help="exporter options as name=value pairs")
    options, _ = arguments.parse_known_args(argv)
    if not options.file.strip():
        fail("Choose a file under Save as first.")
    doc = host.load(options.input_file)
    host.save(doc, options.file, format=None if options.format == FROM_EXTENSION else options.format,
              options=multiline(options.options))
    host.write(doc)


if __name__ == "__main__":
    run(main)
