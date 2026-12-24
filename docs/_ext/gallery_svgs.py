"""
Sphinx extension: the examples' and demos' real SVG output on the docs pages.

``scripts/svgwriter_tools/_gallery.py`` writes the SVGs when the build starts (into ``docs/_gallery/gallery``,
copied to the site's ``gallery/`` folder). The ``svg-figure`` directive shows one by name: as an ``<img>``, or as an
``<object>`` when it reacts to the pointer (hover, click-started animation, links), as images get no pointer events.
Animation (SMIL) plays either way.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from html import escape
from pathlib import Path
from typing import Any

from docutils import nodes
from docutils.parsers.rst import Directive, directives

ROOT = Path(__file__).resolve().parents[2]
FOLDER = "gallery"
INTERACTIVE = re.compile(r":hover|:active|:focus|<a[\s>]|begin=\"[^\"]*(?:click|dblclick|mouse\w+|focus\w*|activate)")
VIEWBOX = re.compile(r'<svg[^>]*?viewBox="\s*[-\d.e]+[\s,]+[-\d.e]+[\s,]+([\d.e]+)[\s,]+([\d.e]+)')
SIZE = re.compile(r'<svg[^>]*?\swidth="([\d.]+)[a-z]*"[^>]*?\sheight="([\d.]+)')


def _build(app: Any) -> None:
    path = ROOT / "scripts" / "svgwriter_tools" / "_gallery.py"
    spec = importlib.util.spec_from_file_location("_svgwriter_gallery", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    module.build_site(Path(app.srcdir) / "_gallery" / FOLDER)


def _size(svg: str) -> tuple[float, float]:
    found = VIEWBOX.search(svg) or SIZE.search(svg)
    return (float(found[1]), float(found[2])) if found else (0.0, 0.0)


class SvgFigure(Directive):
    """``{svg-figure} name`` with ``:alt:`` and ``:width:`` (pixels; default: its own width, kept between 400 and 800)."""

    required_arguments = 1
    option_spec = {"alt": directives.unchanged, "width": directives.positive_int}

    def run(self) -> list[nodes.Node]:
        env = self.state.document.settings.env
        name = self.arguments[0]
        file = Path(env.srcdir) / "_gallery" / FOLDER / f"{name}.svg"
        if not file.exists():
            raise self.error(f"svg-figure: no picture {name!r}")
        svg = file.read_text(encoding="utf-8")
        url = "../" * env.docname.count("/") + f"{FOLDER}/{name}.svg"
        alt = escape(self.options.get("alt", name), quote=True)
        width, height = _size(svg)
        shown = self.options.get("width", min(max(int(width), 400), 800))
        ratio = f"aspect-ratio:{width:g}/{height:g};" if width and height else ""
        style = f"{ratio}width:100%;max-width:{shown}px"
        if INTERACTIVE.search(svg):
            html = (f'<object class="gallery-svg" type="image/svg+xml" data="{url}" aria-label="{alt}" '
                    f'style="{style}"><img src="{url}" alt="{alt}"></object>')
        else:
            html = f'<img class="gallery-svg" src="{url}" alt="{alt}" style="{style}">'
        return [nodes.raw("", f'<p class="gallery-figure">{html}</p>', format="html")]


def setup(app: Any) -> dict[str, Any]:
    (Path(app.srcdir) / "_gallery" / FOLDER).mkdir(parents=True, exist_ok=True)
    app.add_directive("svg-figure", SvgFigure)
    app.connect("builder-inited", _build)
    return {"parallel_read_safe": False, "env_version": 1}
