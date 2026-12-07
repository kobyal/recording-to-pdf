# -*- coding: utf-8 -*-
"""r2r doctor: say what is missing before a long job fails halfway.

Checks the external tools on PATH and the Python packages (by import spec only: nothing is imported, no Whisper
model is loaded, no network is touched). Prints one line per item, with the install line for this platform for
each missing one. Exit 1 if a required item is missing; optional ones only warn.
"""
import importlib.util, platform, shutil, sys

# (binary, brew package, apt package, pip package or None)
TOOLS = [
    ("ffmpeg",   "ffmpeg",      "ffmpeg",        None),
    ("ffprobe",  "ffmpeg",      "ffmpeg",        None),
    ("yt-dlp",   "yt-dlp",      None,            "yt-dlp"),   # distro yt-dlp is often stale: pip on Linux
    ("soffice",  "libreoffice", "libreoffice",   None),
    ("pdftoppm", "poppler",     "poppler-utils", None),
]
# (import name, label, pip package, required)
PACKAGES = [
    ("docx", "python-docx", "python-docx",            True),
    ("PIL",  "pillow",      "pillow",                 True),
    ("cv2",  "opencv",      "opencv-python-headless", False),
    ("pptx", "python-pptx", "python-pptx",            False),
]


def detect_platform():
    """'macos-arm64', 'macos-x86', 'debian' (Debian/Ubuntu and derivatives) or 'other'."""
    system = platform.system()
    if system == "Darwin":
        return "macos-arm64" if platform.machine() in ("arm64", "aarch64") else "macos-x86"
    if system == "Linux":
        ids = ""
        try:
            with open("/etc/os-release", encoding="utf-8") as f:
                for line in f:
                    if line.startswith(("ID=", "ID_LIKE=")):
                        ids += " " + line.split("=", 1)[1].strip().strip('"').lower()
        except OSError:
            pass
        if "debian" in ids or "ubuntu" in ids:
            return "debian"
    return "other"


def asr_backend(plat):
    """The ASR package lib/asr.py uses on this platform: (import name, pip package)."""
    return ("mlx_whisper", "mlx-whisper") if plat == "macos-arm64" else ("faster_whisper", "faster-whisper")


def has_module(name):
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError, AttributeError):
        return False


def tool_hint(plat, brew, apt, pip):
    if plat.startswith("macos"):
        return "brew install " + brew
    if plat == "debian" and apt:
        return "sudo apt install " + apt
    if pip:
        return "pip install " + pip
    return "install %s with your package manager" % brew


def collect(plat=None):
    """List of (ok, label, detail, required, hint)."""
    plat = plat or detect_platform()
    items = []
    for exe, brew, apt, pip in TOOLS:
        path = shutil.which(exe)
        items.append((bool(path), exe, path or "", True,
                      "" if path else tool_hint(plat, brew, apt, pip)))
    mods = list(PACKAGES)
    mod, pip = asr_backend(plat)
    mods.append((mod, mod + " (ASR)", pip, True))
    for mod, label, pip, req in mods:
        ok = has_module(mod)
        items.append((ok, label, "found" if ok else "", req, "" if ok else "pip install " + pip))
    return items


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    plat = detect_platform()
    print("r2r doctor (%s, python %s: %s)" % (plat, platform.python_version(), sys.executable))
    missing_required = missing_optional = 0
    for ok, label, detail, required, hint in collect(plat):
        if ok:
            print("✓ %-22s %s" % (label, detail))
        elif required:
            missing_required += 1
            print("✗ %-22s missing. Install: %s" % (label, hint))
        else:
            missing_optional += 1
            print("✗ %-22s missing (optional, warning only). Install: %s" % (label, hint))
    if missing_required:
        print("\n%d required item(s) missing." % missing_required)
        return 1
    print("\nAll required items found."
          + (" %d optional item(s) missing." % missing_optional if missing_optional else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
