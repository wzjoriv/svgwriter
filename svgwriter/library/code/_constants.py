"""
Constants for ``svgwriter.library.code``: the token roles, the measures of a code block and the plain languages.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "BASELINE",
    "CODE_PADDING",
    "CODE_RADIUS",
    "EXTRA",
    "GUTTER_GAP",
    "LINE_HEIGHT",
    "PLAIN_LANGUAGES",
    "TAB_SIZE",
    "TOKEN_ROLES",
]

TOKEN_ROLES: Final = {
    "Keyword": "keyword", "Keyword.Constant": "constant", "Keyword.Type": "type",
    "Name.Builtin": "function", "Name.Builtin.Pseudo": "constant", "Name.Function": "function",
    "Name.Class": "type", "Name.Exception": "type", "Name.Decorator": "decorator", "Name.Tag": "keyword",
    "Name.Attribute": "function", "Name.Constant": "constant", "Name.Label": "decorator",
    "Name.Entity": "constant", "Literal.String": "string", "Literal.Number": "number",
    "Comment": "comment", "Comment.Preproc": "decorator", "Operator": "operator", "Operator.Word": "keyword",
    "Punctuation": "punctuation", "Generic.Inserted": "inserted", "Generic.Deleted": "deleted",
    "Generic.Prompt": "prompt", "Generic.Output": "output", "Generic.Heading": "keyword",
    "Generic.Subheading": "function", "Generic.Error": "error", "Generic.Traceback": "error", "Error": "error",
}
"""The code role (``code.<name>``) of each Pygments token type; a type not listed takes its parent's, and
names, text and whitespace stay in the line's own color."""
PLAIN_LANGUAGES: Final = frozenset({"text", "plain", "none"})
"""Language names that mean no highlighting."""
EXTRA: Final = "pip install 'pysvgwriter[code]'"
"""The install command for the highlighter."""

CODE_PADDING: Final = 12.0
"""Space around the code inside a block's background, in user units."""
CODE_RADIUS: Final = 6.0
"""Corner radius of a block's background."""
LINE_HEIGHT: Final = 1.5
"""Distance between baselines as a multiple of the font size."""
GUTTER_GAP: Final = 1.5
"""Room between the line numbers and the code, in character widths."""
TAB_SIZE: Final = 4
"""Columns a tab advances to the next multiple of."""
BASELINE: Final = 0.35
"""How far below a line's middle its baseline sits, as a fraction of the font size."""
