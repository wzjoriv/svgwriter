"""
Equations typeset by TeX, Ziamath or matplotlib mathtext, as glyph outlines or as text in an embedded math font.
"""

from __future__ import annotations

import hashlib
import tempfile
import xml.etree.ElementTree as ElementTree
from importlib.util import find_spec
from pathlib import Path
from typing import TYPE_CHECKING

from ..._internal._constants import (
    ASCIIMATH_SOURCE,
    DISPLAY_SCALE,
    DVISVGM,
    ENGINES,
    ENVIRONMENT_RE,
    EQUATION_ROLE,
    EQUATION_SIZE,
    ID_REFERENCE_RE,
    LATEX,
    LATEX_SOURCE,
    LATEX_TEMPLATE,
    MATH_ROLE,
    MATH_SIZE,
    MATHML_SOURCE,
    MATHTEXT_SIZE,
    MPL_CLOSE,
    MPL_CURVE3,
    MPL_CURVE4,
    MPL_LINETO,
    MPL_MOVETO,
    TEX_DISPLAY_ENVIRONMENTS,
    TEX_SIZE,
    ZIAMATH_ENVIRONMENTS,
    ZIAMATH_SIZE,
)
from ..._internal._errors import DiagramToolError
from ..._internal._platform import available, missing
from ..._internal._tools import find_tool, run_tool, svg_document

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any

    from ...model.elements.structure import Group
    from ._equation import Equation

__all__ = ["asciimath", "available_engines", "latex", "mathml"]


def latex(source: str, *, display: bool = False, font_size: float | None = None, preamble: str = "", engine: str = "auto",
          as_text: bool = False) -> Equation:
    r"""A LaTeX formula or snippet as an equation group.

    With ``engine="auto"`` the first available engine typesets it: real TeX
    (``latex`` + ``dvisvgm``, exact and with every package), then Ziamath
    (pure Python, the ``pysvgwriter[math]`` extra), then matplotlib's mathtext.
    Also available at the top level as ``svg.latex``.

    Parameters
    ----------
    source : str
        Math without delimiters (``r"e^{i\pi} + 1 = 0"``), or any LaTeX body
        when it already contains ``$`` or ``\begin``.
    display : bool, optional
        Typeset math in display style. Defaults to False.
    font_size : float, optional
        The text size to match, as a text's ``font_size`` in user units: ``font_size=20`` sits beside
        ``svg.text(..., font_size=20)``. Defaults to None, size 10.
    preamble : str, optional
        Extra preamble lines (``\usepackage{...}``), TeX only. Defaults to "".
    engine : {"auto", "tex", "ziamath", "mathtext"}, optional
        Which typesetter to use. Defaults to "auto"; ``svg.math.engines``
        lists the ones usable now.
    as_text : bool, optional
        Write real ``<text>`` in the math font instead of outlines: every
        glyph sits exactly where the typesetter put it, stretched delimiters
        and radicals are the font's own size variants and assembly pieces,
        and the used glyphs are embedded as an ``@font-face`` subset, so the
        equation stays selectable and searchable. Needs Ziamath and fontTools
        (``engine`` "auto" or "ziamath"). Defaults to False.

    Returns
    -------
    Equation
        The equation with the start of its baseline at its origin; place it with ``place`` or
        ``align``, or on a line of text with ``right_of(label, align="baseline")``. It has the theme
        role ``text``, so it takes the theme's text color unless given a ``fill``. Its ``data-latex`` and ``data-math-size``
        attributes keep the source and font size, so PowerPoint and Word
        exports write an editable equation instead; a ``<title>`` and an
        ``aria-label`` carry the source for screen readers.

    Raises
    ------
    DiagramToolError
        If ``latex`` or ``dvisvgm`` is missing or the source does not compile.
    ValueError
        For an unknown engine, ``as_text`` with an engine other than Ziamath, or a `font_size` that is not
        positive.

    Examples
    --------
    >>> import svgwriter as svg
    >>> formula = svg.math.latex(r"\int_0^1 x^2\,dx = \frac{1}{3}", engine="mathtext")
    >>> formula.get("data-latex"), formula.get("aria-label")
    ('\\int_0^1 x^2\\,dx = \\frac{1}{3}', '\\int_0^1 x^2\\,dx = \\frac{1}{3}')
    >>> label = svg.text("The area is", x=0, y=30, font_size=20)
    >>> area = svg.math.latex(r"A = \pi r^2", font_size=20, engine="mathtext").right_of(label, gap=6, align="baseline")
    >>> area.baseline_left.y == label.baseline_left.y, area.classes
    (True, ['role-text'])
    """
    scale = _scale(font_size)
    if engine not in ENGINES:
        raise ValueError(f"unknown engine {engine!r}; use one of {', '.join(ENGINES)}")
    if as_text and engine not in ("auto", "ziamath"):
        raise ValueError(f"as_text typesets with Ziamath; use engine='ziamath' or 'auto', not {engine!r}")
    environments = sorted(set(ENVIRONMENT_RE.findall(source)))
    chosen = _engine(engine, environments, as_text)
    if chosen == "tex":
        return _remember(_tex(source, display, preamble), LATEX_SOURCE, source, TEX_SIZE, source, scale)
    if chosen == "ziamath":
        return _remember(_ziamath_group(_ziamath_latex(source, display), as_text=as_text),
                         LATEX_SOURCE, source, ZIAMATH_SIZE, source, scale)
    result = _mathtext(source, display)
    if result is None:
        raise missing("matplotlib", "the mathtext engine", DiagramToolError)
    return _remember(result, LATEX_SOURCE, source, MATHTEXT_SIZE * (DISPLAY_SCALE if display else 1.0), source, scale)


def _handles(engine: str, environments: list[str]) -> bool:
    """Whether *engine* typesets every one of *environments*."""
    if engine == "tex":
        return True
    supported = ZIAMATH_ENVIRONMENTS if engine == "ziamath" else frozenset()
    return all(name in supported for name in environments)


def _engine(engine: str, environments: list[str], as_text: bool) -> str:
    """The engine to typeset with: *engine*, or for "auto" the first available one handling *environments*.

    Raises :class:`DiagramToolError` naming the environments and the engines that would handle them.
    """
    candidates = ("ziamath",) if as_text else ("tex", "ziamath", "mathtext")
    if engine != "auto":
        candidates = (engine,)
    usable = available_engines()
    for name in candidates:
        if _handles(name, environments) and (engine != "auto" or name in usable):
            if name == "ziamath" and name not in usable:
                raise missing("ziamath", "the ziamath engine", DiagramToolError)
            return name
    if not environments:
        if as_text:
            raise missing("ziamath", "svg.math.latex with as_text=True", DiagramToolError)
        return "tex"  # nothing else is installed: TeX's own error says how to get it
    shown = ", ".join(rf"\begin{{{name}}}" for name in environments)
    able = [name for name in ("tex", "ziamath") if _handles(name, environments) and not (as_text and name == "tex")]
    hints = {"tex": "real TeX (latex and dvisvgm, engine='tex')", "ziamath": "Ziamath (pip install 'pysvgwriter[math]')"}
    tried = f"engine={engine!r}" if engine != "auto" else f"the available engines ({', '.join(usable) or 'none'})"
    needed = " or ".join(hints[name] for name in able) if able else "no engine"
    raise DiagramToolError(f"{shown} is not supported by {tried}; it needs {needed}")


def mathml(source: str, *, display: bool = False, font_size: float | None = None, as_text: bool = False) -> Equation:
    """A MathML formula as an equation group, typeset by Ziamath.

    Parameters
    ----------
    source : str
        A ``<math>`` element, with or without the MathML namespace.
    display : bool, optional
        Typeset in display style (``display="block"``). Defaults to False,
        which keeps the element's own ``display``.
    font_size : float, optional
        The text size to match, as in :func:`latex`. Defaults to None, size 10.
    as_text : bool, optional
        Write real ``<text>`` in the embedded math font instead of outlines,
        as in :func:`latex`. Defaults to False.

    Returns
    -------
    Equation
        The equation with the start of its baseline at its origin and the theme role ``text``, as
        from :func:`latex`. Its ``data-mathml`` and ``data-math-size`` attributes keep the source and
        font size for PowerPoint and Word exports; the ``<title>`` and
        ``aria-label`` hold the ``alttext`` attribute when given, else the
        formula's characters.

    Raises
    ------
    ImportError
        If Ziamath is not installed.
    ValueError
        If *source* is not a ``<math>`` element, or `font_size` is not positive.

    Examples
    --------
    >>> import svgwriter as svg
    >>> formula = svg.math.mathml("<math><msup><mi>x</mi><mn>2</mn></msup></math>")
    >>> formula.get("aria-label")
    'x 2'
    """
    scale = _scale(font_size)
    try:
        root = ElementTree.fromstring(source.strip())
    except ElementTree.ParseError as error:
        raise ValueError(f"cannot read MathML: {error}") from error
    if root.tag.rpartition("}")[2] != "math":
        raise ValueError(f"MathML must be a <math> element, not <{root.tag.rpartition('}')[2]}>")
    label = root.get("alttext") or " ".join(part.strip() for part in root.itertext() if part.strip())
    if display:
        root.set("display", "block")
    return _remember(_mathml_group(root, as_text), MATHML_SOURCE, source.strip(), ZIAMATH_SIZE, label, scale)


def _mathml_group(root: ElementTree.Element, as_text: bool) -> Group:
    """The MathML *root* typeset by Ziamath."""
    ziamath = _import_ziamath("svg.math.mathml")
    text = ElementTree.tostring(root, encoding="unicode")
    return _ziamath_group(lambda: ziamath.Math(text, size=ZIAMATH_SIZE), as_text=as_text)


def asciimath(source: str, *, display: bool = False, font_size: float | None = None, as_text: bool = False) -> Equation:
    """An AsciiMath formula as an equation group, through MathML and Ziamath.

    Parameters
    ----------
    source : str
        AsciiMath, such as ``"sum_(i=1)^n i^3=((n(n+1))/2)^2"``.
    display : bool, optional
        Typeset in display style. Defaults to False.
    font_size : float, optional
        The text size to match, as in :func:`latex`. Defaults to None, size 10.
    as_text : bool, optional
        Write real ``<text>`` in the embedded math font instead of outlines,
        as in :func:`latex`. Defaults to False.

    Returns
    -------
    Equation
        The equation with the start of its baseline at its origin and the theme role ``text``, as
        from :func:`latex`. Its ``data-asciimath`` and ``data-math-size`` attributes keep the source and
        font size; the ``<title>`` and ``aria-label`` hold the source.

    Raises
    ------
    ImportError
        If Ziamath is not installed.
    ValueError
        If `font_size` is not positive.

    Examples
    --------
    >>> import svgwriter as svg
    >>> formula = svg.math.asciimath("x^2 + y^2 = r^2")
    >>> formula.get("data-asciimath"), formula.get("aria-label")
    ('x^2 + y^2 = r^2', 'x^2 + y^2 = r^2')
    """
    from ..._internal._math._asciimath import asciimath_to_mathml

    scale = _scale(font_size)
    root = ElementTree.fromstring(asciimath_to_mathml(source, display=display))
    return _remember(_mathml_group(root, as_text), ASCIIMATH_SOURCE, source, ZIAMATH_SIZE, source, scale)


def available_engines() -> tuple[str, ...]:
    """The typesetters usable now, in the order ``engine="auto"`` tries them.

    Returns
    -------
    tuple of str
        Some of ``"tex"``, ``"ziamath"`` and ``"mathtext"``.

    Examples
    --------
    >>> set(available_engines()) <= {"tex", "ziamath", "mathtext"}
    True
    """
    found = (("tex", available("latex")), ("ziamath", _importable("ziamath")), ("mathtext", _importable("matplotlib")))
    return tuple(name for name, usable in found if usable)


def _importable(module: str) -> bool:
    """Whether *module* can be imported (False also when it is blocked in ``sys.modules``)."""
    try:
        return find_spec(module) is not None
    except ValueError:
        return False


def _scale(font_size: float | None) -> float:
    """The factor from the engines' text size to *font_size* (None: 1)."""
    if font_size is None:
        return 1.0
    if not font_size > 0:
        raise ValueError(f"font_size is the text size to match, above 0; got {font_size!r}")
    return float(font_size) / EQUATION_SIZE


def _remember(typeset: Group, key: str, source: str, size: float, label: str, scale: float = 1.0) -> Equation:
    """*typeset* as an equation keeping its source and font size, labeled for screen readers.

    The glyphs are scaled by *scale* about the origin, the start of the baseline, and the equation takes
    the text role so it follows the theme's text color.
    """
    from ..._internal._roles import with_role
    from ...model.elements.structure import Title
    from ._equation import Equation

    group = Equation()
    group.attributes.update(typeset.attributes)
    for child in list(typeset):
        typeset.remove(child)
        if scale != 1.0 and hasattr(child, "scale"):
            child.scale(scale, about=(0.0, 0.0))
        group.add(child)
    group.set(key, source)
    group.set(MATH_SIZE, size * scale)
    group.set("role", MATH_ROLE)
    group.set("aria-label", label)
    group.insert(0, Title(label))
    return with_role(group, EQUATION_ROLE, ())


def _tex(source: str, display: bool, preamble: str) -> Group:
    """The formula through ``latex`` and ``dvisvgm`` as outlines."""
    from ...model.elements.structure import Group

    names = ENVIRONMENT_RE.findall(source)
    if "$" in source or any(name in TEX_DISPLAY_ENVIRONMENTS for name in names):
        body = source
    elif "split" in names:
        body = rf"\begin{{equation*}}{source}\end{{equation*}}"
    else:
        body = rf"$\displaystyle {source}$" if display else f"${source}$"
    latex_tool, svg_tool = find_tool(LATEX), find_tool(DVISVGM)
    with tempfile.TemporaryDirectory() as folder:
        tex = Path(folder) / "formula.tex"
        text = LATEX_TEMPLATE.format(body=body)
        if preamble:
            text = text.replace(r"\begin{document}", preamble + "\n" + r"\begin{document}", 1)
        tex.write_text(text, encoding="utf-8")
        run_tool([latex_tool, "-interaction=nonstopmode", "-halt-on-error", f"-output-directory={folder}", str(tex)])
        output = run_tool([svg_tool, "--no-fonts", "--exact-bbox", "--stdout", str(tex.with_suffix(".dvi"))])
    drawing = svg_document(output)
    _own_ids(drawing.root, f"tex{hashlib.blake2b(output if isinstance(output, bytes) else output.encode(), digest_size=4).hexdigest()}-")
    group = Group()
    for element in list(drawing.root):
        if element.tag not in ("title", "desc", "metadata"):
            drawing.root.remove(element)
            group.add(element)
    return group


def _own_ids(root: Any, prefix: str) -> None:
    """Prefix every id under *root* and the references to them.

    dvisvgm names glyphs ``g0-49`` in every formula, for different glyphs; without this,
    a second formula in the same document draws the first formula's glyphs.
    """
    renamed = {str(element.id): f"{prefix}{element.id}" for element in root.iter() if element.id}
    for element in root.iter():
        if element.id:
            element.id = renamed[str(element.id)]
        for key, value in list(element.attributes.items()):
            if isinstance(value, str) and "#" in value:
                element.attributes[key] = ID_REFERENCE_RE.sub(
                    lambda found: "#" + renamed.get(found.group(1), found.group(1)), value)


def _import_ziamath(action: str) -> Any:
    """The ``ziamath`` module, or the install hint for *action*."""
    try:
        import ziamath
    except ImportError:
        raise missing("ziamath", action) from None
    return ziamath


def _ziamath_latex(source: str, display: bool) -> Callable[[], Any]:
    """What builds the Ziamath expression of the LaTeX *source*."""
    ziamath = _import_ziamath("svg.math.latex with Ziamath")
    if "$" in source:
        return lambda: ziamath.Latex(source, size=ZIAMATH_SIZE)
    return lambda: ziamath.Math.fromlatex(source, size=ZIAMATH_SIZE, mathstyle="display" if display else "text")


def _ziamath_group(make: Callable[[], Any], *, as_text: bool) -> Group:
    """The Ziamath expression *make* builds, as outlines or as text in an embedded subset of its math font."""
    from ._glyphs import outline_group, text_group, typeset

    rendered, placed = typeset(make)
    return text_group(rendered, placed) if as_text else outline_group(rendered)


def _mathtext(source: str, display: bool) -> Group | None:
    """The formula through matplotlib's mathtext (no TeX needed; a large subset of TeX math), or None."""
    try:
        from matplotlib.font_manager import FontProperties
        from matplotlib.textpath import TextPath
    except ImportError:
        return None
    from ..._internal._pathbuilder import PathBuilder
    from ...model.elements.shapes import Path
    from ...model.elements.structure import Group

    text = source if "$" in source else f"${source}$"
    try:
        outline = TextPath((0, 0), text, size=MATHTEXT_SIZE * (DISPLAY_SCALE if display else 1.0),
                           prop=FontProperties(math_fontfamily="cm"))
    except ValueError as error:
        raise DiagramToolError(f"mathtext could not typeset {source!r}: {error}") from error
    builder = PathBuilder()
    vertices, codes = outline.vertices, outline.codes
    index = 0
    while index < len(codes):
        code = codes[index]
        x, y = float(vertices[index][0]), -float(vertices[index][1])
        if code == MPL_MOVETO:
            builder.move_to(x, y)
        elif code == MPL_LINETO:
            builder.line_to(x, y)
        elif code == MPL_CURVE3:
            end = vertices[index + 1]
            builder.quad_to(x, y, float(end[0]), -float(end[1]))
            index += 1
        elif code == MPL_CURVE4:
            second, end = vertices[index + 1], vertices[index + 2]
            builder.curve_to(x, y, float(second[0]), -float(second[1]), float(end[0]), -float(end[1]))
            index += 2
        elif code == MPL_CLOSE:
            builder.close()
        index += 1
    return Group(Path(builder.build()))
