from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

MODULES = "VECSCRIPT_CANVASKIT_MODULES"
"""Set to a node_modules folder holding pyodide and canvaskit-wasm to run the check against real CanvasKit."""
COMPARE = Path(__file__).resolve().parents[3] / "scripts" / "canvaskit_parity" / "compare.py"

pytestmark = pytest.mark.skipif(not os.environ.get(MODULES) or shutil.which("node") is None,
                                reason=f"needs Node and {MODULES}")


def test_geometry_through_real_canvaskit_in_pyodide_matches_skia() -> None:
    done = subprocess.run([sys.executable, str(COMPARE), os.environ[MODULES]], capture_output=True, text=True,
                          encoding="utf-8", check=False, timeout=600)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
