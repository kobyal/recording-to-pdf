# -*- coding: utf-8 -*-
"""python tests/test_rtl.py: in a Hebrew document an English-dominant paragraph is LTR
(w:bidi w:val="0", no w:rtl on runs) and a Hebrew-dominant one stays RTL."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
from docx.oxml.ns import qn
from PIL import Image
from builder import Doc, _mostly_latin

HE = "Claude Code עבר לגרסה חדשה."


def direction(par_el):
    """('ltr'|'rtl', runs_with_rtl, runs) for a w:p element."""
    pPr = par_el.find(qn("w:pPr"))
    bidi = pPr.find(qn("w:bidi")) if pPr is not None else None
    assert bidi is not None, "paragraph has no explicit w:bidi"
    d = "ltr" if bidi.get(qn("w:val")) == "0" else "rtl"
    runs = par_el.findall(qn("w:r"))
    n_rtl = sum(1 for r in runs if r.find(qn("w:rPr")) is not None
                and r.find(qn("w:rPr")).find(qn("w:rtl")) is not None)
    return d, n_rtl, len(runs)


def find(doc, text):
    """The w:p element whose text contains `text`."""
    for p in doc.d.element.body.iter(qn("w:p")):
        if text in "".join(t.text or "" for t in p.iter(qn("w:t"))):
            return p
    raise AssertionError("paragraph not found: " + text)


def is_ltr(doc, text):
    d, n_rtl, n = direction(find(doc, text))
    assert n > 0
    if d == "ltr":
        assert n_rtl == 0, "LTR paragraph still has w:rtl runs: " + text
    else:
        assert n_rtl == n, "RTL paragraph has runs without w:rtl: " + text
    return d == "ltr"


def test_mostly_latin():
    assert _mostly_latin("Run the tests.")
    assert _mostly_latin("OK")
    assert not _mostly_latin("")
    assert not _mostly_latin("10:30 - 12:45")
    assert not _mostly_latin(HE)
    assert not _mostly_latin("הפגישה ב-10:30")
    assert not _mostly_latin("ראו https://example.com")
    # backtick spans are ignored when counting
    assert not _mostly_latin("`pytest -q --maxfail=1 --disable-warnings` הרצה של הבדיקות")
    assert _mostly_latin("Run `שלום עולם בדיקה` now")
    # 85% boundary: 17 Latin + 3 Hebrew fires, 16 + 4 stays quiet
    assert _mostly_latin("abcdefghijklmnopq אבג")
    assert not _mostly_latin("abcdefghijklmnop אבגד")


def test_headings_and_body():
    d = Doc(rtl=True)
    d.h1("Run the tests.")
    d.h2("Plan ahead!")
    d.h3("Deploy it.")
    d.body("Use pytest -q.")
    d.h1("הרצת הבדיקות")
    d.body(HE)
    d.body("הפגישה התחילה ב-10:30 וכתובת https://example.com/a")
    d.body("`pytest -q --maxfail=1 --disable-warnings` הרצה של הבדיקות.")
    for t in ("Run the tests.", "Plan ahead!", "Deploy it.", "Use pytest -q."):
        assert is_ltr(d, t), t
    for t in ("הרצת הבדיקות", "Claude Code עבר", "10:30", "הרצה של הבדיקות"):
        assert not is_ltr(d, t), t


def test_bullets():
    d = Doc(rtl=True)
    d.bullets(["Claude Code (v2.1) is live!", HE, ("Deploy: ", "done (OK)."),
               ("פריסה: ", "הסתיימה"), ("Dana: ", "שלחה את התוכנית לכל הצוות")])
    assert is_ltr(d, "Claude Code (v2.1)")
    assert not is_ltr(d, "Claude Code עבר")
    assert is_ltr(d, "done (OK).")          # lead and rest decided together
    assert not is_ltr(d, "הסתיימה")
    assert not is_ltr(d, "שלחה את")         # mixed: Hebrew-dominant as a whole


def test_callout():
    d = Doc(rtl=True)
    d.callout("Deploy done (OK).")
    d.callout("הבדיקות עברו בהצלחה (OK).")
    d.callout("Rollback done.", label="Note:")
    assert is_ltr(d, "Deploy done (OK).")
    assert not is_ltr(d, "הבדיקות עברו")
    assert is_ltr(d, "Rollback done.")


def test_table_cells():
    d = Doc(rtl=True)
    d.table(["Name", "שם"], [["Run the tests.", "דנה לוי"], ["Use `pytest -q` now.", "בדיקה 10:30"]])
    assert is_ltr(d, "Run the tests.")
    assert is_ltr(d, "Use ")
    assert is_ltr(d, "Name")
    assert not is_ltr(d, "דנה לוי")
    assert not is_ltr(d, "10:30")
    assert not is_ltr(d, "שם")


def test_caption():
    tmp = tempfile.mkdtemp()
    img = os.path.join(tmp, "a.png")
    Image.new("RGB", (40, 20), "white").save(img)
    d = Doc(rtl=True)
    d.image(img, caption="Figure one.")
    d.image(img, caption="איור ראשון")
    assert is_ltr(d, "Figure one.")
    assert not is_ltr(d, "איור ראשון")


def test_ltr_document_untouched():
    d = Doc(rtl=False)
    d.body("Use pytest -q.")
    assert find(d, "Use pytest").find(qn("w:pPr")) is None or \
        find(d, "Use pytest").find(qn("w:pPr")).find(qn("w:bidi")) is None


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
    print("ok:", n, "tests")
