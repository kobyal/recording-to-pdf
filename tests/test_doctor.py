# -*- coding: utf-8 -*-
"""python tests/test_doctor.py: doctor reports missing tools/packages, and only required ones fail the exit code.
shutil.which and importlib.util.find_spec are monkeypatched, so this passes on any machine."""
import contextlib, importlib.util, io, os, shutil, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import doctor

BINS = ["ffmpeg", "ffprobe", "yt-dlp", "soffice", "pdftoppm"]
MODS = ["docx", "PIL", "cv2", "pptx", "mlx_whisper", "faster_whisper"]


def run(plat, bins=BINS, mods=MODS):
    """Run doctor.main() with only `bins` on PATH and only `mods` findable. Returns (exit code, output)."""
    real = (shutil.which, importlib.util.find_spec, doctor.detect_platform)
    shutil.which = lambda exe, *a, **k: "/fake/bin/" + exe if exe in bins else None
    importlib.util.find_spec = lambda name, *a, **k: object() if name in mods else None
    doctor.detect_platform = lambda: plat
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            code = doctor.main()
    finally:
        shutil.which, importlib.util.find_spec, doctor.detect_platform = real
    return code, buf.getvalue()


def line(out, label):
    return [l for l in out.splitlines() if l[2:].startswith(label)][0]


def test_all_present():
    code, out = run("macos-arm64")
    assert code == 0, out
    assert "✗" not in out and out.count("✓") == 10


def test_missing_required_tool_fails_with_install_line():
    code, out = run("macos-arm64", bins=[b for b in BINS if b != "soffice"])
    assert code == 1
    assert line(out, "soffice").startswith("✗") and "brew install libreoffice" in line(out, "soffice")
    assert line(out, "ffmpeg").startswith("✓")


def test_install_lines_per_platform():
    _, mac = run("macos-arm64", bins=[])
    _, deb = run("debian", bins=[])
    assert "brew install poppler" in line(mac, "pdftoppm")
    assert "sudo apt install poppler-utils" in line(deb, "pdftoppm")
    assert "sudo apt install ffmpeg" in line(deb, "ffprobe")
    assert "pip install yt-dlp" in line(deb, "yt-dlp")


def test_missing_required_package_fails():
    code, out = run("debian", mods=[m for m in MODS if m != "docx"])
    assert code == 1
    assert line(out, "python-docx").startswith("✗") and "pip install python-docx" in line(out, "python-docx")


def test_optional_missing_only_warns():
    code, out = run("debian", mods=[m for m in MODS if m not in ("cv2", "pptx")])
    assert code == 0, out
    for label in ("opencv", "python-pptx"):
        assert line(out, label).startswith("✗") and "optional" in line(out, label)


def test_asr_backend_follows_platform():
    only_fw = [m for m in MODS if m != "mlx_whisper"]
    assert run("debian", mods=only_fw)[0] == 0
    code, out = run("macos-arm64", mods=only_fw)
    assert code == 1 and "pip install mlx-whisper" in line(out, "mlx_whisper")
    only_mlx = [m for m in MODS if m != "faster_whisper"]
    code, out = run("debian", mods=only_mlx)
    assert code == 1 and "pip install faster-whisper" in line(out, "faster_whisper")


def test_no_model_loaded():
    # only specs are looked up: the ASR packages are never imported
    run("debian")
    assert "faster_whisper" not in sys.modules and "mlx_whisper" not in sys.modules


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
