#!/usr/bin/env python3
"""Unit tests for tex_source.py and check_deck.py; no LaTeX is needed.

All slide text is invented.
"""

import contextlib
import io
from itertools import groupby
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/econ-slides/scripts"))
import tex_source as tex  # noqa: E402
import check_deck as cd  # noqa: E402

fitz = cd.fitz
W, H = 453.5, 255.1


def deck(*pages):
    """A PDF whose pages are lists of (x, baseline, size, text[, colour])."""
    doc = fitz.open()
    for lines in pages:
        page = doc.new_page(width=W, height=H)
        for x, y, size, text, *color in lines:
            page.insert_text((x, y), text, fontsize=size,
                             color=color[0] if color else (0, 0, 0))
    return fitz.open("pdf", doc.tobytes())


def checks(items):
    return [f["check"] for f in items]


def draw(*pages):
    """A PDF whose pages are lists of steps, each drawn over the one before.

    A step is a line of text as in ``deck``, with ``"math"`` last for a font of
    mathematics, or a rectangle with ``"bar"`` or ``"white"`` (filled areas),
    ``"line"`` (a stroke along its top edge), ``"photo"`` (a bitmap; a shade of
    grey may follow) or ``"plot"`` (a PDF figure; its label may follow).
    """
    doc = fitz.open()
    for steps in pages:
        page = doc.new_page(width=W, height=H)
        for step in steps:
            if not isinstance(step[0], tuple):
                page.insert_text(step[:2], step[3], fontsize=step[2],
                                 fontname="cour" if step[4:] else "helv")
                continue
            box, kind, *more = fitz.Rect(step[0]), *step[1:]
            if kind in ("bar", "white"):
                page.draw_rect(box, color=None,
                               fill=(.1, .2, .5) if kind == "bar" else (1, 1, 1))
            elif kind == "line":
                page.draw_line(box.tl, box.tr, color=(0, 0, 0), width=1)
            elif kind == "photo":
                photo = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 40, 20), False)
                photo.clear_with(*more or [200])
                photo.set_rect(fitz.IRect(10, 0, 30, 20), (90, 90, 90))
                page.insert_image(box, pixmap=photo, keep_proportion=False)
            elif kind == "plot":
                plot = fitz.open()
                inside = plot.new_page(width=200, height=100)
                inside.draw_rect(inside.rect, color=(0, 0, 0), fill=(.9, .9, .9))
                inside.insert_text((60, 14), "".join(more), fontsize=10, fontname="tiro")
                page.show_pdf_page(box, plot, 0, keep_proportion=False)
        for font in page.get_fonts():
            if font[4] == "cour":
                doc.xref_set_key(font[0], "BaseFont", "/CMMI10")
    return fitz.open("pdf", doc.tobytes())


def add_content(page, stream, first=False):
    """Draw raw PDF code after the page, or before it."""
    doc, new = page.parent, page.parent.get_new_xref()
    doc.update_object(new, "<<>>")
    doc.update_stream(new, stream)
    old = page.get_contents()
    doc.xref_set_key(page.xref, "Contents", "[%s]" % " ".join(
        f"{xref} 0 R" for xref in ([new, *old] if first else [*old, new])))


def add_ball(page):
    """The shading of a round bullet, whose size PyMuPDF does not know."""
    doc, ball = page.parent, page.parent.get_new_xref()
    doc.update_object(ball, "<</ShadingType 3/ColorSpace/DeviceGray/Coords[9 9 0 9 9 5]"
                      "/Extend[true false]"
                      "/Function<</FunctionType 2/Domain[0 1]/C0[0]/C1[1]/N 1>>>>")
    resources = doc.xref_get_key(page.xref, "Resources")[1].split()[0]
    doc.xref_set_key(int(resources), "Shading", f"<</Ball {ball} 0 R>>")
    add_content(page, b"/Ball sh")


def split_spans():
    """Within this context, every word and every gap of a line is a span of its
    own. PyMuPDF 1.27 and later read a PDF without space characters, as XeTeX
    writes it, in that way; here any version does."""
    read = fitz.TextPage.extractRAWDICT

    def split(*args, **kwargs):
        found = read(*args, **kwargs)
        for line in (l for block in found["blocks"] for l in block.get("lines", ())):
            groups = [(s, list(chars)) for s in line["spans"]
                      for _, chars in groupby(s["chars"], lambda char: char["c"] == " ")]
            line["spans"] = [{**s, "chars": chars, "origin": chars[0]["origin"], "bbox": tuple(
                fitz.Rect(chars[0]["bbox"]) | fitz.Rect(chars[-1]["bbox"]))}
                for s, chars in groups]
        return found
    return mock.patch.object(fitz.TextPage, "extractRAWDICT", split)


def report(doc, *args, source=""):
    """What check_deck.py prints for this PDF; with ``source``, --tex is used."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder, "d.pdf")
        doc.save(path)
        if source:
            Path(folder, "d.tex").write_text(source, encoding="utf-8")
            args = ("--tex", str(Path(folder, "d.tex")), *args)
        done = subprocess.run([sys.executable, cd.__file__, str(path), *map(str, args)],
                              capture_output=True, text=True, encoding="utf-8")
    assert done.returncode in (0, 1), done.stderr
    return done.stdout


class SourceTest(unittest.TestCase):
    def test_comments_after_a_line_break_and_escaped_percent(self):
        text = tex.typeset_source("a\\\\% \\item[$\\to$] old\nrose 3\\% now % x\n")
        self.assertEqual(text, "a\\\\\nrose 3\\% now \n")

    def test_iffalse_nesting_and_else(self):
        src = "a\n\\iffalse\nb \\ifx c \\fi d\n\\else\nlive\n\\fi\ne"
        text = tex.typeset_source(src)
        self.assertNotIn("b", text)
        self.assertIn("live", text)
        self.assertEqual(text.count("\n"), src.count("\n"))
        self.assertIn("e", tex.typeset_source("\\iffalse x \\iff y \\fi e"))

    def test_a_switch_that_nothing_sets_is_false(self):
        src = ("\\newif\\iflong\n\\begin{document}\n\\iflong\n"
               "\\begin{frame}[label=old:bus]{Old}x\\end{frame}\n\\else\n"
               "\\begin{frame}{Short}x\\end{frame}\n\\fi\n"
               "\\begin{frame}{Last}x\\end{frame}\n\\end{document}\n")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "d.tex")

            def titles(text):
                path.write_text(text)
                source = tex.read_source(path)
                return [(f["plain"], source.where(f["start"])[1])
                        for f in tex.frames(source.text)]
            self.assertEqual(titles(src), [("Short", 6), ("Last", 8)])
            for setting in ("\\longtrue", "\\let\\iflong\\iftrue",
                            "\\setboolean{long}{true}"):
                self.assertIn(("Old", 4), titles(src.replace(
                    "\\begin{document}", setting + "\\begin{document}")), setting)

    def test_a_switch_that_a_package_of_the_deck_sets(self):
        src = ("\\documentclass{talk}\n\\newif\\iflong\n%s\n\\begin{document}\n"
               "\\iflong\n\\begin{frame}{Old}x\\end{frame}\n\\fi\n\\end{document}\n")
        sets = "\\AtBeginDocument{\\longtrue}\n"
        for load, files, shown in (
                ("\\usepackage[a]{b, deck}", {"deck.sty": sets}, True),
                ("\\usepackage{deck}", {"deck.sty": "\\RequirePackage{more}",
                                        "more.sty": sets}, True),
                ("", {"talk.cls": sets}, True),
                ("\\usetheme{deck}", {"beamerthemedeck.sty": sets}, True),
                ("\\usecolortheme{deck}", {"beamercolorthemedeck.sty": sets}, True),
                ("\\usepackage{deck}", {"deck.sty": "%" + sets}, False),
                ("% \\usepackage{deck}", {"deck.sty": sets}, False),
                ("\\usepackage{gone}", {"deck.sty": sets}, False)):
            with tempfile.TemporaryDirectory() as folder:
                for name, text in {**files, "d.tex": src % load}.items():
                    Path(folder, name).write_text(text)
                found = tex.frames(tex.read_source(Path(folder, "d.tex")).text)
            self.assertEqual([f["plain"] for f in found], ["Old"] if shown else [], load)

    def test_a_switch_that_a_package_of_the_deck_declares(self):
        src = ("\\usepackage{deck}\n%s\\begin{document}\n\\iflong\n"
               "\\begin{frame}[label=old:bus]{Old}x\\end{frame}\n\\fi\n\\end{document}\n")
        for setting, shown in (("", []), ("\\longtrue\n", ["Old"])):
            with tempfile.TemporaryDirectory() as folder:
                Path(folder, "deck.sty").write_text("\\newif\\iflong\n")
                Path(folder, "d.tex").write_text(src % setting)
                found = tex.frames(tex.read_source(Path(folder, "d.tex")).text)
            self.assertEqual([f["plain"] for f in found], shown)

    def test_the_else_part_of_a_switch_that_is_always_true(self):
        """Its slides are never typeset, so none of them is lost."""
        src = ("\\newif\\ifshort%s\n\\begin{document}\n\\ifshort\n"
               "\\begin{frame}{Short}\\ifx a b x\\else y\\fi\\end{frame}\n\\else\n"
               "\\begin{frame}[label=old:bus]{Old}x\\end{frame}\n\\fi\n"
               "\\ifshort\\else\\begin{frame}[label=old:tram]{Old}x\\end{frame}\\fi\n"
               "\\begin{frame}{Last}x\\end{frame}\n\\end{document}\n")

        def lost(text, style=""):
            with tempfile.TemporaryDirectory() as folder:
                Path(folder, "deck.sty").write_text(style)
                path = Path(folder, "d.tex")
                path.write_text(text)
                source = tex.read_source(path)
                shown = [(f["plain"], source.where(f["start"])[1])
                         for f in tex.frames(source.text)]
                self.assertIn(("Last", 9), shown)
                return shown, checks(cd.check_tex(path)).count("lost-frame")
        self.assertEqual(lost(src % "\\shorttrue"), ([("Short", 4), ("Last", 9)], 0))
        self.assertEqual(lost(src % ""), ([("Old", 6), ("Old", 8), ("Last", 9)], 2))
        # Where it may also be false, the slides count, and Beamer drops them.
        for setting in ("\\shorttrue\\shortfalse", "\\shorttrue\\setboolean{short}{false}",
                        "\\ifdefined\\MakeShort\\shorttrue\\fi",
                        "\\newcommand{\\makeshort}{\\shorttrue}"):
            self.assertEqual(lost(src % setting)[1], 2, setting)
        option = "\\newif\\ifshort\\DeclareOption{brief}{\\shorttrue}\\ProcessOptions"
        self.assertEqual(lost(src.replace("\\newif\\ifshort%s", "\\usepackage{deck}"),
                              option)[1], 2)

    def test_a_switch_that_let_sets(self):
        """The \\iffalse of \\let\\ifshort\\iffalse opens no block."""
        src = ("%s\n\\begin{document}\n\\begin{frame}{First}x\\end{frame}\n\\ifshort\n"
               "\\begin{frame}{Short}x\\end{frame}\n\\else\n\\begin{frame}{Long}x\\end{frame}\n"
               "\\fi\n\\begin{frame}[label=map:stops]{Last}x\\end{frame}\n\\end{document}\n")
        true, false, both = ["Short"], ["Long"], ["Short", "Long"]
        for setting, shown in (
                ("\\let\\ifshort\\iffalse", false), ("\\let\\ifshort=\\iffalse", false),
                ("\\let \\ifshort = \\iffalse", false), ("\\let\\ifshort\\iftrue", true),
                ("\\newif\\ifshort\\let\\ifshort\\iffalse", false),
                ("\\newif\\ifshort\\let\\ifshort=\\iftrue", true),
                # Which of them holds is not sure.
                ("\\let\\ifshort\\iftrue\\let\\ifshort\\iffalse", both),
                ("\\newif\\ifshort\\newcommand{\\makeshort}{\\let\\ifshort\\iftrue}", both),
                ("\\newif\\iflong\\longtrue\\let\\ifshort\\iflong", both)):
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder, "d.tex")
                path.write_text(src % setting)
                source = tex.read_source(path)
                self.assertEqual(checks(cd.check_tex(path)), ["lost-frame"], setting)
            found = [(f["plain"], source.where(f["start"])[1]) for f in tex.frames(source.text)]
            self.assertEqual([title for title, _ in found], ["First", *shown, "Last"], setting)
            self.assertEqual(found[-1], ("Last", 9), setting)

    def test_text_after_the_document_is_ignored(self):
        self.assertNotIn("later", tex.typeset_source(
            "\\end{document}\n\\begin{frame}later\\end{frame}"))

    def test_line_numbers_survive_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            main, part = Path(folder, "main.tex"), Path(folder, "part.tex")
            part.write_text("% note\n\\begin{frame}{Part}\\end{frame}\n")
            main.write_text("\\begin{document}\n\\input{part}\n\n"
                            "\\begin{frame}{Last}\\end{frame}\n\\end{document}\n")
            source = tex.read_source(main)
            where = [source.where(f["start"]) for f in tex.frames(source.text)]
            self.assertEqual([(p.name, n) for p, n in where],
                             [("part.tex", 2), ("main.tex", 4)])

    def test_inputs_are_found_as_tex_finds_them(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder, "Exposé d'été")
            (root / "sections").mkdir(parents=True)
            for name in ("sections/2.1-data.tex", "road.tex", "two words.tex"):
                (root / name).write_text(
                    "\\begin{frame}{%s}x\\end{frame}\n" % Path(name).stem)
            main = root / "talk.tex"
            (root / "loop.tex").write_text("\\input{loop}\\input{talk}")
            main.write_text(
                "\\begin{document}\n\\input{sections/2.1-data}\n\\input road\n"
                "\\input{road.tex}\n\\input{\"two words\"}\n\\include{gone}\n"
                "\\input{loop}\n\\end{document}\n")
            self.assertEqual(
                [f["plain"] for f in tex.frames(tex.read_source(main).text)],
                ["2.1-data", "road", "road", "two words"])

    def test_colon_in_the_first_option_loses_the_frame(self):
        lost = ["[label=a:b]", "[t,label=a:c]", "\n  [label=sec:x, t]",
                "[handout:zz]", "[label=a:b][t]"]
        kept = ["[label=a-b]", "[label={a:b}]", "<1->[label=a:b]",
                "[<+->][label=a:b]", ""]
        for option in lost + kept:
            frame = tex.frames("\\begin{document}\\begin{frame}" + option
                               + "{T}x\\end{frame}\\end{document}")[0]
            self.assertEqual(frame["lost"], option in lost, option)
        frame = tex.frames("\\begin{document}\\frame[label=a:i]{x}")[0]
        self.assertTrue(frame["lost"])

    def test_an_overlay_rule_in_brackets_is_no_label(self):
        """Beamer shows the slide: the colon belongs to a mode such as handout."""
        for option, lost in (("[<+-| handout:1->]", 0), ("[<+-| handout:0>][t]", 0),
                             ("[<1-| handout:1>][label=stops]", 0), ("[label=map:stops]", 1)):
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder, "d.tex")
                path.write_text("\\begin{document}\n\\begin{frame}" + option
                                + "{Bus stops}x\\end{frame}\n\\end{document}\n")
                found = checks(cd.check_tex(path))
            self.assertEqual(found.count("lost-frame"), lost, option)

    def test_an_overlay_specification_without_angle_brackets_is_no_label(self):
        """Beamer still reads the old form [1-2]; a mode in it has a colon."""
        meant = ["[handout:1]", "[handout:0]", "[1-| handout:1]", "[beamer:2-|handout:1-3,5]",
                 "[+-|handout:1][t]", "[ trans: 1 ]", "[alert@1| handout:1]"]
        lost = ["[label=map:stops]", "[t,label=a:c]", "[label=a:1]", "[handout:1,label=a:b]",
                "[handout:1|label=a:b]", "[handout:zz]"]
        for option in meant + lost:
            frame = tex.frames("\\begin{document}\\begin{frame}" + option
                               + "{Bus stops}x\\end{frame}\\end{document}")[0]
            self.assertEqual(frame["lost"], option in lost, option)

    def test_titles_read_as_they_show(self):
        src = (r"\newcommand{\Main}{3 percent}\begin{document}\begin{frame}"
               r"{\textcolor{blue}{Rents rise \Main{} \\ in \emph{cities}}}"
               r"\end{frame}\begin{frame}\frametitle{Costs \& benefits}\end{frame}")
        self.assertEqual([f["plain"] for f in tex.frames(src)],
                         ["Rents rise 3 percent in cities", "Costs & benefits"])
        self.assertEqual(tex.plain_title(
            r"The \texorpdfstring{$\beta$ of \emph{rents}}{beta} rises"),
            "The of rents rises")

    def test_waiver_in_parked_text_is_not_a_waiver(self):
        src = ("% econ-slides: waive density -- a table of results\n"
               "\\iffalse\n% econ-slides: waive arrow-bullet\n\\fi\n"
               "%% econ-slides: waive wrapped-title, off-centre (on purpose)\n")
        text, items = tex.take_waivers(tex.typeset_source(tex.mark_waivers(src)))
        self.assertEqual([i["names"] for i in items],
                         [["density"], ["wrapped-title", "off-centre"]])
        self.assertNotIn("econslideswaive", text)


    def test_one_way_to_write_a_waiver(self):
        for text in ("density, body-size", "density;body-size -- why",
                     "density body-size (why)", "density,body-size \u2014 a full table",
                     "density body-size \u2013 why", "density body-size - why"):
            self.assertEqual(tex.waiver_names(text), ["density", "body-size"], text)
            flags = cd.parse_waive_flags([text])
            self.assertEqual([f["name"] for f in flags], ["density", "body-size"])
            _, items = tex.take_waivers(tex.mark_waivers(
                "% econ-slides: waive " + text))
            self.assertEqual(items[0]["names"], ["density", "body-size"])
        self.assertEqual(tex.waiver_names(" -- no name"), [])
        with self.assertRaisesRegex(ValueError, "--help lists the names"):
            cd.parse_waive_flags(["densty"])


class PageTest(unittest.TestCase):
    def test_text_cut_or_lost_at_every_edge(self):
        for line in [(400, 100, 11, "pushed far beyond the edge"),
                     (-20, 100, 11, "pushed off the left side"),
                     (30, H + 4, 11, "half of this line is cut"),
                     (30, H + 40, 11, "this line is lost"),
                     (30, 5, 11, "this line is cut at the top")]:
            page = deck([(30, 100, 11, "control"), line])[0]
            self.assertIn("edge-overflow", checks(cd.check_page(page, 2)), line)

    def test_text_outside_the_page_that_a_clip_path_hides(self):
        """A map, or a zoom lens, on a grey slide with black and with white text."""
        width, height = 453.54, 255.12      # the edge does not fall between two pixels
        for color in (b"0 g", b"1 g"):
            for clip, lost in ((b"", True), (b"40 60 200 100 re W n", False)):
                for x, y in ((W + 40, 100), (W - 20, 100), (100, H + 40), (100, -40),
                             (-40, 100), (100, -3)):
                    page = fitz.open().new_page(width=width, height=height)
                    page.insert_text((30, 130), "control", fontname="helv")
                    add_content(page, b".3 g 0 0 %f %f re f %s q %s BT /helv 11 Tf %d %d Td "
                                b"(Harbour town) Tj ET Q" % (width, height, color, clip, x, y))
                    page = fitz.open("pdf", page.parent.tobytes())[0]
                    self.assertEqual(bool(cd.off_page(page)), lost, (color, clip, x, y))

    def test_footer_on_the_paper_edge_and_parked_text_are_fine(self):
        page = deck([(30, 100, 11, "control"), (300, H - 0.2, 8, "a footer"),
                     (30, 9000, 11, "parked by an overlay")])[0]
        self.assertNotIn("edge-overflow", checks(cd.check_page(page, 2)))

    def test_only_text_past_the_edge_blocks(self):
        for fill, expected in ((False, True), (True, False)):
            doc = fitz.open()
            page = doc.new_page(width=W, height=H)
            if fill:
                page.draw_circle((W - 10, H - 10), 60, color=None, fill=(.5, 0, 0))
            else:
                page.draw_line((30, 180), (W + 40, 180), color=(0, 0, 0))
            page = fitz.open("pdf", doc.tobytes())[0]
            self.assertEqual(bool(cd.figures_off_page(page)), expected)
            self.assertFalse(cd.off_page(page))
        self.assertTrue(cd.off_page(deck([(W - 40, 100, 11, "A sentence cut off")])[0]))

    def test_a_pdf_figure_that_the_paper_cuts(self):
        """The labels of its axis are lost. A plot that fills the slide as a
        background, or of which a part is trimmed off, loses nothing."""
        def found(box):
            page = draw([(box, "plot", "Riders"), (30, 30, 11, "control")])[0]
            return [f["detail"].split(":")[0] for f in cd.check_page(page, 2)
                    if f["check"] == "edge-overflow"]
        self.assertEqual(found((30, 60, 420, 220)), [])
        self.assertEqual(found((-210, 60, 240, 220)), ["text lies outside the page (left edge)"])
        self.assertEqual(found((-170, 60, 280, 220)), ["text is cut (left edge)"])
        self.assertEqual(found((-400, -5, W + 10, H + 5)), [])
        self.assertIn("edge-overflow", cd.HARD_BLOCKERS)
        page = deck([(30, 30, 11, "control")])[0]
        page.show_pdf_page(fitz.Rect(20, 60, 420, 220), draw([(100, 100, 11, "Riders")]), 0,
                           keep_proportion=False, clip=fitz.Rect(W / 2, 0, W, H))
        page = fitz.open("pdf", page.parent.tobytes())[0]
        self.assertLess(min(l["bbox"].x0 for l in cd.all_lines(page)), -100)
        self.assertNotIn("edge-overflow", checks(cd.check_page(page, 2)))

    def test_unfilled_template_prompts_are_read_from_the_templates(self):
        self.assertTrue(cd.template_prompts())
        # A PDF may hold "ffi" as one character.
        self.assertEqual(cd._prompt_key("[One shared a\ufb03liation]"),
                         cd._prompt_key("[One shared affiliation]"))

    def prompts(self, pno, *lines):
        page = deck([(30, 60 + 20 * k, 11, text) for k, text in enumerate(lines)])[0]
        return checks(cd.check_visible_words(page, pno, True))

    def test_an_authors_own_brackets_are_no_placeholder(self):
        """A starter types \\begin{proposition}[Proposition 1] or the like."""
        for pno in (1, 2):
            self.assertEqual(self.prompts(pno, "Buses run late [Proposition 1]"), [])
            self.assertEqual(self.prompts(pno, "[Case 1] Few buses", "[Case 2] No buses"), [])
        # One short prompt may be the author's text; two, or a longer one, not.
        short = sorted(f"[{key}]" for key in cd.template_prompts() if key.count(" ") < 2)
        self.assertIn("[outcome]", short)
        for prompt in short:
            self.assertEqual(self.prompts(2, prompt), ["todo-placeholder"], prompt)
        self.assertEqual(self.prompts(2, *short[:2]), ["placeholder-text"])
        self.assertEqual(self.prompts(2, "[The main result as a finding]"),
                         ["placeholder-text"])

    def test_credit_for_another_papers_exhibit_is_no_pointer(self):
        for line in ("Source: Smith (2019), Figure 3", "(Smith et al. 2019, Table 2)",
                     "Fares by town, from Table 2 in Smith and Jones (2019)"):
            self.assertEqual(self.prompts(2, line), [], line)
        for line in ("Table 5 (2010-2019 sample)", "See Table 5 (2008 excluded)",
                     "Table 5: fares by year (2015 = 100)", "Fares rise, see Table 5"):
            self.assertEqual(self.prompts(2, line), ["pointer-text"], line)

    def test_every_prompt_of_the_title_page_blocks(self):
        for name in ("Authors", "Presenter", "Coauthors", "Discussant", "Affiliation",
                     "Conference", "Venue", "Month Year"):
            self.assertEqual(self.prompts(1, "Bus fares", f"[{name}]"),
                             ["placeholder-text"], name)

    def test_text_over_text_but_not_two_close_lines(self):
        over = deck([(30, 100, 11, "The first sentence is here"),
                     (30, 104, 11, "The second sentence is here")])[0]
        close = deck([(30, 100, 11, "The first sentence is here"),
                      (30, 111, 11, "The second sentence is here")])[0]
        self.assertTrue(cd.text_overlaps(over))
        self.assertFalse(cd.text_overlaps(close))

    def test_sub_and_superscripts_are_no_text_over_text(self):
        """They come back as two lines, "Riders park" and "near"."""
        word = (30, 100, 11, "Riders")
        scripts = [(63, 96, 7, "park"), (63, 102.5, 7, "near")]
        self.assertEqual(cd.text_overlaps(draw([word, *scripts])[0]), [])
        # Poor man's bold: the same letters twice.
        self.assertEqual(cd.text_overlaps(draw([word, (30.3, 100.3, 11, "Riders ")])[0]), [])

    def test_a_table_column_of_single_letters_over_the_next_column(self):
        """Each cell is a line of its own; one letter alone may be an index."""
        beside = [(100, 100, 11, "All towns have buses"), (100, 113, 11, "and some have trams")]
        cells = [(103, 103, 11, "N"), (103, 116, 11, "Y")]
        self.assertEqual(len(cd.text_overlaps(draw([*beside, *cells])[0])), 2)
        self.assertEqual(cd.text_overlaps(draw([*beside, cells[0]])[0]), [])
        indices = [(*cell, "math") for cell in cells]
        self.assertEqual(cd.text_overlaps(draw([*beside, *indices])[0]), [])

    def test_a_label_of_opacity_0_is_not_there(self):
        """TikZ styles such as "visible on=<2>" hide a node in this way."""
        def found(opacity, y, stream=b""):
            page = deck([(100, 100, 11, "Riders by town")])[0]
            page.insert_text((100, y), "Fares by street", fontsize=11, fill_opacity=opacity)
            add_content(page, stream)
            page = fitz.open("pdf", page.parent.tobytes())[0]
            return cd.text_overlaps(page) + [
                line for line, lost, _ in cd.covered_text(page) if lost]
        bar = b"0 0 1 rg 95 %d 90 12 re f" % (H - 162)
        for y, stream in ((100, b""), (160, bar)):
            self.assertEqual(len(found(1, y, stream)), 1)
            self.assertEqual(found(0, y, stream), [])

    def test_a_wide_hat_and_a_halo_are_no_text_over_text(self):
        page = deck([(100, 100, 11, "ATT (g, t)")])[0]     # \\210 is U+02C6, a hat
        add_content(page, b"BT /helv 11 Tf 102 %d Td (\\210 \\210 \\210) Tj ET" % (H - 101))
        page = fitz.open("pdf", page.parent.tobytes())[0]
        self.assertIn("\u02c6", page.get_text())
        self.assertEqual(cd.text_overlaps(page), [])
        # \\contour prints a word many times around itself.
        halo = [(100 + 1.4 * x, 100 + 1.4 * y, 11, "Riders") for x in (-1, 0, 1)
                for y in (-1, 0, 1)]
        self.assertEqual(cd.text_overlaps(draw([*halo, (100, 100, 11, "Riders ")])[0]), [])

    def test_something_drawn_over_a_part_of_a_line(self):
        text = "Percent of buses, by town"

        def found(*steps):
            return cd.partly_hidden(draw(steps)[0])
        line, low = (30, 50, 10, text), (20, 47, 300, 200)
        for kind in ("photo", "bar", "plot"):
            self.assertEqual(found(line, (low, kind)), [text], kind)
            self.assertEqual(found((low, kind), line), [], kind)
            self.assertEqual(found(line, ((20, 53, 300, 200), kind)), [], kind)
            # The whole line is replaced on a click.
            self.assertEqual(found(line, ((20, 30, 300, 200), kind)), [], kind)

    def test_a_transparent_picture_hides_nothing(self):
        doc = fitz.open()
        page = doc.new_page(width=W, height=H)
        page.insert_text((30, 50), "Percent of buses, by town", fontsize=10)
        picture = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 40, 20), True)
        picture.clear_with(0)
        picture.set_alpha(bytes(800))
        page.insert_image(fitz.Rect(20, 47, 300, 200), pixmap=picture, keep_proportion=False)
        page = fitz.open("pdf", doc.tobytes())[0]
        self.assertEqual(cd.partly_hidden(page), [])
        self.assertEqual([lost for _, lost, _ in cd.covered_text(page)], [0])

    def test_the_boxes_of_bitmaps_and_pdf_figures(self):
        page = draw([((40, 60, 140, 110), "plot"), ((200, 60, 300, 120), "photo"),
                     ((10, 200, 100, 210), "bar")])[0]
        self.assertEqual(sorted(tuple(map(round, box)) for _, box in cd.figure_boxes(page)),
                         [(40, 60, 140, 110), (200, 60, 300, 120)])

    def test_the_labels_of_a_figure_whose_font_has_no_name(self):
        """Ghostscript leaves the Type 3 fonts of matplotlib without a name."""
        plot = deck([(20, 40, 10, "unused")])
        font, glyph = plot.get_new_xref(), plot.get_new_xref()
        plot.update_object(glyph, "<<>>")
        plot.update_stream(glyph, b"900 0 0 0 750 750 d1 0 0 750 750 re f")
        plot.update_object(font, (
            "<</Type/Font/Subtype/Type3/FontBBox[0 0 750 750]/FontMatrix[.001 0 0 .001 0 0]"
            f"/CharProcs<</a {glyph} 0 R/b {glyph} 0 R>>/Encoding<</Differences[97/a/b]>>"
            "/FirstChar 97/LastChar 98/Widths[900 900]/Resources<<>>>>"))
        plot.xref_set_key(plot[0].xref, "Resources", f"<</Font<</R13 {font} 0 R>>>>")
        plot.update_stream(plot[0].get_contents()[0], b"BT /R13 9 Tf 40 100 Td (abba) Tj ET")
        slide = deck([(30, 30, 11, "Riders by town")])
        slide[0].show_pdf_page(fitz.Rect(100, 60, 400, 240), plot)
        slide = fitz.open("pdf", slide.tobytes())
        self.assertEqual({l["text"].strip(): l["figure"] for l in cd.all_lines(slide[0])},
                         {"Riders by town": False, "abba": True})

    def test_wrap_by_tex_but_not_by_the_author(self):
        marker = (30, 100, 11, "1.")
        tex_break = deck([marker, (43, 100, 10, "words " * 13 + "words"),
                          (43, 113, 10, "alone here")])[0]
        author = deck([marker, (43, 100, 10, "A short point"),
                       (43, 113, 10, "and its second line")])[0]
        self.assertTrue(cd.bullet_wraps(tex_break, cd.body_lines(tex_break)))
        self.assertFalse(cd.bullet_wraps(author, cd.body_lines(author)))

    def test_only_a_bad_wrap_is_a_prompt(self):
        full = "words " * 13 + "words"
        def found(*rest, first=full, x=43):
            lines = [(x - 13, 100, 11, "1."), (x, 100, 10, first)]
            lines += [(x, 113 + 13 * k, 10, text) for k, text in enumerate(rest)]
            return "wrapped-bullet" in checks(cd.check_page(deck(lines)[0], 2))
        self.assertTrue(found("alone here"))
        self.assertTrue(found(full, "and a third line of text"))
        self.assertFalse(found("a second line that is well filled"))
        # Text in a column beside a figure wraps at every item.
        narrow = [(290, 100, 11, "1."), (303, 100, 10, "words " * 4 + "words"),
                  (303, 113, 10, "alone here")]
        self.assertNotIn("wrapped-bullet", checks(cd.check_page(deck(narrow)[0], 2)))

    def test_density_counts_one_list_not_two(self):
        items = [(30, 60 + 14 * k, 11, f"{k + 1}. Point number") for k in range(7)]
        self.assertIn("density", checks(cd.check_page(deck(items)[0], 2)))
        split = [(x, y + (20 if k > 3 else 0), s, t)
                 for k, (x, y, s, t) in enumerate(items)]
        split.append((20, 60 + 14 * 4 + 5, 11, "A second heading"))
        self.assertNotIn("density", checks(cd.check_page(deck(split)[0], 2)))

    def test_doubled_word_and_allowed_doubles(self):
        page = deck([(30, 100, 11, "Rents rise when when the tax comes"),
                     (30, 130, 11, "We know that that tax is small")])[0]
        self.assertEqual(checks(cd.check_page(page, 2)).count("doubled-word"), 1)

    def test_small_text_scales_with_the_page(self):
        note = "This note is long enough to count as text that people read"
        page = deck([(30, 100, 11, "control"), (30, 150, 5, note)])[0]
        self.assertIn("small-text", checks(cd.check_page(page, 2)))
        doc = fitz.open()
        doc.new_page(width=2 * W, height=2 * H).insert_text(
            (60, 300), note, fontsize=10)
        page = fitz.open("pdf", doc.tobytes())[0]
        self.assertIn("small-text", checks(cd.check_page(page, 2)))

    def test_visible_placeholder_and_pointer(self):
        page = deck([(30, 100, 11, "[Placeholder - no matching material]"),
                     (30, 130, 11, "Estimates as in Table 3, column 2")])[0]
        self.assertEqual(set(checks(cd.check_visible_words(page, 1, True))),
                         {"placeholder-text", "pointer-text"})
        page = deck([(30, 100, 11, "Theorem 1 holds on [0, 1] in 2020"),
                     (30, 130, 11, "Tables turn when figures change")])[0]
        self.assertEqual(cd.check_visible_words(page, 1, True), [])


class DeckTest(unittest.TestCase):
    TITLE = (30, 22, 14.3)

    def slides(self, doc):
        return cd.pdf_frames(doc)

    def test_pages_of_one_slide_share_counter_and_title(self):
        doc = deck([(*self.TITLE, "One"), (400, 250, 8, "1 / 2")],
                   [(*self.TITLE, "One"), (400, 250, 8, "1 / 2")],
                   [(*self.TITLE, "Two"), (400, 250, 8, "2 / 2")])
        found = [(s["first"], s["last"], s["number"]) for s in self.slides(doc)]
        self.assertEqual(found, [(1, 2, "1"), (3, 3, "2")])

    def test_a_lone_number_in_the_footer_must_count_the_slides(self):
        def numbers(*feet):
            return cd.printed_numbers(deck(*(
                [(30, 100, 11, "control"), (380, 250, 8, foot)] for foot in feet)))
        self.assertEqual(numbers("1", "2", "3", "A1", "A 2"), ["1", "2", "3", "A1", "A2"])
        self.assertEqual(numbers("3 of 9", "4 / 9"), ["3", "4"])
        self.assertEqual(numbers("A1 / A17", "A2/A17", "A3 of A17"), ["A1", "A2", "A3"])
        self.assertEqual(numbers(*["Seminar, March 12"] * 4), [None] * 4)
        # A date is no "n / m".
        for date in ("12/25/2030", "5/2030", "5/12", "2030/5/12"):
            self.assertEqual(numbers(*(f"{date}  {n}" for n in range(1, 5))),
                             ["1", "2", "3", "4"], date)
        self.assertEqual(numbers(*(f"5/12  {n} / 4" for n in range(1, 5))),
                         ["1", "2", "3", "4"])

    def test_low_contrast_and_shrunk_title(self):
        pages = [[(*self.TITLE, f"Title number {k}"),
                  (30, 100, 11, "Ordinary words on this slide")]
                 for k in range(5)]
        pages[3][0] = (30, 22, 12.0, "A title that was made smaller")
        pages[4].append((30, 130, 11, "nearly invisible", (.8, .8, .8)))
        doc = deck(*pages)
        found = cd.check_deck_level(doc, self.slides(doc))
        self.assertEqual({(f["check"], f["page"]) for f in found},
                         {("shrunk-text", 4), ("low-contrast", 5)})

    def test_frames_match_in_spite_of_lost_and_automatic_slides(self):
        src = tex.frames(
            r"\begin{document}\begin{frame}[label=a:b]{Lost words}\end{frame}"
            r"\begin{frame}{Wage setting}\end{frame}"
            r"\begin{frame}{Long proof}\end{frame}"
            r"\begin{frame}{$x=y$}\end{frame}")
        shown = [{"first": k, "last": k, "title": t} for k, t in
                 enumerate(["Outline", "Wage setting", "x = y"], start=1)]
        self.assertEqual(cd.match_frames(src, shown), [None, 1, None, 2])

    def link_deck(self, back_to):
        doc = fitz.open()
        for name, foot in (("One", "1 / 2"), ("Two", "2 / 2"), ("Backup", "A1")):
            page = doc.new_page(width=W, height=H)
            page.insert_text(self.TITLE[:2], name, fontsize=14.3)
            page.insert_text((400, 250), foot, fontsize=8)
        for page, target in ((0, 2), (2, back_to)):
            doc[page].insert_link({"kind": fitz.LINK_GOTO, "page": target,
                                   "from": fitz.Rect(30, 200, 80, 212),
                                   "to": fitz.Point(0, 0)})
        return fitz.open("pdf", doc.tobytes())

    def button_deck(self, *area, pages=1, below=""):
        """A "Back" button in the footer whose clickable area is ``area``."""
        doc = fitz.open()
        for _ in range(pages):
            page = doc.new_page(width=W, height=H)
            page.insert_text((330, 240), "Back", fontsize=8)
            if below:
                page.insert_text((335, 244), below, fontsize=8)
        for page in doc:
            page.insert_link({"kind": fitz.LINK_GOTO, "page": 0, "to": fitz.Point(0, 0),
                              "from": fitz.Rect(326, area[0], 356, area[1])})
        return fitz.open("pdf", doc.tobytes())

    def test_a_clickable_area_that_misses_its_label(self):
        # \smash around the link leaves an area of 2pt on the baseline.
        for area, expected in (((229, 244), []), ((233, 241), []),
                               ((239, 241), ["link-area"]), ((224, 235), ["link-area"])):
            found = cd.check_nav_overlap(self.button_deck(*area)[0], 1)
            self.assertEqual(checks(found), expected, area)
        found = cd.check_nav_overlap(self.button_deck(239, 241)[0], 1)[0]
        self.assertIn("'Back': the clickable area is 2.0pt high", found["detail"])
        # Other text under the button is still a fault, also with a flat area.
        for area in ((229, 244), (239, 241)):
            doc = self.button_deck(*area, below="A. Author")
            self.assertIn("nav-footer-overlap", checks(cd.check_nav_overlap(doc[0], 1)))

    def test_a_link_in_a_sentence_is_no_button_over_text(self):
        doc = fitz.open()
        page = doc.new_page(width=W, height=H)
        page.insert_text((30, 235), "The result holds in the longer sample of towns", fontsize=11)
        word = page.search_for("longer sample")[0]
        page.insert_link({"kind": fitz.LINK_GOTO, "page": 0, "to": fitz.Point(0, 0),
                          "from": word + (-1, -1, 1, 1)})
        page = fitz.open("pdf", doc.tobytes())[0]
        self.assertEqual(cd.check_nav_overlap(page, 1), [])
        # A button that reaches into the word beside it is a fault.
        doc[0].delete_link(doc[0].first_link)
        doc[0].insert_link({"kind": fitz.LINK_GOTO, "page": 0, "to": fitz.Point(0, 0),
                            "from": word + (-1, -1, 6, 1)})
        page = fitz.open("pdf", doc.tobytes())[0]
        self.assertEqual(checks(cd.check_nav_overlap(page, 1)), ["nav-footer-overlap"])

    def covering_button(self, y, up=9):
        """A button with its text at ``y`` over a line whose baseline is at 235;
        its clickable area starts ``up`` points above that text."""
        doc = fitz.open()
        page = doc.new_page(width=W, height=H)
        page.insert_text((30, 235), "This line runs to the lower right corner of the "
                         "slide, where a button sits", fontsize=11)
        page.insert_text((250, y), "Long appendix button", fontsize=8)
        page.insert_link({"kind": fitz.LINK_GOTO, "page": 0, "to": fitz.Point(0, 0),
                          "from": fitz.Rect(246, y - up, 334, y + 3)})
        return fitz.open("pdf", doc.tobytes())

    def test_a_button_that_covers_whole_words(self):
        for y in (232, 235, 238):
            self.assertEqual(checks(cd.check_nav_overlap(self.covering_button(y)[0], 1)),
                             ["nav-footer-overlap"], y)

    def test_a_line_that_comes_back_word_by_word(self):
        """The findings do not depend on how PyMuPDF cuts a line into spans. A word
        under the button, nearer to the middle of its area, is not its label."""
        def found(*place):
            return cd.check_nav_overlap(self.covering_button(*place)[0], 1)
        for place in ((232, 9), (235, 9), (235, 11), (238, 9), (238, 13)):
            whole = found(*place)
            self.assertEqual(checks(whole), ["nav-footer-overlap"], place)
            with split_spans():
                self.assertEqual(found(*place), whole, place)
        # Words without space characters; the last two are blue.
        page = deck([(30, 100, 11, "control")])[0]
        add_content(page, b"BT /helv 11 Tf 30 60 Td [(Fares) -300 (fell) -300 (at) -300 "
                    b"(night)] TJ 0 0 1 rg [-300 (in) -300 (town)] TJ ET")
        pdf = page.parent.tobytes()
        for context in (contextlib.nullcontext(), split_spans()):
            with context:
                line = cd.all_lines(fitz.open("pdf", pdf)[0])[1]
            self.assertEqual([s["text"].strip() for s in line["spans"]],
                             ["Fares fell at night", "in town"])

    def test_link_names_with_accents(self):
        """TeX writes the name in UTF-8, in the link and in the list of targets."""
        doc = self.link_deck(0)
        name = "caf\u00e9".encode("utf-8")
        names = doc.get_new_xref()
        doc.update_object(names, f"<</Names[<{name.hex()}> [{doc.page_xref(2)} 0 R /XYZ 0 0 0]]>>")
        doc.xref_set_key(doc.pdf_catalog(), "Names", f"<</Dests {names} 0 R>>")
        link = doc[0].first_link.xref

        def found(target):
            doc.xref_set_key(link, "Dest", "null")
            doc.xref_set_key(link, "A", f"<</S/GoTo/D<{target.hex()}>>>")
            shown = fitz.open("pdf", doc.tobytes())
            return [f for f in cd.check_links(shown, self.slides(shown), None)
                    if f["check"] == "dead-link"]
        self.assertEqual(found(name), [])
        gone = found("caff\u00e8".encode("utf-8"))
        self.assertEqual(len(gone), 1)
        self.assertIn("'caff\u00e8'", gone[0]["detail"])

    def test_one_line_for_one_cause(self):
        doc = self.button_deck(229, 244, pages=3, below="A. Author")
        for args, lines in ((), 1), (("--all",), 3):
            out = [l for l in report(doc, *args).splitlines() if "[nav-footer" in l]
            self.assertEqual(len(out), lines, out)
        self.assertIn("(p1, p2, p3)", report(doc))

    def test_bold_greek_that_the_font_lacks(self):
        def found(body, *shown, commands="\\newcommand{\\vc}[1]{\\mathbf{#1}}"):
            doc = fitz.open()
            page = doc.new_page(width=W, height=H)
            for k, (text, font) in enumerate(shown):
                page.insert_text((30, 60 + 20 * k), text, fontsize=11, fontname=font)
            doc = fitz.open("pdf", doc.tobytes())
            return [f["detail"].split(":")[0] for f in cd.check_greek(
                body, cd.greek_commands(commands), doc, {"first": 1, "last": 1})]
        wrong = [("The share", "helv"), ("ff", "hebo")]
        self.assertEqual(found(r"The share $\mathbf{\alpha}_i$", *wrong),
                         [r"\mathbf{\alpha} prints 'ff'"])
        self.assertEqual(found(r"The share $\vc{\alpha}$", *wrong),
                         [r"\vc{\alpha} prints 'ff'"])
        # The letter is there, or the source has no such command, or the
        # letters belong to a word.
        self.assertEqual(found(r"$\mathbf{\alpha}$", ("The share a", "helv")), [])
        self.assertEqual(found(r"$\bm{\alpha}$ and $\mathbf{X}$", *wrong), [])
        self.assertEqual(found(r"$\mathbf{\alpha}$", ("The offer", "hebo")), [])
        # Dashes and quotes stand on many slides.
        self.assertEqual(found(r"$\mathbf{\mu}$", ("\u2013", "hebo")), [])

    def test_bold_greek_is_found_from_the_source(self):
        doc = fitz.open()
        page = doc.new_page(width=W, height=H)
        page.insert_text(self.TITLE[:2], "Shares", fontsize=14.3)
        page.insert_text((30, 90), "ff", fontsize=11, fontname="hebo")
        source = ("\\documentclass{beamer}\\newcommand{\\shares}{\\mathbf{\\alpha}}\n"
                  "\\begin{document}\\begin{frame}{Shares}$\\shares$\\end{frame}"
                  "\\end{document}\n")
        self.assertIn("[missing-glyph]", report(doc, source=source))
        self.assertNotIn("[missing-glyph]", report(
            doc, source=source.replace("mathbf", "bm")))

    def test_backup_must_return_to_where_it_was_opened(self):
        for back_to, expected in ((0, []), (1, ["back-mismatch"])):
            doc = self.link_deck(back_to)
            found = cd.check_links(doc, self.slides(doc), None)
            self.assertEqual(checks(found), expected)


class FrameTest(unittest.TestCase):
    def frame(self, body, title="A topic"):
        src = (r"\begin{document}\begin{frame}{" + title + "}" + body
               + r"\end{frame}\end{document}")
        return [c for c, _ in cd.check_frame(tex.frames(src)[0],
                                             {"includegraphics"})]

    def test_one_closing_arrow_is_fine(self):
        one = r"\begin{itemize}\item a\item[$\Rightarrow$] b\end{itemize}"
        two = one.replace(r"\item a", r"\item[$\to$] a")
        self.assertNotIn("arrow-bullet", self.frame(one))
        self.assertIn("arrow-bullet", self.frame(two))

    def test_reading_may_stand_anywhere_beside_the_exhibit(self):
        picture = r"\includegraphics{x.pdf}"
        self.assertIn("exhibit-reading", self.frame(picture))
        self.assertIn("exhibit-reading",
                      self.frame(picture + "\nSource: survey of many firms\n"))
        for body in (picture + "\nRents rise in every city\n",
                     "Rents rise in every city\n\n" + picture):
            self.assertNotIn("exhibit-reading", self.frame(body))
        self.assertNotIn("exhibit-reading", self.frame(
            picture, "Rents rise in every city after the tax reform"))

    def test_skip_inside_a_paragraph(self):
        def found(body):
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder, "d.tex")
                path.write_text("\\begin{document}\n" + body)
                return len(cd.skips_in_paragraph(path))
        self.assertEqual(found("Rents rise.\n\\bigskip\nQuantities fall.\n"), 1)
        self.assertEqual(found("Rents rise.\n% note\n\\bigskip\nQuantities.\n"), 1)
        for fine in ("Rents rise.\n\n\\bigskip\nQuantities fall.\n",
                     "Rents rise.\\\\[1ex]\n\\bigskip\nQuantities fall.\n",
                     "Rents rise.\n\\bigskip\n\n\\begin{tabular}{l}x\n"):
            self.assertEqual(found(fine), 0, fine)


class LogTest(unittest.TestCase):
    LOG = "Overfull \\hbox (15.2pt too wide) detected at line 48\n[]\n []\n\n"
    PLAIN = (30, 100, 11, "Buses run every ten minutes")

    def box(self, *steps, kind="hbox"):
        """What the box means on a page with these steps: (check, reason)."""
        found = cd.check_log(self.LOG.replace("hbox", kind) + "[1]\n", draw(steps))
        return (found[0]["check"], found[0]["detail"].split(": ")[-1]) if found else None

    def test_a_box_matters_when_the_page_shows_it(self):
        self.assertIsNone(self.box(self.PLAIN))
        close = (3, 130, 11, "Close to the edge")
        self.assertEqual(self.box(self.PLAIN, close),
                         ("overfull-minor", "'Close to the edge' comes close to the edge"))
        self.assertIsNone(self.box(self.PLAIN, close, kind="vbox"))
        self.assertEqual(self.box((30, H + 4, 11, "half of this line is cut"))[0], "overfull")
        # Without the PDF nothing shows that it is harmless.
        self.assertEqual(checks(cd.check_log(self.LOG + "[1]\n")), ["overfull"])

    def test_a_box_whose_page_shows_covered_text_blocks(self):
        """A footer bar over the last line; a column of a table under a figure."""
        bar = ((0, 240, W, H), "bar")
        self.assertEqual(
            self.box(self.PLAIN, (30, 245, 11, "Fares fell last"), bar, kind="vbox"),
            ("overfull", "'Fares fell last' is covered by something drawn over it"))
        # A footer that stands on every slide.
        doc = draw(*([(30, 100, 11, f"Buses in town {k}"), bar, (30, 251, 8, "Bus talk")]
                     for k in "abcd"))
        self.assertEqual(cd.check_log(self.LOG.replace("hbox", "vbox") + "[2]\n", doc), [])
        table = [(30, 80, 10, "Town"), (150, 80, 10, "Riders"), (30, 95, 10, "Northam"),
                 (150, 95, 10, "4120")]
        for kind in ("photo", "bar", "plot"):
            self.assertEqual(self.box(*table, ((140, 60, 400, 200), kind))[0], "overfull", kind)
            self.assertIsNone(self.box(*table, ((220, 60, 400, 200), kind)), kind)

    def test_a_picture_much_larger_than_the_page(self):
        """A tall picture at the full text width; a wide one that starts below the title."""
        for box in ((30, 40, 420, 560), (-22, 40, W + 22, 340)):
            self.assertEqual(self.box((30, 25, 11, "Riders"), (box, "photo")),
                             ("overfull", "a picture or drawing passes the bottom edge"), box)
        self.assertIsNone(self.box(((-2, -40, W + 2, H + 40), "photo"), self.PLAIN))

    def test_a_picture_that_is_wholly_off_the_page(self):
        beside, half = (W + 10, 60, W + 190, 160), (W - 30, 60, W + 60, 160)
        lost = ("overfull", "a picture or drawing passes the right edge")
        for kind in ("photo", "plot", "line", "bar"):
            self.assertEqual(self.box(self.PLAIN, (beside, kind)), lost, kind)
        # A coloured area may run off the page on purpose; Beamer parks what an
        # overlay hides far away; nobody sees a white area.
        self.assertEqual(self.box(self.PLAIN, (half, "bar"))[0], "overfull-minor")
        self.assertIsNone(self.box(self.PLAIN, ((3 * W, 60, 3 * W + 90, 160), "photo")))
        self.assertNotEqual(self.box(self.PLAIN, (beside, "white"))[0], "overfull")

    def test_the_hidden_half_of_a_trimmed_figure(self):
        """The left bitmap of a PDF figure, of which the slide shows the right half."""
        figure = draw([((0, 0, 0.4 * W, H), "photo"), ((0.6 * W, 0, W, H), "photo", 220)])
        doc = draw([self.PLAIN])
        doc[0].show_pdf_page(fitz.Rect(20, 120, 420, 220), figure, 0, keep_proportion=False,
                             clip=fitz.Rect(W / 2, 0, W, H))
        doc = fitz.open("pdf", doc.tobytes())
        self.assertLess(min(i["bbox"][0] for i in doc[0].get_image_info()), -300)
        self.assertEqual(cd.check_log(self.LOG + "[1]\n", doc), [])

    def test_pictures_cut_at_the_same_place_on_several_slides(self):
        def found(*shades):
            box = (30, 60, W + 40, 200)
            doc = draw([self.PLAIN], *([(box, "photo", shade)] for shade in shades), [self.PLAIN])
            log = "[1]\n" + "".join(self.LOG.replace("48", str(n)) + f"[{n}]\n"
                                    for n in range(2, len(shades) + 2))
            return checks(cd.check_log(log, doc))
        self.assertEqual(found(150, 170, 200, 230), ["overfull"] * 4)
        # The same picture on most slides belongs to the theme.
        self.assertEqual(found(200, 200, 200, 200), ["overfull-minor"] * 4)

    def test_a_picture_that_also_stands_on_a_slide_without_a_box(self):
        """A strip at the edge of some slides is not what the box is about."""
        strip, cut = ((W - 60, 40, W + 20, 220), "photo"), ((30, 60, W + 40, 200), "photo")
        doc = draw([strip], [strip], *([self.PLAIN] for _ in range(6)), [cut], [cut])
        log = f"{self.LOG}[1]\n" + "".join(f"[{n}]\n" for n in range(2, 9)) \
            + "".join(self.LOG.replace("48", str(n)) + f"[{n}]\n" for n in (9, 10))
        self.assertEqual([(f["check"], f["page"]) for f in cd.check_log(log, doc)],
                         [("overfull-minor", 1), ("overfull", 9), ("overfull", 10)])

    def test_silence_only_when_formulas_and_wide_boxes_are_clear(self):
        word = (100, 100, 11, "Riders by town")
        self.assertEqual(self.box(word, (103, 103, 11, "x", "math")),
                         ("overfull-minor", "'Riders by town' touches 'x'"))
        self.assertIsNone(self.box(word, (103, 118, 11, "x", "math")))
        for kind, size, prompt in (("hbox", "27.0", False), ("hbox", "52.1", True),
                                   ("vbox", "52.1", False)):
            log = self.LOG.replace("15.2", size).replace("hbox", kind)
            found = cd.check_log(f"{log}[1]\n", draw([word]))
            self.assertEqual([(f["check"], f["page"]) for f in found],
                             [("overfull-minor", 1)] if prompt else [], (kind, size))
            self.assertTrue(not prompt or "so wide a box leaves its column" in found[0]["detail"])

    def test_a_table_or_an_equation_over_the_next_column(self):
        """A maths font, for the stars or the letters, is no excuse."""
        over = (120, 100, 10, "Buses run late in winter")
        cells = [(105, 97, 10, "0.0312"), (136, 93, 7, "**", "math")]
        equation = (30, 103, 11, "log y = a + beta x + gamma z", "math")
        for steps in (cells, [equation]):
            check, reason = self.box(*steps, over)
            self.assertEqual(check, "overfull", steps)
            self.assertIn("is printed over", reason)
            apart = [(x, y - 30, *rest) for x, y, *rest in steps]
            self.assertIsNone(self.box(*apart, over), steps)

    def test_the_footer_bar_after_a_matplotlib_figure(self):
        """A space in a Type 3 font fills a path without content, which PyMuPDF
        leaves out when it numbers the drawings."""
        doc = draw([self.PLAIN, (30, 245, 11, "Fares fell last"), ((0, 240, W, H), "bar")])
        add_content(doc[0], b"f " * 9, first=True)
        found = cd.check_log(self.LOG + "[1]\n", fitz.open("pdf", doc.tobytes()))
        self.assertEqual(checks(found), ["overfull"])
        self.assertIn("'Fares fell last' is covered", found[0]["detail"])

    def test_a_label_painted_over_in_a_picture(self):
        paper = ((0, 0, W, H), "white")          # Beamer draws the background too
        figure = ((40, 60, 240, 160), "plot", "Riders by town")
        new = (90, 74, 10, "Riders by bus stop")

        def found(*steps):
            result = self.box(paper, (30, 25, 11, "Riders"), figure, *steps)
            return result and result[0]
        over = ((40, 60, 240, 80), "white")
        self.assertNotEqual(found(over, new), "overfull")
        self.assertEqual(found(((40, 60, 240, 71), "white")), "overfull")
        # Another picture that hides the label did not paint it over.
        self.assertEqual(found(((90, 50, 290, 150), "plot")), "overfull")

    def test_a_line_replaced_on_a_click(self):
        paper, title = ((0, 0, W, H), "white"), (30, 22, 14.3, "Bus fares")
        old, new = (30, 100, 11, "Fares fell in the first year"), (34, 100, 11, "Fares rose")

        def found(*before, cover=(20, 85, 300, 115)):
            doc = draw([paper, title, *before], [paper, title, old, (cover, "white"), new])
            add_ball(doc[1])
            doc = fitz.open("pdf", doc.tobytes())
            return checks(cd.check_log(f"[1]\n{self.LOG}[2]\n", doc))
        self.assertEqual(found(old), ["overfull-minor"])
        self.assertEqual(found(old, cover=(20, 97, 300, 115)), ["overfull"])
        # Nobody has seen the line.
        self.assertEqual(found(), ["overfull"])
        self.assertEqual(found(old, ((20, 85, 300, 115), "white")), ["overfull"])

    def test_a_block_that_hides_a_table_column_on_a_click(self):
        cells = {90: ("2010", "2015", "2020"), 108: ("1.2", "1.6", "1.9"),
                 121: ("1.1", "1.3", "1.5")}
        rows = [((30, y, 230, y + 1), "line") for y in (78, 96, 128)] + [
            (x, y, 10, text) for y, row in cells.items() for x, text in zip((100, 150, 205), row)]
        block = ((200, 70, 420, 140), "bar")

        def found(size, cover, text=rows):
            log = f"[1]\n{self.LOG.replace('15.2', size)}[2]\n"
            return cd.check_log(log, draw(text, [*text, (cover, "bar")]))
        blocked = found("47.2", block[0])
        self.assertEqual(checks(blocked), ["overfull"])
        self.assertIn("is covered by something drawn over it", blocked[0]["detail"])
        # A callout over a table that sticks out by 5pt, or over a list, is meant.
        self.assertNotIn("overfull", checks(found("5.2", block[0])))
        self.assertNotIn("overfull", checks(found("47.2", (90, 100, 260, 126))))
        self.assertNotIn("overfull", checks(found("47.2", block[0], rows[3:])))

    def test_a_box_with_words_or_a_white_area_over_a_table(self):
        """A click brings the box, or takes the area away; the table is 9pt too wide."""
        rows = {70: ("Town", "2010", "2015", "2020"), 90: ("Northam", "41", "43", "47"),
                105: ("Easton", "12", "15", "19"), 120: ("Weston", "31", "36", "38"),
                135: ("Southam", "22", "24", "28")}
        table = [((30, y, 330, y + 1), "line") for y in (58, 76, 142)] + [
            (x, y, 10, text) for y, row in rows.items()
            for x, text in zip((36, 150, 210, 270), row)]
        # It hides a part of the letters of one row; its words stand on the next row.
        words = [((90, 101, 300, 128), "bar"), (130, 121, 11, "Fares fell most in small towns")]

        def found(*pages):
            log = "".join(f"{self.LOG.replace('15.2', '9.0')}[{n}]\n"
                          for n in range(1, len(pages) + 1))
            return checks(cd.check_log(log, draw(*pages)))
        self.assertEqual(found(table, table + words), ["overfull-minor"])
        self.assertEqual(found(table + words, table), ["overfull-minor"])
        self.assertEqual(found([*table, ((200, 40, 340, 160), "white")], table),
                         ["overfull-minor"])
        # No build shows the row, or letters peep out from under the white area.
        self.assertEqual(found(table + words, table + words), ["overfull"])
        self.assertEqual(found([*table, ((200, 40, 340, 102), "white")], table), ["overfull"])
        # A picture over the text beside it, also when a click brings it.
        for kind in ("photo", "plot"):
            picture = [*table, ((140, 101, 400, 200), kind)]
            for pages in ([picture], [table, picture], [picture, table]):
                self.assertEqual(found(*pages), ["overfull"], kind)
        # The second table runs off the paper.
        wide = [((30, 58, W + 20, 59), "line"), (36, 70, 10, "Town"), (W - 12, 70, 10, "2020")]
        self.assertEqual(found(table, wide), ["overfull"])

    def test_a_table_that_reaches_the_bullets_of_the_next_column(self):
        """A ball, or the ball of a number, is a small picture."""
        table = [((30, y, 230, y + 1), "line") for y in (70, 88, 130)] + [
            (x, y, 10, text) for y, row in ((82, ("Town", "Riders")), (102, ("Northam", "4120")),
                                            (118, ("Easton", "3075")))
            for x, text in zip((36, 170), row)]

        def item(x, *number):
            return [((x, 96, x + 6, 102), "plot"), (x + 12, 102, 10, "Fares fell in town"),
                    *((x + 1, 101, 5, text) for text in number)]
        meant = ("overfull-minor", "a table touches the bullets of the next column")
        self.assertEqual(self.box(*table, *item(226)), meant)
        self.assertEqual(self.box(*table, *item(226, "1")), meant)
        self.assertIsNone(self.box(*table, *item(238)))
        self.assertIsNone(self.box(*table, *item(226), kind="vbox"))
        # A single rule is no table, and a list may stand between two tables.
        self.assertIsNone(self.box(table[0], *item(226)))
        self.assertIsNone(self.box(table[0], table[2], *item(36)))

    def test_a_figure_that_runs_under_a_block(self):
        figure, reason = ((40, 60, 260, 200), "plot"), "a figure and a filled box overlap"
        for kind in ("plot", "photo"):
            self.assertEqual(self.box(self.PLAIN, ((40, 120, 260, 200), kind),
                                      ((180, 110, 430, 220), "bar")), ("overfull-minor", reason))
        # The coloured frame of a figure, a small label, two figures side by side.
        self.assertIsNone(self.box(self.PLAIN, ((30, 110, 270, 210), "bar"),
                                   ((40, 120, 260, 200), "plot")))
        for other in (((200, 190, 270, 205), "bar"), ((255, 60, 440, 200), "plot")):
            self.assertNotEqual((self.box(figure, other) or ("", ""))[1], reason)
        # The background of a figure is no block.
        self.assertEqual(self.box(figure, ((180, 60, 420, 200), "photo")),
                         ("overfull-minor", "two pictures overlap"))

    def test_a_box_that_may_do_harm_is_a_prompt(self):
        photo = ((40, 120, 240, 220), "photo")
        for steps, reason in (
                ([photo, ((230, 120, 400, 220), "plot")], "two pictures overlap"),
                ([photo, (30, 130, 11, "Riders by town")],
                 "'Riders by town' touches a picture or drawing"),
                ([(30, 130, 11, "Riders"), ((30, 129.7, 90, 160), "bar")],
                 "'Riders' touches something drawn over it")):
            self.assertEqual(self.box(self.PLAIN, *steps), ("overfull-minor", reason))
        self.assertEqual(
            self.box(self.PLAIN, (30, 249, 11, "The last line"), kind="vbox"),
            ("overfull-minor", "'The last line' stands at the foot of the page"))
        self.assertIsNone(self.box(self.PLAIN, photo, ((250, 120, 400, 220), "plot")))
        # The log names no page.
        found = cd.check_log(self.LOG, draw([self.PLAIN]))
        self.assertEqual([(f["check"], f["page"]) for f in found], [("overfull-minor", None)])

    def test_every_build_of_a_slide_is_looked_at(self):
        cut = ((300, 150, W + 60, 160), "line")
        doc = draw([self.PLAIN], [self.PLAIN], [self.PLAIN, cut])
        log = "".join(f"{self.LOG}[{n}]\n" for n in (1, 2, 3))
        found = cd.check_log(log, doc)
        self.assertEqual([(f["check"], f["page"]) for f in found], [("overfull", 3)])
        self.assertIn("passes the right edge", found[0]["detail"])

    def test_a_page_counter_that_starts_again(self):
        """The appendix starts at page 1: the log's [1] is the third page."""
        doc = draw([self.PLAIN], [self.PLAIN], [(400, 100, 11, "cut off at the edge")])
        found = cd.check_log(f"[1]\n[2]\n{self.LOG}[1]\n", doc)
        self.assertEqual([(f["check"], f["page"]) for f in found], [("overfull", 3)])

    def test_a_bar_of_the_theme_past_the_edge_is_no_fault(self):
        rule = ((200, 30, W + 30, 31), "line")
        doc = draw(*([(30, 100, 11, f"Buses in town {k}"), rule] for k in "abcdef"))
        self.assertEqual(checks(cd.check_log(f"{self.LOG}[2]\n", doc)), ["overfull-minor"])

    def test_errors_in_the_file_line_error_format(self):
        log = ("(./talk.tex\n./talk.tex:7: Undefined control sequence.\n"
               "l.7 The \\buss\n             runs late\n[1]\n")
        found = cd.compile_errors(log)
        self.assertEqual(checks(found), ["compile-error"])
        self.assertIn("Undefined control sequence", found[0]["detail"])
        self.assertIn("source line 7", found[0]["detail"])
        plain = log.replace("./talk.tex:7: ", "! ")
        self.assertEqual([f["detail"] for f in cd.compile_errors(plain)],
                         [f["detail"] for f in found])
        self.assertEqual(cd.compile_errors("notes.txt:7: a remark\n[1]\n"), [])

    def test_a_context_line_of_exactly_79_characters(self):
        """It is no broken line; the "l.7 ..." line after it names the error."""
        for context in ("<argument> " + "x" * 68, "<argument> " + "x" * 65 + "..."):
            self.assertEqual(len(context), 79)
            for mark in ("./talk.tex:7: ", "! "):
                found = cd.compile_errors(
                    f"{mark}Undefined control sequence.\n{context}\nl.7 The \\buss\n"
                    "             runs late\n[1]\n")
                self.assertEqual(checks(found), ["compile-error"], context)
                self.assertIn("(source line 7)", found[0]["detail"])

    def test_a_citation_in_the_quoted_words_is_not_the_page(self):
        log = ("Overfull \\hbox (30.0pt too wide) in paragraph at lines 9--10\n"
               "[]\\OT1/cmss/m/n/10.95 as shown in [1] and by many others\n []\n\n[7]\n")
        pages = [[(30, 100, 11, "control")]] * 6 + [[(400, 100, 11, "cut off at the edge")]]
        self.assertEqual([(f["check"], f["page"]) for f in cd.check_log(log, deck(*pages))],
                         [("overfull", 7)])

    def test_a_line_break_inside_an_accented_file_name(self):
        name = "Expos\u00e9 d'\u00e9t\u00e9"
        with tempfile.TemporaryDirectory() as folder:
            pdf = Path(folder, name + ".pdf")
            pdf.write_bytes(deck([(30, 100, 11, "control")]).tobytes())
            log = pdf.with_suffix(".log")
            for shift in range(12):
                line = ("Output written on /build/" + "d" * (40 + shift) + "/" + name
                        + ".pdf (1 page, 42 bytes).").encode()
                log.write_bytes(b"This is pdfTeX, Version 3.14\n" + line[:79] + b"\n"
                                + line[79:] + b"\n")
                cd.read_log(log, pdf, 1)      # ValueError when the name is lost

    def test_repeated_builds_report_one_box(self):
        log = "Overfull \\vbox (15.2pt too high) detected at line 48\n[1]\n" * 3
        self.assertEqual(len(cd.check_log(log)), 1)

    def test_missing_target_is_named_by_both_engines(self):
        texts = ("pdfTeX warning (dest): name{a\\040b} has been referenced but "
                 "does not exist, replaced by a fixed one",
                 "warning  (pdf backend): unreferenced destination with name 'a b'")
        for text in texts:
            doc = deck([(30, 100, 11, "control")])
            found = cd.check_links(doc, cd.pdf_frames(doc), text)
            self.assertEqual(checks(found), ["dead-link"])
            self.assertIn("'a b'", found[0]["detail"])


class VerdictTest(unittest.TestCase):
    def test_a_larger_box_is_not_inherited(self):
        old = [{"check": "overfull", "page": 3,
                "detail": "\\vbox overfull: box 10.0pt too tall"}]
        for size, inherited in ((9.0, 1), (11.5, 1), (60.0, 0)):
            now = [{"check": "overfull", "page": 9, "detail":
                    f"\\vbox {size}pt too tall at source line 9", "size": size}]
            self.assertEqual(
                len(cd.classify_blocker_regressions(now, old)[0]), inherited)

    def test_a_prompt_with_new_numbers_is_not_new(self):
        note = "Source: the authors, Table 3, column 1; all firms in the sample"
        fine = "A long note in small type, much longer than forty characters"

        def talk(*texts, size=5.0):
            return deck(*([(30, 30, 14.3, f"Slide on {name}"), (30, 100, 10, text),
                           (30, 200, size, fine + f" {len(text)}")]
                          for name, text in zip(("wages", "prices", "entry"), texts)))
        rest = ("A plain line that says something about the wages of all workers",
                "Another plain line that says something about the entry of firms")
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder, "base.json")
            base.write_text(report(talk(note, *rest), "--json"))

            def new(doc):
                result = json.loads(report(doc, "--baseline-json", base, "--json"))
                return [(f["check"], f["page"]) for f in result["new_prompts"]]
            self.assertEqual(new(talk(note, *rest)), [])
            # Numbers and a few words of the author's own line were updated.
            self.assertEqual(new(talk(
                "Source: the authors, Table 5, column 2; all 1,240 firms in the sample",
                *rest)), [])
            # Another slide, another sentence, or smaller type: new.
            self.assertEqual(new(talk(rest[0], note.replace("3", "4"), rest[1])),
                             [("pointer-text", 2)])
            self.assertEqual(new(talk("As we saw in Figure 9, wages rise with the size of "
                                      "a firm", *rest)),
                             [("pointer-text", 1)])
            self.assertEqual(new(talk(note, *rest, size=4.0)),
                             [("small-text", k) for k in (1, 2, 3)])
            # An inserted slide moves the pages, not the prompts.
            first = [(30, 30, 14.3, "A new motivation"), (30, 100, 10, "Plain")]
            moved = fitz.open()
            for part in (deck(first), talk(note.replace("3", "4"), *rest)):
                moved.insert_pdf(part)
            self.assertEqual(new(moved), [])

    def test_old_style_blockers_in_a_baseline_are_ignored(self):
        old = [{"check": "arrow-bullet", "page": 1, "detail": "x"}]
        self.assertEqual(cd.classify_blocker_regressions([], old), ([], [], []))

    def test_waivers(self):
        self.assertEqual([w["page"] for w in cd.parse_waive_flags(
            ["density,body-size", "overfull@7"])], [None, None, 7])
        for bad in ("nope", "dead-link", "dead-link@3", "overfull", "density@x"):
            with self.assertRaises(ValueError):
                cd.parse_waive_flags([bad])
        found = [{"check": "density", "page": 2, "slide_index": 1},
                 {"check": "density", "page": 3, "slide_index": 2}]
        waiver = {"name": "density", "page": None, "slide": 1,
                  "from": "source comment"}
        kept, waived, idle = cd.apply_waivers(found, [waiver])
        self.assertEqual((len(kept), len(waived), idle), (1, 1, []))
        self.assertTrue(cd.apply_waivers([], [waiver])[2])

    def test_a_waiver_holds_for_every_page_of_the_slide(self):
        title, foot = (30, 22, 14.3, "Bus fares"), (400, 250, 8, "1 / 2")
        cut = (400, 120, 11, "cut off at the edge")
        doc = deck([title, foot], [title, foot, cut], [title, foot, cut],
                   [(30, 22, 14.3, "Bus stops"), (400, 250, 8, "2 / 2")])
        self.assertIn("[edge-overflow]", report(doc))
        for page in (1, 2, 3):
            self.assertNotIn("[edge-overflow]", report(doc, "--waive", f"edge-overflow@{page}"))
        for page in (4, 9):
            out = report(doc, "--waive", f"edge-overflow@{page}")
            self.assertIn("[edge-overflow]", out)
            self.assertIn("matches nothing", out)

    def test_a_placeholder_on_an_early_build(self):
        title, foot = (30, 22, 14.3, "Bus fares"), (400, 250, 8, "1 / 1")
        doc = deck([title, foot, (30, 100, 11, "[Placeholder - a map of the stops]")],
                   [title, foot, (30, 100, 11, "The map of the stops is here")])
        self.assertIn("[placeholder-text]", report(doc))

    def test_text_that_jumps_at_a_click(self):
        """Pages of one slide share title and number. Only a whole line that both views show can jump."""
        first = [(30, 25, 14, "Hours and visits"), (30, 90, 11, "Libraries open late in twelve towns"),
                 (30, 120, 11, "Parents come after work"), (430, 250, 6, "4")]

        def seen(*views):
            doc = deck(*views)
            slides = cd.pdf_frames(doc)
            self.assertEqual(len(slides), 1)
            return [(f["page"], f["detail"]) for f in cd.check_clicks(doc, slides)]

        def at(y, *more):
            return [first[0], (30, y, 11, first[1][3]), *first[2:], *more]

        self.assertEqual(seen(first, [*first, (30, 150, 11, "Students come before exams")]), [])
        self.assertEqual(seen(first, at(82)), [(2, "view 1 to 2, by 8pt, e.g. 'Libraries open late in twelve towns'")])
        self.assertEqual(seen(first, at(89)), [])                                    # nobody sees one point
        self.assertEqual([page for page, _ in seen(first, at(87), at(75))], [2, 3])  # each click by itself
        # Columns of a table come one after the other: the next "Yes" is not the first one, moved.
        def table(columns):
            return [first[0], first[3], *((x, y, 10, cell) for y, row in ((80, "Broadband 0.04 0.03 0.02"), (
                96, "Region Yes Yes Yes"), (112, "Year Yes Yes Yes"), (128, "N 8,420 8,420 8,420"))
                for x, cell in zip((30, 150, 230, 310), row.split()[:columns + 1]))]
        self.assertEqual(seen(table(1), table(2), table(3)), [])
        # Two words are enough, and Chinese has no spaces; a number alone may be a value over a bar.
        for words, count in (("Fewer visits", 1), ("\u5c0f\u9547\u5f97\u76ca\u6700\u591a", 1), ("6.1", 0)):
            doc = fitz.open()
            for y in (120, 132):
                page = doc.new_page(width=W, height=H)
                page.insert_text((30, 90), "Libraries open late", fontsize=11)
                page.insert_text((30, y), words, fontsize=11, fontname="helv" if words.isascii() else "china-s")
            self.assertEqual(bool(cd.moved_by_click(doc[0], doc[1])), bool(count), words)
        # The axis labels of another figure are not text that stayed; one figure on both views can move.
        box, text = (100, 60, 300, 160), (30, 50, 11, "Libraries open late")
        doc = draw([text, (box, "plot", "Years since")], [text, ((100, 72, 300, 172), "plot", "Years since")])
        self.assertIsNone(cd.moved_by_click(doc[0], doc[1]))
        doc, xref = fitz.open(), 0
        for y in (60, 72):
            page = doc.new_page(width=W, height=H)
            page.insert_text((30, 50), text[3], fontsize=11)
            photo = {"xref": xref} if xref else {"pixmap": fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 40, 20), False)}
            xref = page.insert_image(fitz.Rect(100, y, 300, y + 100), **photo)
        far, what = cd.moved_by_click(doc[0], doc[1])
        self.assertEqual((round(far), what), (12, "a picture"))
        # A word set in bold pushes the rest of its line, and a new picture may keep a word of its caption.
        self.assertEqual(seen([*first, (30, 150, 11, "They stay for an hour")], [
            *first, (30, 150, 11, "They stay"), (84, 150, 11, "for an hour")]), [])
        doc = deck([(30, 90, 11, "Gains in small towns"), (30, 110, 9, "north south east west coast")],
                   [(30, 140, 11, "Gains in small towns"), (30, 60, 9, "red green blue")])
        self.assertIsNone(cd.moved_by_click(doc[0], doc[1]))
        # An old jump stays old when a word changes, unless it gets longer.
        old, near, far = ({"check": "click-jump", "title": "Hours", "page": 3, "detail": f"view 1 to 2, by {pt}pt, "
                           f"e.g. '{words} open late'"} for pt, words in ((8, "Libraries"), (9, "Many"), (20, "Many")))
        for now, count in ((near, 0), (far, 1), ({**old, "detail": old["detail"].replace("8pt", "20pt")}, 1)):
            self.assertEqual(len(cd.split_by_baseline([now], [old], lambda a, b: True)[1]), count)

    def test_every_check_is_documented_once(self):
        names = set(cd.DEDUCT)
        self.assertFalse(cd.HARD_BLOCKERS & {*cd.LOOK, *cd.STYLE})
        self.assertEqual(set(cd.ADVICE), {*cd.LOOK, *cd.STYLE})
        for name in names:
            self.assertIn(name, cd.__doc__)

    def test_text_output_gives_no_score_and_no_approval(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "d.pdf")
            path.write_bytes(deck([(30, 100, 11, "control")]).tobytes())
            out = io.StringIO()
            sys.argv = ["check_deck.py", str(path)]
            with contextlib.redirect_stdout(out):
                self.assertEqual(cd.main(), cd.EXIT_NOT_READY)
            text = out.getvalue()
            self.assertIn("incomplete", text.splitlines()[0])
            self.assertIn("This is not approval", text)
            self.assertNotIn("score", text)
            sys.argv.append("--json")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                cd.main()
            result = json.loads(out.getvalue())
            self.assertLessEqual({"score", "verdict", "blockers", "findings",
                                  "summary"}, set(result))


class InputTest(unittest.TestCase):
    def test_a_file_that_is_no_pdf_stops_with_one_line(self):
        """PyMuPDF opens pictures and text too, and crashes on them later."""
        with tempfile.TemporaryDirectory() as folder:
            doc = deck([(30, 100, 11, "control")])
            doc[0].get_pixmap().save(Path(folder, "pic.png"))
            Path(folder, "notes.txt").write_text("notes")
            Path(folder, "empty.pdf").write_bytes(b"")
            doc.save(Path(folder, "locked.pdf"), user_pw="x", owner_pw="y",
                     encryption=fitz.PDF_ENCRYPT_AES_256)
            for name, says in (("pic.png", "is not a PDF"), ("notes.txt", "is not a PDF"),
                               ("empty.pdf", "cannot open"), ("none.pdf", "not found"),
                               (".", "is not a regular file"),
                               ("locked.pdf", "is password-protected")):
                done = subprocess.run([sys.executable, cd.__file__, str(Path(folder, name))],
                                      capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(done.returncode, 2, name)
                self.assertIn(says, done.stderr)
                self.assertEqual(done.stderr.count("\n"), 1, done.stderr)

    def test_a_faulty_figure_does_not_spoil_the_json(self):
        """MuPDF writes its remarks on a page to stdout by default."""
        doc = deck([(30, 100, 11, "control")])
        add_content(doc[0], b"/Nowhere cs 1 scn 100 100 50 50 re f")
        self.assertEqual(json.loads(report(doc, "--json"))["pages"], 1)

    def test_the_nav_file_beside_the_pdf_is_read_without_a_log(self):
        with tempfile.TemporaryDirectory() as folder:
            pdf = Path(folder, "d.pdf")
            deck([(30, 100, 11, "One view")], [(30, 100, 11, "Quite another view")]).save(pdf)
            Path(folder, "d.nav").write_text(r"\headcommand {\beamer@framepages {1}{2}}")
            done = subprocess.run([sys.executable, cd.__file__, str(pdf), "--json"],
                                  capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(len(json.loads(done.stdout)["slides"]), 1)


if __name__ == "__main__":
    unittest.main()
