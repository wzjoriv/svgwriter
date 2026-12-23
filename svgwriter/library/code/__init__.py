"""Code as real SVG text: ``svg.CodeBlock`` highlights source in the theme's monospace font and code roles.

Highlighting goes through Pygments, the optional ``code`` extra (``pip install 'pysvgwriter[code]'``);
without it code is drawn plain. Token colors are the theme's ``code.*`` roles (``code.keyword``,
``code.string``, ``code.comment``, ...), so themes restyle code like any other text. The block is a component
(``code_block``): a saved file reopens it from its source. :class:`svgwriter.mockups.Editor` and
:class:`svgwriter.mockups.Terminal` draw a window around code.

Examples
--------
>>> import svgwriter as svg
>>> doc = svg.Document(360, 120)
>>> block = doc.add(svg.CodeBlock("for step in range(3):\\n    print(step)", line_numbers=True)).translate(10, 10)
>>> "code_block" in svg.components.list()
True
"""

from __future__ import annotations

from ..._internal._component import COMPONENTS as _COMPONENTS
from ..._internal._component import describe_component as _describe_component
from ..._internal._namespace import public_dir as _public_dir
from ._block import CodeBlock
from ._highlight import display_name, has_highlighter, language_for

__all__ = ["CodeBlock", "display_name", "has_highlighter", "language_for"]

_describe_component(CodeBlock, category="text", preview={
    "code": "def greet(name):\n    # say hello\n    return f\"Hi {name}!\"", "line_numbers": True})
_COMPONENTS.seal()

__dir__ = _public_dir(globals())
