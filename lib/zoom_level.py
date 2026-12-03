"""Level of a byte range of a raw mono float32 file (zoom_audio.swift's zoom.f32): what zoom_record.sh watch
uses to tell whether the others are heard.   python3 zoom_level.py <file.f32> <from_byte> [to_byte]
Prints "peak_db rms_db seconds" (-inf for digital silence, seconds = how much audio the range holds)."""
import array, math, sys


def level(path, start, end=None):
    with open(path, "rb") as f:
        f.seek(start)
        data = f.read((end - start) if end is not None else -1)
    data = data[: len(data) // 4 * 4]
    a = array.array("f"); a.frombytes(data)
    if not a:
        return float("-inf"), float("-inf"), 0.0
    peak = max(max(a), -min(a))
    rms = math.sqrt(math.fsum(x * x for x in a) / len(a))
    db = lambda v: 20 * math.log10(v) if v > 0 else float("-inf")
    return db(peak), db(rms), len(a) / 48000


if __name__ == "__main__":
    p, s = sys.argv[1], int(sys.argv[2])
    e = int(sys.argv[3]) if len(sys.argv) > 3 else None
    print("%.1f %.1f %.1f" % level(p, s, e))
