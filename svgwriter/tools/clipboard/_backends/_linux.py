"""
The Linux clipboard through ``wl-copy``/``wl-paste`` (Wayland) or ``xclip`` (X11), found at runtime.
"""

from __future__ import annotations

import os
import shutil
import subprocess

from ...._internal._errors import ClipboardError
from ...._internal._platform import run_tree
from .._constants import TOOL_TIMEOUT
from ._base import Backend

__all__ = ["LinuxBackend", "linux_tools"]

INSTALL = "install wl-clipboard (Wayland) or xclip (X11) with your package manager to use the clipboard"


def linux_tools() -> tuple[str, ...] | None:
    """The programs to use: ``("wl-copy", "wl-paste")`` under Wayland, ``("xclip",)`` under X11, or None."""
    if os.environ.get("WAYLAND_DISPLAY") and shutil.which("wl-copy") and shutil.which("wl-paste"):
        return ("wl-copy", "wl-paste")
    if os.environ.get("DISPLAY") and shutil.which("xclip"):
        return ("xclip",)
    return None


class LinuxBackend(Backend):
    """The clipboard of a Wayland or X11 session; format names are MIME types and X11 targets."""

    platform = "linux"
    single = True

    def __init__(self, tools: tuple[str, ...] | None = None) -> None:
        found = tools or linux_tools()
        if found is None:
            raise ClipboardError(f"no clipboard program found; {INSTALL}")
        self.wayland = found[0] == "wl-copy"

    def _run(self, command: list[str], data: bytes | None = None) -> bytes:
        try:
            done = run_tree(command, timeout=TOOL_TIMEOUT, input=data)
        except subprocess.TimeoutExpired as error:
            raise ClipboardError(f"{command[0]} did not answer within {TOOL_TIMEOUT} s") from error
        if done.returncode:
            return b""
        return done.stdout

    def names(self) -> list[str]:
        if self.wayland:
            out = self._run(["wl-paste", "--list-types"])
        else:
            out = self._run(["xclip", "-selection", "clipboard", "-t", "TARGETS", "-o"])
        return [line.strip() for line in out.decode("utf-8", "replace").splitlines() if line.strip()]

    def read(self, name: str) -> bytes | None:
        if self.wayland:
            out = self._run(["wl-paste", "--no-newline", "--type", name])
        else:
            out = self._run(["xclip", "-selection", "clipboard", "-t", name, "-o"])
        return out or None

    def write(self, items: list[tuple[str, bytes]]) -> list[str]:
        if not items:
            self.clear()
            return []
        name, data = items[0]
        if self.wayland:
            command = ["wl-copy", "--type", name]
        else:
            command = ["xclip", "-selection", "clipboard", "-t", name, "-i"]
        # The program stays behind to serve the clipboard, so its output must not be a pipe we wait on.
        try:
            done = subprocess.run(command, input=data, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                  timeout=TOOL_TIMEOUT, check=False)
        except subprocess.TimeoutExpired as error:
            raise ClipboardError(f"{command[0]} did not answer within {TOOL_TIMEOUT} s") from error
        if done.returncode:
            raise ClipboardError(f"{command[0]} failed (exit status {done.returncode})")
        return [name]

    def clear(self) -> None:
        command = ["wl-copy", "--clear"] if self.wayland else ["xclip", "-selection", "clipboard", "-i", "/dev/null"]
        subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=TOOL_TIMEOUT, check=False)
