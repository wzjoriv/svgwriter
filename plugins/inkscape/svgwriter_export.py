"""Inkscape effect: save the open drawing through svgwriter to another format.

Any format svgwriter exports works (``pptx`` with animations, ``tikz``,
``gcode``, ``pdf``, ...). The drawing itself is returned to Inkscape unchanged.
"""

from __future__ import annotations

from svgwriter_extension import multiline, parser, run

__all__ = ["main"]

FROM_EXTENSION = "auto"


def main(argv: list[str] | None = None) -> None:
    """Export the drawing to ``--output`` in ``--format`` and echo it back."""
    from svgwriter.tools import host

    arguments = parser("Save an Inkscape drawing through svgwriter.")
    arguments.add_argument("--output", default="", help="file to write")
    arguments.add_argument("--format", default=FROM_EXTENSION, help="exporter name, or auto for the file extension")
    arguments.add_argument("--options", default="", help="exporter options as name=value pairs")
    options, _ = arguments.parse_known_args(argv)
    doc = host.load(options.input_file)
    host.save(doc, options.output, format=None if options.format == FROM_EXTENSION else options.format,
              options=multiline(options.options))
    host.write(doc)


if __name__ == "__main__":
    run(main)
