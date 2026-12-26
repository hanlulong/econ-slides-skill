"""Tests for check_script.py, compile_deck.py and crop_figure.py.

Only CompileTest runs TeX, on one empty and one one-word article.

All decks, scripts and numbers here are invented for the tests.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "econ-slides" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import check_script as cs  # noqa: E402
import compile_deck as cd  # noqa: E402
import tex_source as ts  # noqa: E402


def run_script(*args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPTS / "check_script.py"), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8")

try:
    import pymupdf
except ImportError:
    pymupdf = None
needs_pymupdf = unittest.skipUnless(pymupdf, "PyMuPDF is not installed")

DECK = r"""\documentclass{beamer}
\usepackage{appendixnumberbeamer}
\newcommand{\MainLoss}{2.4}
\newcommand{\roadmap}{\begin{frame}[noframenumbering]{Roadmap}x\end{frame}}
\begin{document}
\begin{frame}\titlepage\end{frame}
\addtocounter{framenumber}{-1}
\begin{frame}{Parks raise rents by \MainLoss\%}a \pause b\end{frame}
\roadmap
\begin{frame}{Building falls,\\prices rise}\only<1>{a}\only<2>{b}\only<3>{c}\end{frame}
\iffalse
\begin{frame}{Parked}x\end{frame}
\fi
\begin{frame}{Conclusion}x\end{frame}
\appendix
\begin{frame}{Data sources}x\end{frame}
\begin{frame}{Placebo parks}x\end{frame}
\end{document}
\begin{frame}{Scrap after the end}x\end{frame}
"""
HEADINGS = r"""\documentclass{article}
\newcommand{\watch}[1]{\textbf{Watch:} #1}
\newcommand{\aside}[2]{\emph{#1 #2}}
\begin{document}
\section*{Opening (Before Slide 1)}
Thank you for having me. This is joint work with two colleagues, and the usual
disclaimer applies to everything I am going to say here today.
\section*{Main Deck Script}
\subsection*{Slide 1: Parks Raise Rents by 2.4\%}
\watch{Pause before [Click 1].}
This table shows the rent effect of a new park.

\textbf{[Click 1]} Rents rise by two point four percent.
\subsection*{Roadmap (After Slide 1, No Slide Number)}
Two steps today, first the data and then the mechanism behind the result.
\subsection*{Slide 2: Building Falls, Prices Rise}
Fewer flats are built. \textbf{[Click 1]} Prices rise. \textbf{[Click 2]} So
tenants gain less than the rent effect alone suggests.
\subsection*{Slide 3: Conclusion}
Parks raise rents, and building decides who gains. Let me stop here. Thank you.
\section*{Likely Questions}
\subsection*{Is it only large parks?}
No. See A2, ``Placebo parks''.
\section*{Appendix Slide Scripts}
\subsection*{A1 --- Data Sources}
The rent data come from the housing office.
\end{document}
"""


class Files(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)

    def write(self, name: str, text: str) -> Path:
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def check(self, script: str, deck: str = DECK, *args: str,
              status: int | None = None) -> dict:
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "check_script.py"),
             str(self.write("script.tex", script)), "--deck",
             str(self.write("talk.tex", deck)), "--json",
             *(args or ("--speaking-minutes", "5"))],
            capture_output=True, text=True, encoding="utf-8")
        if status is not None:
            self.assertEqual(proc.returncode, status, proc.stdout + proc.stderr)
        return json.loads(proc.stdout)

    def tags(self, result: dict, bucket: str) -> list[str]:
        return [item[1:].split("]")[0] for item in result[bucket]]


class TypesetSourceTest(unittest.TestCase):
    def test_only_typeset_text_is_kept(self):
        src = "\n".join([
            r"live \% kept", r"row \\% dropped", r"\iffalse", r"cut \ifnum1=1 x\fi",
            r"\fi", r"\iffalse gone \else back \fi", r"\begin{comment}", "gone",
            r"\end{comment}", r"$a \iff b$", r"\end{document}", "scrap"])
        out = ts.typeset_source(src)
        for word in ("live", "kept", "back", "row", r"\iff b"):
            self.assertIn(word, out)
        for word in ("dropped", "cut", "gone", "scrap"):
            self.assertNotIn(word, out)
        self.assertEqual(out.split("\n").index(r"$a \iff b$"), 9)

    def test_a_percent_sign_in_a_listing_is_not_a_comment(self):
        out = ts.typeset_source("\\begin{verbatim}\n5 % \\end{x}\n"
                                "\\end{verbatim}\nafter")
        self.assertIn("after", out)
        self.assertNotIn("5", out)


class BuildCountTest(unittest.TestCase):
    # Expected counts are what Beamer's .nav file records for each body.
    CASES = {
        r"a \pause b": 2,
        r"\begin{itemize}[<+->]\item a\item b\item c\end{itemize}": 3,
        r"\begin{itemize}[<+->]\item a\item b\item c\end{itemize}\pause d": 5,
        r"a\pause\begin{itemize}\item<+-> a\item<+-> b\end{itemize}": 3,
        r"\only<+>{a}\only<+>{b}\only<.>{c}": 2,
        r"\only<2-3>{a}\uncover<4->{b}": 4,
        r"\begin{itemize}[<+-| alert@+>]\item a\item b\end{itemize}": 2,
        r"\uncover<+(1)->{a}\uncover<+(1)->{b}": 3,
        r"a\pause[3]b": 3,
        r"\only<1|handout:0>{a}\only<2|handout:1>{b}": 2,
        r"$\rho<1$ and $\sigma>2$": 1,
    }

    def test_counts_match_beamer(self):
        for body, expected in self.CASES.items():
            self.assertEqual(cs.overlay_max(body), expected, body)

    def test_a_frame_specification_restricts_the_builds(self):
        self.assertEqual(cs.frame_builds("3", 3), 1)
        self.assertEqual(cs.frame_builds("1-2", 3), 2)
        self.assertEqual(cs.frame_builds("2-", 4), 3)
        self.assertEqual(cs.frame_builds("", 4), 4)
        # What Beamer makes of a frame with three views, by mode.
        for spec, views in {
                "handout:0": 3, "beamer|handout:0": 3, "1-|handout:1": 3, "+-": 3,
                "all:2": 1, "beamer:1": 1, "1|handout:0": 1, "presentation:1": 1,
                "-2": 2, "1,3": 2, "4": 1,
                "0": 0, "beamer:0|handout:1": 0, "handout": 0, "article": 0}.items():
            self.assertEqual(cs.frame_builds(spec, 3), views, spec)

    def test_formulas_and_other_modes_are_not_builds(self):
        for body in (r"$\rho<1$ and $\sigma>2$", r"$\rho<1, x>2$",
                     r"\only<handout:0>{a}", r"\begin{description}[<+->]\item[a] b"):
            self.assertFalse(cs.has_semantic_build(body), body)
        self.assertEqual(cs.overlay_max(r"$\rho<3, x>2$"), 1)
        for body in (r"\only<2>{a}", r"\uncover<2-|handout:0>{a}", r"\alert<+->{a}"):
            self.assertTrue(cs.has_semantic_build(body), body)


class FrameTest(unittest.TestCase):
    def test_numbers_are_those_the_audience_sees(self):
        frames = cs.deck_frames(ts.typeset_source(DECK))
        self.assertEqual(
            [(f["number"], f["title"]) for f in frames],
            [("1", r"Parks raise rents by 2.4\%"), (None, "Roadmap"),
             ("2", "Building falls, prices rise"), ("3", "Conclusion"),
             ("A1", "Data sources"), ("A2", "Placebo parks")])

    def test_a_slide_for_the_handout_only_is_not_in_the_talk(self):
        # Beamer counts the hidden slide, except with <0>.
        for spec, number in (("beamer:0|handout:1", "3"), ("handout", "3"), ("0", "2")):
            frames = cs.deck_frames(
                r"\begin{document}\begin{frame}{One}x\end{frame}\begin{frame}<" + spec
                + r">{Hidden}x\end{frame}\begin{frame}<handout:0>{Two}"
                r"\begin{itemize}\item<1-> a\item<2-> b\end{itemize}\end{frame}\end{document}")
            self.assertEqual([(f["title"], f["number"], f["overlays"], f["semantic_build"])
                              for f in frames],
                             [("One", "1", 1, False), ("Two", number, 2, False)], spec)

    def test_a_title_page_inside_a_frame_is_one_slide(self):
        for title in (r"\begin{frame}\maketitle\end{frame}", r"\frame{\maketitle}",
                      r"\maketitle", r"\begin{frame}\titlepage\end{frame}"):
            frames = cs.deck_frames(r"\begin{document}" + title
                                    + r"\begin{frame}{Question}x\end{frame}\end{document}")
            self.assertEqual([f["number"] for f in frames], ["2"], title)

    def test_a_hidden_slide_without_a_number_is_not_counted(self):
        for spec, number in (("beamer:0", "2"), ("handout", "2"), ("0", "2")):
            frames = cs.deck_frames(
                r"\begin{document}\begin{frame}{One}x\end{frame}\begin{frame}<" + spec
                + r">[noframenumbering]{Hidden}x\end{frame}"
                r"\begin{frame}{Two}x\end{frame}\end{document}")
            self.assertEqual([f["number"] for f in frames], ["1", number], spec)

    def test_command_frames_and_double_options_are_read(self):
        frames = cs.deck_frames(
            r"\begin{document}\frame{\frametitle{One}a\pause b}"
            r"\begin{frame}[<+->][label={a:b}]{Two}\begin{itemize}\item a"
            r"\item b\end{itemize}\end{frame}\end{document}")
        self.assertEqual([(f["title"], f["overlays"]) for f in frames],
                         [("One", 2), ("Two", 2)])


class ScriptFormatTest(Files):
    def test_heading_script_is_in_sync(self):
        result = self.check(HEADINGS, status=0)
        self.assertEqual(result["main_blocks"], 4)
        self.assertEqual(result["qa_blocks"], 2)
        self.assertEqual([b["slide"] for b in result["blocks"]],
                         [None, "1", None, "2", "3"])
        self.assertEqual(result["findings"], [])
        self.assertNotIn("title-sync", self.tags(result, "warnings"))
        self.assertNotIn("slide-number", self.tags(result, "warnings"))

    def test_unknown_format_stops_with_one_message(self):
        result = self.check("\\begin{document}\n[Slide: Parks] Some words here."
                            "\n\\end{document}\n", status=2)
        self.assertEqual(result["error"], "script-format")
        self.assertIn("scriptframe", result["detail"])

    def test_a_retitled_slide_is_paired_and_a_missing_one_fails(self):
        result = self.check(HEADINGS.replace(
            "Building Falls, Prices Rise", "Building Falls and Prices Rise Slowly"),
            status=0)
        self.assertIn("title-sync", self.tags(result, "warnings"))
        result = self.check(HEADINGS.replace(
            r"\subsection*{Slide 3: Conclusion}",
            r"\subsection*{Slide 3: Unrelated welfare arithmetic}"), status=1)
        self.assertEqual(self.tags(result, "findings"), ["title-sync"] * 2)

    def test_frames_limits_the_check_to_one_section(self):
        part = HEADINGS.replace(r"\subsection*{Slide 3: Conclusion}", r"\iffalse"
                                ).replace(r"\section*{Likely", r"\fi\section*{Likely")
        self.check(part, status=1)
        self.check(part, DECK, "--speaking-minutes", "5", "--frames",
                   "1..Building falls, prices rise", status=0)

    def test_a_waived_finding_does_not_fail(self):
        part = HEADINGS.replace(r"\subsection*{Slide 3: Conclusion}", r"\iffalse"
                                ).replace(r"\section*{Likely", r"\fi\section*{Likely")
        result = self.check("% econ-slides: waive title-sync\n" + part, status=0)
        self.assertEqual(len(result["waived"]), 1)


class ClickTest(Files):
    def test_both_numberings_pass_but_not_a_mix(self):
        by_build = HEADINGS.replace("[Click 2]", "[Click 3]").replace(
            r"\textbf{[Click 1]}", r"\textbf{[Click 2]}")
        self.check(by_build, status=0)
        mixed = HEADINGS.replace(
            r"\textbf{[Click 1]} Prices rise. \textbf{[Click 2]}",
            r"\textbf{[Click 2]} Prices rise. \textbf{[Click 3]}")
        self.assertEqual(self.tags(self.check(mixed, status=1), "findings"),
                         ["click-sync"])

    def test_a_click_too_many_fails(self):
        result = self.check(HEADINGS.replace(
            "building decides", "[Click 1] building decides"), status=1)
        self.assertEqual(self.tags(result, "findings"), ["click-sync"])

    def test_pause_reveals_need_no_mark(self):
        self.check(HEADINGS.replace(r"\textbf{[Click 1]} Rents", "Rents"), status=0)

    def test_a_script_without_marks_is_a_warning(self):
        import re
        result = self.check(re.sub(r"\\textbf\{\[Click \d\]\}", "", HEADINGS),
                            status=0)
        self.assertIn("click-sync", self.tags(result, "warnings"))


class SpeechTest(Files):
    def test_only_spoken_words_count(self):
        macros = {"Pause": r"\textcolor{ScriptGray}{\textit{[pause]}}"}
        for body, words in {
                r"\Pause\ The \textcolor{red}{big} effect": 3,
                r"One \vspace{1em} two \color{blue!50} three": 3,
                r"\begin{itemize}\item one\item two\end{itemize}": 2,
                r"Say it. [Click 2] \Click{3} \Cue{not this} [pause here] Now.": 3,
                r"\Watch{not this either} Now.": 1,
                r"from \$5 billion in 2019 to \$7 billion": 8,
                r"so $a_i < \$3$ holds": 2,
                r"take \(f(x)\) and \[a[1]=2\] now": 3,
                r"we get \begin{align*} a &= b \end{align*} here": 3,
                r"see \url{https://example.org/a} there": 2,
                "Se\u00f1or N\u00fa\u00f1ez is na\u00efve": 4,
                r"Se\~nor N\'u\~nez is na\"{\i}ve, \c{c}a va": 6}.items():
            self.assertEqual(cs.word_count(cs.spoken_text(body, macros)), words,
                             body)

    def test_minutes_in_a_label(self):
        for hint, minutes in {"1.5 min": 1.5, ".5 min": 0.5, "2-minute": 2, "1:30 min": 1.5,
                              "0:45": 0.75, "45 sec": 0.75, "90 s": 1.5,
                              "1 min 30 sec": 1.5, "1m30s": 1.5, "1m 30s": 1.5, "2m": 2,
                              "1m30": None, "3 main points": None,
                              "1/2 min": None, "0:30--1:30": None,
                              "2 slides": None, "unlabeled": None,
                              # The clock after the slide is not its length.
                              "1.4 min, to 3:10": 1.4, "45 sec (to 12:05)": 0.75,
                              "1:30, to 3:10": 1.5, "to 3:10": None,
                              "0:30 to 1:30": None}.items():
            self.assertEqual(cs.time_minutes(hint), minutes, hint)

    def test_text_without_word_spaces_is_not_timed_in_silence(self):
        self.assertEqual(cs.word_count("\u6211\u4eec use \u6570\u636e"), 1)
        result = self.check(HEADINGS.replace("Fewer flats are built.",
                                             "\u4f01\u4e1a\u51cf\u5c11\u3002"), status=0)
        self.assertTrue(any("4 Chinese or Japanese" in w for w in result["warnings"]))

    @needs_pymupdf
    def test_a_deck_pdf_that_cannot_be_read(self):
        self.write("talk.tex", DECK)
        script = self.write("script.tex", HEADINGS)
        def run(*args):
            return subprocess.run(
                [sys.executable, str(SCRIPTS / "check_script.py"), str(script), "--deck",
                 str(self.dir / "talk.tex"), "--speaking-minutes", "5", *args],
                capture_output=True, text=True, encoding="utf-8")
        bad = self.write("build/talk.pdf", "not a PDF")
        self.assertEqual(run().returncode, 0)          # found by itself: left out
        doc = pymupdf.open()
        doc.new_page()
        doc.save(self.dir / "locked.pdf", encryption=pymupdf.PDF_ENCRYPT_AES_256,
                 user_pw="x", owner_pw="y")
        for path in (bad, self.dir / "locked.pdf", script):
            done = run("--deck-pdf", str(path))
            self.assertEqual(done.returncode, 2, done.stderr)
            self.assertIn(f"cannot read {path}", done.stderr)
            self.assertNotIn("Traceback", done.stderr)

    @needs_pymupdf
    def test_a_slide_may_print_a_share_without_its_zero(self):
        doc = pymupdf.open()
        doc.new_page().insert_text((50, 50), "A share of .42 of 3,214 firms")
        doc.save(self.dir / "d.pdf")
        self.assertEqual(cs.pdf_numbers(self.dir / "d.pdf"), {0.42, 3214.0})

    @needs_pymupdf
    def test_a_font_that_prints_the_decimal_point_as_a_colon(self):
        doc = pymupdf.open()
        doc.new_page().insert_text((50, 50), "4:31% of 12;480, and 0\u00b742")
        doc.save(self.dir / "d.pdf")
        shown = cs.pdf_numbers(self.dir / "d.pdf")
        self.assertEqual(cs.unseen_numbers("4.31, 12,480 and 0.42, not 7.31", shown), ["7.31"])

    @needs_pymupdf
    def test_the_slide_counter_is_no_number_of_the_slide(self):
        doc = pymupdf.open()
        for number in range(1, 10):
            page = doc.new_page(width=454, height=255)
            page.insert_text((22, 24), f"Parks and rents {'abcdefghi'[number - 1]}", fontsize=14)
            page.insert_text((22, 90), "Rents rise by 4 percent near a park", fontsize=10)
            page.insert_text((420, 250), f"{number} / 9", fontsize=6)
        doc.save(self.dir / "d.pdf")
        self.assertEqual(cs.pdf_numbers(self.dir / "d.pdf"), {4.0})

    @needs_pymupdf
    def test_a_decimal_comma_in_the_script_and_in_the_deck(self):
        deck = DECK.replace("2.4", "2,4")
        script = HEADINGS.replace("rise by two point four percent",
                                  r"steigen um 2,4 Prozent, nicht um 7{,}3, bei 9{,}400 Mieten")
        self.assertNotEqual(script, HEADINGS)
        self.write("talk.tex", deck)
        doc = pymupdf.open()
        doc.new_page().insert_text((50, 50), "Die Mieten steigen um 2,4 Prozent bei 9,400 Mieten")
        doc.save(self.dir / "d.pdf")
        result = self.check(script, deck, "--speaking-minutes", "5", "--deck-pdf",
                            str(self.dir / "d.pdf"))
        found = [w for w in result["warnings"] if "[unseen-number]" in w]
        self.assertEqual(len(found), 1)
        self.assertRegex(found[0], r"not in the text of d\.pdf: 7,3 in '")

    @needs_pymupdf
    def test_a_fault_in_the_pdf_does_not_enter_the_json(self):
        self.write("talk.tex", DECK)
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((50, 50), "Rents rise by 2.4 percent")
        stream = page.get_contents()[0]
        doc.update_stream(stream, doc.xref_stream(stream) + b"\n/Nope Do\n")
        (self.dir / "build").mkdir()
        doc.save(self.dir / "build" / "talk.pdf")
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "check_script.py"),
             str(self.write("script.tex", HEADINGS)), "--deck", str(self.dir / "talk.tex"),
             "--speaking-minutes", "5", "--json"],
            capture_output=True, text=True, encoding="utf-8")
        self.assertTrue(result.stdout.startswith("{"), result.stdout[:200])

    @needs_pymupdf
    def test_the_compiled_deck_is_found_and_named(self):
        deck, script = self.write("talk.tex", DECK), self.write("script.tex", HEADINGS)
        doc = pymupdf.open()
        doc.new_page().insert_text((50, 50), "Rents rise by 7.31 percent")
        doc.save(self.dir / "talk.pdf")
        def report():
            return subprocess.run(
                [sys.executable, str(SCRIPTS / "check_script.py"), str(script), "--deck",
                 str(deck), "--speaking-minutes", "5"],
                capture_output=True, text=True, encoding="utf-8").stdout
        found = report()                              # beside the source
        self.assertIn(f"looked up in {(self.dir / 'talk.pdf').resolve()}", found)
        self.assertIn("[unseen-number] not in the text of talk.pdf: two point four", found)
        self.assertIn("page image", found)
        (self.dir / "build").mkdir()
        doc.save(self.dir / "build" / "talk.pdf")     # the build folder comes first
        self.assertIn(str(Path("build") / "talk.pdf"), report())
        for pdf in ("talk.pdf", "build/talk.pdf"):    # older than the source: neither
            os.utime(self.dir / pdf, (1, 1))
        self.assertIn("spoken numbers not looked up", report())

    def test_notes_macro_is_named_and_can_be_ignored(self):
        script = HEADINGS
        for title in ("Slide 1", "Slide 2", "Slide 3"):
            script = script.replace(rf"\subsection*{{{title}", "\\aside{two notes}"
                                    rf"{{here}}\subsection*{{{title}")
        counted = self.check(script)
        self.assertEqual(counted["counted_macros"], [r"\aside (3x)"])
        ignored = self.check(script, DECK, "--speaking-minutes", "5",
                             "--ignore-macro", "aside")
        self.assertEqual(ignored["counted_macros"], [])
        self.assertLess(ignored["planned_words"], counted["planned_words"])

    def test_spoken_numbers(self):
        text = ("Two point zero six percent, 1,250 firms, minus fifty percent, "
                "twenty-five basis points, and three reasons.")
        self.assertEqual([v for _, v, _ in cs.spoken_numbers(text)],
                         [2.06, 1250, 50, 25])
        self.assertEqual(cs.unseen_numbers("about 5 percent, then 7.3",
                                           {4.8, 7.6}), ["7.3"])

    def test_allocation_keeps_slack_and_optional_text_may_be_skipped(self):
        def script(words, optional=0):
            return (r"\begin{document}\scriptopening{0.2 min}{"
                    + "Thank you all. " * 8 + r"}\scriptframe{Conclusion}{9 min}{"
                    + "We learn one thing. " * (words // 4) + r"\Optional{"
                    + "Skip this part now. " * (optional // 4)
                    + r"}}\end{document}")
        deck = r"\begin{document}\begin{frame}{Conclusion}x\end{frame}\end{document}"
        args = ("--speaking-minutes", "10")
        for words, optional, status, tag in ((1000, 0, 0, None),
                                             (1240, 0, 0, "total-time"),
                                             (1000, 400, 0, "total-time"),
                                             (1400, 0, 1, None)):
            result = self.check(script(words, optional), deck, *args, status=status)
            found = self.tags(result, "warnings")
            self.assertEqual("total-time" in found, tag is not None, result)


    def test_a_script_a_little_under_the_window_is_not_too_short(self):
        # Conference, 20 minutes: the window is 15 to 16; 90 percent of 15 is 13.5.
        deck = r"\begin{document}\begin{frame}{Conclusion}x\end{frame}\end{document}"
        for minutes, status, short in ((13.4, 0, True), (13.6, 0, False), (15.9, 0, False),
                                       (16.2, 1, False)):
            words = round(minutes * 100)
            result = self.check(
                r"\begin{document}\scriptopening{0.2 min}{" + "Thank you all. " * 8
                + r"}\scriptframe{Conclusion}{9 min}{" + "word " * (words - 24)
                + r"}\end{document}", deck, "--slot-minutes", "20", "--wpm", "100",
                status=status)
            self.assertEqual("total-time" in self.tags(result, "warnings"), short, minutes)

    def test_answers_without_a_backup_slide_are_counted(self):
        script = (r"\newcommand{\Question}[2]{\textbf{#1} #2}\begin{document}"
                  r"\scriptframe{Conclusion}{1 min}{We learn one thing.}\ScriptAppendix"
                  r"\scriptframe{Data}{if asked}{\Question{Why?}{Because it holds.}}"
                  r"\Question{Is it only large parks?}{No, small ones too.}\end{document}")
        deck = (r"\begin{document}\begin{frame}{Conclusion}x\end{frame}\appendix"
                r"\begin{frame}{Data}x\end{frame}\end{document}")
        result = self.check(script, deck, status=0)
        self.assertEqual((result["qa_blocks"], result["qa_words"]), (2, 8))
        self.assertNotIn("title-sync", self.tags(result, "findings"))


class OwnWordsTest(Files):
    """--own: which sentences of the script come from the speaker."""

    TRANSCRIPT = """[00:12] So this is, um, joint work with two colleagues, the usual disclaimer applies
to everything I say today.
[01:40] This table shows you the rent effect of a new park. Tenants gain less than the
rent effect alone suggests. And the rent data come from the housing office.
"""

    def own(self, script: str, *sources: str, status: int = 0) -> str:
        (self.dir / "script.tex").write_text(script, encoding="utf-8")
        done = subprocess.run(
            [sys.executable, str(SCRIPTS / "check_script.py"), "script.tex", "--own", *sources],
            cwd=self.dir, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(done.returncode, status, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def test_the_sentences_of_others_are_listed(self):
        (self.dir / "talk.txt").write_text(self.TRANSCRIPT, encoding="utf-8")
        said = self.own(HEADINGS, "talk.txt")
        self.assertTrue(said.startswith("3 of 6 sentences come from the speaker. The others"), said)
        for others in ("Rents rise by two point four percent", "Two steps today, first the data",
                       "Parks raise rents, and building decides who gains"):
            self.assertIn(others, said)
        for left_out in ("Watch", "housing office", "Placebo", "Thank you", "[Click"):
            self.assertNotIn(left_out, said)
        # An earlier script is a source as well, and several count together.
        (self.dir / "old.tex").write_text(HEADINGS, encoding="utf-8")
        self.assertEqual(self.own(HEADINGS, "talk.txt", "old.tex"),
                         "6 of 6 sentences come from the speaker.\n")

    def test_notes_and_the_head_of_a_transcript_are_no_speech(self):
        (self.dir / "talk.txt").write_text(
            "Practice run in the large room on 9 June 2031, 52 minutes in all.\n\n== Slide 23\n" + self.TRANSCRIPT,
            encoding="utf-8")
        script = HEADINGS.replace("Thank you.", r"Thank you. \practice{You hurried through this part again last time.}", 1)
        self.assertIn("You hurried", self.own(script, "talk.txt"))
        said = self.own(script, "talk.txt", "--ignore-macro", "practice")
        self.assertNotIn("You hurried", said)
        self.assertNotIn("2031", said)
        self.assertNotRegex(said, r"\b23\b")

    def test_lines_to_learn_come_first(self):
        (self.dir / "talk.txt").write_text(self.TRANSCRIPT, encoding="utf-8")
        script = HEADINGS.replace(r"\begin{document}", r"\newcommand{\learn}[1]{\hl{#1}}" "\n" r"\begin{document}")
        script = script.replace("Parks raise rents, and building decides who gains.",
                                r"\learn{Parks raise rents, and building decides who gains.} \Memo{Tenants gain less "
                                "than the rent effect alone suggests.}")
        said = self.own(script, "talk.txt")
        self.assertIn("To learn by heart, but not in the speaker's words (1 of 2)", said)
        self.assertLess(said.index("  Parks raise rents"), said.index("sentences come from"))

    def test_what_became_of_the_earlier_script(self):
        (self.dir / "old.tex").write_text(HEADINGS, encoding="utf-8")
        self.assertRegex(self.since(HEADINGS), r"^(\d+) of \1 sentences of old\.tex \(from 6 words up\) stand word for word, numbers aside, 0 are reworded, "
                                               r"0 are gone\.\n$")
        self.assertIn("0 are reworded", self.since(HEADINGS.replace("two point four percent", "three percent")))
        said = self.since(HEADINGS.replace("Parks raise rents, and building decides who gains.",
                                           "Parks raise rents, and building alone decides who gains.")
                          .replace("tenants gain less than the rent effect alone suggests.", ""))
        self.assertIn("1 are reworded, 1 are gone", said)
        self.assertRegex(said, r"Reworded:\n  .*Parks raise rents, and building decides who gains\.\n"
                               r"      now: Parks raise rents, and building alone decides who gains\.\nGone:\n")
        self.assertIn("no sentence of", self.since("Thank you.", status=2))

    def test_the_blocks_of_the_script_layout(self):
        block = (r"\begin{document}\scriptopening{0.2 min}{Thank you all for coming here this morning.}"
                 r"\scriptframe{%s}{%s}{Let me conclude with what this means for a town. \Memo{%s}}\end{document}")
        (self.dir / "old.tex").write_text(block % ("Conclusion", "1.1 min", "Parks pay."), encoding="utf-8")
        said = self.since(block % ("What we learn", "1.3 min, to 20:00", "Parks do pay."))
        self.assertIn("2 of 2 sentences of old.tex", said)                # neither title nor time is speech
        self.assertIn("New lines to learn by heart: 1; marked in old.tex: 1\n  Parks do pay.", said)
        self.assertNotIn("by heart", self.since(r"\newcommand{\todo}[1]{\hl{#1}}" + block % (
            "Conclusion", "1.1 min", "Parks pay.") + r"\todo{Ask whether this holds for all the towns.}"))

    def test_a_sentence_that_moved_to_a_backup_left_the_talk(self):
        (self.dir / "old.tex").write_text(HEADINGS, encoding="utf-8")
        line = "This table shows the rent effect of a new park."
        said = self.since(HEADINGS.replace(line, "").replace("No. See A2,", line + " No. See A2,"))
        self.assertRegex(said, r"0 are gone\.\nNow only under questions or backups:\n  .*This table shows the rent effect")

    def test_a_research_question_is_a_slide(self):
        head, talk = r"\documentclass{article}\begin{document}", "We ask whether parks raise rents in small towns."
        for form in (head + "\\subsection*{%s}" + talk + "\\subsection*{Data}%s\\subsection*{%s}%s\\end{document}",
                     "# %s\n" + talk + "\n# Data\n%s\n# %s\n%s\n"):
            suffix, data = "tex" if form.startswith(head) else "md", "We use the tax records of all firms."
            old, new = self.dir / f"old.{suffix}", self.dir / f"new.{suffix}"
            old.write_text(form % ("What we ask", data, "Likely questions", ""), encoding="utf-8")
            for title, here, there, moved in (("Research question", data, "", False), ("The question", "", data, True)):
                new.write_text(form % (title, here, "Likely questions", there), encoding="utf-8")
                done = run_script(new, "--was", old)
                self.assertIn("0 are reworded, 0 are gone", done.stdout, done.stderr)
                self.assertEqual("Now only under questions or backups:\n  Data: We use" in done.stdout, moved, done.stdout)

    def test_headings_of_questions(self):
        for title in ("Likely questions", "Question and answer", "Question period", "Question 1: Why not later years?", "Q&A"):
            self.assertTrue(cs.no_slide(title), title)
        for title in ("Research question", "Research questions", "The question", "Our question: who gains?"):
            self.assertFalse(cs.no_slide(title), title)

    def test_reworded_and_moved_to_a_backup(self):
        (self.dir / "old.tex").write_text(HEADINGS, encoding="utf-8")
        line = "This table shows the rent effect of a new park."
        said = self.since(HEADINGS.replace(line, "").replace("No. See A2,", line.replace("new", "very new") + " No. See A2,"))
        self.assertIn("effect of a very new park. (now only under questions or backups)", said)

    def test_a_note_macro_is_nothing_to_learn(self):
        script = HEADINGS.replace(r"\begin{document}", r"\newcommand{\practice}[1]{\hl{#1}}" "\n" r"\begin{document}")
        (self.dir / "old.tex").write_text(script, encoding="utf-8")
        (self.dir / "new.tex").write_text(script.replace("Thank you.", r"Thank you. \practice{You hurried through this part.}", 1),
                                          encoding="utf-8")
        for options, listed in (((), True), (("--ignore-macro", "practice"), False)):
            self.assertEqual(cs.to_learn(self.dir / "new.tex", ["Memo", "memo", *options[1:]]) == [], not listed)
            said = run_script(self.dir / "new.tex", "--was", self.dir / "old.tex", *options).stdout
            self.assertEqual("New lines to learn by heart" in said, listed, said)

    def since(self, script: str, status: int = 0) -> str:
        (self.dir / "script.tex").write_text(script, encoding="utf-8")
        done = subprocess.run([sys.executable, str(SCRIPTS / "check_script.py"), "script.tex", "--was", "old.tex"],
                              cwd=self.dir, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(done.returncode, status, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def test_new_lines_to_learn_are_named(self):
        old = HEADINGS.replace("Parks raise rents, and building decides who gains.",
                               r"\Memo{Parks raise rents, and building decides who gains.}")
        (self.dir / "old.tex").write_text(old, encoding="utf-8")
        self.assertNotIn("to learn by heart", self.since(old))
        said = self.since(HEADINGS.replace("Let me stop here.", r"\Memo{Let me stop here with the parks.}"))
        self.assertIn("New lines to learn by heart: 1; marked in old.tex: 1\n  Let me stop here with", said)

    def test_numbers_that_were_dropped_are_named(self):
        (self.dir / "old.md").write_text(
            "[12:30] We follow 25 towns and 1,630 flats over 3 long years. Rents rise by two point four percent "
            "near a park, and by 0.64 points elsewhere.\n\n# Q&A\nThe other 88 towns have no housing office at all.",
            encoding="utf-8")
        self.assertIn("\nNumbers of the source that the script no longer says: 25, 1,630, 0.64. Say what was dropped.\n",
                      self.own(HEADINGS, "old.md"))

    def test_a_transcript_without_punctuation(self):
        words = " ".join(self.TRANSCRIPT.replace(".", " ").replace(",", " ").lower().split())
        filler = " and then we walk along the river to the next bridge" * 12
        (self.dir / "talk.txt").write_text(filler + " " + words + filler, encoding="utf-8")
        self.assertIn("3 of 6 sentences", self.own(HEADINGS, "talk.txt"))

    def test_scattered_words_are_no_sentence_of_the_speaker(self):
        (self.dir / "talk.txt").write_text(
            "Parks are green, and I raise children there who like the long walk, see the rents of "
            "boats, watch a building and hear someone who decides what the club gains.", encoding="utf-8")
        self.assertIn("0 of 6 sentences", self.own(HEADINGS, "talk.txt"))

    def test_chinese_sentences(self):
        # Without spaces a whole sentence was one word, and too short to be looked at.
        (self.dir / "talk.txt").write_text(
            "大家好。图书馆晚上开门，小镇的读者多了很多。"
            "孩子睡了，父母才有时间来读书。", encoding="utf-8")
        said = self.own(r"\begin{document}\section*{Main}\subsection*{Slide 1: A}"
                        "图书馆晚上开门，小镇的读者多了不少。"
                        "大城市的效果较小，因为那里早就有夜校。"
                        r"\end{document}", "talk.txt")
        self.assertTrue(said.startswith("1 of 2 sentences come from the speaker. The others"), said)
        self.assertIn("大城市的效果", said)

    def test_what_cannot_be_read(self):
        (self.dir / "talk.docx").write_bytes(b"PK\x03\x04\xff\xfe")
        (self.dir / "short.txt").write_text("Thank you.", encoding="utf-8")
        for source, says in (("talk.docx", "plain text"), ("none.txt", "cannot read none.txt"),
                             ("none.tex", "cannot read none.tex"), ("short.txt", "no sentence of 6 words")):
            with self.subTest(source=source):
                said = self.own(HEADINGS, source, status=2)
                self.assertIn(says, said)
                self.assertNotIn("Traceback", said)


class SlideNumberTest(Files):
    def test_stale_numbers_in_script_and_sheet(self):
        moved = HEADINGS.replace("Slide 3: Conclusion", "Slide 4: Conclusion")
        sheet = self.write("qa.md", "Jump to A1, \"Placebo parks\". See slide 9. "
                           "Table A7 of the paper. A2 is fine.")
        result = self.check(moved, DECK, "--speaking-minutes", "5",
                            "--qa-sheet", str(sheet), status=0)
        notes = [w for w in result["warnings"] if w.startswith("[slide-number]")]
        self.assertEqual(len(notes), 2)
        self.assertIn("'Conclusion' is now 3", notes[0])
        self.assertIn("A1 'Placebo parks' is now A2", notes[1])
        self.assertIn("slide 9 does not exist", notes[1])
        self.assertNotIn("A7", notes[1])

    def test_no_guess_when_the_source_does_not_settle_the_numbers(self):
        frames = cs.deck_frames(
            r"\AtBeginSection{\begin{frame}x\end{frame}}\begin{document}"
            r"\section{A}\begin{frame}{One}x\end{frame}\end{document}")
        self.assertEqual(cs.stale_slide_numbers("slide 12", frames), [])


class EngineEvidenceTest(Files):
    @needs_pymupdf
    def test_each_source_of_evidence(self):
        tex = self.write("talk.tex", r"\documentclass{beamer}")
        self.assertIsNone(cd.engine_from_evidence(tex))
        self.write("latexmkrc", "# $pdf_mode = 1;\n$pdf_mode = 4;\n")
        self.assertEqual(cd.engine_from_evidence(tex)[:2],
                         ("lualatex", "latexmkrc"))
        for lines, engine, why in (
                ("$pdf_mode = 1;\n$pdflatex = 'xelatex -interaction=nonstopmode %O %S';\n",
                 "xelatex", "$pdflatex"),
                ("$pdflatex=q/lualatex %O %S/;", "lualatex", "$pdflatex"),
                ("$pdf_mode = 1;\n# $pdflatex = 'xelatex %O %S';\n", "pdflatex", "$pdf_mode"),
                ("$pdf_mode = 1;\n$pdflatex = 'pdflatex -shell-escape %O %S';\n",
                 "pdflatex", "$pdflatex"),
                ("$pdflatex = 'pdflatex %O %S';\n$pdf_mode = 5;\n", "xelatex", "$pdf_mode")):
            self.write("latexmkrc", lines)
            found = cd.engine_from_evidence(tex)
            self.assertEqual((found[0], found[2]), (engine, f"{why} in latexmkrc"), lines)
        self.write("talk.log", "This is XeTeX, Version 3.14\n")
        self.assertEqual(cd.engine_from_evidence(tex)[:2],
                         ("xelatex", "log"))
        doc = pymupdf.open()
        doc.new_page()
        doc.set_metadata({"producer": "MiKTeX pdfTeX-1.40.27"})
        doc.save(self.dir / "talk.pdf")
        self.assertEqual(cd.engine_from_evidence(tex)[:2],
                         ("pdflatex", "pdf"))
        self.assertEqual(cd.engine_named_in("xdvipdfmx (20250205)"), "xelatex")
        self.assertEqual(cd.engine_named_in("LuaTeX-1.21.0"), "lualatex")

    @needs_pymupdf
    def test_other_documents_in_the_folder_do_not_count(self):
        self.write("paper.tex", "x")
        self.write("paper.log", "This is pdfTeX, Version 3.14\n")
        doc = pymupdf.open()
        doc.new_page()
        doc.set_metadata({"producer": "pdfTeX-1.40.27"})
        doc.save(self.dir / "paper.pdf")
        tex = self.write("talk.tex", "\\pdfgentounicode=1\n")
        self.assertIsNone(cd.engine_from_evidence(tex))


class LogTest(unittest.TestCase):
    def test_dead_destinations_from_both_engines(self):
        log = ("pdfTeX warning (dest): name{backup:placebo-parks-with-a-long-label"
               "-that-wrap\ns} has been referenced but does not exist, replaced by "
               "a fixed one\n\nwarning  (pdf backend): unreferenced destination "
               "with name 'main<9>'\n")
        self.assertEqual(cd.dead_destinations(log),
                         ["backup:placebo-parks-with-a-long-label-that-wraps",
                          "main<9>"])

    def test_a_character_that_pdflatex_does_not_know(self):
        for log in ("! LaTeX Error: Unicode character \u2208 (U+2208)\n"
                    "               not set up for use with LaTeX.\n\nl.3 a \u2208\n",
                    "! Package inputenc Error: Unicode character \u2208 (U+2208)\n"
                    "(inputenc)                not set up for use with LaTeX.\n\nl.3 a\n",
                    "! Package inputenc Error: Unicode char \\u8:\u2208 not set up for use "
                    "with LaTeX.\n\nl.3 a\n"):
            error, hint = cd.find_error(log)
            self.assertIn("(source line 3)", error)
            self.assertNotIn("\n", error)
            for part in ("\u2208", "--engine xelatex", "TeX command"):
                self.assertIn(part, hint)


    def test_a_log_with_file_and_line_before_the_error(self):
        # As written by latexmk or an editor with -file-line-error.
        for first, rest, says in (
                ("Undefined control sequence.", "l.7 Rents rise \\badmacro",
                 "Undefined command"),
                ("LaTeX Error: File `parks.sty' not found.",
                 "\nType X to quit or <RETURN> to proceed,\n\nl.7 \\begin", "parks.sty"),
                ("Package pdftex.def Error: File `figs/rents-by-district-and-year.pdf' "
                 "not found: using draft setting.", "\nl.7 ...ics{x}", "figs/rents-by-district")):
            line = f"./sections/results.tex:7: {first}"
            wrapped = "\n".join(line[k:k + 79] for k in range(0, len(line), 79))
            error, hint = cd.find_error(f"(./talk.tex\n{wrapped}\n{rest} here\n")
            self.assertTrue(error.startswith("! "), error)
            self.assertIn("(sections/results.tex, line 7)", error)
            self.assertIn(says, hint)
        self.assertEqual(cd.pdftex_only_primitive(
            "./talk.tex:7: Undefined control sequence.\nl.7 \\pdfgentounicode\n   =1\n"),
            "\\pdfgentounicode")
        self.assertIsNone(cd.find_error("(./talk.tex\nnotes.tex:7: a remark\nl.70 x\n"))
        # A line of 79 characters before "l.9 ..." is not a wrapped line.
        context = "<argument> Rents rise \\badmacro ".ljust(79, "x")
        for first in ("! Undefined control sequence.",
                      "./talk.tex:9: Undefined control sequence."):
            error, _ = cd.find_error(f"(./talk.tex\n{first}\n{context}\nl.9 \\end{{frame}}\n")
            self.assertRegex(error, r"\(source line 9\)|\(talk\.tex, line 9\)")


class ErrorPlaceTest(Files):
    def test_the_line_of_an_error_that_has_no_hint_of_its_own(self):
        for message in ("Extra alignment tab has been changed to \\cr.",
                        "LaTeX Error: Something's wrong--perhaps a missing \\item."):
            error, hint = cd.find_error(f"(./talk.tex\n! {message}\n<recently read> x\n\n"
                                        "l.9 \\end{frame}\n")
            self.assertEqual(error, f"! {message} (source line 9)")
            self.assertIn("Unrecognized", hint)
        # The line of a later error is not the line of this one.
        self.assertEqual(cd.find_error("! File ended while scanning use of \\frame.\n"
                                       "<*> talk.tex\n! Missing number.\nl.12 x\n")[0],
                         "! File ended while scanning use of \\frame.")

    def test_the_file_of_an_error(self):
        main = self.write("talk.tex", "a\n\\begin{frame}\n\\input{sub/part}\n\\end{frame}\n")
        part = self.write("sub/part.tex", "b\n\\begin{frame}\nRents \\badmacro here\n")

        def place(line, shown, first="! Undefined control sequence."):
            return cd.find_error(f"(./talk.tex (./sub/part.tex\n{first}\nl.{line} {shown}\n"
                                 "      here\n", (main, part))[0].split("sequence")[1]
        self.assertEqual(place(3, r"Rents \badmacro"), " (sub/part.tex, line 3)")
        self.assertEqual(place(3, r"...\badmacro"), " (sub/part.tex, line 3)")
        self.assertEqual(place(4, r"\end{frame}"), " (source line 4)")
        self.assertEqual(place(2, r"\begin{frame}"), " (talk.tex or sub/part.tex, line 2)")
        self.assertIn("line 3 of the file TeX was reading", place(3, r"\other"))
        for name, says in (("./sub/part.tex", " (sub/part.tex, line 2)"),
                           ("./talk.tex", " (source line 2)")):
            self.assertEqual(place(2, r"\begin{frame}",
                                   f"{name}:2: Undefined control sequence."), says)


@unittest.skipUnless(shutil.which("pdflatex"), "pdflatex is not installed")
class CompileTest(Files):
    def compile(self, body: str, *args: str) -> tuple[int, dict]:
        tex = self.write("talk.tex", r"\documentclass{article}\begin{document}"
                         + body + r"\end{document}")
        done = subprocess.run(
            [sys.executable, str(SCRIPTS / "compile_deck.py"), str(tex), "--engine",
             "pdflatex", "--json", *args], capture_output=True, text=True,
            encoding="utf-8")
        return done.returncode, json.loads(done.stdout)

    def test_no_page_is_a_failure_even_beside_an_older_pdf(self):
        self.assertEqual(self.compile("x")[0], 0)
        status, result = self.compile("")
        self.assertEqual((status, result["ok"], result["error"]),
                         (1, False, "TeX wrote no pages"))
        self.assertTrue((self.dir / "build" / "talk.pdf").exists())

    @unittest.skipUnless(shutil.which("bibtex"), "bibtex is not installed")
    def test_two_passes_are_too_few_for_a_bibliography(self):
        self.write("refs.bib", "@article{a20, author={A. Author}, title={Parks}, "
                   "journal={J}, year={2020}}")
        status, result = self.compile(
            r"\cite{a20}\bibliographystyle{plain}\bibliography{refs}", "--passes", "2")
        self.assertEqual((status, result["passes"], result["undefined_refs"]), (0, 3, 0))
        self.assertEqual(self.compile("x", "--passes", "2")[1]["passes"], 2)

    def test_a_build_folder_that_is_a_file(self):
        status, result = self.compile("x", "--build-dir", str(self.write("taken", "")))
        self.assertEqual((status, result["ok"]), (1, False))
        self.assertIn("build folder", result["error"])


@needs_pymupdf
class CropCandidateTest(Files):
    def test_clipped_lines_and_page_background(self):
        from crop_figure import candidate_regions
        doc = pymupdf.open()
        page = doc.new_page(width=612, height=792)
        page.draw_rect(page.rect, color=None, fill=(1, 1, 1))
        # Hatching drawn far past a 300 x 150 pt plot and clipped to it.
        hatch = " ".join(f"{x} 0 m {x + 400} 792 l S" for x in range(-300, 600, 20))
        xref = doc.get_new_xref()
        doc.update_object(xref, "<<>>")
        doc.update_stream(xref, (f"q 150 400 300 150 re W n {hatch} Q "
                                 "150 400 300 150 re S").encode())
        refs = " ".join(f"{i} 0 R" for i in [*page.get_contents(), xref])
        doc.xref_set_key(page.xref, "Contents", f"[{refs}]")
        doc.save(self.dir / "plot.pdf")
        with pymupdf.open(self.dir / "plot.pdf") as saved:
            boxes = [tuple(round(v) for v in r) for r in candidate_regions(saved[0])]
        self.assertEqual(boxes, [(150, 242, 450, 392)])

    def test_a_page_shown_turned(self):
        from crop_figure import candidate_regions
        doc = pymupdf.open()
        page = doc.new_page(width=612, height=792)
        page.draw_rect((100, 200, 300, 700), width=1)
        page.set_rotation(90)
        doc.save(self.dir / "turned.pdf")
        with pymupdf.open(self.dir / "turned.pdf") as saved:
            boxes = candidate_regions(saved[0])
            self.assertEqual([tuple(round(v) for v in r) for r in boxes],
                             [(92, 100, 592, 300)])
            # The crop at these coordinates holds the frame's four sides.
            crop = saved[0].get_pixmap(clip=boxes[0], colorspace=pymupdf.csGRAY)
            self.assertLess(crop.pixel(crop.width // 2, 0)[0], 200)

    def test_what_cannot_be_cropped_stops_with_exit_2(self):
        doc = pymupdf.open()
        doc.new_page()
        doc.save(self.dir / "p.pdf")
        doc[0].get_pixmap().save(self.dir / "p.png")
        good = ["--bbox", "10,10,90,90", "--out"]
        for name, args, says in (
                ("p.png", ["--list"], "is not a PDF"),
                ("none.pdf", ["--list"], "not found"),
                ("p.pdf", [*good, str(self.dir / "p.pdf" / "c.png")], "cannot write"),
                ("p.pdf", [*good, str(self.dir / "c.pdf")], "must end in")):
            done = subprocess.run(
                [sys.executable, str(SCRIPTS / "crop_figure.py"), str(self.dir / name),
                 "--page", "1", *args], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(done.returncode, 2, done.stderr)
            self.assertIn(says, done.stderr)


if __name__ == "__main__":
    unittest.main()
