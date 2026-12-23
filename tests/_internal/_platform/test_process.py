import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from svgwriter._internal._platform import Watchdog, kill_tree, open_tree, run_tree

SPAWNER = ("import subprocess, sys, time; "
           "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); "
           "print(child.pid, flush=True); time.sleep(60)")


def _alive(pid: int) -> bool:
    if os.name == "nt":
        found = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True,
                               stdin=subprocess.DEVNULL, timeout=30)
        return str(pid) in found.stdout
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _gone(pid: int) -> bool:
    deadline = time.monotonic() + 10
    while _alive(pid) and time.monotonic() < deadline:
        time.sleep(0.1)
    return not _alive(pid)


def test_run_tree_returns_output_and_reads_no_stdin():
    done = run_tree([sys.executable, "-c", "import sys; print(repr(sys.stdin.read()))"], timeout=30)
    assert done.returncode == 0 and done.stdout.strip() == b"''"
    assert run_tree([sys.executable, "-c", "import sys; print(sys.stdin.read())"], timeout=30, input=b"hi").stdout.strip() == b"hi"


def test_run_tree_timeout_stops_children():
    started = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        run_tree([sys.executable, "-c", "import time; time.sleep(60)"], timeout=0.5)
    assert time.monotonic() - started < 20


def test_kill_tree_stops_grandchildren():
    parent = open_tree([sys.executable, "-c", SPAWNER], stdout=subprocess.PIPE)
    assert parent.stdout is not None
    child = int(parent.stdout.readline())
    kill_tree(parent)
    parent.stdout.close()
    assert parent.returncode is not None and _gone(child)


def test_watchdog_fires_only_while_fed():
    sleeper = open_tree([sys.executable, "-c", "import time; time.sleep(60)"])
    with Watchdog(sleeper, 0.2) as dog:
        dog.feed()
        dog.stop()
        time.sleep(0.4)
        assert not dog.fired and sleeper.poll() is None
        dog.feed()
        sleeper.wait(30)
    assert dog.fired


def test_hung_ffmpeg_is_stopped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from svgwriter.errors import FFmpegError
    from svgwriter.motion.video import _sources

    script = tmp_path / "hang.py"
    script.write_text("import time; time.sleep(60)\n", encoding="utf-8")
    if os.name == "nt":
        fake = tmp_path / "ffmpeg.cmd"
        fake.write_text(f'@"{sys.executable}" "{script}" %*\n', encoding="utf-8")
    else:
        fake = tmp_path / "ffmpeg"
        fake.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8")
        fake.chmod(0o755)
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"")
    monkeypatch.setattr(_sources, "PROBE_TIMEOUT", 0.5)
    started = time.monotonic()
    import svgwriter as svg

    with pytest.raises(FFmpegError, match="was stopped"):
        len(svg.video.Footage(video, decoder=svg.video.backends.ffmpeg.configure(executable=str(fake))))
    assert time.monotonic() - started < 20
