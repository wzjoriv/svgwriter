"""
Constants for converting equations between LaTeX, MathML, AsciiMath and Office Math (OMML).
"""

from __future__ import annotations

from typing import Final

__all__ = ["ACCENT_COMMANDS", "BAR_CHARS", "FUNCTION_NAMES", "GROUP_CHARS", "LATEX_ESCAPES", "MATHML_NS", "M_NS",
           "NARY_CHARS"]

M_NS: Final = "http://schemas.openxmlformats.org/officeDocument/2006/math"
MATHML_NS: Final = "http://www.w3.org/1998/Math/MathML"
NARY_CHARS: Final = frozenset("∑∏∐∫∬∭∮∯∰⋃⋂⋁⋀"
                              "⨀⨁⨂⨄⨆")
BAR_CHARS: Final = frozenset("―¯‾_̲")
GROUP_CHARS: Final = frozenset("⏞⏟")
ACCENT_COMMANDS: Final = {"^": r"\hat", "\u0302": r"\hat", "\u02c6": r"\hat", "~": r"\tilde", "\u0303": r"\tilde",
                          "\u02dc": r"\tilde", "\u00af": r"\bar", "\u0304": r"\bar", "\u02d9": r"\dot",
                          "\u0307": r"\dot", "\u00a8": r"\ddot", "\u0308": r"\ddot", "\u2192": r"\vec",
                          "\u20d7": r"\vec", "\u02c7": r"\check", "\u030c": r"\check", "\u00b4": r"\acute",
                          "\u0301": r"\acute", "`": r"\grave", "\u0300": r"\grave", "\u02d8": r"\breve", "\u0306": r"\breve"}
"""LaTeX accent commands by the accent character of an Office equation."""
FUNCTION_NAMES: Final = frozenset({"sin", "cos", "tan", "cot", "sec", "csc", "sinh", "cosh", "tanh", "coth", "arcsin",
                                   "arccos", "arctan", "log", "ln", "lg", "exp", "lim", "max", "min", "sup", "inf",
                                   "det", "dim", "gcd", "deg", "arg", "ker", "Pr", "hom"})
"""Function names LaTeX writes upright with a command of their own."""
LATEX_ESCAPES: Final = {"{": r"\{", "}": r"\}", "%": r"\%", "#": r"\#", "&": r"\&", "$": r"\$", "_": r"\_",
                        "\\": r"\backslash "}
"""Characters of equation text that LaTeX reads as markup, written as themselves."""
