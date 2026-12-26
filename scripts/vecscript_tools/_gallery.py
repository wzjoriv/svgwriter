"""
README gallery: run the examples and build the demos, and render their pictures to PNG (animated ones as GIF).
"""

from __future__ import annotations

import io
import os
import runpy
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple

__all__ = ["DEMO_DIR", "DEMO_GALLERY", "GALLERY", "GALLERY_DIR", "DemoPicture", "DemoVariant", "Picture", "build_demos",
           "build_gallery", "build_site"]

ROOT = Path(__file__).resolve().parents[2]
GALLERY_DIR = ROOT / "docs" / "_static" / "tutorial"
DEMO_DIR = ROOT / "docs" / "_static" / "demos"
DEMOS = ROOT / "demos"
SCALE = 2.0
SCENE_FPS = 12.0
SCENE_HOLD = 1.0


class Picture(NamedTuple):
    """One gallery picture: the example that makes it, the file it saves and how to render it.

    A picture with ``scenes`` is a GIF of those scene classes of the example played one after another. An
    ``optional`` picture names what it needs (``"LaTeX"``); when its example fails, it is skipped with a note.
    """

    example: str
    file: str = ""
    background: str | None = None
    padding: float = 0.0
    scenes: tuple[str, ...] = ()
    optional: str = ""


GALLERY = {
    "basic_shapes": Picture("01_basics/01_first_drawing", "01_first_drawing.svg"),
    "transforms": Picture("01_basics/03_transforms", "03_transforms.svg"),
    "alignment": Picture("01_basics/04_alignment", "04_alignment.svg"),
    "boolean_ops": Picture("02_shapes_and_paths/04_booleans", "04_booleans.svg"),
    "typography": Picture("05_text/01_typography", "01_typography.svg"),
    "fonts": Picture("05_text/04_making_fonts", "04_fonts.svg"),
    "layout": Picture("06_layout/01_layout", "01_layout.svg"),
    "callouts": Picture("06_layout/01_layout", "01_callouts.svg"),
    "callout_shapes": Picture("06_layout/01_layout", "01_callout_shapes.svg"),
    "widgets": Picture("09_interactivity/03_widgets", "03_card_sweep.gif"),
    "paths_and_markers": Picture("02_shapes_and_paths/01_paths", "01_trail.svg"),
    "animation": Picture("07_motion/01_animation", "01_presets.gif"),
    "math": Picture("05_text/05_math", "05_formulas.svg", optional="LaTeX"),
    "paint": Picture("03_color_and_style/01_paint", "01_paint.svg"),
    "scenes": Picture("07_motion/03_scenes", scenes=("Title", "Bars")),
    "themes": Picture("03_color_and_style/04_themes", "04_themes.svg"),
    "powerpoint": Picture("10_export_and_interop/03_powerpoint", "03_powerpoint.svg"),
    "effects": Picture("04_images_and_effects/07_effects", "07_sentence.gif"),
    "goo": Picture("04_images_and_effects/07_effects", "07_goo.gif"),
    "effect_looks": Picture("04_images_and_effects/07_effects", "07_looks.gif"),
    "pattern_catalog": Picture("04_images_and_effects/06_presets", "06_patterns.svg"),
    "gradient_catalog": Picture("04_images_and_effects/06_presets", "06_gradients.svg"),
    "filter_catalog": Picture("04_images_and_effects/06_presets", "06_filters.svg"),
    "filter_gallery": Picture("04_images_and_effects/06_presets", "06_filter_gallery.svg"),
    "marker_catalog": Picture("04_images_and_effects/06_presets", "06_markers.svg", background="white"),
    "photo_poster": Picture("04_images_and_effects/02_photos", "02_poster.svg"),
    "podium_3d": Picture("08_3d/04_project_podium", "04_podium.gif"),
    "chart_dashboard": Picture("11_data_graphics/02_charts", "02_dashboard.svg", background="white", padding=8),
    "logo": Picture("12_capstone/02_logo", "02_logo-stride.svg", padding=16),
}


class DemoVariant(NamedTuple):
    """One panel of a composed demo tile: control values, an optional theme file of the demo and a size factor."""

    values: dict[str, object] = {}
    theme: str | None = None
    scale: float = 1.0


class DemoPicture(NamedTuple):
    """One demo tile: the demo folder, the output format and file that make it, and that format's options.

    The options replace the demo's own for the tile (keeping its ``expected_losses``), so animations come out small enough for the README. A PNG
    tile with ``variants`` is several builds of the demo (other control values or theme) side by side on one
    wide picture, so the row of tiles keeps one landscape shape. ``columns`` stacks the panels instead: how many
    go in each column, top to bottom, so wide panels can share a column and keep the tile near 2:1.
    """

    demo: str
    format: str
    file: str
    options: dict[str, float]
    variants: tuple[DemoVariant, ...] = ()
    columns: tuple[int, ...] = ()


DEMO_GALLERY = {
    "animal-card": DemoPicture("animal-card", "gif", "animal-card-table.gif", {"fps": 8, "scale": 0.5}),
    "keyboard-kit": DemoPicture("keyboard-kit", "png", "keyboard-kit.png", {"scale": 1}, (
        DemoVariant({"theme": "dark", "layout": "60%", "backlight": True, "highlight": "WASD", "accent": "#5b5bd6",
                     "shot": False},
                    scale=16 / 15),
        DemoVariant(),
        DemoVariant({"theme": "retro", "layout": "numpad", "position": "center", "radius": 12, "shot": False},
                    scale=1.6)),
        (2, 1)),
    "game-title-screen": DemoPicture("game-title-screen", "gif", "game-title-screen.gif",
                                     {"fps": 8, "duration": 6, "scale": 0.5}),
    "solar-system-lesson": DemoPicture("solar-system-lesson", "gif", "solar-system-lesson-Orbits3D.gif",
                                       {"fps": 8, "scale": 0.375}),
    "hero-banner": DemoPicture("hero-banner", "gif", "hero-banner.gif", {"fps": 8, "scale": 0.4}),
    "beach-cleanup-poster": DemoPicture("beach-cleanup-poster", "png", "beach-cleanup-poster.png", {"dpi": 72}),
    "weather-app": DemoPicture("weather-app", "gif", "weather-app.gif", {"fps": 8, "scale": 0.35}),
    "sticker-pack": DemoPicture("sticker-pack", "png", "sticker-pack-showcase.png", {"scale": 0.75}),
}


def build_demos(out: Path = DEMO_DIR) -> list[Path]:
    """Build each demo tile's output in a temporary copy of its project and copy it to *out* as ``<demo>.<ext>``.

    Parameters
    ----------
    out : Path, optional
        Destination folder. Defaults to ``docs/_static/demos``.

    Returns
    -------
    list of Path
        The files written, one per entry of :data:`DEMO_GALLERY`.
    """
    out.mkdir(parents=True, exist_ok=True)
    written = []
    with tempfile.TemporaryDirectory(prefix="vecscript-demos-") as work:
        for name, picture in DEMO_GALLERY.items():
            target = out / f"{name}{Path(picture.file).suffix}"
            if picture.variants:
                panels = [_build_demo(work, picture, variant) for variant in picture.variants]
                _compose(panels, [variant.scale for variant in picture.variants], target, columns=picture.columns)
            else:
                shutil.copyfile(_build_demo(work, picture), target)
            written.append(target)
    return written


def _build_demo(work: str, picture: DemoPicture, variant: DemoVariant | None = None) -> Path:
    """Build *picture*'s file in a fresh temporary copy of its demo, with *variant*'s values and theme."""
    import tomlkit

    import vecscript as vs

    variant = variant or DemoVariant()
    root = Path(tempfile.mkdtemp(dir=work, prefix=f"{picture.demo}-"))
    shutil.copytree(DEMOS / picture.demo, root, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("output", "__pycache__"))
    manifest = root / "vecscript.toml"
    document = tomlkit.parse(manifest.read_text(encoding="utf-8"))
    own = document["outputs"].get(picture.format, {})
    kept = {key: own[key] for key in ("expected_losses",) if key in own}
    document["outputs"][picture.format] = {**kept, **picture.options}
    if variant.theme:
        document["project"]["theme"] = variant.theme
    manifest.write_text(tomlkit.dumps(document), encoding="utf-8")
    built = {path.name: path for path in vs.Project.load(root).build([picture.format], values=variant.values)}
    return built[picture.file]


def _compose(panels: list[Path], scales: list[float], target: Path, gap: int = 20,
             columns: tuple[int, ...] = ()) -> None:
    """Place the PNG *panels*, each resized by its scale, on a transparent sheet.

    Without *columns* they stand side by side, centerd vertically; with it, ``columns[i]`` panels stack in
    column ``i``, centerd horizontally, and the columns are centerd vertically.
    """
    from PIL import Image

    images = []
    for path, scale in zip(panels, scales, strict=True):
        image = Image.open(path).convert("RGBA")
        if scale != 1:
            image = image.resize((round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS)
        images.append(image)
    counts = columns or (1,) * len(images)
    groups, start = [], 0
    for count in counts:
        groups.append(images[start:start + count])
        start += count
    sizes = [(max(image.width for image in group), sum(image.height for image in group) + gap * (len(group) - 1))
             for group in groups]
    height = max(size[1] for size in sizes)
    sheet = Image.new("RGBA", (sum(size[0] for size in sizes) + gap * (len(sizes) + 1), height + 2 * gap))
    x = gap
    for group, (width, tall) in zip(groups, sizes, strict=True):
        y = gap + (height - tall) // 2
        for image in group:
            sheet.paste(image, (x + (width - image.width) // 2, y))
            y += image.height + gap
        x += width + gap
    sheet.save(target)


EXAMPLE_TIMEOUT = 600
"""Seconds one example script may run before the gallery build gives up on it."""


def example_script(name: str) -> Path:
    """The script of lesson *name* (``NN_module/NN_lesson``): the one ``.py`` in ``tutorial/NN_module/NN_lesson``."""
    return next((ROOT / "tutorial" / name).glob("[!_]*.py"))


def _run_tree(command: list[str], folder: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    """Run *command*; past ``EXAMPLE_TIMEOUT`` stop it with every process it started (a venv launcher's child too)."""
    flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)  # Windows' own process groups
    with subprocess.Popen(command, cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, creationflags=flags,
                          start_new_session=os.name != "nt") as process:
        try:
            out, err = process.communicate(timeout=EXAMPLE_TIMEOUT)
        except subprocess.TimeoutExpired:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
            else:
                os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            raise
    return subprocess.CompletedProcess(command, process.returncode, out, err)


def _run_example(picture: Picture, folder: Path, env: dict[str, str]) -> bool:
    """Run *picture*'s example headless in a copy of its folder; False (after a note) when an optional one cannot run."""
    script = example_script(picture.example)
    shutil.copytree(script.parent, folder, ignore=shutil.ignore_patterns("*.ipynb", "__pycache__"))
    done = _run_tree([sys.executable, script.name], folder, {**env, "VECSCRIPT_HEADLESS": "1"})
    if not done.returncode:
        return True
    if picture.optional:
        print(f"skipped {picture.example}: needs {picture.optional}, which is not available", file=sys.stderr)
        return False
    raise RuntimeError(f"example {picture.example} failed: {done.stderr[-2000:]}")


def build_gallery(out: Path = GALLERY_DIR, scale: float = SCALE) -> list[Path]:
    """Run each gallery example in a temporary copy of its folder and write its picture to *out*.

    Parameters
    ----------
    out : Path, optional
        Destination folder. Defaults to ``docs/_static/tutorial``.
    scale : float, optional
        Raster scale of the PNGs. Defaults to 2.

    Returns
    -------
    list of Path
        The files written: ``<name>.png``, or ``<name>.gif`` for an animated picture.
    """
    import vecscript as vs

    out.mkdir(parents=True, exist_ok=True)
    written = []
    ran: set[str] = set()
    with tempfile.TemporaryDirectory(prefix="vecscript-gallery-") as work:
        env = {**os.environ, "PYTHONPATH": str(ROOT)}
        for name, picture in GALLERY.items():
            if picture.scenes:
                written.append(_scenes_gif(picture, out / f"{name}.gif"))
                continue
            folder = Path(work) / picture.example
            if picture.example not in ran and not _run_example(picture, folder, env):
                continue
            ran.add(picture.example)
            source = folder / picture.file
            if source.suffix == ".gif":
                target = out / f"{name}.gif"
                shutil.copyfile(source, target)
            else:
                target = out / f"{name}.png"
                vs.Document.open(source).save(target, scale=scale, background=picture.background, padding=picture.padding)
            written.append(target)
        written.extend(_readme_pictures(out, Path(work), scale))
    return written


def build_site(out: Path) -> list[Path]:
    """Write the docs site's pictures to *out* as SVG: each example's own drawing and each demo's built SVGs.

    Examples are run in a temporary copy of their folder (the picture is the example's ``.svg`` of the same
    name as the gallery's ``.png``/``.gif``, so an animated example keeps its animation); every demo's committed
    ``output/*.svg`` is copied as it is (a demo without any is skipped).

    Parameters
    ----------
    out : Path
        Destination folder, emptied of old ``.svg`` files first.

    Returns
    -------
    list of Path
        The files written: ``<name>.svg`` per gallery picture and ``<file>.svg`` per demo output.
    """
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.svg"):
        old.unlink()
    written = []
    ran: set[str] = set()
    with tempfile.TemporaryDirectory(prefix="vecscript-site-") as work:
        env = {**os.environ, "PYTHONPATH": str(ROOT)}
        for name, picture in GALLERY.items():
            if picture.scenes:
                continue
            folder = Path(work) / picture.example
            if picture.example not in ran and not _run_example(picture, folder, env):
                continue
            ran.add(picture.example)
            source = folder / Path(picture.file).with_suffix(".svg")
            if source.exists():
                written.append(Path(shutil.copyfile(source, out / f"{name}.svg")))
    for source in sorted(DEMOS.glob("*/output/*.svg")):
        written.append(Path(shutil.copyfile(source, out / source.name)))
    return written


def _scenes_gif(picture: Picture, target: Path) -> Path:
    """Play *picture*'s scenes one after another, each held on its last frame, and save them as a GIF."""
    from PIL import Image

    namespace = runpy.run_path(str(example_script(picture.example)), run_name="gallery")
    frames = []
    for name in picture.scenes:
        scene = namespace[name]()
        clip = [(Image.open(io.BytesIO(frame.data)) if frame.png
                 else Image.frombytes("RGBA", (frame.width, frame.height), frame.data)).convert("RGB")
                for frame in scene.frames(fps=SCENE_FPS)]
        frames += clip + clip[-1:] * int(SCENE_FPS * SCENE_HOLD)
    frames[0].save(target, save_all=True, append_images=frames[1:], duration=round(1000 / SCENE_FPS), loop=0)
    return target


README_PICTURES = {"readme.png": 0, "placement.png": 1}
"""Each README picture and the index of the README's Python block that draws it (its ``doc``)."""


def _readme_pictures(out: Path, work: Path, scale: float) -> list[Path]:
    """Run each README Python block in :data:`README_PICTURES` in *work* and save its ``doc`` in *out*."""
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    blocks = [part.split("```", 1)[0] for part in text.split("```python\n")[1:]]
    written = []
    for name, index in README_PICTURES.items():
        namespace: dict[str, object] = {}
        previous = Path.cwd()
        os.chdir(work)
        try:
            exec(compile(blocks[index], "README.md", "exec"), namespace)
        finally:
            os.chdir(previous)
        target = out / name
        namespace["doc"].save(target, scale=scale)  # type: ignore[attr-defined]
        written.append(target)
    return written
