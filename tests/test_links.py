# -*- coding: utf-8 -*-
"""python tests/test_links.py: {{label|https://url}} becomes a clickable hyperlink in body, bullets, tables and callouts."""
import os, sys, tempfile, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
from builder import Doc

URL = "https://youtu.be/abc123?t=3996"


def build(rtl):
    d = Doc(rtl=rtl)
    d.body("Intro {{1:06:36|%s}} and more." % URL)
    d.bullets([("Lead: ", "see {{2:00|%s}}" % URL), "plain {{3:00|%s}}" % URL])
    d.table(["Time", "Topic"], [["{{4:00|%s}}" % URL, "row"]])
    d.callout("callout {{5:00|%s}}" % URL, label="Note")
    path = os.path.join(tempfile.mkdtemp(), "t.docx")
    d.save(path)
    with zipfile.ZipFile(path) as z:
        return z.read("word/document.xml").decode(), z.read("word/_rels/document.xml.rels").decode()


def test_links_become_hyperlinks():
    for rtl in (False, True):
        doc, rels = build(rtl)
        assert doc.count("<w:hyperlink") == 5
        assert rels.count(URL) >= 1 and 'TargetMode="External"' in rels
        assert "{{" not in doc and "|https" not in doc
        for label in ("1:06:36", "2:00", "3:00", "4:00", "5:00"):
            assert label in doc


def test_text_without_links_is_unchanged():
    d = Doc(rtl=False)
    d.body("a | b {{not a link}} `code`")
    path = os.path.join(tempfile.mkdtemp(), "t.docx")
    d.save(path)
    with zipfile.ZipFile(path) as z:
        doc = z.read("word/document.xml").decode()
    assert "<w:hyperlink" not in doc and "{{not a link}}" in doc


if __name__ == "__main__":
    test_links_become_hyperlinks(); test_text_without_links_is_unchanged(); print("ok")
