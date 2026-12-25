from __future__ import annotations

from pathlib import Path

import pytest

from vecscript.motion.video import _pyav


@pytest.fixture
def bare(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """No ffmpeg program and no PyAV: only the built-in writers run."""
    monkeypatch.setenv("VECSCRIPT_FFMPEG", str(tmp_path / "missing-ffmpeg"))
    monkeypatch.setattr(_pyav.PyAVVideo, "usable", lambda self, need=None: False)
