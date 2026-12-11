"""
Constants for ``svgwriter.tools.project``: file names, manifest keys, defaults and the preview page.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

__all__ = [
    "ANIMATED_FORMATS",
    "ASSET_FOLDER",
    "BACKGROUNDS",
    "BAKED_FORMATS",
    "BUILD_IDLE_SECONDS",
    "BUILTIN_PRESETS",
    "CELL_MARKER",
    "DEFAULT_ENTRY",
    "DEFAULT_FORMATS",
    "DEFAULT_GIF_FPS",
    "DEFAULT_NOTEBOOK_OBJECT",
    "DEFAULT_OUTPUT",
    "DEFAULT_PORT",
    "DOT_PREFIX",
    "EXPECTED_LOSSES",
    "FITS",
    "FONT_FOLDER",
    "FONT_SUFFIXES",
    "GALLERY_STYLE",
    "HEADLESS_ENV",
    "IMAGE_TYPES",
    "KEEPS_ANIMATION",
    "KERNEL",
    "KILOBYTE",
    "LAYOUTS",
    "MAIN_GUARD",
    "MANIFEST",
    "MARKDOWN_TAG",
    "MILLISECONDS",
    "NBFORMAT",
    "NBFORMAT_MINOR",
    "NOTEBOOK_SUFFIX",
    "NOTEBOOK_TIMEOUT",
    "OUTPUT_KEYS",
    "PLACEHOLDERS",
    "POLL_SECONDS",
    "PREVIEW_CELLS",
    "PREVIEW_DEBOUNCE_MS",
    "PREVIEW_KEYS",
    "PROJECT_FORMATS",
    "PROJECT_KEYS",
    "PYPROJECT",
    "PYPROJECT_TABLE",
    "RASTER_SIZES_FORMATS",
    "TEMPLATES",
    "TEMPLATE_SUFFIX",
    "THEME_FILE",
    "TOP_KEYS",
    "VIDEO_FORMATS",
    "VIDEO_TYPES",
    "WEB_MANIFEST",
    "WATCH_IGNORED",
]

MANIFEST: Final = "svgwriter.toml"
THEME_FILE: Final = "theme.toml"
PYPROJECT: Final = "pyproject.toml"
PYPROJECT_TABLE: Final = ("tool", "svgwriter")

TOP_KEYS: Final = frozenset({"project", "outputs", "preview", "themes", "tool"})   # [tool.*]: other tools' settings
PROJECT_KEYS: Final = frozenset({"name", "entry", "size", "theme", "fonts", "assets"})
OUTPUT_KEYS: Final = frozenset({"formats", "directory"})
PREVIEW_KEYS: Final = frozenset({"pages", "background", "layout", "fit", "port", "open", "debounce_ms", "build_on_save",
                                 "formats_on_build"})

DEFAULT_ENTRY: Final = "main:build"
DEFAULT_NOTEBOOK_OBJECT: Final = "build"
DEFAULT_FORMATS: Final = ("svg", "png")
DEFAULT_OUTPUT: Final = "output"
FONT_FOLDER: Final = "assets/fonts"
ASSET_FOLDER: Final = "assets"
EXPECTED_LOSSES: Final = "expected_losses"   # a format option naming losses that build without a warning
FONT_SUFFIXES: Final = frozenset({".ttf", ".otf", ".ttc"})
NOTEBOOK_SUFFIX: Final = ".ipynb"
NOTEBOOK_TIMEOUT: Final = 600
HEADLESS_ENV: Final = "SVGWRITER_PROJECT_HEADLESS"
MAIN_GUARD: Final = 'if __name__ == "__main__":'
CELL_MARKER: Final = "# %%"
MARKDOWN_TAG: Final = "[markdown]"
NBFORMAT: Final = 4
NBFORMAT_MINOR: Final = 5
KERNEL: Final = "python3"
PREVIEW_CELLS: Final = (
    ("markdown", "Every output of the project, as `svgwriter build` writes it: animations play here. "
                 "`project.build()` writes the files to `output/`."),
    ("code", "project = svg.Project.load()\nproject.preview()"),
)

KEEPS_ANIMATION: Final = frozenset({"svg", "svgz", "html", "pptx", "gif"})
ANIMATED_FORMATS: Final = frozenset({"gif"})
BAKED_FORMATS: Final = KEEPS_ANIMATION - ANIMATED_FORMATS
VIDEO_FORMATS: Final = frozenset({"mp4", "webm", "mov", "apng"})
DEFAULT_GIF_FPS: Final = 15.0
PROJECT_FORMATS: Final = frozenset({"webmanifest"})
RASTER_SIZES_FORMATS: Final = frozenset({"png", "jpeg", "webp"})
WEB_MANIFEST: Final = {"display": "standalone", "start_url": "/"}

IMAGE_TYPES: Final = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
                      ".webp": "image/webp", ".bmp": "image/bmp", ".svg": "image/svg+xml"}
VIDEO_TYPES: Final = {".mp4": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime"}

TEMPLATES: Final = Path(__file__).resolve().parent / "templates"
BUILTIN_PRESETS: Final = {
    "blank": ("A canvas with a title component and a project animation; SVG and PNG", None),
    "poster": ("An A4 page in millimetres with a bar chart from a CSV file; PDF, SVG and PNG", "blank"),
    "slides": ("A 16:9 deck of scenes on a shared base slide, animations as effects; PowerPoint and PDF", "blank"),
    "animation": ("A Scene with SMIL presets and per-frame updates; GIF and animated SVG", "blank"),
    "social": ("Social media cards from one design: 1200x630 link preview and 1080x1080 square; PNG and SVG",
               None),
    "logo": ("A logo and its app files: SVG, PNG icon sizes, favicon ICO, macOS ICNS and web manifest", None),
    "icons": ("An icon set on a 24x24 grid: one SVG per icon, a sprite and PNG previews", None),
    "diagram": ("Boxes and arrows laid out on a grid from a TOML file; SVG, PNG and PDF", None),
    "chart": ("A line chart drawn from a CSV file with svgwriter shapes; SVG, PNG and PDF", None),
}
PLACEHOLDERS: Final = {"project_name": "{{ project_name }}", "preset": "{{ preset }}"}
TEMPLATE_SUFFIX: Final = "-tpl"
DOT_PREFIX: Final = "dot-"

DEFAULT_PORT: Final = 8000
POLL_SECONDS: Final = 0.5
BUILD_IDLE_SECONDS: Final = 1.0
PREVIEW_DEBOUNCE_MS: Final = 80
MILLISECONDS: Final = 1000
BACKGROUNDS: Final = ("checker", "light", "dark")
LAYOUTS: Final = ("auto", "right", "bottom")
FITS: Final = ("contain", "actual")
WATCH_IGNORED: Final = frozenset({"output", ".git", "__pycache__", ".ipynb_checkpoints", ".venv"})
KILOBYTE: Final = 1024
GALLERY_STYLE: Final = (
    ".svgwriter-preview{display:flex;flex-wrap:wrap;gap:16px;font-family:system-ui,sans-serif}"
    ".svgwriter-preview h3{flex-basis:100%;margin:0}"
    ".svgwriter-preview figure{margin:0;max-width:100%;display:flex;flex-direction:column;gap:6px}"
    ".svgwriter-preview img,.svgwriter-preview video{max-width:min(100%,640px);max-height:480px;"
    "border:1px solid #d4d4d8;background:repeating-conic-gradient(#f4f4f5 0 25%,#fff 0 50%) 0 0/16px 16px}"
    ".svgwriter-preview figcaption{font-size:13px;color:#3f3f46}"
)
