"""Themes: palettes, fonts and role styles that documents apply as CSS classes.

A :class:`Theme` is immutable. Elements opt in with ``element.as_role("box")``; a document writes one
``<style>`` rule per role it uses, so the SVG stays portable and can be restyled by swapping the sheet.
Built-in themes are families with a light and a dark side, picked with ``color_scheme``: ``default``, ``paper``
(dark: Noir), ``print``, ``mono``, ``brutalist``, ``dracula`` (light: Alucard), ``one`` (One Light and One Dark)
and ``sketch``. They ship as TOML files in ``svgwriter/model/theme/builtin``.
"""

from __future__ import annotations

from .data import ThemeData
from .fonts import Fonts
from .palette import Palette, PaletteGroup
from .roles import Role, Roles
from .theme import Theme

__all__ = ["Fonts", "Palette", "PaletteGroup", "Role", "Roles", "Theme", "ThemeData"]


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
