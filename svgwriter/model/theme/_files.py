"""
Theme files: ``Theme.open``, ``save``, ``from_toml`` and ``to_toml``.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING

from ._toml_read import load_theme_file, theme_from_toml
from ._toml_write import theme_to_toml

if TYPE_CHECKING:
    from ...types import PathLike
    from .theme import Theme

__all__ = ["ThemeFiles"]


class ThemeFiles:
    """Reading and writing TOML theme files; mixed into :class:`~svgwriter.Theme`."""

    __slots__ = ()

    @classmethod
    def open(cls, path: PathLike) -> Theme:
        """Read a TOML theme file (see :meth:`from_toml`).

        ``extends`` may name another theme file instead of a registered theme: a value ending in ``.toml``
        is a path relative to this file, so a variant (``theme-dark.toml``) holds only what differs from
        ``theme.toml``. Files can chain; a cycle raises :class:`~svgwriter.errors.ThemeError`.

        Parameters
        ----------
        path : str or os.PathLike
            The file.

        Returns
        -------
        Theme
            The theme. It remembers the file's text, so :meth:`save` keeps its comments and layout.

        Raises
        ------
        ThemeError
            If the file is not a valid theme; the message starts with the file's path.

        Examples
        --------
        >>> import svgwriter as svg, tempfile, pathlib
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     path = pathlib.Path(folder) / "night.toml"
        ...     svg.themes.get("default").dark.replace(name="night").save(path)
        ...     svg.Theme.open(path).name
        'night'

        ``extends`` naming a sibling file:

        >>> with tempfile.TemporaryDirectory() as folder:
        ...     svg.themes.get("default").dark.replace(name="night").save(pathlib.Path(folder) / "night.toml")
        ...     _ = (pathlib.Path(folder) / "dim.toml").write_text('extends = "night.toml"\\n[palette]\\nprimary = "#336699"\\n')
        ...     dim = svg.Theme.open(pathlib.Path(folder) / "dim.toml")
        >>> dim.name, dim.palette["primary"].hex, dim.extends
        ('night', '#336699', 'night.toml')
        """
        return load_theme_file(Path(os.fspath(path)))

    def save(self, path: PathLike) -> None:
        """Write the theme as TOML (see :meth:`to_toml`).

        The file is written whole or not at all: the text goes to a temporary file beside it, which then replaces
        it, so an error or a crash midway leaves the old file as it was.

        Parameters
        ----------
        path : str or os.PathLike
            The file to write.

        Examples
        --------
        >>> import svgwriter as svg, tempfile, pathlib
        >>> with tempfile.TemporaryDirectory() as folder:
        ...     path = pathlib.Path(folder) / "night.toml"
        ...     svg.themes.get("default").dark.replace(name="night").save(path)
        ...     print(path.read_text(encoding="utf-8"))
        name = "night"
        extends = {theme = "default", color_scheme = "dark"}
        <BLANKLINE>
        """
        import tempfile

        target = Path(os.fspath(path))
        text = self.to_toml()
        handle, temporary = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
        try:
            with os.fdopen(handle, "w", encoding="utf-8", newline="") as stream:
                stream.write(text)
            os.replace(temporary, target)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise

    @classmethod
    def from_toml(cls, text: str) -> Theme:
        """Build a theme from TOML text.

        The file is a variant of ``extends`` (a registered name, default ``"default"``) with
        ``name``, ``[palette]`` (with groups such as ``[palette.tiger]``), ``[fonts]`` (with ``[fonts.sizes]``,
        ``[fonts.weights]`` and the ``[fonts.scale]`` type scale) and ``[roles.<name>]`` tables. Values are text,
        numbers, color arrays (``[r, g, b]`` or ``[r, g, b, a]``: all floats from 0 to 1 or all integers from 0 to
        255), ``{palette.name}`` / ``{fonts.sizes.name}`` references and expressions marked with a leading ``=``;
        nothing in the file runs Python. ``fonts.family`` and ``fonts.monospace`` are a family name or a list
        of font files (relative to the theme file when read with :meth:`open`), which become a
        :class:`~svgwriter.Typeface`. Any other table or key is data of your own, kept in :attr:`data`; a table
        named close to a known one (``[pallete]``) warns.

        Parameters
        ----------
        text : str
            The TOML document.

        Returns
        -------
        Theme
            The theme. It remembers *text*, so :meth:`to_toml` keeps its comments and layout.

        Raises
        ------
        ThemeError
            On invalid TOML, unknown keys of a known table, unsupported values, unknown references or cycles.

        Examples
        --------
        >>> import svgwriter as svg
        >>> theme = svg.Theme.from_toml('''
        ... name = "night"
        ... extends = {theme = "default", color_scheme = "dark"}
        ... [palette]
        ... primary = "#ff8800"
        ... accent = "{palette.primary}"
        ... [roles.badge]
        ... fill = "{palette.accent}"
        ... ''')
        >>> theme.style("badge")["fill"].hex
        '#ff8800'
        """
        return theme_from_toml(text)

    def to_toml(self) -> str:
        """The theme as TOML: what differs from the theme it extends.

        Returns
        -------
        str
            The TOML document; :meth:`from_toml` reads it back to an equal theme.

        Raises
        ------
        ThemeError
            If the theme it extends is no longer registered.

        Notes
        -----
        Text values are written as given, so references and expressions stay live. Values given
        as Python functions are written as what they resolve to. A theme read from a file is
        written into that file's text: unchanged entries, comments and layout stay as they were,
        and only edited or new keys change. :meth:`~svgwriter.Theme.replace` on a registered theme
        records it as ``extends`` (a side of one as ``extends = {theme = "paper", color_scheme = "dark"}``); a theme
        built directly with ``Theme(...)`` is written in full, over ``default``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> text = '''# brand colors
        ... extends = "paper"
        ...
        ... [palette]
        ... primary = "#7c3aed"   # violet
        ... '''
        >>> theme = svg.Theme.from_toml(text).replace(palette={"accent": "{palette.primary}"})
        >>> print(theme.to_toml())
        # brand colors
        extends = "paper"
        <BLANKLINE>
        [palette]
        primary = "#7c3aed"   # violet
        accent = "{palette.primary}"
        <BLANKLINE>
        """
        return theme_to_toml(self)  # type: ignore[arg-type]
