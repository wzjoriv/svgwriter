"""
Writing a project's outputs: pages through the formats, scenes as GIF frames or baked SMIL, video through the video backends.

Still formats (PDF, PNG, ...) show a page or scene once its animations (and a scene's clock) have ended;
``seconds = 0`` in the format's options shows the start instead. ``sizes`` in the PNG, JPEG or WebP options
writes one file per width (``<name>-<width>.png``), and the ``webmanifest`` output lists the build's PNG and
SVG files as web app icons.
"""

from __future__ import annotations

import json
import os
import shutil
import struct
import tempfile
from collections.abc import Collection, Mapping, Sequence
from contextlib import nullcontext
from pathlib import Path
from typing import Any, NamedTuple

from ..._internal._codecs._gif import encode_gif_animation
from ..._internal._codecs._rgba import to_uint8
from ..._internal._losses import expecting
from ...document import Document
from ...errors import ProjectError
from ...formats import find as find_format
from ...formats.export._exchange import save
from ...model.theme import Theme
from ...model.units.sizes import PageSize
from ...motion.video import Scene, animation_duration, frame_times
from ..widgets._infer import controls_of
from ._config import ProjectConfig
from ._constants import (
    ANIMATED_FORMATS,
    BAKED_FORMATS,
    DEFAULT_GIF_FPS,
    EXPECTED_LOSSES,
    FONT_FORMATS,
    KEEPS_ANIMATION,
    NAMED_FORMATS,
    PROJECT_FORMATS,
    RASTER_SIZES_FORMATS,
    VIDEO_FORMATS,
    WEB_MANIFEST,
)
from ._entry import FontPage, Item, NamedPage

__all__ = ["View", "blank_page", "control_arguments", "draw_page", "page_views", "scene_names", "scene_views", "view_items", "write_outputs"]


class View(NamedTuple):
    """One drawing the live preview shows: a page or a scene, named as its SVG output, and its SVG text."""

    name: str
    svg: str


def _extension(format: str) -> str:
    exporter = find_format(format)
    return exporter.extensions[0] if exporter is not None and exporter.extensions else f".{format}"


def _scene_names() -> frozenset[str]:
    """The names a scene owns: its public attributes and methods, and its ``name``."""
    return frozenset(name for name in dir(Scene) if not name.startswith("_")) | {"name"}


def control_arguments(function: Any, values: Mapping[str, Any]) -> dict[str, Any]:
    """Keyword arguments for the controls *function* declares: *values* where given, else the starting values.

    Raises ProjectError when *function* is a scene class with a control named like a scene attribute, which the
    control's value would replace on the scene.
    """
    controls = controls_of(function, infer=False)
    if isinstance(function, type) and issubclass(function, Scene):
        clash = sorted(controls.keys() & _scene_names())
        if clash:
            raise ProjectError(f"{function.__name__} has a control named {clash[0]!r}, which is also a vs.video.Scene "
                               f"attribute that the control's value would replace; rename the control "
                               f"(for example {'scene_' + clash[0]!r})")
    return {name: control.argument(control.check(values[name]) if name in values else control.initial)
            for name, control in controls.items()}


def blank_page(config: ProjectConfig) -> Document:
    """An empty document of the project's size."""
    if isinstance(config.size, (str, PageSize)):
        return Document(size=config.size)
    if config.size is not None:
        return Document(*config.size)
    return Document()


def draw_page(config: ProjectConfig, function: Any, arguments: Mapping[str, Any]) -> Document:
    """Call page *function* on a blank project page with ready *arguments*; return what it drew."""
    doc = blank_page(config)
    result = function(doc, **arguments)
    return result if isinstance(result, Document) else doc


def _page(config: ProjectConfig, function: Any, values: Mapping[str, Any]) -> Document:
    return draw_page(config, function, control_arguments(function, values))


def _numbered(stem: str, count: int, extension: str) -> list[str]:
    if count == 1:
        return [f"{stem}{extension}"]
    width = len(str(count))
    return [f"{stem}-{index:0{width}d}{extension}" for index in range(1, count + 1)]


def _page_names(stem: str, items: Sequence[Item], extension: str) -> list[str]:
    """File names of the pages among *items*: ``<stem>-<name>`` for named pages, else numbered."""
    pages = [item for item in items if not isinstance(item, (Scene, type))]
    if pages and all(isinstance(page, NamedPage) for page in pages):
        return [f"{stem}-{page.page_name}{extension}" for page in pages]   # type: ignore[union-attr]
    return _numbered(stem, len(pages), extension)


def _sized(page: Document, target: Path, format: str, options: Mapping[str, Any]) -> list[Path]:
    """*page* once per width in ``options["sizes"]``, as ``<stem>-<width><suffix>``, keeping its aspect ratio."""
    box = page.root.get("viewBox")
    rest = {key: value for key, value in options.items() if key not in ("sizes", "scale", "dpi")}
    written = []
    for width in options["sizes"]:
        height = max(1, round(int(width) * box.height / box.width)) if box is not None and box.width else int(width)
        written.append(save(page, target.with_name(f"{target.stem}-{int(width)}{target.suffix}"), format,
                            pixels=(int(width), height), **rest))
    return written


def _png_size(path: Path) -> tuple[int, int]:
    """Width and height from a PNG file's header."""
    with path.open("rb") as file:
        header = file.read(24)
    return struct.unpack(">II", header[16:24])


def _write_manifest(config: ProjectConfig, theme: Theme | None, written: Sequence[Path]) -> Path:
    """``<name>.webmanifest``: the project's name, its theme colors and the build's PNG and SVG files as icons."""
    icons: list[dict[str, str]] = []
    for path in written:
        if path.suffix == ".png":
            width, height = _png_size(path)
            icons.append({"src": path.name, "sizes": f"{width}x{height}", "type": "image/png"})
        elif path.suffix == ".svg" and not path.name.endswith(".sprite.svg"):
            icons.append({"src": path.name, "sizes": "any", "type": "image/svg+xml"})
    manifest: dict[str, Any] = {"name": config.name, "short_name": config.name, "icons": icons, **WEB_MANIFEST}
    manifest.update(config.options.get("webmanifest", {}))
    if theme is not None:
        manifest.setdefault("theme_color", str(theme.palette["primary"]))
        manifest.setdefault("background_color", str(theme.palette["background"]))
    target = config.root / config.output / f"{config.name}.webmanifest"
    target.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return target


def _gif(scene: Scene, options: Mapping[str, Any]) -> bytes | None:
    """The scene's frames, ``step`` included, as an animated GIF; None when nothing moves."""
    fps = float(options.get("fps", DEFAULT_GIF_FPS))
    length = options.get("duration") or scene.duration or animation_duration(scene.document)
    if not length:
        return None
    raster = {key: options[key] for key in ("scale", "background") if key in options}
    frames = []
    for seconds in frame_times(fps, float(length)):
        scene._advance(scene.document, seconds)
        frames.append(to_uint8(scene.document.snapshot(seconds).rasterize(**raster)))
    return encode_gif_animation(frames, fps, loop=int(options.get("loop", 0)))


def _baked(scene: Scene, options: Mapping[str, Any]) -> Document | None:
    """The scene with its per-frame animations baked into SMIL; None when nothing moves."""
    duration = options.get("duration")
    if duration or scene.duration or animation_duration(scene.document):
        return scene.bake(options.get("fps"), duration=duration)
    return None


def _write_scene(scene: Scene, target: Path, format: str, options: Mapping[str, Any]) -> Path:
    if format in VIDEO_FORMATS:
        if "ffmpeg" in options:
            raise ProjectError("the output option ffmpeg is now encoder = \"ffmpeg\", with VECSCRIPT_FFMPEG naming "
                               "the program")
        return scene.save(target, fps=options.get("fps"), duration=options.get("duration"),
                          encoder=options.get("encoder"))
    if format in ANIMATED_FORMATS:
        data = _gif(scene, options)
        if data is not None:
            target.write_bytes(data)
            return target
    baked = _baked(scene, options) if format in BAKED_FORMATS else None
    if baked is not None:
        return save(baked, target, format, **{k: v for k, v in options.items() if k not in ("fps", "duration")})
    if format not in KEEPS_ANIMATION:
        return save(_still(scene, options), target, format, **options)
    scene._advance(scene.document, 0.0)
    return save(scene.document, target, format, **options)


def _still(scene: Scene, options: Mapping[str, Any]) -> Document:
    """*scene* for a still format: at ``seconds`` when the options give it, else once its clock and animations end."""
    if "seconds" in options:
        scene._advance(scene.document, float(options["seconds"]))
        return scene.document
    end = max(float(scene.duration or 0.0), animation_duration(scene.document) or 0.0)
    scene._advance(scene.document, end)
    return scene.document.snapshot(end) if end else scene.document


def _settled(page: Document) -> Document:
    """*page* as it looks once its animations have ended, for still formats."""
    end = animation_duration(page)
    return page.snapshot(end) if end else page


def _write_pages(pages: Sequence[Document], targets: list[Path], format: str, options: Mapping[str, Any]) -> list[Path]:
    if format in VIDEO_FORMATS:
        return [_write_scene(Scene(page), target, format, options) for page, target in zip(pages, targets, strict=True)]
    if format not in KEEPS_ANIMATION and "seconds" not in options:
        pages = [_settled(page) for page in pages]
    exporter = find_format(format)
    if len(pages) > 1 and exporter is not None and exporter.multipage:
        return [save(list(pages), targets[0], format, **options)]
    if format in RASTER_SIZES_FORMATS and options.get("sizes"):
        return [path for page, target in zip(pages, targets, strict=True)
                for path in _sized(page, target, format, options)]
    return [save(page, target, format, **options) for page, target in zip(pages, targets, strict=True)]


def _scenes(items: Sequence[Item], values: Mapping[str, Any] | None = None) -> list[Scene]:
    """The scenes among *items*; a scene class is made with the controls it declares, at *values* or their start."""
    return [item if isinstance(item, Scene) else item(**control_arguments(item, values or {})) for item in items
            if isinstance(item, Scene) or isinstance(item, type) and issubclass(item, Scene)]


def _pages(config: ProjectConfig, items: Sequence[Item], values: Mapping[str, Any]) -> list[Document]:
    return [_page(config, item, values) for item in items if not isinstance(item, (Scene, type))]


def _scene_stem(config: ProjectConfig, scene: Scene, scenes: int, pages: int) -> str:
    return config.name if scenes == 1 and not pages else f"{config.name}-{scene.name}"


def page_views(config: ProjectConfig, items: Sequence[Item], theme: Theme | None,
               values: Mapping[str, Any], only: Collection[str] | None = None) -> list[View]:
    """Draw the page functions of *items* with *values* and return their SVG, without writing a file.

    Pages are named as :func:`write_outputs` names their SVG files; animations stay in the SVG. With *only*,
    just the pages of those names are drawn.
    """
    pages = [item for item in items if not isinstance(item, (Scene, type))]
    chosen = [(name, page) for name, page in zip(_page_names(config.name, items, ""), pages, strict=True)
              if only is None or name in only]
    with theme if theme is not None else nullcontext():
        return [View(name, _page(config, page, values).to_string()) for name, page in chosen]


def scene_names(config: ProjectConfig, items: Sequence[Item]) -> list[str]:
    """The names of the scenes among *items*, as their SVG outputs are named."""
    pages = sum(1 for item in items if not isinstance(item, (Scene, type)))
    scenes = [item for item in items if isinstance(item, Scene) or isinstance(item, type) and issubclass(item, Scene)]
    return [config.name if len(scenes) == 1 and not pages else f"{config.name}-{_scene_name(item)}"
            for item in scenes]


def view_items(config: ProjectConfig, items: Sequence[Item]) -> list[tuple[str, Item]]:
    """Each page, then each scene, of *items* with the name its SVG output (and so its preview tab) goes by."""
    pages = [item for item in items if not isinstance(item, (Scene, type))]
    return [*zip(_page_names(config.name, items, ""), pages, strict=True),
            *zip(scene_names(config, items), _scene_items(items), strict=True)]


def _scene_name(item: Scene | type) -> str:
    """The name a scene (or the class of one) gives its outputs."""
    return item.name if isinstance(item, Scene) else item.__name__


def scene_views(config: ProjectConfig, items: Sequence[Item], theme: Theme | None,
                values: Mapping[str, Any] | None = None, only: Collection[str] | None = None) -> list[View]:
    """Each scene of *items* as animated SVG (its per-frame animations baked into SMIL), without writing a file.

    A scene class is made with the controls it declares, at *values* or their start. With *only*, just the
    scenes of those names are drawn.
    """
    options = config.options.get("svg", {})
    pages = sum(1 for item in items if not isinstance(item, (Scene, type)))
    names = scene_names(config, items)
    with theme if theme is not None else nullcontext():
        scenes = _scenes([item for item, name in zip(_scene_items(items), names, strict=True)
                          if only is None or name in only], values)
        views = []
        for scene in scenes:
            baked = _baked(scene, options)
            if baked is None:
                scene._advance(scene.document, 0.0)
            views.append(View(_scene_stem(config, scene, len(names), pages),
                              (baked if baked is not None else scene.document).to_string()))
    return views


def _scene_items(items: Sequence[Item]) -> list[Item]:
    return [item for item in items if isinstance(item, Scene) or isinstance(item, type) and issubclass(item, Scene)]


def write_outputs(config: ProjectConfig, items: Sequence[Item], theme: Theme | None,
                  formats: Sequence[str], values: Mapping[str, Any] | None = None) -> list[Path]:
    """Draw every page and scene with the project's size and theme, then write each format; return the files.

    Each format builds its scenes afresh, so what ``step`` adds while one format renders never reaches the next.

    Page functions with declared controls receive *values* for them, or their starting values.
    """
    folder = config.root / config.output
    folder.mkdir(parents=True, exist_ok=True)
    with theme if theme is not None else nullcontext():
        return _write_formats(config, items, theme, formats, folder, _pages(config, items, values or {}), values)


def _write_formats(config: ProjectConfig, items: Sequence[Item], theme: Theme | None, formats: Sequence[str],
                   folder: Path, pages: list[Document], values: Mapping[str, Any] | None = None) -> list[Path]:
    """Write each format inside the project's theme: scenes draw their frames while they are written.

    Files are written into a hidden staging folder inside *folder* and then moved into place one by one, so a
    reader (the preview, a watcher, a test) never sees a half-written output.
    """
    folder.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".building-", dir=folder))
    try:
        staged: list[Path] = []
        for format in formats:
            if format in PROJECT_FORMATS:
                continue
            staged += _write_format(config, items, format, stage, pages, values)
        written = [_publish(path, stage, folder) for path in staged]
        if "webmanifest" in formats:
            written.append(_write_manifest(config, theme, written))
        return written
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def _publish(path: Path, stage: Path, folder: Path) -> Path:
    """Move one staged file into *folder* atomically, keeping its path relative to the staging folder."""
    target = folder / path.relative_to(stage)
    target.parent.mkdir(parents=True, exist_ok=True)
    os.replace(path, target)
    return target


def _write_format(config: ProjectConfig, items: Sequence[Item], format: str, folder: Path, pages: list[Document],
                  values: Mapping[str, Any] | None = None) -> list[Path]:
    """Write one format's files: the pages written in it, then each scene (or one deck of them)."""
    written = _write_page_files(config, items, format, folder, pages)
    if format in FONT_FORMATS:
        return written
    options = dict(config.options.get(format, {}))
    every = _scene_items(items)
    scenes = _scenes([item for item in every if _takes(config, _scene_name(item), format)], values)
    extension = _extension(format)
    if scenes and options.get("deck") and _multipage(format):
        with expecting(options.pop(EXPECTED_LOSSES, ())):
            written.append(_write_deck(scenes, folder / f"{config.name}{extension}", format, options))
        return written
    for scene in scenes:
        own = {key: value for key, value in config.page_outputs(scene.name)[1].get(format, {}).items() if key != "deck"}
        stem = _scene_stem(config, scene, len(every), len(pages))
        with expecting(own.pop(EXPECTED_LOSSES, ())):
            written.append(_write_scene(scene, folder / f"{stem}{extension}", format, own))
    return written


def _takes(config: ProjectConfig, name: str, format: str) -> bool:
    """Whether the page or scene *name* is written in *format*, by its ``[outputs.pages]`` tables."""
    formats = config.page_outputs(name)[0]
    return formats is None or format in formats


def _page_keys(items: Sequence[Item]) -> list[str]:
    """The name each page goes by in ``[outputs.pages]``: its key in the entry's dict, else its number from 1."""
    pages = [item for item in items if not isinstance(item, (Scene, type))]
    return [page.page_name if isinstance(page, NamedPage) else str(index) for index, page in enumerate(pages, 1)]


def _write_page_files(config: ProjectConfig, items: Sequence[Item], format: str, folder: Path,
                      pages: list[Document]) -> list[Path]:
    """Write the pages that are written in *format*, each with its own options; a font format writes the fonts.

    A format that holds several pages (PDF, PowerPoint) writes them into one ``<project>`` file, so they must
    share their options; when only one page takes it, that page keeps its own file name.
    """
    if not pages:
        return []
    extension = _extension(format)
    entries = [item for item in items if not isinstance(item, (Scene, type))]
    chosen = []
    for key, item, page, name in zip(_page_keys(items), entries, pages, _page_names(config.name, items, extension),
                                     strict=True):
        formats, options = config.page_outputs(key)
        if (formats is None or format in formats) and (format not in FONT_FORMATS or isinstance(item, FontPage)):
            chosen.append((item, page, folder / name, options.get(format, {})))
    if format in FONT_FORMATS:
        if not any(isinstance(item, FontPage) for item in entries):
            raise ProjectError(f"{config.source}: the {format} output writes a font, and the entry holds none; "
                               "add a vs.FontBuilder to the entry's dict")
        return [item.font.save(target) for item, _, target, _ in chosen]   # type: ignore[union-attr]
    if not chosen:
        return []
    if _multipage(format) and len(chosen) > 1:
        shared = chosen[0][3]
        if any(options != shared for *_, options in chosen):
            raise ProjectError(f"{config.source}: the pages in {config.name}{extension} take different {format} "
                               "options; one file holds them all, so give them the same options")
        groups = [(chosen, folder / f"{config.name}{extension}")]
    else:
        groups = [([entry], entry[2]) for entry in chosen]
    written = []
    for group, target in groups:
        options = dict(group[0][3])
        if format in NAMED_FORMATS:
            options.setdefault("names", [item.page_name if isinstance(item, NamedPage) else str(page.root.get("id") or "")
                                         for item, page, _, _ in group])
        with expecting(options.pop(EXPECTED_LOSSES, ())):
            written += _write_pages([page for _, page, _, _ in group], [target] * len(group), format, options)
    return written


def _multipage(format: str) -> bool:
    exporter = find_format(format)
    return exporter is not None and exporter.multipage and format not in VIDEO_FORMATS


def _write_deck(scenes: Sequence[Scene], target: Path, format: str, options: Mapping[str, Any]) -> Path:
    """Every scene baked onto its own page of one file (``deck = true``): one PowerPoint slide per scene."""
    pages = []
    for scene in scenes:
        baked = _baked(scene, options) if format in BAKED_FORMATS else None
        if baked is None and format not in KEEPS_ANIMATION:
            baked = _still(scene, options)
        elif baked is None:
            scene._advance(scene.document, 0.0)
            baked = scene.document
        pages.append(baked)
    rest = {key: value for key, value in options.items() if key not in ("deck", "fps", "duration")}
    return save(pages, target, format, **rest)
