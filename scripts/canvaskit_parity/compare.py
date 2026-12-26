"""
Compare vecscript's geometry through skia (here) and through CanvasKit (Pyodide under Node).

Needs Node and a folder whose ``node_modules`` holds ``pyodide`` (314 or later) and ``canvaskit-wasm``; keep that
folder outside the repository::

    npm install --prefix <folder> pyodide@314 canvaskit-wasm@0.42.0
    python scripts/canvaskit_parity/compare.py <folder>/node_modules

Raster cases are compared on premultiplied pixels in 0..255. Text uses the same font files on both sides: DejaVu Sans
from matplotlib's data (or ``--fonts``), plus Segoe UI Emoji and Bahnschrift from the system fonts when present.

The output cases (``outputs.py``) must match byte for byte, and each browser check must behave. Node runs with
JavaScript Promise Integration (``--experimental-wasm-jspi``) unless ``--no-jspi`` is given, which checks the errors
synchronous saving and pasting give without it. WebCodecs and the clipboard are stand-ins under Node, listed in the
output. Exits 1 when a case differs by more than its tolerance or a check misbehaves.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import math
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKOUT = HERE.parents[1]
MARK = "PARITY-RESULTS "
RASTER_MARK = "RASTER-RESULTS "
TIMING_MARK = "TIMING-RESULTS "
OUTPUT_MARK = "OUTPUT-RESULTS "
JSPI_FLAG = "--experimental-wasm-jspi"
RASTER_MEAN = 1.0
"""The mean difference allowed per channel, in 0..255; antialiasing and curve flattening differ slightly."""
LOSSY_MEAN = 3.0
"""The same for JPEG and WebP, whose encoders differ between the builds too."""
EXTRA_FONTS = ("seguiemj.ttf", "bahnschrift.ttf")
"""System fonts that add the emoji and variable font cases when found."""
DEJAVU = "DejaVuSans*.ttf"
NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:e-?\d+)?")
TOLERANCE = 2e-3


def matches(expected: str, found: str) -> tuple[bool, float]:
    """Whether the texts agree outside their numbers and each number within the tolerance; the largest gap."""
    if NUMBER.sub("#", expected) != NUMBER.sub("#", found):
        return False, math.inf
    gaps = [abs(float(a) - float(b)) for a, b in zip(NUMBER.findall(expected), NUMBER.findall(found), strict=True)]
    worst = max(gaps, default=0.0)
    return all(math.isclose(float(a), float(b), rel_tol=TOLERANCE, abs_tol=TOLERANCE)
               for a, b in zip(NUMBER.findall(expected), NUMBER.findall(found), strict=True)), worst


def _pixels(encoded: str):
    """Premultiplied RGBA floats in 0..255 of a base64 image."""
    import numpy as np
    import skia

    image = skia.Image.MakeFromEncoded(skia.Data.MakeWithCopy(base64.b64decode(encoded)))
    return image.toarray(colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType).astype(np.float64)


def font_files(folder: Path | None) -> list[str]:
    """DejaVu Sans files from *folder* (matplotlib's fonts by default) and the extra system fonts found."""
    if folder is None:
        import matplotlib

        folder = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    from vecscript._internal._platform import font_dirs

    extra = [str(found) for name in EXTRA_FONTS for directory in font_dirs() if (found := directory / name).is_file()]
    return [str(path) for path in sorted(folder.glob(DEJAVU))] + list(dict.fromkeys(extra))


def compare_raster(expected: dict[str, str], found: dict[str, str]) -> int:
    """Print each raster case's largest and mean difference; the number of failures."""
    failed = 0
    for name, want in expected.items():
        got = found.get(name, "missing")
        if want.startswith("error") or got.startswith("error") or got == "missing":
            same = False
            print(f"DIFF {name:24} skia: {want[:100]}  canvaskit: {got[:200]}")
        else:
            ours, theirs = _pixels(want), _pixels(got)
            if ours.shape != theirs.shape:
                same = False
                print(f"DIFF {name:24} sizes {ours.shape} and {theirs.shape}")
            else:
                gap = abs(ours - theirs)
                limit = LOSSY_MEAN if name.endswith(("jpeg", "webp")) else RASTER_MEAN
                same = gap.mean() <= limit
                print(f"{'ok  ' if same else 'DIFF'} {name:24} max {gap.max():5.1f}  mean {gap.mean():.3f}")
        failed += not same
    print(f"{len(expected) - failed} of {len(expected)} raster cases match")
    return failed


def compare_outputs(expected: dict[str, str], found: dict) -> int:
    """Print each output case and browser check; the number of failures."""
    failed = 0
    for name, want in expected.items():
        got = found["exact"].get(name, "missing")
        same = want == got and not want.startswith("error")
        failed += not same
        print(f"{'ok  ' if same else 'DIFF'} {name:32} {got[:120]}")
        if not same:
            print(f"     desktop: {want[:300]}")
    for name, (behaved, detail) in found["checks"].items():
        failed += not behaved
        print(f"{'ok  ' if behaved else 'FAIL'} {name:32} {detail[:200]}")
    print(f"stand-ins for what Node lacks: {', '.join(found['standIns']) or 'none'}")
    return failed


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").strip().splitlines()[0])
    parser.add_argument("modules", type=Path, help="node_modules holding pyodide and canvaskit-wasm")
    parser.add_argument("--node", default="node", help="the Node executable")
    parser.add_argument("--fonts", type=Path, help="a folder holding DejaVuSans*.ttf; defaults to matplotlib's")
    parser.add_argument("--jspi", action=argparse.BooleanOptionalAction, default=True,
                        help="run Node with JavaScript Promise Integration")
    arguments = parser.parse_args()
    sys.path[:0] = [str(CHECKOUT), str(HERE)]
    import cases
    import outputs

    fonts = font_files(arguments.fonts)
    cases.register_fonts(fonts)

    expected = json.loads(cases.results())
    expected_raster = json.loads(cases.raster_results())
    desktop_timing = json.loads(cases.timings())
    desktop_output = json.loads(asyncio.run(outputs.results()))
    desktop_timing.update(desktop_output["timings"])
    flags = [JSPI_FLAG] if arguments.jspi else []
    done = subprocess.run([arguments.node, *flags, str(HERE / "run.mjs"), str(arguments.modules), str(CHECKOUT),
                           json.dumps(fonts)],
                          capture_output=True, text=True, encoding="utf-8", check=False)
    marked = {mark: [line[len(mark):] for line in done.stdout.splitlines() if line.startswith(mark)]
              for mark in (MARK, RASTER_MARK, TIMING_MARK, OUTPUT_MARK)}
    if done.returncode or not all(marked.values()):
        print(done.stdout[-4000:], done.stderr[-4000:], sep="\n")
        return 1
    found = json.loads(marked[MARK][-1])
    failed = 0
    for name, want in expected.items():
        same, worst = matches(want, found.get(name, "missing"))
        failed += not same
        print(f"{'ok  ' if same else 'DIFF'} {name:24} largest gap {worst:.2g}")
        if not same:
            print(f"     skia:      {want[:300]}\n     canvaskit: {found.get(name, 'missing')[:300]}")
    print(f"{len(expected) - failed} of {len(expected)} cases match")
    failed += compare_raster(expected_raster, json.loads(marked[RASTER_MARK][-1]))
    output = json.loads(marked[OUTPUT_MARK][-1])
    failed += compare_outputs(desktop_output["exact"], output)
    timing = {**json.loads(marked[TIMING_MARK][-1]), **output["timings"]}
    for name, value in timing.items():
        print(f"time {name:24} canvaskit {value:9.1f}  skia {desktop_timing[name]:9.1f}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
