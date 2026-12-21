"""
Compare svgwriter's geometry through skia (here) and through CanvasKit (Pyodide under Node).

Needs Node and a folder whose ``node_modules`` holds ``pyodide`` (314 or later) and ``canvaskit-wasm``; keep that
folder outside the repository::

    npm install --prefix <folder> pyodide@314 canvaskit-wasm@0.42.0
    python scripts/canvaskit_parity/compare.py <folder>/node_modules

Exits 1 when a case differs by more than the tolerance.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKOUT = HERE.parents[1]
MARK = "PARITY-RESULTS "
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("modules", type=Path, help="node_modules holding pyodide and canvaskit-wasm")
    parser.add_argument("--node", default="node", help="the Node executable")
    arguments = parser.parse_args()
    sys.path[:0] = [str(CHECKOUT), str(HERE)]
    import cases

    expected = json.loads(cases.results())
    done = subprocess.run([arguments.node, str(HERE / "run.mjs"), str(arguments.modules), str(CHECKOUT)],
                          capture_output=True, text=True, encoding="utf-8", check=False)
    lines = [line for line in done.stdout.splitlines() if line.startswith(MARK)]
    if done.returncode or not lines:
        print(done.stdout[-4000:], done.stderr[-4000:], sep="\n")
        return 1
    found = json.loads(lines[-1][len(MARK):])
    failed = 0
    for name, want in expected.items():
        same, worst = matches(want, found.get(name, "missing"))
        failed += not same
        print(f"{'ok  ' if same else 'DIFF'} {name:24} largest gap {worst:.2g}")
        if not same:
            print(f"     skia:      {want[:300]}\n     canvaskit: {found.get(name, 'missing')[:300]}")
    print(f"{len(expected) - failed} of {len(expected)} cases match")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
