"""The ``svgwriter`` command line (also ``python -m svgwriter``).

Commands
--------
new                 start a design project from a preset
build               write a project's outputs
presets             list project presets
run                 run a svgwriter script and write its drawing; --json reports for app plugins
preview             serve a live page that redraws as controls move and files change
shapes, elements    list registered composite shapes and element classes
sizes               list named canvas sizes
draw                write a registered shape
format, info        re-serialize or summarize an SVG file
animate             render the scenes of a file to mp4/gif/webm/png frames (ffmpeg)
render              rasterize scenes or an SVG file to PNG (skia-python)
outline             write text as glyph outlines (skia-python)
doctor              what works here, what is missing and how to install it
theme               check theme files (theme check FILE), list and explain theme keys
"""

from __future__ import annotations

from collections.abc import Sequence

import click

from ... import __version__
from ._basic import add_basic_commands
from ._constants import EXIT_ERROR, EXIT_FAILURE
from ._doctor import add_doctor_command
from ._media import add_media_commands
from ._project import add_project_commands
from ._run import add_run_command
from ._theme import add_theme_commands

__all__ = ["app", "main"]


@click.group(name="svgwriter", invoke_without_command=True,
             help="Start design projects and build them; write, reformat, inspect and animate SVG 1.1 files.")
@click.version_option(__version__, "--version", prog_name="svgwriter", message="%(prog)s %(version)s",
                      help="show the version and exit")
@click.pass_context
def app(context: click.Context) -> None:
    """The ``svgwriter`` application: a :class:`click.Group`; ``app.add_command(command)`` adds a command."""
    if context.invoked_subcommand is None:
        click.echo(context.get_help())


add_project_commands(app)
add_run_command(app)
add_basic_commands(app)
add_media_commands(app)
add_doctor_command(app)
add_theme_commands(app)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line.

    Parameters
    ----------
    argv : sequence of str, optional
        Arguments without the program name. Defaults to ``sys.argv[1:]``.

    Returns
    -------
    int
        The exit status: 0 on success, 1 when a command fails, 2 for a usage error or a file that
        cannot be read or written; errors are one line on stderr, without a traceback.

    Examples
    --------
    >>> from svgwriter.tools.cli import main
    >>> main(["draw", "star", "--size", "50", "--compact"])  # doctest: +ELLIPSIS
    <?xml ...?>
    <svg ...</svg>0
    """
    try:
        status = app.main(args=list(argv) if argv is not None else None, prog_name="svgwriter", standalone_mode=False)
    except click.ClickException as error:
        error.show()
        return error.exit_code
    except click.Abort:
        click.secho("Aborted!", fg="red", err=True)
        return EXIT_FAILURE
    except (OSError, ValueError, TypeError) as error:
        click.secho(f"svgwriter: error: {error}", fg="red", err=True)
        return EXIT_ERROR
    return status if isinstance(status, int) else 0


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
