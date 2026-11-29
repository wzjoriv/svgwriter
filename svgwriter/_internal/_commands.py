"""
The registry of command-line commands, kept free of ``click`` so ``svg.registry`` imports cheaply.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from ._registry import Registry

if TYPE_CHECKING:
    import click

__all__ = ["COMMANDS"]

COMMANDS: Final[Registry[click.Command]] = Registry("command")
"""Commands beside the built-in ones, ``svg.registry.command``; plugins use the ``svgwriter.command`` group."""
