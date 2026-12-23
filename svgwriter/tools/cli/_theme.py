"""
``theme check``, ``theme keys`` and ``theme explain``: theme files and keys from the command line.
"""

from __future__ import annotations

from pathlib import Path

import click

from ._constants import EXIT_FAILURE

__all__ = ["add_theme_commands"]


def _theme(name: str, scheme: str | None = None) -> object:
    from ...errors import ThemeError
    from ...model.theme.theme import Theme, themes

    try:
        found = Theme.open(name) if name.lower().endswith(".toml") else themes.get(name)
    except KeyError as error:
        raise click.UsageError(str(error.args[0] if error.args else error)) from None
    except ThemeError as error:
        raise click.UsageError(str(error)) from None
    return found if scheme is None else found.side(scheme)


_SCHEME = click.option("--color-scheme", "scheme", type=click.Choice(["light", "dark"]), default=None,
                       help="the theme's light or dark side (default: the theme as it is)")


@click.group(name="theme")
def theme() -> None:
    """Check theme files and list theme keys."""


@theme.command(name="check")
@click.argument("files", nargs=-1, required=True, type=click.Path(path_type=Path))
def check(files: tuple[Path, ...]) -> None:
    """Report every problem of each theme FILE: unknown keys, bad values and the keys that use them."""
    from ...model.theme.theme import Theme

    failed = False
    for path in files:
        problems = Theme.check(path)
        if not problems:
            click.echo(f"{path}: ok")
            continue
        failed = True
        for problem in problems:
            click.echo(f"{path}: {problem}")
    if failed:
        raise SystemExit(EXIT_FAILURE)


@theme.command(name="keys")
@click.argument("name", default="default")
@click.option("--prefix", default=None, help="only keys starting with it, such as dimensions.code")
@_SCHEME
def keys(name: str, prefix: str | None, scheme: str | None) -> None:
    """List the keys of theme NAME (a built-in name or a .toml file): written value, value and origin."""
    for row in _theme(name, scheme).keys(prefix):  # type: ignore[attr-defined]
        shown = f"{row.written} = {row.value}" if row.is_formula else f"{row.value}"
        click.echo(f"{row.key} = {shown}  ({row.origin})")


@theme.command(name="explain")
@click.argument("name")
@click.argument("key")
@_SCHEME
def explain(name: str, key: str, scheme: str | None) -> None:
    """Show how KEY of theme NAME gets its value, through each key it uses."""
    from ...errors import ThemeError

    try:
        click.echo(_theme(name, scheme).explain(key))  # type: ignore[attr-defined]
    except ThemeError as error:
        raise click.UsageError(str(error)) from None


def add_theme_commands(app: click.Group) -> None:
    """Register ``theme`` and its ``check``, ``keys`` and ``explain`` commands.

    Parameters
    ----------
    app : click.Group
        The command line application.

    Examples
    --------
    >>> from svgwriter.tools.cli import app
    >>> sorted(app.commands["theme"].commands)
    ['check', 'explain', 'keys']
    """
    app.add_command(theme)
