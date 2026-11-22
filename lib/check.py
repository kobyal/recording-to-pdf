# -*- coding: utf-8 -*-
"""Check content.json before render: the measurable half of the review checklist
in lib/meeting-types.md. FAIL = fix before rendering; WARN = look and decide.

  python lib/check.py content.json [--frames work/frames/kept]   (exit 1 on any FAIL)

Names are checked against the people file (R2R_PEOPLE), when there is one.
"""
import argparse, json, os, re, statistics, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import people as P

TASKS_H = re.compile(r"משימות|Tasks|Action items", re.I)
WHO_H = re.compile(r"^(מי|Who|שם|Name)$", re.I)
UPDATE_H = re.compile(r"עדכון|Update", re.I)
TYPE_NOTE = re.compile(r"סוג הפגישה|מבנה|Meeting type|layout|structure", re.I)
PII = [("employee ID", re.compile(r"\b[UuXx]\d{5,7}\b")),
       ("email address", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
       ("phone number", re.compile(r"(?<![\d.])(?:\+972[- ]?|0)(?:[23489]|5\d|7\d)[- ]?\d{3}[- ]?\d{4}(?![\d.])"))]
NO_OWNER = {"", "לא נקבע", "—", "-", "tbd", "unassigned", "none"}


def texts(b):
    """Every string a block shows, flattened."""
    out = [b.get(k, "") for k in ("text", "caption", "by", "label")]
    for i in b.get("items", []):
        out += i if isinstance(i, list) else [i]
    out += b.get("headers", [])
    for r in b.get("rows", []):
        out += r
    return [t for t in out if isinstance(t, str) and t]


def check(spec, frames=None, people=None):
    fails, warns = [], []
    blocks = spec.get("blocks", [])
    m = spec.get("meeting")

    # Text a reader sees, block by block
    for i, b in enumerate(blocks):
        for t in texts(b):
            if "**" in t:
                fails.append(f"block {i} ({b.get('kind')}): '**' shows as literal asterisks; use a bullets item "
                             f"with a bold lead: {t[:60]!r}")
            for what, rx in PII:
                if (x := rx.search(t)):
                    fails.append(f"block {i}: {what} in the text: {x.group(0)!r}")
        if b.get("kind") == "table":
            if any(not h.strip() for h in b.get("headers", [])):
                fails.append(f"block {i}: table with an empty header renders a dark bar and squeezed columns; "
                             f"name every column or use bullets")
            n = len(b.get("headers", []))
            if any(len(r) != n for r in b.get("rows", [])):
                fails.append(f"block {i}: table rows don't all have {n} cells")
        if b.get("kind") == "image" and frames is not None:
            f = b.get("file", "")
            if not any(os.path.exists(os.path.join(d, f)) for d in frames):
                fails.append(f"block {i}: image {f!r} not found (render would skip it silently)")

    # Section numbering
    nums = [int(x.group(1)) for b in blocks if b.get("kind") == "h1"
            and (x := re.match(r"\s*(\d+)\.", b.get("text", "")))]
    if nums and nums != list(range(nums[0], nums[0] + len(nums))):
        fails.append(f"section numbers aren't continuous: {nums}")

    if m:
        # Tasks once: one tasks section whose table rows are exactly meeting.actions
        acts = m.get("actions", [])
        h1 = [i for i, b in enumerate(blocks) if b.get("kind") == "h1"]
        th = [i for i in h1 if TASKS_H.search(blocks[i].get("text", ""))]
        if acts and not th:
            warns.append("no tasks section in the body; render will add its own per-owner tasks + decisions")
        if len(th) > 1:
            fails.append(f"{len(th)} tasks sections: {[blocks[i]['text'] for i in th]}; tasks go in one place")
        if th:
            end = next((j for j in h1 if j > th[0]), len(blocks))
            inside = [r for b in blocks[th[0]:end] if b.get("kind") == "table" for r in b.get("rows", [])]
            cells = {c.strip() for r in inside for c in r}
            missing = [a.get("task", "") for a in acts if a.get("task", "").strip() not in cells]
            if len(inside) != len(acts) or missing:
                fails.append(f"tasks table has {len(inside)} rows, meeting.actions has {len(acts)}"
                             + (f"; not in the table: {missing[:3]}" if missing else "")
                             + " (they must be the same list)")
            for i, b in enumerate(blocks):
                if th[0] <= i < end:
                    continue
                for t in texts(b):
                    for a in acts:
                        task = a.get("task", "").strip()
                        if len(task) > 25 and task in t:
                            warns.append(f"block {i}: repeats the task {task[:50]!r} outside the tasks table")

        # The about callout says which meeting type was used
        first = next((b for b in blocks if b.get("kind") == "callout"), None)
        if not first or not TYPE_NOTE.search(first.get("text", "")):
            warns.append("the first callout doesn't say which meeting type / structure was used")

        # Fair rounds: nobody's row much longer than the rest
        for i, b in enumerate(blocks):
            hs = b.get("headers", [])
            if b.get("kind") == "table" and len(hs) >= 2 and WHO_H.match(hs[0].strip()) and UPDATE_H.search(hs[1]):
                lens = [len(r[1]) for r in b.get("rows", []) if len(r) > 1 and r[1].strip()]
                if len(lens) >= 3:
                    med = statistics.median(lens)
                    for r in b["rows"]:
                        if len(r) > 1 and len(r[1]) > 2.5 * med:
                            warns.append(f"block {i}: {r[0]}'s update is {len(r[1])} chars, the median is "
                                         f"{int(med)}; keep rows about the same length")

        # Names: owners are people from the people file; no first name without a surname
        if people:
            full = {p["name"] for p in people}
            for a in acts:
                o = a.get("owner", "").strip()
                for one in re.split(r"\s*[,/]\s*|\s+ו(?=[\u0590-\u05ff])|\s+and\s+", o):
                    if one.lower() not in NO_OWNER and not any(n in one for n in full):
                        warns.append(f"owner {one!r} isn't a full name from the people file")
            allt = "\n".join(t for b in blocks for t in texts(b)) + "\n" + json.dumps(m, ensure_ascii=False)
            firsts = {}
            for p in people:
                parts = p["name"].split()
                if len(parts) >= 2 and len(parts[0]) >= 3:
                    firsts.setdefault(parts[0], set()).add(" ".join(parts[1:]))
            for fn, lasts in firsts.items():
                bare = [x for x in re.finditer(rf"(?<![\w֐-׿]){re.escape(fn)}(?![\w֐-׿])", allt)
                        if not any(allt[x.end():x.end() + len(l) + 1].strip().startswith(l) for l in lasts)]
                if bare:
                    nxt = {}
                    for x in bare:
                        w = re.match(r"\s*([\w\u0590-\u05ff'\"-]*)", allt[x.end():]).group(1)
                        nxt[w] = nxt.get(w, 0) + 1
                    warns.append(f"{fn!r} without a known surname ({', '.join(lasts)}); words after it: "
                                 + ", ".join(f"{w or '-'} x{n}" for w, n in nxt.items())
                                 + " (a first name alone, or someone missing from the people file)")
    return fails, warns


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("content")
    ap.add_argument("--frames", action="append", help="image folder(s); default <content dir>/frames/kept")
    o = ap.parse_args()
    spec = json.load(open(o.content, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(o.content))
    frames = o.frames or [os.path.join(base, "frames", "kept"), base]
    fails, warns = check(spec, frames, P.load())
    for f in fails:
        print("FAIL", f)
    for w in warns:
        print("WARN", w)
    print(f"check: {len(fails)} FAIL, {len(warns)} WARN")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
