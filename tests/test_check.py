# -*- coding: utf-8 -*-
"""python tests/test_check.py: each review rule fires on a bad example and stays quiet on a good one."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
from check import check

PEOPLE = [{"name": "Dana Levi"}, {"name": "Yossi Cohen"}]
ACTS = [{"owner": "Dana Levi", "task": "Send the migration plan to the whole team"}]


def spec(blocks, actions=ACTS):
    return {"blocks": blocks, "meeting": {"actions": actions}}


GOOD = spec([
    {"kind": "callout", "text": "Meeting type: round."},
    {"kind": "h1", "text": "1. Highlights"},
    {"kind": "bullets", "items": [["Plan: ", "Dana Levi presented the plan."]]},
    {"kind": "h1", "text": "2. Tasks"},
    {"kind": "table", "headers": ["Who", "What"], "rows": [["Dana Levi", ACTS[0]["task"]]]},
])


def has(res, level, text):
    fails, warns = res
    return any(text in x for x in (fails if level == "FAIL" else warns))


def test_good_is_clean():
    assert check(GOOD, people=PEOPLE) == ([], [])


def test_rules_fire():
    b = GOOD["blocks"]
    cases = [
        ("FAIL", "literal asterisks", spec(b + [{"kind": "body", "text": "a **bold** word"}])),
        ("FAIL", "email address", spec(b + [{"kind": "body", "text": "mail dana@example.com"}])),
        ("FAIL", "employee ID", spec(b + [{"kind": "body", "text": "user U123456"}])),
        ("FAIL", "phone number", spec(b + [{"kind": "body", "text": "call 054-123-4567"}])),
        ("FAIL", "empty header", spec(b + [{"kind": "table", "headers": ["", ""], "rows": [["a", "b"]]}])),
        ("FAIL", "section numbers", spec(b + [{"kind": "h1", "text": "5. Open questions"}])),
        ("FAIL", "tasks sections", spec(b + [{"kind": "h1", "text": "3. More tasks"}])),
        ("FAIL", "must be the same list", spec(b, ACTS + [{"owner": "Yossi Cohen", "task": "x"}])),
        ("WARN", "repeats the task", spec(b[:3] + [{"kind": "body", "text": "Also: " + ACTS[0]["task"]}] + b[3:])),
        ("WARN", "meeting type", spec(b[1:])),
        ("WARN", "isn't a full name", spec(b, [{"owner": "Dana", "task": ACTS[0]["task"]}])),
        ("WARN", "without a known surname", spec(b + [{"kind": "body", "text": "Yossi said no."}])),
        ("WARN", "per-owner", spec([b[0], b[1], b[2]])),
    ]
    for level, text, s in cases:
        assert has(check(s, people=PEOPLE), level, text), (level, text, check(s, people=PEOPLE))


def test_missing_image():
    s = spec(GOOD["blocks"] + [{"kind": "image", "file": "nope.jpg"}])
    assert has(check(s, frames=["/nonexistent"]), "FAIL", "not found")


def test_fair_rounds():
    rows = [["Dana Levi", "short update"], ["Yossi Cohen", "short one"], ["Dana Levi", "ok fine"],
            ["Yossi Cohen", "x" * 200]]
    s = spec(GOOD["blocks"] + [{"kind": "table", "headers": ["Who", "Update"], "rows": rows}])
    assert has(check(s, people=PEOPLE), "WARN", "same length")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
