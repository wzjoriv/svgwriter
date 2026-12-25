"""``vecscript doctor`` on systems this machine is not: distribution detection, hints and a missing toolbox."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest

from vecscript._internal import _platform
from vecscript._internal._platform import (
    System,
    distro_system,
    install_hint,
    parse_os_release,
    system_packages_hint,
)
from vecscript._internal._platform._constants import PYTHON_CAPABILITIES, TOOL_CAPABILITIES
from vecscript.tools.cli import main

DISTROS = {
    "ubuntu": ("ID=ubuntu\nID_LIKE=debian\n", "apt"),
    "linuxmint": ('ID=linuxmint\nID_LIKE="ubuntu debian"\n', "apt"),
    "pop": ('ID=pop\nID_LIKE="ubuntu debian"\n', "apt"),
    "kali": ("ID=kali\nID_LIKE=debian\n", "apt"),
    "rhel": ('ID="rhel"\nID_LIKE="fedora"\n', "dnf"),
    "rocky": ('ID="rocky"\nID_LIKE="rhel centos fedora"\n', "dnf"),
    "almalinux": ('ID="almalinux"\nID_LIKE="rhel centos fedora"\n', "dnf"),
    "amzn": ('ID="amzn"\nID_LIKE="centos rhel fedora"\n', "dnf"),
    "arch": ("ID=arch\n", "pacman"),
    "manjaro": ("ID=manjaro\nID_LIKE=arch\n", "pacman"),
    "endeavouros": ("ID=endeavouros\nID_LIKE=arch\n", "pacman"),
    "cachyos": ("ID=cachyos\nID_LIKE=arch\n", "pacman"),
    "leap": ('ID="opensuse-leap"\nID_LIKE="suse opensuse"\n', "zypper"),
    "tumbleweed": ('ID="opensuse-tumbleweed"\nID_LIKE="opensuse suse"\n', "zypper"),
    "sles": ('ID="sles"\nID_LIKE="suse"\n', "zypper"),
    "alpine": ("ID=alpine\n", "apk"),
    "postmarketos": ("ID=postmarketos\nID_LIKE=alpine\n", "apk"),
    "nixos": ("ID=nixos\n", "nix"),
    "quoted": ("# comment\r\nID='fedora'\r\nPRETTY_NAME=\"Fedora = Linux\"\r\n", "dnf"),
}


@pytest.mark.parametrize("name", sorted(DISTROS))
def test_distribution_detection(name: str) -> None:
    text, manager = DISTROS[name]
    found = distro_system(parse_os_release(text))
    assert found.os == "linux" and found.manager == manager


def test_pretty_name_keeps_equals_signs() -> None:
    assert distro_system(parse_os_release(DISTROS["quoted"][0])).name == "Fedora = Linux"


# What each package manager must name for each program: checked against the real package names.
EXPECTED = {
    "apt": {"ffmpeg": "ffmpeg", "latex": "texlive-latex-extra dvisvgm", "graphviz": "graphviz",
            "clipboard": "wl-clipboard xclip", "inkscape": "inkscape"},
    "dnf": {"ffmpeg": "ffmpeg-free", "latex": "texlive-scheme-basic texlive-standalone texlive-dvisvgm",
            "graphviz": "graphviz", "clipboard": "wl-clipboard xclip"},
    "pacman": {"ffmpeg": "ffmpeg", "latex": "texlive-basic texlive-latexextra texlive-binextra", "d2": "d2",
               "clipboard": "wl-clipboard xclip"},
    "zypper": {"latex": "texlive-latex texlive-standalone texlive-dvisvgm", "clipboard": "wl-clipboard xclip"},
    "apk": {"ffmpeg": "ffmpeg", "graphviz": "graphviz", "clipboard": "wl-clipboard xclip"},
    "nix": {"ffmpeg": "nixpkgs#ffmpeg", "graphviz": "nixpkgs#graphviz",
            "clipboard": "nixpkgs#wl-clipboard nixpkgs#xclip"},
}
PREFIX = {"apt": "sudo apt install ", "dnf": "sudo dnf install ", "pacman": "sudo pacman -S ",
          "zypper": "sudo zypper install ", "apk": "sudo apk add ", "nix": "nix profile install "}


@pytest.mark.parametrize("manager", sorted(EXPECTED))
def test_hints_name_the_real_packages(manager: str) -> None:
    found = System("linux", None, "x", manager, None)
    for name, packages in EXPECTED[manager].items():
        assert install_hint(name, found).startswith(PREFIX[manager] + packages)


def test_every_hint_is_a_command_page_or_pip_for_every_system() -> None:
    systems = [System("linux", None, "x", manager, None) for manager in (*PREFIX, None)]
    systems += [System("windows", None, "w", "winget", None), System("macos", None, "m", "brew", None),
                System("pyodide", None, "p", None, None)]
    for on in systems:
        for name in (*TOOL_CAPABILITIES, *PYTHON_CAPABILITIES):
            hint = install_hint(name, on)
            assert hint and "{" not in hint and "None" not in hint


def test_notes_and_complete_packages() -> None:
    assert "RPM Fusion" in install_hint("ffmpeg", System("linux", "fedora", "F", "dnf", None))
    assert "Packman" in install_hint("ffmpeg", System("linux", "suse", "S", "zypper", None))
    assert install_hint("mermaid", System("linux", "nixos", "N", "nix", None)) == "nix profile install nixpkgs#mermaid-cli"


def test_root_needs_no_sudo_on_the_running_machine(monkeypatch: pytest.MonkeyPatch) -> None:
    running = System("linux", "alpine", "Alpine", "apk", None)
    monkeypatch.setattr(_platform._hints, "system", lambda: running)
    monkeypatch.setattr(_platform._hints, "_is_root", lambda: True)
    assert install_hint("graphviz") == "apk add graphviz"
    assert install_hint("graphviz", System("linux", "alpine", "Alpine", "apk", None)) == "sudo apk add graphviz"
    monkeypatch.setattr(_platform._hints, "_is_root", lambda: False)
    assert install_hint("graphviz") == "sudo apk add graphviz"
    assert system_packages_hint(System("linux", None, "x", "apk", None)) is None


@pytest.fixture
def faked(monkeypatch: pytest.MonkeyPatch) -> Iterator[object]:
    """Run the doctor as another system, with no programs installed."""

    def fake(found: System, session: dict[str, str | None] | None = None) -> None:
        for module in (_platform, _platform._capabilities, _platform._hints):
            monkeypatch.setattr(module, "system", lambda: found)
        monkeypatch.setattr(_platform._hints, "_is_root", lambda: False)
        monkeypatch.setattr(_platform._capabilities.shutil, "which", lambda name, *args, **kwargs: None)
        for variable in ("DISPLAY", "WAYLAND_DISPLAY"):
            monkeypatch.delenv(variable, raising=False)
        for variable, value in (session or {}).items():
            monkeypatch.setenv(variable, value or "")
        for tool in ("INKSCAPE", "DOT", "FFMPEG", "LATEX", "DVISVGM", "MMDC", "D2", "PLANTUML", "XCLIP",
                     "WL-COPY", "WL-PASTE"):
            monkeypatch.delenv(f"VECSCRIPT_{tool}", raising=False)

    yield fake
    monkeypatch.undo()
    _platform.capabilities(refresh=True)


def run_doctor(capsys: pytest.CaptureFixture[str], *args: str) -> str:
    assert main(["doctor", *args]) == 0
    return capsys.readouterr().out


@pytest.mark.parametrize("name", sorted(DISTROS))
def test_doctor_runs_on_each_distribution_with_nothing_installed(
        name: str, faked, capsys: pytest.CaptureFixture[str]) -> None:
    found = distro_system(parse_os_release(DISTROS[name][0]))
    faked(found)
    report = json.loads(run_doctor(capsys, "--json"))
    assert report["system"]["manager"] == found.manager
    for tool in TOOL_CAPABILITIES:
        entry = report["capabilities"][tool]
        assert entry["available"] is False and entry["hint"]
        assert PREFIX[str(found.manager)] in entry["hint"] or "see https://" in entry["hint"]
    assert "-- " in run_doctor(capsys)


def test_doctor_without_os_release_still_reports(faked, capsys: pytest.CaptureFixture[str]) -> None:
    faked(System("linux", None, "Linux", None, None))
    table = run_doctor(capsys)
    assert "no known package manager" in table and "see https://ffmpeg.org" in table


def test_doctor_names_alpine_as_unsupported(faked, capsys: pytest.CaptureFixture[str]) -> None:
    faked(distro_system(parse_os_release("ID=alpine\nPRETTY_NAME=\"Alpine Linux\"\n")))
    table = run_doctor(capsys)
    assert "unsupported: skia-python ships no musllinux wheels" in table and "sudo apk add ffmpeg" in table


@pytest.mark.parametrize(("session", "tools", "expected"), [
    ({"WAYLAND_DISPLAY": "wayland-0"}, ("wl-copy", "wl-paste"), True),
    ({"WAYLAND_DISPLAY": "wayland-0"}, ("wl-copy",), False),
    ({"WAYLAND_DISPLAY": "wayland-0"}, ("xclip",), False),
    ({"DISPLAY": ":0"}, ("xclip",), True),
    ({"DISPLAY": ":0"}, ("wl-copy", "wl-paste"), False),
    ({"WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":0"}, ("xclip",), True),
    ({}, ("xclip",), True),
    ({}, ("wl-copy", "wl-paste"), True),
    ({}, (), False),
])
def test_linux_clipboard_follows_the_session(
        session: dict[str, str], tools: tuple[str, ...], expected: bool, faked,
        monkeypatch: pytest.MonkeyPatch) -> None:
    faked(System("linux", "ubuntu", "Ubuntu", "apt", None), session)
    monkeypatch.setattr(_platform._capabilities.shutil, "which",
                        lambda name, *args, **kwargs: f"/usr/bin/{name}" if name in tools else None)
    entry = _platform.capabilities(refresh=True)["clipboard"]
    assert entry.available is expected and _platform.available("clipboard") is expected


@pytest.mark.parametrize("family", ["windows", "macos"])
def test_clipboard_is_built_in_on_desktops(family: str, faked) -> None:
    faked(System(family, None, family, "winget" if family == "windows" else "brew", None))
    entry = _platform.capabilities(refresh=True)["clipboard"]
    assert entry.available and entry.version == "built in"


def test_pyodide_has_no_clipboard(faked) -> None:
    faked(System("pyodide", None, "Pyodide", None, None))
    assert not _platform.capabilities(refresh=True)["clipboard"].available


def test_unreadable_os_release_falls_back(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from vecscript._internal._platform import _system

    _system.system.cache_clear()
    monkeypatch.setattr(_system.sys, "platform", "linux")
    monkeypatch.setattr(_system, "OS_RELEASE", (str(tmp_path), str(tmp_path / "missing")))
    try:
        found = _system.system()
        assert found.os == "linux" and found.manager is None and found.distro is None
    finally:
        monkeypatch.undo()
        _system.system.cache_clear()
