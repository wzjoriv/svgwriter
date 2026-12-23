"""Inkscape effect: style the drawing with an svgwriter theme.

Elements carrying svgwriter roles (``role-*`` classes) take the colors and
fonts of a built-in theme or of a ``theme.toml``; the selection can be given a
role first.
"""

from __future__ import annotations

from pathlib import Path

from svgwriter_extension import parser, run

__all__ = ["main"]


def main(argv: list[str] | None = None) -> None:
    """Apply ``--theme`` (or ``--theme-file``) and print the restyled drawing."""
    from svgwriter.tools import host

    arguments = parser("Apply an svgwriter theme to an Inkscape drawing.")
    arguments.add_argument("--theme", default="default", help="a built-in theme name")
    arguments.add_argument("--color-scheme", default="", dest="color_scheme",
                           help="light, dark or auto (follow the viewer); empty for the theme as it is")
    arguments.add_argument("--theme-file", default="", dest="theme_file", help="a theme.toml, used instead of --theme")
    arguments.add_argument("--role", default="", help="give the selected objects this role first")
    options, _ = arguments.parse_known_args(argv)
    doc = host.load(options.input_file)
    theme = Path(options.theme_file) if options.theme_file else options.theme
    host.apply_theme(doc, theme, role=options.role.strip() or None, selection=host.selected(doc, options.ids),
                     color_scheme=options.color_scheme.strip() or None)
    host.write(doc)


if __name__ == "__main__":
    run(main)
