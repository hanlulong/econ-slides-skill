"""Tests for round.py: whole rounds, with a small stand-in for TeX.

``FAKE_TEX`` draws one page per frame with PyMuPDF and writes a log, so that every
other script of the skill runs as it does on a real deck and CI needs no TeX. The
last class runs one round with XeLaTeX. All talks, numbers and names are invented.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pymupdf

SCRIPTS = Path(__file__).resolve().parent.parent / "skills" / "econ-slides" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import round as rd  # noqa: E402

FAKE_TEX = r'''
import os, re, sys, pathlib, pymupdf
engine, name = pathlib.Path(sys.argv[0]).name, sys.argv[-1]
build = pathlib.Path(next(a.split("=", 1)[1] for a in sys.argv if a.startswith("-output-directory=")))
source, stem = pathlib.Path(name).read_text(encoding="utf-8"), pathlib.Path(name).stem
banner = {"xelatex": "This is XeTeX, Version 3.14", "pdflatex": "This is pdfTeX, Version 3.14"}[engine]
log = build / (stem + ".log")
if "\\broken" in source:
    log.write_text(banner + "\n! Undefined control sequence.\nl.7 \\broken\n")
    sys.exit(1)
for name, value in re.findall(r"\\newcommand\{(\\\w+)\}\{([^{}]*)\}", source):
    source = source.replace("{" + name + "}", "{" + value + "}")
source = source.replace("\\today", os.environ.get("TODAY", "4 May 2026"))
cover = {k: re.sub(r"\\inst\{\d\}|\[1em\]", "", (re.findall(r"\\%s\{((?:[^{}]|\{[^{}]*\})*)\}" % k, source) or [""])[0])
         for k in ("title", "author", "date")}
if cover["title"]:
    source = source.replace("\\titlepage", re.sub(r" *(?:\\and|\\\\) *", "\n", "\n".join(cover.values())))
doc = pymupdf.open()
talk, _, backups = source.partition("\\appendix")
for part, prefix in ((talk, ""), (backups, "A")):
    found = re.findall(r"\\begin\{frame\}(?:\{(.*?)\})?(.*?)\\end\{frame\}", part, re.S)
    views = []
    for k, (title, body) in enumerate(found, 1):         # \click{8}: what stands above it moves up by 8pt
        first, *later = re.split(r"\\click\{(\d+)\}", body)
        views.append((k, title, first, 0))
        views += [(k, title, first + rest, int(up)) for up, rest in zip(later[::2], later[1::2])]
    for k, title, body, up in views:
        page = doc.new_page(width=454, height=255)
        page.insert_text((22, 24), title, fontsize=14)
        y = 60 - up
        for line in body.strip().splitlines():
            figure = re.fullmatch(r"\\figure\{(.*)\}", line)
            if figure:
                plot = pymupdf.open().new_page(width=200, height=150)
                for n, high in enumerate(map(int, figure[1].split(","))):
                    plot.draw_rect((10 + 60 * n, 140 - high, 50 + 60 * n, 140), fill=(.2, .3, .6), color=None)
                page.insert_image((60, 70, 260, 220), pixmap=plot.get_pixmap())
            if line == "\\framed":                       # a frame around the line above
                page.draw_rect((18, y - 28, 400, y - 10), color=(.8, 0, 0))
                continue
            for column, cell in enumerate([] if figure else line.replace("\\item ", "\u2022 ").split(" & ")):
                font = "china-s" if re.search("[\u4e00-\u9fff]", cell) else "helv"
                page.insert_text((22 + 120 * column, y), cell, fontsize=10, fontname=font)      # & in a table
            y += 16
        if "\\nonumbers" not in source:
            page.insert_text((425, 250), prefix + str(k), fontsize=6)
if "\\upright" in source:
    doc.new_page(width=595, height=842)
doc.set_metadata({"producer": {"xelatex": "xdvipdfmx (3.14)", "pdflatex": "pdfTeX-3.14"}[engine],
                  "title": cover["title"], "author": cover["author"].replace(" \\and", ",")})
doc.save(build / (stem + ".pdf"))
glyph = "Missing character: There is no \u03b2 (U+03B2) in font [lmsans10]!\n" if "\\glyph" in source else ""
log.write_text(f"{banner}\n{glyph}Output written on {stem}.pdf ({len(doc)} pages).\n")
'''
TITLE = r"""\begin{frame}
Libraries at night \titlepage
\end{frame}
"""
COVER = r"""\title{Libraries at night}\author{Ann Example\inst{1} \and Bo Sample}\date{Spring workshop, 4 May 2026}
\begin{frame}
\titlepage
\end{frame}
"""
CLAIM = r"""\begin{frame}{Longer hours fill evening classes}
\item Enrolment rises by 12 percent where the library stays open
\item Parents come after eight at night
\end{frame}
"""
CHART = r"""\begin{frame}{Small towns gain most}
\figure{60,90,120}
\end{frame}
"""
MODEL = r"""\begin{frame}{A visit costs an evening}
\item People weigh the visit against the SMC of an evening at home
\end{frame}
"""
TABLE = r"""\begin{frame}{Small towns gain most}
Enrolment & Small & Large
Evenings & 6.1 & 0.4
\item Enrolment rises by 6.1 percent in the 16 small towns
\end{frame}
"""
END = r"""\begin{frame}{Conclusion}
\item Enrolment rises by 6 percent
\item Parents come after eight at night
\end{frame}
"""
BACKUP = r"""\appendix
\begin{frame}{Opening hours by town}
\item Small towns opened for 1.5 hours more than before
\end{frame}
"""
DECK = TITLE + CLAIM + CHART + MODEL + BACKUP
SCRIPT = r"""\documentclass{article}
\newcommand{\scriptopening}[2]{#2}
\newcommand{\scriptframe}[3]{#3}
\newcommand{\Cue}[1]{#1}
\begin{document}
\scriptopening{0.2 min}{Thank you for having me. This talk is about libraries that stay
open at night, and about the people who come.}
\scriptframe{Longer hours fill evening classes}{0.2 min}{Enrolment rises by twelve per cent.
Parents come once their children sleep. \Cue{Say nothing about the game changer.}}
\scriptframe{Small towns gain most}{0.2 min}{The bars are the gains by size of town. The
small ones are on the right, and they gain most.}
\scriptframe{A visit costs an evening}{0.2 min}{Why do people stay away? A visit costs them
an evening. This game changer is the whole model.}
\end{document}
"""


@unittest.skipIf(os.name == "nt", "the stand-in for TeX is a POSIX script")
class Rounds(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.dir = self.home / "my talks"                      # a space in every path
        (self.home / "bin").mkdir()
        self.dir.mkdir()
        for engine in ("xelatex", "pdflatex"):
            path = self.home / "bin" / engine
            path.write_text(f"#!{sys.executable}\n{FAKE_TEX}", encoding="utf-8")
            path.chmod(0o755)
        self.env = os.environ | {"PATH": f"{self.home / 'bin'}{os.pathsep}{os.environ['PATH']}",
                                 "HOME": str(self.home),          # no preferences of this user
                                 "PYTHONPATH": str(Path(pymupdf.__file__).parents[1])}
        self.sheet = self.dir / "build" / "reading.txt"

    def write(self, name: str, text: str) -> Path:
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def round(self, deck: str | None, *args, status: int) -> str:
        if deck is not None:
            self.write("my talk.tex", deck)
        done = subprocess.run([sys.executable, str(SCRIPTS / "round.py"), "my talk.tex", *map(str, args)],
                              cwd=self.dir, env=self.env, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(done.returncode, status, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def keep_as(self, name: str) -> Path:
        (self.dir / "old").mkdir(exist_ok=True)
        return Path(shutil.copyfile(self.dir / "build" / "my talk.pdf", self.dir / "old" / name))

    def fill(self, **answers: str) -> None:
        """Answer every line of the sheet that is still blank."""
        said = {"POINT": "people come when they are free", "STOP": "none", "LOOK": "none",
                "TRUE": "yes, table 1"} | answers
        text = self.sheet.read_text(encoding="utf-8")
        for key in ("POINT", "STOP", "LOOK"):
            text = re.sub(rf"(?m)^{key}: $", f"{key}: {said[key]}", text)
        self.sheet.write_text(re.sub(r"(?m)TRUE\? $", f"TRUE? {said['TRUE']}", text), encoding="utf-8")

    def blank(self) -> dict[str, int]:
        """Slide number: how many of its lines on the sheet wait for an answer."""
        blocks = re.split(r"(?m)^## ", self.sheet.read_text(encoding="utf-8"))[1:]
        return {b.split()[0]: n for b in blocks if (n := len(re.findall(r"(?m)^(?:POINT|STOP|LOOK|.*TRUE\?):? *$", b)))}


class ReadingTest(Rounds):
    def test_an_answer_lasts_until_its_slide_looks_different(self):
        said = self.round(DECK, status=1)
        self.assertIn("not answered in build/reading.txt: 2, 3, 4", said)   # no title page, no backup
        self.assertIn("Never change the", said)                          # not a list to be cleared
        self.assertRegex(said, r"LOOK      3: the exhibit is not centred.* \(.*margin of 60pt on the left")
        self.assertIn("first seen here: SMC", self.sheet.read_text(encoding="utf-8"))
        self.fill()
        said = self.round(None, status=0)                                # rebuilt, nothing changed
        self.assertIn("This is not approval", said)
        self.assertEqual(self.blank(), {})
        # A new slide moves the others, only the figure differs on one, a word on another.
        more = MODEL.replace("A visit", "The second visit")
        self.round(TITLE + CLAIM + more + CHART.replace("90", "50") + MODEL + BACKUP, status=1)
        self.assertEqual(self.blank(), {"2": 1, "3": 4, "4": 4, "A1": 1})  # and is each result still true?
        self.fill()
        self.round(TITLE + CLAIM.replace("Parents", "Mothers") + more + CHART.replace("90", "50")
                   + MODEL + BACKUP, status=1)
        self.assertEqual(self.blank(), {"2": 4})

    def test_the_sheet_of_a_whole_talk_asks_four_things_of_a_slide(self):
        self.round(DECK, status=1)
        self.assertEqual(self.blank(), {"2": 4, "3": 4, "4": 4})
        self.assertIn("a box,\n       tint or gray note nobody needs", self.sheet.read_text(encoding="utf-8"))
        self.fill(TRUE="Yes.", LOOK="the chart is off center")
        said = self.round(None, status=1)                                # yes, but judged against what?
        self.assertIn("  - 2: the page: the chart is off center\n", said)
        self.assertIn("name the table, panel or slide that TRUE? was judged against: 2, 3, 4\n", said)
        self.assertNotIn("not answered", said)
        self.sheet.unlink()
        self.round(DECK.replace("Parents", "Mothers"), "--before", self.keep_as("may.pdf"), status=1)
        text = self.sheet.read_text(encoding="utf-8")
        self.assertEqual((text.count("\nPOINT:"), text.count("\nLOOK:")), (2, 1))   # 3 is only a neighbour
        self.assertIn("LOOK   what your change did to the page", text)

    def test_a_box_a_note_and_a_second_column_have_to_be_explained(self):
        doc = pymupdf.open()
        page = doc.new_page(width=454, height=255)
        page.draw_rect((18, 78, 200, 96), color=None, fill=(.99, .96, .95))
        black, gray = (0, 0, 0), (.45, .5, .55)
        for y, text, size, color in (
                (24, "Two kinds of towns", 14, black), (60, "Small towns have one library", 10, black),
                (90, "Large towns have many of them", 10, black), (120, "Source: housing office", 6, gray),
                (140, "Dashed lines are towns without a library", 7, gray)):
            page.insert_text((22, y), text, fontsize=size, color=color)
        page.insert_text((240, 60), "Readers come from the villages around", fontsize=10)
        doc.save(self.dir / "towns.pdf")
        doc, deck, _ = rd.read_deck(str(self.dir / "towns.pdf"))
        self.assertEqual(rd.extras(deck[0], doc[0]), "box or tint: \"Large towns have many ...\"; small note: "
                         "\"Dashed lines are towns ...\"; text beside something: \"Readers come from the ...\"")
        # In a new talk "none" is no answer to such a list; on the author's own slide nobody asks.
        boxed = DECK.replace("eight at night\n", "eight at night\n\\framed\n")
        self.round(boxed, status=1)
        self.assertRegex(self.sheet.read_text(encoding="utf-8"),
                         r"on this page: box or tint: \"\W*Parents come .*\.\.\.\"\nLOOK: \n")
        self.round(None, status=1)                # the sheet's own lines are nobody's answer
        self.assertEqual(self.blank(), {"2": 4, "3": 4, "4": 4})
        self.fill()
        said = self.round(None, status=1)
        self.assertIn("write \"none; \" under LOOK and, in four words or more, what each thing \"on this page\" "
                      "tells the room, or make it plain text: 2\n", said)
        text = self.sheet.read_text(encoding="utf-8").replace(
            "LOOK: none", "LOOK: none; the frame marks the one line that the model explains", 1)
        self.sheet.write_text(text, encoding="utf-8")
        self.round(None, status=0)
        old = self.keep_as("may.pdf")
        self.round(boxed.replace("Parents", "Mothers"), "--before", old, status=1)
        self.assertNotIn("on this page:", self.sheet.read_text(encoding="utf-8"))

    def test_an_answer_on_several_lines_is_read_to_its_end(self):
        self.round(DECK, status=1)
        self.fill()
        asked = self.sheet.read_text(encoding="utf-8")

        def answered(true: str, status: int, stop: str = "none") -> tuple[str, str]:
            text = asked.replace("TRUE? yes, table 1", "TRUE? " + true, 1).replace("STOP: none", "STOP: " + stop, 1)
            self.sheet.write_text(text, encoding="utf-8")
            said = self.round(None, status=status)
            sheet = self.sheet.read_text(encoding="utf-8")
            self.assertEqual(self.round(None, status=status), said)
            self.assertEqual(self.sheet.read_text(encoding="utf-8"), sheet)      # it settles at once
            return said, sheet

        # A "no" counts wherever it stands, and nothing after it is torn off.
        self.assertIn("2: not true: no: table 3 says 6, so 12 is wrong yes: table 2 has\n", answered(
            "\n- yes: table 2 has\n- no: table 3 says 6,\n  so 12 is wrong", 1)[0])
        self.assertIn("2: not true: no: the slide says 12", answered(
            "yes, table 2:\n| Small | 6.1 |\n| Large | 0.4 |\nno: the slide says 12", 1)[0])
        self.assertIn("TRUE? yes: table 2 yes: .42 in table 3\n", answered(
            "\n1. yes: table 2\n2. yes: .42 in table 3", 0)[1])
        self.assertIn("2: a listener stops: none Not asked, but the axis has no name", answered(
            "yes, table 1", 1, "\n- none\nNot asked, but the axis has no name")[0])

    def test_a_sheet_saved_in_another_encoding_is_kept(self):
        self.round(DECK, status=1)
        self.fill(POINT="\u4eba\u4eec\u6709\u7a7a\u65f6\u624d\u6765")
        raw = self.sheet.read_text(encoding="utf-8").encode("gb18030")
        self.sheet.write_bytes(raw)
        self.round(None, status=0)
        self.assertIn(raw, (self.dir / "build" / "round" / "reading-before.txt").read_bytes())

    def test_a_new_talk_whose_table_changed(self):
        lines = ("6 percent more readers", "6% more hours", "Readers up by 6.1 percent [4.0, 8.2]",
                 "\u8bfb\u8005\u591a\u4e866.1%")
        deck = TITLE + CLAIM.replace(" by 12 percent", "") + TABLE + END.replace(
            "\\item Enrolment rises by 6 percent\n", "".join(f"\\item {x}\n" for x in lines))
        self.round(deck, status=1)
        self.fill()
        self.round(None, status=0)
        new = deck.replace("6.1 &", "2.1 &").replace("by 6.1 percent in", "by 2.1 percent in")
        for _ in range(2):                                               # a question stays until it is answered
            said = self.round(new, status=1)
            self.assertIn("not answered in build/reading.txt: 3, 4\n", said)
            self.assertEqual(self.blank(), {"3": 4, "4": 1})             # 4 looks as it did; is it still true?
        self.fill(TRUE="no: it says 6% more hours")
        self.assertIn("4: not true: no: it says 6%", self.round(None, status=1))
        self.round(new.replace("6% more hours", "2% more hours"), status=1)
        self.assertEqual(self.blank(), {"4": 4})

    def test_answers_that_leave_work(self):
        self.round(DECK, status=1)
        text = self.sheet.read_text(encoding="utf-8").split("## ")
        for k, (point, stop) in enumerate((("Longer hours fill the evening classes", "none; all words are known"),
                                           ("small places react", "the axis has no name"),
                                           ("time is the price", "none, but \"SMC\" comes\nearly")), 1):
            text[k] = text[k].replace("POINT: ", f"POINT: {point}").replace("STOP: ", f"STOP: {stop}")
        self.sheet.write_text("## ".join(text), encoding="utf-8")
        self.fill()
        said = self.round(None, status=1)
        self.assertIn("OPEN\n  - 2: POINT only repeats the title; say what the slide shows\n  - 3: a listener stops: "
                      "the axis has no name\n  - 4: a listener stops: none, but \"SMC\" comes early "
                      "(nothing wrong: \"none\" first, and no \"but\", \"except\" or \"though\")\nNEXT", said)

    def test_a_new_figure_puts_every_stated_size_in_question(self):
        self.round(DECK, status=1)
        old = self.keep_as("may.pdf")
        new = DECK.replace("60,90,120", "120,90,60")
        said = self.round(new, "--before", old, status=1)
        self.assertIn("figure: 3", said)
        self.assertEqual(self.blank(), {"2": 3, "3": 4, "4": 4, "A1": 1})  # 2 and A1 state a size; 4 closes
        self.assertIn("| Enrolment rises by 12 percent where the library stays open | TRUE? ",
                      self.sheet.read_text(encoding="utf-8"))
        self.assertNotIn("Parents come", self.sheet.read_text(encoding="utf-8"))
        self.fill(TRUE="no: small towns lose now")
        said = self.round(None, "--before", old, status=1)
        self.assertIn("3: \"Small towns gain most\" is not true any more: no: small towns lose now", said)
        # The corrected sentence is asked again, the others keep their answers ...
        new = new.replace("Small towns gain most", "Large towns gain most")
        self.round(new, "--before", old, status=1)
        self.assertEqual(self.blank(), {"3": 4})
        # ... until an exhibit changes once more.
        self.fill()
        self.round(new.replace("120,90,60", "120,90,20"), "--before", old, status=1)
        self.assertEqual(self.blank(), {"2": 1, "3": 4, "4": 2, "A1": 1})

    def test_an_answer_ends_with_the_slide_that_explained_a_term(self):
        what = MODEL.replace("A visit costs an evening", "The price of a visit").replace(
            "People weigh the visit against", "An evening at home has a price, called")
        self.round(TITLE + what + CLAIM + MODEL, status=1)
        self.fill()
        self.round(TITLE + CLAIM + MODEL, status=1)
        self.assertEqual(self.blank(), {"3": 1})
        self.assertIn("first seen here: SMC\nPOINT: people come when they are free\nSTOP: \n",
                      self.sheet.read_text(encoding="utf-8"))

    def test_answers_typed_in_another_way(self):
        self.round(DECK, status=1)
        self.sheet.write_text("""## 2 (PDF p. 2): Longer hours
- **POINT:** people come when they are free
- **STOP:** none of the words is new

## 3: the bars
Point: small places react
stop: None.

## 4 (PDF p. 4)
POINT:
  time is the price
STOP: "SMC", what is it?
STOP: "weigh" is odd
""", encoding="utf-8")
        said = self.round(None, status=1)
        self.assertIn("OPEN\n  - 4: a listener stops: \"SMC\", what is it? \"weigh\" is odd\n", said)
        self.assertEqual(self.blank(), {"2": 2, "3": 2, "4": 2})         # LOOK and TRUE? were left out
        # What cannot be read is not lost.
        self.sheet.write_text("## 2 (PDF p. 2)\nPeople are free at night.\n", encoding="utf-8")
        for _ in range(2):
            self.round(None, status=1)
            before = (self.dir / "build" / "round" / "reading-before.txt").read_text(encoding="utf-8")
            self.assertIn("People are free at night.", before)

    def test_a_new_number_in_a_table_puts_short_and_chinese_lines_in_question(self):
        chinese = "\\begin{frame}{小镇}\n小镇的读者多了6.1%\n\\end{frame}\n"
        deck = TITLE + CLAIM + TABLE + chinese + END
        self.round(deck, status=1)
        old = self.keep_as("may.pdf")
        new = deck.replace("6.1 &", "2.1 &").replace("by 6.1", "by 2.1")   # the cell and its sentence
        self.round(new, "--before", old, status=1)
        self.assertEqual(self.blank(), {"2": 3, "3": 5, "4": 3, "5": 2})
        self.assertNotIn("| Conclusion", self.sheet.read_text(encoding="utf-8"))
        self.fill()
        self.round(new.replace("by 6 percent\n", "by 2 percent\n"), "--before", old, status=1)
        self.assertEqual(self.blank(), {"5": 4})                    # a corrected line is no new table

    def test_a_number_that_was_corrected_in_one_place_only(self):
        deck = TITLE + CLAIM.replace("12", "6") + CHART + END
        self.round(deck, status=1)
        old = self.keep_as("may.pdf")
        said = self.round(deck.replace("by 6 percent where", "by 2 percent where"), "--before", old,
                          "--slides", "2", status=1)
        self.assertIn("reading.txt: 2, 4\n", said)
        self.assertIn("| Enrolment rises by 6 percent | TRUE? \n", self.sheet.read_text(encoding="utf-8"))
        self.assertNotIn("POINT:", self.sheet.read_text(encoding="utf-8"))

    def test_a_corrected_number_that_stands_elsewhere_in_another_form(self):
        up = "Enrolment rises by {} percent".format
        for name, old, new, end in (
                ("two digits", "In 16 towns readers come late", "In 18 towns readers come late",
                 "All 16 towns gain readers in the evening"),
                ("words", up("six"), up("two"), up("6")), ("rounded", up("6.13"), up("2.13"), up("about six")),
                ("grouped", "We follow 12,480 readers of all ages", "We follow 11,480 readers of all ages",
                 "The 12 480 readers come after eight at night")):
            with self.subTest(name):
                deck = TITLE + CLAIM.replace("Enrolment rises by 12 percent where the library stays open", old) + CHART \
                    + END.replace("Enrolment rises by 6 percent", end)
                self.round(deck, status=1)
                self.sheet.unlink()
                kept = self.keep_as("may.pdf")
                self.round(deck.replace(old, new), "--before", kept, "--slides", "2", status=1)
                self.assertEqual(self.blank().get("4"), 1)
        # But a word that only went away, or the same rounded number, replaced nothing.
        for was, now, gone in (("two", "", set()), ("6.1", "6.3", {"6.1"}), ("0.62", "0.12", {"0.62", "0.6"}),
                               ("16", "", {"16"}), ("six", "two", {"6"}), (".42", ".12", {"0.42", "0.4"})):
            with self.subTest(was=was, now=now):
                self.assertEqual(rd.replaced([{"changes": [{"before": was, "after": now}, {"note": "moved"}]}]), gone)

    def test_a_deck_without_slide_numbers(self):
        slides = [TABLE.partition("\\item")[0] + "\\end{frame}\n", "\\begin{frame}{Results}\n\\end{frame}\n",
                  "\\begin{frame}{Enrolment rises by 6 percent}\n\\end{frame}\n",
                  "\\begin{frame}{Policy}\n\\item Open late\n\\end{frame}\n",
                  "\\begin{frame}\nw = p - q\n\\figure{60,90}\n\\end{frame}\n", CHART]
        said = self.round(TITLE + "%\\nonumbers\n" + "".join(slides), status=1)
        self.assertIn("reading.txt: p2, p4, p5, p6, p7\n", said)
        self.assertIn("only a title stands there: p3\n", self.sheet.read_text(encoding="utf-8"))


class CompareTest(Rounds):
    def test_an_edit_of_one_slide(self):
        self.round(DECK, status=1)
        old = self.keep_as("may.pdf")
        self.sheet.unlink()
        edit = DECK.replace("Parents come", "Parents arrive")
        packet = self.dir / "changes.pdf"
        said = self.round(edit, "--before", old, "--slides", "2", "--packet", packet, status=0)
        self.assertIn("PACKET", said)
        self.assertTrue(packet.is_file())
        self.assertFalse(self.sheet.exists(), "one slide needs no reading sheet")
        said = self.round(edit, "--before", old, "--slides", "3-4", status=1)
        self.assertIn("2: wording changed outside the request", said)
        self.assertFalse(self.sheet.exists())
        self.round(edit, "--before", old, "--slides", "2-4", status=1)
        self.assertEqual(set(self.blank()), {"2", "3"})                  # the change and its neighbour
        self.round(edit, "--before", old, "--slides", "2", "--full", status=1)
        self.assertEqual(set(self.blank()), {"2", "3", "4"})
        self.assertIn("no slide 9", self.round(edit, "--before", old, "--slides", "9", status=2))

    def test_the_engine_of_the_earlier_pdf(self):
        self.round(DECK, "--engine", "pdflatex", status=1)
        old = self.keep_as("may.pdf")
        shutil.rmtree(self.dir / "build")
        said = self.round(DECK, "--before", old, status=0)               # xelatex is the default
        self.assertEqual(rd.pdf_engine(self.dir / "build" / "my talk.pdf"), "pdflatex")
        self.assertIn("against old/may.pdf: nothing", said)
        self.round(DECK, status=1)                                       # and it stays
        self.assertEqual(rd.pdf_engine(self.dir / "build" / "my talk.pdf"), "pdflatex")
        # The engine named in the source wins; then somebody has to compare the figures.
        said = self.round("% !TEX program = xelatex\n" + DECK, "--before", old, status=1)
        self.assertIn("figures and type were not compared", said)

    def test_a_small_edit_that_changes_a_result(self):
        deck = TITLE + CLAIM.replace("12", "6") + TABLE + MODEL + END
        self.round(deck, status=1)
        self.fill()
        old = self.keep_as("may.pdf")
        new = deck.replace("6.1 &", "2.1 &")
        said = self.round(new, "--before", old, "--slides", "3", status=1)
        self.assertIn("reading.txt: 2, 3, 5\n", said)
        self.assertEqual(self.blank(), {"2": 1, "3": 2, "5": 2})         # only what is still true
        self.fill()
        self.round(None, "--before", old, "--slides", "3", status=0)
        self.round(None, status=1)                                       # the other answers still stand
        self.assertEqual(self.blank(), {"2": 1, "3": 4, "4": 1, "5": 1})

    def test_an_edit_of_the_looks_asks_nothing(self):
        self.round(DECK, status=1)
        self.sheet.unlink()
        old = self.keep_as("may.pdf")
        said = self.round(DECK.replace("eight at night\n", "eight at night\n\\framed\n"), "--before", old,
                          "--slides", "2", status=0)
        self.assertIn("figure: 2", said)
        self.assertFalse(self.sheet.exists())

    def test_a_conclusion_that_only_repeats_an_earlier_slide(self):
        lines = ["Enrolment rises by 12 percent where the library stays open", "Parents come after eight at night",
                 "Small towns gain twice as much as large ones"]
        paper = "\\begin{frame}{This paper}\n" + "".join(f"\\item {x}\n" for x in lines) + "\\end{frame}\n"
        again = "LOOK      4: 3 of its {} lines stand on 2 too; the room has now seen the evidence"
        copy = paper.replace("This paper", "Conclusion")
        said = self.round(TITLE + paper + CHART + copy + BACKUP, status=1)
        self.assertIn(again.format(3), said)
        old = self.keep_as("may.pdf")
        more = copy.replace("\\end", "\\item Towns can plan their evenings around a door that stays open\n\\end")
        self.assertIn(again.format(4), self.round(TITLE + paper + CHART + more, status=1))
        for deck, args in ((TITLE + paper + CHART + copy + BACKUP, ["--before", old]),       # the author's own
                           (TITLE + paper + CHART + more.replace(lines[2], "Night buses matter as much as books"), []),
                           (TITLE + paper + CHART + END, [])):
            self.assertNotIn("stand on 2 too", self.round(deck, *args, status=0 if args else 1))

    def test_a_replaced_number_in_another_table(self):
        deck = TITLE + TABLE + MODEL + "\\appendix\n" + TABLE.partition("\\item")[0] + "\\end{frame}\n"
        self.round(deck, status=1)
        old = self.keep_as("may.pdf")
        said = self.round(deck.replace("6.1", "2.1", 2), "--before", old, "--slides", "2", status=1)
        self.assertIn("LOOK      replaced numbers still stand in a table, a chart or large type: 6.1 on A1. ", said)
        self.assertNotIn("LOOK      replaced", self.round(deck, "--before", old, "--slides", "2", status=0))

    def test_a_cut_slide_that_explained_a_term(self):
        what = MODEL.replace("A visit costs an evening", "The price of a visit").replace(
            "People weigh the visit against", "An evening at home has a price, called")
        deck = TITLE + what + CLAIM + MODEL
        self.round(deck, status=1)
        old = self.keep_as("may.pdf")
        for args, new, status in ((["--slides", "2", "--allow", "removed"], TITLE + CLAIM + MODEL, 0),
                                  ([], TITLE + CLAIM + MODEL + what, 1)):
            said = self.round(new, "--before", old, *args, status=status)
            self.assertIn("LOOK      3: now the first slide with SMC; is each still explained?\n", said)
        self.assertNotIn("now the first", self.round(deck, "--before", old, status=0))

    def test_what_was_there_before_is_left_alone(self):
        deck = DECK.replace("\\item Parents come after eight at night\n",
                            "Parents come late.\n\\bigskip\nThey read.\n") + "%\\glyph\n"
        said = self.round(deck, status=1)
        self.assertIn("LOOK      2: \\bigskip", said)
        self.assertIn("  - log: missing-glyph", said)
        old = self.keep_as("my talk.pdf")
        said = self.round(None, "--before", old, status=0)
        self.assertNotIn("bigskip", said)
        self.assertRegex(said, "LOOK      log: missing-glyph: .* This may be older than the edit")
        # The log of the earlier build settles it.
        shutil.copyfile(self.dir / "build" / "my talk.log", old.with_suffix(".log"))
        self.assertNotIn("glyph", self.round(None, "--before", old, status=0))
        self.round(DECK, status=1)
        shutil.copyfile(self.dir / "build" / "my talk.log", old.with_suffix(".log"))
        self.assertIn("  - log: missing-glyph", self.round(deck, "--before", old, status=1))

    def test_text_that_jumps_at_a_click(self):
        jump = DECK.replace("\\item Parents come", "\\click{8}\n\\item Parents come")
        still, line = jump.replace("click{8}", "click{0}"), "what stays (?:on the slide )?moves at a click"
        self.assertRegex(self.round(jump, status=1), f"LOOK      2: {line}")
        old = self.keep_as("jump.pdf")
        # Nobody touched the slide, or only a word on it: the jump is named once, as older than the edit.
        for new in (DECK.replace("A visit costs", "One visit costs"), DECK.replace("Enrolment rises", "Enrolment grows")):
            said = self.round(new.replace("\\item Parents come", "\\click{8}\n\\item Parents come"),
                              "--before", old, status=1)
            self.assertEqual(len(re.findall(line, said)), 1, said)
            self.assertRegex(said, f"LOOK      2: {line}, as it did before your edit \\(view 1 to 2, by 8pt")
            self.assertNotRegex(said.partition("OPEN")[2], line)
        self.assertNotRegex(self.round(still, "--before", old, status=1), line)
        # The edit made it, or made it longer: it is the edit's own.
        for before, new in ((still, jump), (jump, jump.replace("click{8}", "click{20}"))):
            self.round(before, status=1)
            said = self.round(new, "--before", self.keep_as("before.pdf"), status=1)
            self.assertEqual(len(re.findall(line, said)), 1, said)
            self.assertNotIn("before your edit", said)

    def test_a_changed_exhibit_has_to_show_its_title(self):
        self.round(DECK, status=1)
        old, new = self.keep_as("may.pdf"), DECK.replace("60,90,120", "90,60,120").replace("People weigh", "Many weigh")
        self.round(new, "--before", old, status=1)
        self.assertEqual(self.sheet.read_text(encoding="utf-8").count("on this page: a changed exhibit\nLOOK: \n"), 1)
        self.fill()
        said = self.round(None, "--before", old, status=1)
        self.assertIn("in four words or more, what on the changed exhibit shows the title: 3\n", said)
        self.sheet.write_text(self.sheet.read_text(encoding="utf-8").replace(
            "exhibit\nLOOK: none", "exhibit\nLOOK: none; all but one of the bars rise"), encoding="utf-8")
        self.round(None, "--before", old, status=0)

        # A number in a bullet is no exhibit, and an edit of one slide is not asked.
        self.round(DECK.replace("by 12 percent", "by 13 percent"), "--before", old, status=1)
        self.assertNotIn("on this page: a changed", self.sheet.read_text(encoding="utf-8"))
        self.sheet.unlink()
        self.round(DECK.replace("60,90,120", "90,60,120"), "--before", old, "--slides", "3", status=1)
        self.assertNotIn("on this page: a changed", self.sheet.read_text(encoding="utf-8"))

    def test_a_conclusion_without_a_number_is_asked_after_a_new_exhibit(self):
        deck = TITLE + CLAIM + CHART + END.replace("Enrolment rises by 6 percent", "Small towns gain more than large ones") + BACKUP
        self.round(deck, status=1)
        old = self.keep_as("may.pdf")
        self.round(deck.replace("60,90,120", "120,90,60"), "--before", old, status=1)
        closing = self.sheet.read_text(encoding="utf-8").partition("Conclusion\n")[2]
        for line in ("Small towns gain more than large ones", "Parents come after eight at night"):
            self.assertRegex(closing, rf"\| \W*{line} \| TRUE\? \n")

    def test_a_sentence_in_new_words_is_asked_too(self):
        self.round(DECK, status=1)
        old, new = self.keep_as("may.pdf"), DECK.replace("People weigh the visit", "Some people weigh the visit")
        self.round(new, "--before", old, status=1)
        self.assertRegex(self.sheet.read_text(encoding="utf-8"), r"\| \W*Some people weigh .* \| TRUE\? \n")
        self.fill(TRUE="no, assumed")
        self.assertRegex(self.round(None, "--before", old, status=1), "Some people weigh .* only says an assumption again; propose")
        self.sheet.unlink()                                          # an edit of one slide asks less
        self.round(new, "--before", old, "--slides", "4", status=0)

    def test_a_new_title_is_judged_too(self):
        self.round(DECK, status=1)
        old = self.keep_as("may.pdf")
        self.round(DECK.replace("Small towns gain", "Large towns gain"), "--before", old, status=1)
        self.assertIn("| Large towns gain most | TRUE?", self.sheet.read_text(encoding="utf-8"))

    def test_the_conclusion_stands_before_the_thanks(self):
        thanks = "\\begin{frame}{Thank you}\nQuestions are welcome at any time of the day\n\\end{frame}\n"
        self.round(TITLE + CHART + END + thanks, status=1)
        old = self.keep_as("may.pdf")
        self.round(TITLE + CHART.replace("60,90,120", "120,90,60") + END + thanks, "--before", old, status=1)
        sheet = self.sheet.read_text(encoding="utf-8")
        self.assertIn("Parents come after eight at night | TRUE?", sheet)
        self.assertNotIn("Questions are welcome at any time of the day | TRUE?", sheet)

    def test_an_answer_that_opens_with_on_this_page(self):
        block = "STOP: \"SMC\"\nOn this page nobody says what it means\nLOOK: none\n"
        self.assertEqual(rd.answer(block, "STOP"), "\"SMC\" On this page nobody says what it means")
        self.assertEqual(rd.answer("STOP: none\non this page: a changed exhibit\nLOOK: none\n", "STOP"), "none")

    def test_none_with_a_but(self):
        for text, none in (("none; all but two dots lie above zero", True), ("none; every dot except one is above", False),
                           ("none; the labels are all but unreadable", False),
                           ("none, but the label is small", False), ("none except the label", False),
                           ("none; it fits, though barely", False), ("no axis has a name", False), ("None.", True)):
            self.assertEqual(rd.says_none(text), none, text)

    def test_the_date_of_the_day(self):
        for date in ("Workshop on public places, \\today", "\\today"):
            deck = COVER.replace("Spring workshop, 4 May 2026", date) + CLAIM + CHART
            self.env["TODAY"] = "4 May 2026"
            self.round(deck, status=1)
            old = self.keep_as("may.pdf")
            self.fill(TRUE="yes")
            for today in ("5 June 2027", "26th December 2027", "2027 \u5e7412 \u670826 \u65e5"):
                self.env["TODAY"] = today
                said = self.round(deck.replace("Parents come", "Parents arrive"), "--before", old, "--slides", "2", status=0)
                self.assertRegex(said, "LOOK      1: prints the date of the day; .*4 May 2026\" -> \".*2027")
                self.assertIn("OPEN      nothing, but judge the LOOK lines above.", said)
            for was, now in (("Bo Sample", "Cy Sample"), (" \\and Bo Sample", ""), ("Libraries at", "Museums at")):
                said = self.round(deck.replace(was, now), "--before", old, "--slides", "2", status=1)
                self.assertRegex(said, "OPEN[\\s\\S]* 1: .*changed outside the request")
        daily = deck.replace("{Libraries at night}", "{Libraries at night, \\today}")
        self.env["TODAY"] = "4 May 2026"
        self.round(daily, status=1)
        new, self.env["TODAY"] = self.keep_as("daily.pdf"), "5 June 2027"
        self.round(daily, "--before", new, "--slides", "2", status=0)
        packet = self.dir / "changes.pdf"                                # a line it cannot judge stays marked
        self.round(deck.replace("\\titlepage", "\\titlepage\nVersion three"), "--before", old, "--slides", "2",
                   "--packet", packet, status=0)
        with pymupdf.open(packet) as doc:
            self.assertIn("NOT ASKED FOR", doc[0].get_text())

    def test_a_new_venue_is_no_change_outside_the_request(self):
        deck = COVER + CLAIM + CHART
        self.round(deck, status=1)
        old, packet = self.keep_as("may.pdf"), self.dir / "changes.pdf"
        for venue in ("Autumn meeting, 9 October 2026", "Autumn meeting\\\\[1em] 9 October 2026",
                      "Conference on Libraries, 4 May 2027"):        # a word of the title
            new = deck.replace("Spring workshop, 4 May 2026", venue)
            for scope in (["--slides", "2"], ["--slides", ""], ["--allow", "numbers"]):
                self.round(new, "--before", old, *scope, "--packet", packet, status=0)
                with pymupdf.open(packet) as doc:
                    self.assertEqual(len(doc), 1)
                    self.assertNotIn("NOT ASKED FOR", doc[0].get_text())
        said = self.round(new, "--before", old, "--slides", "2", status=0)
        self.assertRegex(said, "LOOK      1: date and venue may change; did anything else change\\? .*Conference")
        self.assertRegex(said, "date or venue: 1\\n")

    def test_a_date_of_two_lines(self):
        """The source beside the earlier PDF says what the old date was."""
        deck = COVER.replace("workshop, 4", "workshop\\\\ 4") + CLAIM + CHART
        two = ("Spring workshop\\\\ 4 May 2026", "Autumn meeting\\\\ 9 October 2027")
        school = deck.replace("{Ann Example\\inst{1} \\and Bo Sample}", "{Ann Example \\and Bo Sample}").replace(
            "\\titlepage", "Example School\n\\titlepage")
        for was, now, saved, status in (
                (deck, deck.replace(*two), deck, 0), (deck, deck.replace(*two), None, 1), (deck, deck.replace(*two), deck.replace(*two), 1),
                (school, school.replace(*two).replace("Example School\n", ""), school, 1),
                (school, school.replace("Spring", "Autumn").replace("Example School\n", ""), school, 1),      # one line stays
                (deck, deck.replace("Spring", "Autumn"), deck, 0)):
            self.round(was, status=1)
            old = self.keep_as("may.pdf")
            if saved:
                old.with_suffix(".tex").write_text(saved, encoding="utf-8")
            else:
                old.with_suffix(".tex").unlink()
            with self.subTest(now=now, saved=saved):
                self.round(now, "--before", old, "--slides", "2", status=status)

    def test_the_title_and_the_names_are_settled(self):
        macros = ("\\newcommand{\\PaperTitle}{Libraries at night}\n\\newcommand{\\PaperAuthors}{Ann Example \\and Bo Sample}\n"
                  + COVER.replace("{Libraries at night}", "{\\PaperTitle}").replace(
                      "{Ann Example\\inst{1} \\and Bo Sample}", "{\\PaperAuthors}"))
        packet, gone, line = self.dir / "changes.pdf", (" \\and Bo Sample", ""), ("\\titlepage", "\\titlepage\nA new line")
        venue, lower = ("Spring workshop, 4 May 2026", "Autumn meeting, 9 October 2026"), ("\\date{", "\\date{\\\\")
        for cover, edits in (
                (COVER, ([gone], [gone, venue], [("at night", "by night")], [line], [lower])),
                (COVER.replace("{Spring", "{Example School\\\\ Spring"),
                 ([("Example School\\\\ ", ""), venue],               # a line went with the old date
                  [("Example School\\\\ ", ""), (venue[0], "Autumn meeting\\\\ 9 October 2026")])),
                (macros, ([("Libraries at", "Museums at")], [("Bo Sample", "Bob Sample")], [gone, venue]))):
            deck = cover + CLAIM + CHART
            self.round(deck, status=1)
            old = self.keep_as("may.pdf")
            for edit in edits:
                new = deck
                for was, now in edit:
                    self.assertIn(was, new)
                    new = new.replace(was, now)
                with self.subTest(cover=cover, edit=edit):
                    said = self.round(new, "--before", old, "--slides", "2", "--packet", packet, status=1)
                    self.assertRegex(said, "OPEN[\\s\\S]* 1: .*changed outside the request")
                    with pymupdf.open(packet) as doc:
                        self.assertIn("NOT ASKED FOR", doc[0].get_text())

    def test_the_packet_marks_only_what_nobody_asked_for(self):
        self.round(COVER + CLAIM + CHART, status=1)
        old, packet = self.keep_as("may.pdf"), self.dir / "changes.pdf"
        self.round((COVER + CLAIM + CHART).replace("Spring", "Autumn").replace("Parents come", "Mothers come"),
                   "--before", old, "--slides", "3", "--packet", packet, status=1)
        with pymupdf.open(packet) as doc:
            self.assertEqual(["NOT ASKED FOR" in page.get_text() for page in doc], [False, True])

    def test_a_coauthor_in_the_line_of_the_date(self):
        deck = COVER.replace(" \\and Bo Sample", "").replace("{Spring", "{joint with Bo Sample, Spring") + CLAIM + CHART
        self.round(deck, status=1)
        old = self.keep_as("may.pdf")
        for was, now in (("Bo Sample", "Cy Other"), ("joint with Bo Sample, Spring", "Autumn")):
            self.round(deck.replace(was, now), "--before", old, "--slides", "2", status=1)

    def test_a_deck_that_names_no_title_and_authors(self):
        deck = DECK.replace("\\titlepage", "\\titlepage\nBo Sample\nSpring workshop, 4 May 2026")
        self.round(deck, status=1)
        old = self.keep_as("may.pdf")
        for was, now in (("Spring", "Autumn"), ("Bo Sample", "Cy Sample")):
            self.round(deck.replace(was, now), "--before", old, "--slides", "2", status=1)

    def test_a_short_sentence_before_another_is_asked_too(self):
        deck = DECK.replace("\\figure{60,90,120}\n", "Blue: wet days. Orange: dry days. All towns together.\n\\figure{60,90,120}\n")
        self.round(deck, status=1)
        old = self.keep_as("may.pdf")
        self.round(deck.replace("60,90,120", "120,90,60"), "--before", old, status=1)
        self.assertIn("| Blue: wet days. Orange: dry days.", self.sheet.read_text(encoding="utf-8"))

    def test_a_short_sentence_with_a_letter_for_a_word(self):
        deck = DECK.replace("\\figure{60,90,120}\n", "A visit costs an evening. New tenants pay for most of the whole increase.\n\\figure{60,90,120}\n")
        self.round(deck, status=1)
        old = self.keep_as("may.pdf")
        self.round(deck.replace("60,90,120", "120,90,60"), "--before", old, status=1)
        self.assertIn("| A visit costs an evening. New tenants pay", self.sheet.read_text(encoding="utf-8"))

    def test_slides_that_came_or_went(self):
        self.round(DECK, status=1)
        old = self.keep_as("may.pdf")
        said = self.round(DECK.replace(MODEL, MODEL + END), "--before", old, "--slides", "4", status=1)
        self.assertIn("slide 5 was added; undo it, propose it, or pass --allow added if it was asked for", said)
        said = self.round(TITLE + CHART, "--before", old, status=1)
        self.assertIn("removed (numbers of the earlier deck): 2, 4, A1\n", said)

    def test_pages_that_compare_decks_groups_otherwise(self):
        # Without a .nav file on both sides it may take page 3 for a slide of its own.
        slides = {1: mock.Mock(pages=[0], shapes={}), 2: mock.Mock(pages=[1, 2], shapes={})}
        row = {"before": {"pages": [3]}, "after": {"pages": [3]}, "outside_request": [],
               "kinds": ["wording"], "changes": [{"kinds": ["wording"]}]}
        with mock.patch.object(rd, "tool", return_value={"slides": [row]}):
            self.assertEqual(rd.differences(Path("a"), Path("b"), slides)["slides"][0]["page"], 2)


    def test_a_line_that_left_the_deck_is_named(self):
        self.round(DECK, status=1)
        old = self.keep_as("v1.pdf")
        cut = DECK.replace("\\item Parents come after eight at night\n", "")
        said = self.round(cut, "--before", old, status=1)
        self.assertIn('lines that left the main talk, though their slide stayed: 2 "Parents come after eight at night"', said)
        moved = cut.replace("\\item People weigh", "\\item At night, after eight, parents come\n\\item People weigh")
        self.assertNotIn("left the main talk", self.round(moved, "--before", old, status=1))


class DecisionTest(Rounds):
    PLAN = """| Kind | Exact words, or the choice | Where | Reason |
|---|---|---|---|
| keep | [approved title or sentence] | slides | [...] |
| keep | Longer hours fill evening classes | slides | approved in May |
| keep | "Libraries are for everybody" (last line) | all | |
| avoid | game changer | slides, script | |
| avoid | late-night culture | [...] | |
| replaced | 12% | slides | now 9 |
| replaced | 2 percent | all | |
| decided | People weigh the visit | slide 4 | |
"""

    def test_plan_and_preferences(self):
        self.write("plan.md", self.PLAN)
        self.write("talk-preferences.md", "## Wording\n\n- Avoid: [word or phrase] (slides / speech / both; "
                   "except when ...)\n- Avoid: \"sleep\", evening at home (speech)\n"
                   "- **Avoid:** Parents (slides; except when they pay)\n<!--\n- Avoid: open\n-->\n")
        (self.home / ".config" / "econ-slides").mkdir(parents=True)
        (self.home / ".config" / "econ-slides" / "talk-preferences.md").write_text(
            "- Avoid: stays open (both; except when ...)\n", encoding="utf-8")
        script = self.write("script.tex", SCRIPT)
        said = self.round(DECK, "--plan", "plan.md", "--script", script, "--speaking-minutes", 2, status=1)
        points = [line[4:] for line in said.partition("OPEN\n")[2].splitlines() if line.startswith("  - ")]
        self.assertEqual(points[:-1], [
            "\"Libraries are for everybody\" is gone, but plan.md says keep",
            "\"game changer\" (avoid) stands on script 'A visit costs an evening'",      # not the \Cue
            "\"12%\" (replaced) stands on 2",
            "\"sleep\" (avoid) stands on script 'Longer hours fill evening classes'",
            "\"stays open\" (avoid) stands on 2"])
        self.assertIn("LOOK      2: \"Parents\" is to be avoided except when they pay", said)
        self.assertRegex(said, r"SCRIPT    0\.\d min at 135 words a minute\n")

    def test_what_the_script_check_wants_judged_stands_with_the_other_looks(self):
        script = self.write("script.tex", SCRIPT.replace("twelve per cent", "7 percent"))
        said = self.round(DECK, "--script", script, "--speaking-minutes", 1, status=1)
        self.assertRegex(said, r"\nLOOK      script: \[unseen-number\] .*\b7\b(?s:.*)\nOPEN\n")
        self.fill()
        self.assertNotIn("OPEN      nothing.", self.round(None, "--script", script, "--speaking-minutes", 1, status=0))

    def test_a_plan_without_a_table_and_a_script_without_blocks(self):
        self.write("plan.md", "We keep the order of the slides.\n")
        script = self.write("notes.md", "Thank you. Parents come late, a game changer.\n")
        said = self.round(DECK, "--plan", "plan.md", "--script", script, status=1)
        self.assertIn("0 wordings of plan.md searched; it needs rows such as", said)
        self.assertIn("  - script: script format not recognised", said)
        self.assertIn("1x  the script", self.round(None, "--find", "Game-changer", "--script", script, status=0))
        script.write_bytes(b"PK\x03\x04\xff\xfe\x00")
        self.assertIn("not plain text", self.round(None, "--script", script, status=2))

    def test_rows_and_lines_as_people_write_them(self):
        slides = [("2", rd.forms("Wages of the treated rise by 6 percent; \U0001d70f = 0.5 in all towns")),
                  ("3", rd.forms("The treated live near a stop, a robust and very old one")),
                  ("5", rd.forms("Hourly fees rise by about 9 points; \u03bbt for each worker; \u2206w = 7"))]
        speech = [("script 'One'", rd.forms("This is robust, very robust."))]
        for text, still, looks in (
                (r"| keep | Wages of the \textbf{treated} rise by 6 percent | slides |", [], []),
                (r"| keep | $\tau=0.5$ in \emph{all} towns | slides |", [], []),
                (r"| replaced | $\tau=\Half$ | slides |", [r'"$\tau=\Half$" (replaced) stands on 2'], []),
                (r"| avoid | \alert<2>{near} a stop | |", [r"\alert<2>{near} a stop"], []),
                (r"| avoid | \frac{1}{2} | |", [r'\frac{1}{2}" (avoid) was not searched'], []),
                ("| replaced | 6 percent -> 2 percent | all |", ['"6 percent" (replaced) stands on 2'], []),
                ('| replaced | "6 percent" \u2192 "all towns" | all |', ['"6 percent" (replaced) stands on 2'], []),
                ("| keep | rise by 6 percent; \u03c4 | slide 9 |", [], []),
                ("| replaced | fees -> hourly fees | all |", [], []),
                ("| replaced | 9 points -> about 9 points | slides |", [], []),
                ("| replaced | hourly fees -> fees | all |", ['"hourly fees" (replaced) stands on 5'], []),
                ("| replaced | worker -> old worker | all |", ['"worker" (replaced) stands on 5'], []),
                ("| replaced | 7 percent -> 4 percent | all |", [],
                 ['"4 percent" was to replace "7 percent" but stands nowhere; was "7 percent" only deleted?']),
                (r"| keep | $\lambda t$ for each worker | slides |", [], []),
                (r"| avoid | $\lambda$ | slides |", [r'"$\lambda$" (avoid) stands on 5'], []),
                (r"| replaced | $\Delta w = 7$ | slides |", [r'"$\Delta w = 7$" (replaced) stands on 5'], []),
                ("| avoid | robust, basically; near | slides |", [], [
                    '3: "robust" is to be avoided if its row lists single words; give each its own row',
                    '3: "near" is to be avoided if its row lists single words; give each its own row']),
                ("| avoid | treated | slide 3 |", [], ['2, 3: "treated" is to be avoided on slide 3']),
                ("- Avoid: very, robust (speech; because the slide already says it)",
                 ["\"very\" (avoid) stands on script 'One'", "\"robust\" (avoid) stands on script 'One'"], []),
                ("- Avoid: robust (slides; because it reads as speech)", ['"robust" (avoid) stands on 3'], []),
                ('- Avoid: "very", near a stop (speech; as filler (my supervisor counts them))',
                 ["\"very\" (avoid) stands on script 'One'"], []),
                ("- Avoid: robust (both; because it says nothing; except when it names a test)", [],
                 ["3, script 'One': \"robust\" is to be avoided except when it names a test"])):
            with self.subTest(text), mock.patch("builtins.print"):
                said: list[str] = []
                points = rd.decided_words(self.write("plan.md", text + "\n"), {"Half": "0.5"}, slides, speech, said)
                self.assertEqual((len(points), said), (len(still), looks), points)
                for point, start in zip(points, still):
                    self.assertIn(start, point)

    def test_find(self):
        script = self.write("script.tex", SCRIPT)
        said = self.round(DECK, "--find", "12 per cent", "--script", script, status=0)
        self.assertEqual(said, "1x  slide 2: Longer hours fill evening classes\n")
        said = self.round(None, "--find", "an evening", "--script", script, status=0)
        self.assertEqual(said, "2x  slide 4: A visit costs an evening\n1x  script 'A visit costs an evening'\n")
        self.assertIn("stands nowhere on the slides", self.round(None, "--find", "opera", status=0))
        self.assertIn("stands nowhere on the slides", self.round(None, "--find", "4", status=0))   # but the slide number

    def test_phrases(self):
        for words, text, found in (
                ("television", "We watch tele-\nvision", 1),
                ("small-town effect", "the Small-\ntown  effect, again", 1), ("small town", "small-\ntown", 1),
                ("cafe\u0301", "le caf\u00b4e et le CAF\u00c9", 2), ("it's", "It\u2019s late", 1),
                ("naive", "a na\u00efve, nai\u0308ve reader", 2),
                ("1.5", "11.5, 1.55, 1.5.", 1), ("15", "15.2 of 0.15 and 15%", 1),
                ("3 percent", "3\u202f% or 13%", 1),
                ("6.1", "It is 6:1 now", 1), ("per cent", "12% and 5 percent", 2), ("class", "classes", 0),
                ("\u03b2 = 0.5", "\U0001d6fd=0.5", 1),
                ("\u56fe\u4e66\u9986", "\u5728\u56fe\u4e66\n\u9986\u91cc", 1)):
            with self.subTest(words=words, text=text):
                self.assertEqual(max(len(rd.pattern(words).findall(form)) for form in rd.forms(text)), found)
        self.assertIsNone(rd.pattern(" ... "))


class AcceptedTest(Rounds):
    """--accepted and --style-of: what earlier talks kept, and how the speaker's own talk looks."""

    GAME = r"""\begin{frame}{How a family plans its evening}
\item A parent looks at bedtime, the bus, and the cost of a sitter
\item The library competes with the sofa and with sleep
\end{frame}
"""
    MORE = r"""\begin{frame}{Librarians like the later shift}
\item Staff turnover falls once the late shift pays a premium
\item Vacancies are filled within three weeks
\end{frame}
"""

    def talk(self, name: str, deck: str) -> Path:
        self.round(deck, status=1)
        return self.keep_as(name)

    def test_what_every_accepted_talk_had_comes_back_or_gets_a_reason(self):
        short = self.talk("short.pdf", TITLE + CLAIM + self.GAME + END)
        long = self.talk("long.pdf", TITLE + CLAIM + self.GAME + MODEL + self.MORE + END)
        draft = TITLE + CLAIM + CHART + END + BACKUP + self.GAME
        said = self.round(draft, "--accepted", short, long, status=1)
        self.assertIn("ACCEPTED  main slides of short, long that are not in the main part here: 1\n", said)
        self.assertRegex(said, r'"How a family plans its evening" \(short 3, long 3\): backup A2 here')
        self.assertNotIn("Librarians", said)                          # only the long talk had it
        self.assertRegex(said, r"NEW       main slides that no accepted talk has: \S+\n")
        references = END.replace("Conclusion", "References")
        self.assertNotIn('"References"', self.round(draft, "--accepted", self.talk("refs.pdf", TITLE + CLAIM + references),
                                                    status=1))
        self.round(draft, status=1)
        for reason, open_ in (("", True), ("the paper dropped it", False)):
            plan = self.write("plan.md", "| cut | How a family plans its evening | main talk | " + reason + " |\n")
            said = self.round(None, "--accepted", short, long, "--plan", plan, status=1)
            self.assertEqual("backup A2 here" in said, open_)
        self.assertNotIn("backup A2", self.round(TITLE + CLAIM + self.GAME + CHART + END, "--accepted", short, long,
                                                 status=1))

    def test_one_accepted_talk_or_a_much_longer_one_only_names_what_is_gone(self):
        long = self.talk("long.pdf", TITLE + CLAIM + self.GAME + MODEL + self.MORE + END)
        for talks in ([long], [long, Path(shutil.copyfile(long, long.with_name("again.pdf")))]):
            said = self.round(TITLE + CLAIM + END, "--accepted", *talks, status=1)
            self.assertRegex(said, 'LOOK      for your message, if they stay out: .*"How a family plans its evening"')
            self.assertNotIn('"Conclusion"', said)
            self.assertNotIn("every accepted talk that was compared has", said)

    def test_a_talk_that_shares_nothing_is_only_named(self):
        other = self.talk("other.pdf", TITLE + self.GAME + self.MORE + MODEL)
        said = self.round(TITLE + CLAIM + CHART + BACKUP, "--accepted", other, status=1)
        self.assertIn("other.pdf: too different", said)
        self.assertNotIn("ACCEPTED", said)

    def test_odd_input_to_accepted(self):
        self.round(DECK, status=1)
        for flag in ("--accepted", "--style-of"):
            self.assertIn("this round writes that file", self.round(None, flag, "build/my talk.pdf", status=2))
            (self.dir / "empty.pdf").write_bytes(b"")
            self.assertNotIn("Traceback", self.round(None, flag, "empty.pdf", status=2))
        one = self.talk("one.pdf", TITLE + CLAIM + self.GAME + END)
        (self.dir / "b").mkdir()
        same = Path(shutil.copyfile(one, self.dir / "b" / "one.pdf"))
        self.round(BACKUP, status=0)
        backups = self.keep_as("backups.pdf")
        said = self.round(TITLE + CLAIM + CHART + END, "--accepted", backups, one, one, same, status=1)
        self.assertIn("main slides of old/one, b/one that are not in the main part here: 1\n", said)
        self.assertIn('"How a family plans its evening" (old/one 3, b/one 3): not in this deck', said)
        self.assertIn("backups.pdf: too different", said)

    def test_titles_in_a_cut_row(self):
        title = "Longer hours | a very long title that says how the towns with a library changed after the reform of the year"
        slide = self.GAME.replace("How a family plans its evening", title)
        old = [self.talk(f"{k}.pdf", TITLE + CLAIM + slide + END) for k in "ab"]
        deck = TITLE + CLAIM + CHART + END
        said = self.round(deck, "--accepted", *old, status=1)
        shown = re.search(r'"(Longer hours .*)" \(a 3', said)[1]
        plan = self.write("plan.md", f"| cut | {shown} | main talk | [...] |\n")
        self.assertIn(shown, self.round(None, "--accepted", *old, "--plan", plan, status=1))         # still a prompt
        plan.write_text(f"| cut | {shown} | main talk | old |\n", encoding="utf-8")
        self.assertNotIn("a very long title", self.round(None, "--accepted", *old, "--plan", plan, status=1))
        # A title that was corrected by a letter is the same slide.
        near = TITLE + CLAIM + CHART.replace("Small towns gain most", title.replace("changed", "change")) + END
        self.assertNotIn("not in this deck", self.round(near, "--accepted", *old, status=1))

    def test_summary_statistics_are_no_conclusion(self):
        table = self.GAME.replace("How a family plans its evening", "Summary statistics")
        old = [self.talk(f"{k}.pdf", TITLE + CLAIM + table + END) for k in "ab"]
        for deck in (TITLE + CLAIM + CHART + END, TITLE + CLAIM + CHART + END + BACKUP + table):
            self.assertIn("main part here: 1\n", self.round(deck, "--accepted", old[0], "--accepted", old[1], status=1))
        self.assertRegex(self.round(None, "--accepted", *old, status=1), r'"Summary statistics" \(a 3, b 3\): backup')
        results = [self.talk(f"{k}.pdf", TITLE + CLAIM + END.replace("Conclusion", "Summary of results")) for k in "cd"]
        self.assertIn("main part here: 0\n", self.round(TITLE + CLAIM + CHART + END, "--accepted", *results, status=1))

    def test_a_missing_slide_without_a_title(self):
        bare = self.GAME.replace("{How a family plans its evening}", "")
        old = [self.talk(f"{k}.pdf", TITLE + CLAIM + bare + END) for k in "ab"]
        self.assertIn("main part here: 0; and 1 without a title", self.round(TITLE + CLAIM + CHART + END, "--accepted", *old, status=1))
        self.assertNotIn("without a title", self.round(TITLE + CLAIM + bare + CHART + END, "--accepted", *old, status=1))

    def test_a_sibling_slide_is_not_counted_twice(self):
        men = self.GAME.replace("a family plans its evening", "men fill the evening classes")
        women = men.replace("men", "women")
        short, long = self.talk("s.pdf", TITLE + CLAIM + men + women + END), self.talk("l.pdf", TITLE + CLAIM + women + END)
        self.assertNotIn("How men fill", self.round(TITLE + CLAIM + women + CHART + END, "--accepted", short, long, status=1)
                         .partition("OPEN")[2])

    def test_the_empty_form_opens_nothing(self):
        form = (SCRIPTS.parent / "templates" / "structure-plan.md").read_text(encoding="utf-8")
        self.write("plan.md", form)
        self.assertNotIn("plan.md", self.round(DECK, "--plan", "plan.md", status=1).partition("OPEN")[2])
        first = self.talk("first.pdf", DECK)
        self.assertIn('no filled row "why"', self.round(DECK + "%", "--plan", "plan.md", "--accepted", first, status=1))

    def test_the_look_of_the_speakers_own_talk(self):
        slides = [CLAIM, self.GAME, MODEL, self.MORE, END]
        own = self.talk("own.pdf", TITLE + "".join(slides))
        boxed = TITLE + "".join(s.replace("\n\\end{frame}", "\n\\framed\n\\end{frame}") for s in slides)
        said = self.round(boxed, "--style-of", own, status=1)
        self.assertIn("box or tint on 5 of 5 slides (there 0 of 5): 2, 3, 4, 5, 6", said.partition("OPEN")[2])
        self.assertIn("talk has less of", said)
        plan = self.write("plan.md", "| look | small note, box or tint | slides | the box holds the one formula of the talk |\n")
        self.assertNotIn("talk has less of", self.round(None, "--style-of", own, "--plan", plan, status=1))
        # The kinds as the message lists them.
        self.write("plan.md", "| look | small note, or box or tint | slides | the box holds the one formula of the talk |\n")
        self.assertNotIn("talk has less of", self.round(None, "--style-of", own, "--plan", plan, status=1))
        said = self.round(TITLE + "".join(slides), "--style-of", own, status=1)
        self.assertIn("STYLE OF  own.pdf: box or tint on 0 of 5", said)
        self.assertNotIn("talk has less of", said)
        few = self.talk("few.pdf", TITLE + CLAIM + CHART)
        self.assertIn("few.pdf: not compared", self.round(TITLE + "".join(slides), "--style-of", few, status=1))
        self.assertIn("not found", self.round(None, "--style-of", "none.pdf", status=2))

    def test_the_plan_says_why_each_part_is_there(self):
        first = self.talk("first.pdf", TITLE + CLAIM + CHART + END)
        plan = self.write("plan.md", """## Why each part is there
| Kind | Where | What the paper says there | Words on the slide |
|---|---|---|---|
| note | too slow on 3 | slide 3 | |
| note | say "evening" | slide 2 | done, slide 2 |
| note | [the speaker's note] | [every place] | [done, how] |
| note | [slide 5] too much text | slide 5 | |
| studied | slide 1 | libraries that stay open | Longer hours fill evening classes |
| why | the model | a visit has a cost | "stay at home because it is late" |
| means | [an estimate] | [...] | [what it says] |
""")
        said = self.round(None, "--plan", plan, "--accepted", first, status=1)
        points = [line[4:] for line in said.partition("OPEN\n")[2].splitlines() if line.startswith("  - ")]
        self.assertEqual(points[:-1], [
            'note "too slow on 3": say in plan.md what was done with it',
            'note "[slide 5] too much text": say in plan.md what was done with it',
            'plan.md, why, the model: "stay at home because it is late" stands on no main slide',
            'plan.md has no filled row "ending": the paper\'s own closing points. If the talk needs none, write none and '
            'why'])
        self.assertNotIn('no filled row', self.round(None, "--plan", plan, status=1))      # an edit needs none


class SpeechTest(Rounds):
    def test_a_deck_of_backups_has_no_last_slide(self):
        script = self.write("script.tex", SCRIPT)
        self.assertNotIn("Traceback", self.round(BACKUP, "--script", script, "--speaking-minutes", 3, status=1))

    """What the script does with the slide beside it."""

    LAST = r"""\begin{frame}{Conclusion}
\item Longer hours fill the evening classes in every small town we study
\item Parents come after eight at night once their children are asleep
\end{frame}
"""

    def looks(self, closing: str, model: str = MODEL, more: str = "") -> str:
        script = self.write("script.tex", SCRIPT.replace("Why do people", more + "Why do people").replace(
            r"\end{document}", r"\scriptframe{Conclusion}{0.3 min}{" + closing + "}\n" + r"\end{document}"))
        return self.round(TITLE + CLAIM + CHART + model + self.LAST, "--script", script, "--speaking-minutes", 3,
                          status=1)

    def test_a_conclusion_that_reads_the_slide(self):
        self.assertRegex(self.looks("First, longer hours fill the evening classes in every small town we study. Second, "
                                    "parents come after eight at night once their children are asleep. Thank you."),
                         r"LOOK      script, 5: \d+% of the words on the last slide are read aloud")
        self.assertNotIn("read aloud", self.looks(
            "So who gains when the lights stay on? The people for whom the day is too short, and most of all those who "
            "live far from a city. Thank you."))

    def test_symbols_nobody_names(self):
        model = MODEL.replace("People weigh", r"With $\varepsilon$ and $\kappa$ people weigh")
        said = self.looks("Thank you.", model)
        self.assertIn('the speech never names epsilon, kappa on "A visit costs an evening"', said)
        self.assertIn("stand on one slide of the talk only: epsilon, kappa", said)
        self.assertNotIn("never names", self.looks("Thank you."))
        for spelled in ("Here $\\varepsilon$ and $\\kappa$ say how fast they tire. ", "\u03b5 and \u03ba say how fast they tire. ",
                        "\u7cfb\u6570epsilon\u548ckappa\u5f88\u91cd\u8981\u3002 "):
            self.assertNotIn("never names", self.looks("Thank you.", model, spelled))
        for gap in (" ", r"\;", r"\quad "):
            wage = MODEL.replace("People weigh", r"$w = \alpha + \beta s +" + gap + r"\varepsilon_{it}$ and people weigh")
            self.assertNotRegex(self.looks("Thank you.", wage), "never names|one slide of the talk only")
        weight = MODEL.replace("People weigh", r"With $\lambda$ and $\mu$ people weigh")
        for spelled in ("\u03bb and \u03bc say how fast they tire. ", r"At \$5 a visit, $\lambda$ and $\mu$ matter. ",
                        r"Say it slowly:\\$\lambda$ and $\mu$ matter. "):
            self.assertNotIn("never names", self.looks("Thank you.", weight, spelled))
        self.assertIn("never names lambda, mu", self.looks("Thank you.", weight, "They must not read much. "))
        self.assertIn('the speech never names kappa on "A visit costs an evening"', self.looks("Thank you.", MODEL.replace(
            "People weigh", r"With $\varepsilon$ and $\kappa$ people weigh"), "Epsilon is how fast they tire. "))

    def test_notes_of_the_speaker_are_no_speech(self):
        script = self.write("script.tex", SCRIPT.replace("is the whole model.", "is the whole model. "
                                                         r"\practice{" + "Slow down here. " * 60 + "}"))
        self.write("plan.md", "| avoid | game changer | script |\n")
        ask = ("--script", script, "--plan", "plan.md", "--speaking-minutes", 1)
        self.assertRegex(self.round(DECK, *ask, status=1), r"SCRIPT    [12]\.\d min")
        self.assertRegex(self.round(None, *ask, "--ignore-macro", "practice", status=1), r"SCRIPT    0\.\d min")


class ExitTest(Rounds):
    def test_what_does_not_compile(self):
        said = self.round(TITLE + "\\broken", status=1)
        self.assertIn("does not compile: ! Undefined control sequence", said)

    def test_what_cannot_run(self):
        self.write("my talk.tex", DECK)
        for args, says in (
                (["--plan", "none.md"], "none.md not found"), (["--slides", "2"], "need --before"),
                (["--find", "..."], "--find needs a word"), (["--engine", "nroff"], "compile_deck.py"),
                (["--build-dir", "my talk.tex"], "build folder")):
            with self.subTest(args=args):
                self.assertIn(says, self.round(None, *args, status=2))
        self.round(None, status=1)
        said = self.round(None, "--plan", self.write("talk-preferences.md", "- Avoid: opera\n").name, status=1)
        self.assertEqual(said.count("1 wording of talk-preferences.md searched"), 1)
        built = self.dir / "build" / "my talk.pdf"
        self.assertIn("this round writes that file", self.round(None, "--before", built, status=2))
        self.assertIn("compare_decks.py", self.round(None, "--before", self.write("no.pdf", "x"), status=2))
        self.assertIn("this is not a deck", self.round("\\documentclass{article} \\upright", status=2))

    def test_a_crash_is_no_verdict(self):
        code = ("import sys, round as r\nr.one_round = lambda o: 1 / 0\nsys.argv = ['round.py', 'x.tex']\n"
                "sys.exit(r.run_script(r.main, 'round.py', 'the talk'))")
        done = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(SCRIPTS)!r})\n{code}"],
                              capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(done.returncode, 3, done.stderr)

    def test_a_build_folder_elsewhere_leaves_the_talk_alone(self):
        build = self.home / "local build"
        said = self.round(DECK, "--build-dir", build, status=1)
        self.assertIn(str(build / "reading.txt"), said)
        self.assertEqual([p.name for p in self.dir.iterdir()], ["my talk.tex"])

    def test_help_is_short(self):
        said = subprocess.run([sys.executable, str(SCRIPTS / "round.py"), "--help"], capture_output=True, text=True)
        self.assertEqual(said.returncode, 0)
        self.assertLess(len(said.stdout.splitlines()), 32)


@unittest.skipUnless(shutil.which("xelatex"), "needs XeLaTeX")
class TexTest(Rounds):
    """One round on a real deck with its own theme: the number stands in the headline."""

    THEME = r"""\mode<presentation>
\setbeamertemplate{headline}{\hbox to \paperwidth{\hfill\insertframenumber\hskip1em}}
\setbeamertemplate{footline}{}
\setbeamertemplate{navigation symbols}{}
\mode<all>
"""
    SLIDE = r"""\begin{frame}{Evening classes fill in the %s quarter}
\begin{itemize}
\item The library in the %s quarter closes at ten at night
\item<2-> Enrolment there rises by %d.5 percent within one year
\end{itemize}
\end{frame}
"""
    PAGE = r"""\documentclass[aspectratio=169]{beamer}
\usetheme{Reading}
\title{Libraries at Night}\author{A. Example}\date{4 May 2026}
\begin{document}
\begin{frame}\titlepage\end{frame}
"""

    def test_a_round(self):
        self.env["PATH"] = os.environ["PATH"]                            # the real engine
        self.write("beamerthemeReading.sty", self.THEME)
        slides = [self.SLIDE % (name, name, k) for k, name in enumerate(("north", "east", "south", "west", "old"), 1)]
        end = "\\end{document}\n"
        self.assertIn("reading.txt: p2, p4, p6, p8, p10", self.round(self.PAGE + "".join(slides) + end, status=1))
        old = self.keep_as("may.pdf")
        shutil.copyfile(self.dir / "build" / "my talk.nav", old.with_suffix(".nav"))
        self.fill()
        said = self.round(None, "--before", old, status=0)
        self.assertIn("may.pdf: nothing", said)
        slides.insert(1, self.SLIDE % ("new", "new", 6))
        said = self.round(self.PAGE + "".join(slides) + end, "--before", old, status=1)
        self.assertRegex(said, r"may\.pdf:\n +added: p4\n(?! )")
        self.assertEqual(self.blank(), {"p4": 6})                    # a new slide, and its sentences
        for _ in range(2):
            self.fill()
            self.round(None, status=1 - _)                               # now the whole talk
        slides.insert(2, "\\begin{frame}\\[ w = p - q \\]\\end{frame}\n")              # no title, but no divider
        self.round(self.PAGE + "".join(slides) + end, status=1)
        self.assertEqual(self.blank(), {"p6": 4})

    def test_the_cover_of_the_starter(self):
        """Title, names and date stand in macros of results.tex."""
        self.env["PATH"] = os.environ["PATH"]
        skill = SCRIPTS.parent
        shutil.copyfile(skill / "themes" / "econ-slides-house.sty", self.dir / "econ-slides-house.sty")
        deck = (skill / "templates" / "paper-talk.tex").read_text(encoding="utf-8")
        deck = "\\end{frame}".join(deck.split("\\end{frame}")[:2]) + "\\end{frame}\n\\end{document}\n"
        words = (skill / "templates" / "results.tex").read_text(encoding="utf-8")
        for was, now in (("[Exact paper title]", "Who Comes to the Library at Night?"), ("[Venue, Month Year]", "Spring Workshop, May 2026"),
                         ("[Authors]", "Ann Example \\and Jos\\'e P\\'erez")):
            self.assertIn(was, words)
            words = words.replace(was, now)
        self.write("results.tex", words)
        self.round(deck, status=1)
        old = self.keep_as("may.pdf")
        venue = ("Spring Workshop, May 2026", "Autumn Meeting\\\\[0.4em] 9~October 2026")
        for edits, settled in (([venue], True), ([("at Night", "by Night")], False), ([("P\\'erez", "P\\'eres")], False),
                               ([(" \\and Jos\\'e P\\'erez", ""), venue], False)):
            new = words
            for was, now in edits:
                self.assertIn(was, new)
                new = new.replace(was, now)
            self.write("results.tex", new)
            with self.subTest(edits=edits):
                said = self.round(None, "--before", old, "--slides", "", status=1 - settled)
                self.assertEqual("date or venue: p1" in said, settled, said)
                self.assertEqual("p1: " in said.partition("OPEN")[2], not settled, said)

    def test_a_cover_with_the_number_of_the_next_slide(self):
        self.env["PATH"] = os.environ["PATH"]
        self.write("beamerthemeReading.sty", "\\setbeamertemplate{footline}[frame number]\n")
        deck = self.PAGE + "\\addtocounter{framenumber}{-1}\n" + "".join(
            self.SLIDE % (name, name, k) for k, name in enumerate(("north", "east", "south", "west"), 1)) + "\\end{document}\n"
        self.round(deck, status=1)
        old, packet = self.keep_as("may.pdf"), self.dir / "changes.pdf"
        said = self.round(deck.replace("4 May 2026", "9 October 2026").replace("north quarter closes at ten", "north quarter closes at nine"),
                          "--before", old, "--slides", "", "--packet", packet, status=1)
        self.assertIn("date or venue: 1 (PDF p. 1)", said)
        with pymupdf.open(packet) as doc:
            self.assertIn("NOT ASKED FOR", doc[-1].get_text())


if __name__ == "__main__":
    unittest.main()
