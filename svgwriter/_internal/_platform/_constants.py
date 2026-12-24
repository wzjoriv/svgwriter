"""
Constants for the platform layer: operating systems, package managers, tools, extras and fonts.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "APK",
    "APT",
    "BACKEND_MODULES",
    "BREW",
    "BROWSER_CLIPBOARD",
    "BROWSER_PLATFORM",
    "BROWSER_UNAVAILABLE",
    "CACHE_NAME",
    "CLIPBOARD",
    "COMMANDS",
    "DISTRO_FAMILIES",
    "DNF",
    "EMOJI_SAMPLE",
    "ENV_PREFIX",
    "FFI_MODULE",
    "FONT_DIRS",
    "INSTALL_DIRS",
    "JS_MODULE",
    "GENERIC_CANDIDATES",
    "LINUX",
    "MAC_FALLBACK_FAMILIES",
    "METRIC_ALIASES",
    "MACOS",
    "MANAGER_OF",
    "NIX",
    "OS_RELEASE",
    "PACMAN",
    "PUBLIC_REGISTRY",
    "PYODIDE",
    "DISPLAY_VARIABLES",
    "HEADLESS_VARIABLE",
    "TERMINAL_SHELL",
    "PYODIDE_UNAVAILABLE",
    "PYTHON_CAPABILITIES",
    "SUDO",
    "SUMMARY_FAMILY",
    "SUMMARY_GENERICS",
    "SYSTEM_FONTS",
    "TOOL_CAPABILITIES",
    "UNSUPPORTED_DISTROS",
    "VERSION_END",
    "VERSION_TIMEOUT",
    "KILL_TIMEOUT",
    "WINDOWS",
    "WINGET",
    "ZYPPER",
]

WINDOWS: Final = "windows"
MACOS: Final = "macos"
LINUX: Final = "linux"
PYODIDE: Final = "pyodide"
BROWSER_PLATFORM: Final = "emscripten"
"""``sys.platform`` in Pyodide."""
JS_MODULE: Final = "js"
"""Pyodide's module for the page's JavaScript global scope."""
FFI_MODULE: Final = "pyodide.ffi"
BROWSER_CLIPBOARD: Final = "navigator.clipboard"
"""How the browser's clipboard is reported: the page's asynchronous Clipboard API."""
BROWSER_UNAVAILABLE: Final = "not available in Pyodide"
"""How an install hint starts for what cannot run in the browser."""
DISPLAY_VARIABLES: Final = ("DISPLAY", "WAYLAND_DISPLAY")
HEADLESS_VARIABLE: Final = "SVGWRITER_HEADLESS"
"""Set (to anything but empty) to treat the machine as having no display: no browser tabs or windows open."""
"""Environment variables that tell a Linux desktop session apart from a headless one."""
TERMINAL_SHELL: Final = "TerminalInteractiveShell"
"""The IPython shell of a terminal, which shows no rich output; every other shell is a notebook front end."""

APT: Final = "apt"
DNF: Final = "dnf"
PACMAN: Final = "pacman"
ZYPPER: Final = "zypper"
APK: Final = "apk"
NIX: Final = "nix"
BREW: Final = "brew"
WINGET: Final = "winget"

OS_RELEASE: Final = ("/etc/os-release", "/usr/lib/os-release")
ENV_PREFIX: Final = "SVGWRITER_"
CACHE_NAME: Final = "svgwriter"
CLIPBOARD: Final = "clipboard"
"""The capability whose programs depend on the session, so it is checked by its own rule."""
VERSION_TIMEOUT: Final = 10
KILL_TIMEOUT: Final = 10
"""Seconds allowed for stopping a process tree."""
VERSION_END: Final = " Copyright"

DISTRO_FAMILIES: Final = {
    "debian": APT, "ubuntu": APT, "linuxmint": APT, "pop": APT, "raspbian": APT, "kali": APT, "devuan": APT,
    "elementary": APT, "zorin": APT, "neon": APT,
    "fedora": DNF, "rhel": DNF, "centos": DNF, "rocky": DNF, "almalinux": DNF, "ol": DNF, "amzn": DNF,
    "nobara": DNF,
    "arch": PACMAN, "manjaro": PACMAN, "endeavouros": PACMAN, "cachyos": PACMAN, "garuda": PACMAN,
    "artix": PACMAN, "steamos": PACMAN,
    "suse": ZYPPER, "opensuse": ZYPPER, "opensuse-tumbleweed": ZYPPER, "opensuse-leap": ZYPPER,
    "opensuse-slowroll": ZYPPER, "sles": ZYPPER, "sled": ZYPPER,
    "alpine": APK, "postmarketos": APK,
    "nixos": NIX,
}
"""``/etc/os-release`` ``ID`` / ``ID_LIKE`` words and the package manager of that family."""

UNSUPPORTED_DISTROS: Final = {"alpine": "skia-python ships no musllinux wheels, so Alpine (musl) is unsupported"}

MANAGER_OF: Final = {WINDOWS: WINGET, MACOS: BREW}

SUDO: Final = "sudo "
"""How the install commands of a non-root user begin."""

COMMANDS: Final = {
    APT: "sudo apt install {}",
    DNF: "sudo dnf install {}",
    PACMAN: "sudo pacman -S {}",
    ZYPPER: "sudo zypper install {}",
    APK: "sudo apk add {}",
    NIX: "nix profile install {}",
    BREW: "brew install {}",
    WINGET: "winget install {}",
}

TOOL_CAPABILITIES: Final = {
    "ffmpeg": {
        "tools": ("ffmpeg",), "version": ("-version",), "purpose": "video export and reading",
        "packages": {APT: "ffmpeg", DNF: "ffmpeg-free", PACMAN: "ffmpeg", ZYPPER: "ffmpeg-7", APK: "ffmpeg",
                     NIX: "nixpkgs#ffmpeg", BREW: "ffmpeg", WINGET: "Gyan.FFmpeg"},
        "notes": {DNF: "ffmpeg-free has no H.264 (.mp4); for it enable RPM Fusion and install ffmpeg instead",
                  ZYPPER: "for H.264 (.mp4) use the Packman repository's ffmpeg"},
        "url": "https://ffmpeg.org/download.html",
    },
    "latex": {
        "tools": ("latex", "dvisvgm"), "version": ("--version",), "purpose": "svg.math.latex with real TeX",
        "packages": {APT: "texlive-latex-extra dvisvgm",
                     DNF: "texlive-scheme-basic texlive-standalone texlive-dvisvgm",
                     PACMAN: "texlive-basic texlive-latexextra texlive-binextra",
                     ZYPPER: "texlive-latex texlive-standalone texlive-dvisvgm",
                     APK: "texlive dvisvgm", NIX: "nixpkgs#texliveSmall",
                     BREW: "--cask mactex-no-gui", WINGET: "MiKTeX.MiKTeX"},
        "url": "https://tug.org/texlive/",
    },
    "mermaid": {
        "tools": ("mmdc",), "version": ("--version",), "purpose": "Mermaid diagrams beyond flowcharts",
        "packages": {APT: "nodejs npm", DNF: "nodejs npm", PACMAN: "nodejs npm", ZYPPER: "nodejs-default npm-default",
                     APK: "nodejs npm", NIX: "nixpkgs#mermaid-cli", BREW: "node", WINGET: "OpenJS.NodeJS"},
        "then": "npm install -g @mermaid-js/mermaid-cli",
        "complete": (NIX,),
        "url": "https://github.com/mermaid-js/mermaid-cli",
    },
    "graphviz": {
        "tools": ("dot",), "version": ("-V",), "purpose": "Graphviz DOT diagrams",
        "packages": {APT: "graphviz", DNF: "graphviz", PACMAN: "graphviz", ZYPPER: "graphviz", APK: "graphviz",
                     NIX: "nixpkgs#graphviz", BREW: "graphviz", WINGET: "Graphviz.Graphviz"},
        "layouts": {APT: "libgvplugin-neato-layout8"},
        "register": "dot -c",
        "url": "https://graphviz.org/download/",
    },
    "plantuml": {
        "tools": ("plantuml",), "version": ("-version",), "purpose": "PlantUML diagrams",
        "packages": {APT: "plantuml", DNF: "plantuml", PACMAN: "plantuml", ZYPPER: "plantuml", APK: "plantuml",
                     NIX: "nixpkgs#plantuml", BREW: "plantuml"},
        "url": "https://plantuml.com/download",
    },
    "d2": {
        "tools": ("d2",), "version": ("--version",), "purpose": "D2 diagrams",
        "packages": {PACMAN: "d2", NIX: "nixpkgs#d2", BREW: "d2", WINGET: "Terrastruct.D2"},
        "url": "https://d2lang.com/tour/install",
    },
    "inkscape": {
        "tools": ("inkscape",), "version": ("--version",), "purpose": "the Inkscape extension",
        "packages": {APT: "inkscape", DNF: "inkscape", PACMAN: "inkscape", ZYPPER: "inkscape", APK: "inkscape",
                     NIX: "nixpkgs#inkscape", BREW: "--cask inkscape", WINGET: "Inkscape.Inkscape"},
        "url": "https://inkscape.org/release/",
    },
    "clipboard": {
        "tools": ("wl-copy", "wl-paste", "xclip"), "version": (), "purpose": "copy and paste through the system clipboard",
        "packages": {APT: "wl-clipboard xclip", DNF: "wl-clipboard xclip", PACMAN: "wl-clipboard xclip",
                     ZYPPER: "wl-clipboard xclip", APK: "wl-clipboard xclip",
                     NIX: "nixpkgs#wl-clipboard nixpkgs#xclip"},
        "url": "https://github.com/bugaevc/wl-clipboard",
    },
}
"""External programs: executables (each ``SVGWRITER_<NAME>`` overrides PATH), version flag and packages.

Graphviz also names the package holding its layout engines other than ``dot`` where a distribution ships
them apart (Ubuntu 26.04: ``layouts``), and the command that registers installed plugins (``register``).
"""

PYTHON_CAPABILITIES: Final = {
    "skia": {"module": "skia", "distribution": "skia-python", "purpose": "geometry, text and rendering",
             "pip": "skia-python"},
    "harfbuzz": {"module": "uharfbuzz", "distribution": "uharfbuzz", "purpose": "text shaping", "pip": "uharfbuzz"},
    "lcms2": {"module": "lcms2", "distribution": "python-lcms2", "purpose": "ICC color profiles",
              "pip": "python-lcms2"},
    "fonttools": {"module": "fontTools", "distribution": "fonttools", "purpose": "building, subsetting and reading web fonts",
                  "pip": "'pysvgwriter[fonts]'"},
    "brotli": {"module": "brotli", "distribution": "brotli", "purpose": "woff2 fonts", "pip": "'pysvgwriter[fonts]'"},
    "ipywidgets": {"module": "ipywidgets", "distribution": "ipywidgets", "purpose": "svg.explore in notebooks",
                   "pip": "'pysvgwriter[widget]'"},
    "matplotlib": {"module": "matplotlib", "distribution": "matplotlib", "purpose": "plots and mathtext",
                   "pip": "'pysvgwriter[plot]'"},
    "shapely": {"module": "shapely", "distribution": "shapely", "purpose": "shapely geometries (doc.to_object('shapely'))",
                "pip": "'pysvgwriter[geo]'"},
    "osmnx": {"module": "osmnx", "distribution": "osmnx", "purpose": "OpenStreetMap maps (svg.geo.place)",
              "pip": "'pysvgwriter[geo]'"},
    "pyproj": {"module": "pyproj", "distribution": "pyproj", "purpose": "map projections between coordinate systems",
               "pip": "'pysvgwriter[geo]'"},
    "contourpy": {"module": "contourpy", "distribution": "contourpy", "purpose": "contour lines of elevation grids",
                  "pip": "'pysvgwriter[geo]'"},
    "pillow": {"module": "PIL", "distribution": "pillow", "purpose": "PIL images (doc.to_object('pil'))", "pip": "pillow"},
    "ziamath": {"module": "ziamath", "distribution": "ziamath", "purpose": "svg.math without TeX",
                "pip": "'pysvgwriter[math]'"},
    "office": {"module": "pptx", "distribution": "python-pptx", "purpose": "PowerPoint, Word and Excel export",
               "pip": "'pysvgwriter[office]'"},
    "notebook": {"module": "nbclient", "distribution": "nbclient", "purpose": "notebook projects",
                 "pip": "'pysvgwriter[notebook]'"},
    "questionary": {"module": "questionary", "distribution": "questionary", "purpose": "arrow-key prompts",
                    "pip": "'pysvgwriter[cli]'"},
    "pygments": {"module": "pygments", "distribution": "pygments", "purpose": "highlighted code (svg.CodeBlock)",
                 "pip": "'pysvgwriter[code]'"},
    "pyav": {"module": "av", "distribution": "av", "purpose": "video files without the ffmpeg program",
              "pip": "'pysvgwriter[video]'"},
}
"""Python libraries: import name, distribution (for the version), purpose and what to pip install."""

BACKEND_MODULES: Final = ("svgwriter._internal._backend._registry", "svgwriter.motion.video._backends")
"""The modules defining each built-in capability's backends, imported before ``svgwriter doctor`` lists them."""
PUBLIC_REGISTRY: Final = "svg.registry."
"""How the ``adds`` of a public registry begins; ``svgwriter doctor`` names only those."""

PYODIDE_UNAVAILABLE: Final = frozenset({"skia"})
"""Python libraries with no Pyodide wheel; skia's place there is taken by CanvasKit."""

SYSTEM_FONTS: Final = {
    APT: "libegl1 libgl1 libfontconfig1 fonts-dejavu-core fonts-noto-color-emoji",
    DNF: "mesa-libEGL mesa-libGL fontconfig dejavu-sans-fonts dejavu-serif-fonts dejavu-sans-mono-fonts google-noto-color-emoji-fonts",
    PACMAN: "libglvnd fontconfig ttf-dejavu noto-fonts-emoji",
    ZYPPER: "Mesa-libEGL1 Mesa-libGL1 fontconfig dejavu-fonts noto-coloremoji-fonts",
}
"""Linux system libraries skia loads and a baseline of fonts, per package manager."""

GENERIC_CANDIDATES: Final = {
    "sans-serif": ("Arial", "Helvetica", "Liberation Sans", "Arimo", "DejaVu Sans", "Noto Sans"),
    "serif": ("Times New Roman", "Georgia", "Times", "Liberation Serif", "DejaVu Serif", "Noto Serif"),
    "monospace": ("Consolas", "Courier New", "Menlo", "Monaco", "Liberation Mono", "DejaVu Sans Mono",
                  "Noto Sans Mono", "Courier"),
    "cursive": ("Comic Sans MS", "Segoe Script", "Apple Chancery", "URW Chancery L"),
    "fantasy": ("Impact", "Papyrus", "Luminari"),
}
"""Concrete families tried for each CSS generic family, Windows faces first, then macOS, then Linux."""

METRIC_ALIASES: Final = {
    "arial": ("Liberation Sans", "Arimo"),
    "helvetica": ("Arial", "Liberation Sans", "Arimo", "Nimbus Sans", "TeX Gyre Heros"),
    "times new roman": ("Liberation Serif", "Tinos"),
    "times": ("Times New Roman", "Liberation Serif", "Tinos", "Nimbus Roman", "TeX Gyre Termes"),
    "courier new": ("Liberation Mono", "Cousine"),
    "courier": ("Courier New", "Liberation Mono", "Cousine", "Nimbus Mono PS", "TeX Gyre Cursor"),
    "calibri": ("Carlito",),
    "cambria": ("Caladea",),
}
"""Installed families that stand in for a named family that is missing, with the same advance widths, as Linux
font configuration substitutes them: a list naming Helvetica or Arial lays out alike on every system."""

MAC_FALLBACK_FAMILIES: Final = (
    "Helvetica Neue", "Arial Unicode MS", "PingFang SC", "Hiragino Sans", "Apple SD Gothic Neo",
    "Kohinoor Devanagari", "Kohinoor Bangla", "Geeza Pro", "Noto Nastaliq Urdu", "Thonburi", "Apple Color Emoji",
)
"""Families searched first for a missing glyph on macOS, where skia's character matching is unusable."""

SUMMARY_GENERICS: Final = ("sans-serif", "serif", "monospace")
SUMMARY_FAMILY: Final = "sans-serif"
EMOJI_SAMPLE: Final = "😀"

FONT_DIRS: Final = {
    WINDOWS: ("%WINDIR%/Fonts", "%LOCALAPPDATA%/Microsoft/Windows/Fonts"),
    MACOS: ("/System/Library/Fonts", "/Library/Fonts", "~/Library/Fonts"),
    LINUX: ("/usr/share/fonts", "/usr/local/share/fonts", "~/.local/share/fonts", "~/.fonts"),
    PYODIDE: (),
}
"""Where each operating system keeps installed fonts (variables and ``~`` expanded on use)."""

INSTALL_DIRS: Final = {
    "inkscape": {
        WINDOWS: ("${ProgramFiles}/Inkscape/bin/inkscape.exe", "${ProgramFiles(x86)}/Inkscape/bin/inkscape.exe",
                  "${LOCALAPPDATA}/Programs/Inkscape/bin/inkscape.exe"),
        MACOS: ("/Applications/Inkscape.app/Contents/MacOS/inkscape",
                "~/Applications/Inkscape.app/Contents/MacOS/inkscape"),
        LINUX: ("/var/lib/flatpak/exports/bin/org.inkscape.Inkscape",
                "~/.local/share/flatpak/exports/bin/org.inkscape.Inkscape", "/snap/bin/inkscape"),
    },
    "dot": {
        WINDOWS: ("${ProgramFiles}/Graphviz/bin/dot.exe", "${ProgramFiles(x86)}/Graphviz/bin/dot.exe"),
    },
}
"""Standard install locations searched when a program is not on ``PATH`` (variables and ``~`` expanded on use)."""
