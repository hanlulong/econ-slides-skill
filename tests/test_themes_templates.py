"""Themes, templates and the sample talk: what a reader or an editor relies on.

python3 tests/test_themes_templates.py     (from the repository root)
The render tests need XeLaTeX (some also pdfLaTeX) and are skipped without it.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "econ-slides"
THEMES, TEMPLATES = SKILL / "themes", SKILL / "templates"
SAMPLE = ROOT / "docs" / "sample-talk"
sys.path.insert(0, str(SKILL))

from scripts.check_script import deck_frames, script_blocks, tex_tree  # noqa: E402

LOOKS = ("house", "clean", "boxed")
DECKS = [TEMPLATES / f for f in ("paper-talk.tex", "theory-talk.tex", "discussion.tex")]
SCRIPTS = [TEMPLATES / f for f in ("script.tex", "theory-script.tex", "discussion-script.tex")]
# As in 0.3.1: figures of finished talks were made with these.
ACCENTS = {"cAccentA": "0072B2", "cAccentB": "D55E00", "cAccentC": "009E73", "cAccentD": "E69F00"}
FOR_WORDS = ("cAccentA", "cAccentBText", "cAccentCText", "cAccentDText", "esGray")


def code(path):
    """Source without comments."""
    return re.sub(r"(?<!\\)%.*", "", path.read_text(encoding="utf-8"))


def theme(name):
    return (THEMES / f"econ-slides-{name}.sty").read_text(encoding="utf-8")


def color(name, source):
    found = re.search(r"color\{%s\}\{HTML\}\{(\w{6})\}" % name, source)
    return found.group(1) if found else None


def frame(text, title):
    body = text.split("{" + title + "}", 1)[1]
    return body.split(r"\end{frame}", 1)[0]


def block(text, title):
    """One script block, up to the next one."""
    body = text.split(r"\scriptframe{" + title + "}", 1)[1]
    return re.split(r"\\script(?:frame|opening)|\\ScriptAppendix", body)[0]


def outside_prompts(text):
    """What stays on the slide or in the speech when every [prompt] is filled."""
    text = re.sub(r"\\(?:setcounter|setlength|vspace|begin|end|hypertarget)\s*(?:\{[^{}]*\}|\[[^]]*\])*", " ", text)
    while "[" in text and re.search(r"\[[^][]*\]", text):
        text = re.sub(r"\[[^][]*\]", " ", text)
    return re.sub(r"\\[A-Za-z]+", " ", text)


def use(prefix, text):
    """Switch on an optional part of a starter: its lines start with %idx."""
    return re.sub(rf"(?m)^%{prefix} ?", "", text)


def luminance(rgb):
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


class Themes(unittest.TestCase):
    def test_shared_interface_is_identical(self):
        blocks = [re.search(r"% >>> shared interface.*?% <<< shared interface",
                            theme(n), re.S).group(0) for n in LOOKS]
        self.assertEqual(blocks[0], blocks[1])
        self.assertEqual(blocks[0], blocks[2])

    def test_accent_colors_of_finished_decks_stay(self):
        for name in LOOKS + ("compat",):
            for accent, value in ACCENTS.items():
                self.assertEqual(color(accent, theme(name)), value, (name, accent))
            self.assertIn(r"\colorlet{cGood}{cAccentC}", theme(name))
            self.assertIn(r"\colorlet{cBad}{cAccentB}", theme(name))

    def test_words_are_readable_on_white(self):
        for name in LOOKS + ("compat",):
            for word in FOR_WORDS:
                value = color(word, theme(name))
                self.assertIsNotNone(value, (name, word))
                rgb = [int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)]
                self.assertGreaterEqual(1.05 / (luminance(rgb) + 0.05), 4.5, (name, word))

    def test_values_are_documented_in_one_place(self):
        readme = (THEMES / "README.md").read_text(encoding="utf-8")
        guides = "".join(p.read_text(encoding="utf-8")
                         for p in [SKILL / "SKILL.md", *(SKILL / "references").glob("*.md")])
        for name in (*ACCENTS, *FOR_WORDS):
            value = color(name, theme("house"))
            self.assertIn(f"`{name}`", readme)
            self.assertIn(value, readme)
            self.assertNotIn(value, guides)


class Templates(unittest.TestCase):
    def test_words_use_the_text_colors(self):
        for deck in DECKS:
            self.assertNotRegex(deck.read_text(encoding="utf-8"), r"\{cAccent[BCD]\}", deck.name)

    def test_claims_are_shared_and_the_conclusion_has_no_buttons(self):
        for deck in DECKS[:2] + [SAMPLE / "conference-30min.tex"]:
            text = code(deck)
            for title in ("This paper", "Conclusion"):
                self.assertIn(r"\KeyIdea{\ResultHeadlineSlide}", frame(text, title))
                self.assertIn(r"\textbf{\ResultSupportSlide}", frame(text, title))
            self.assertNotRegex(frame(text, "Conclusion"), r"\\(PlaceNav|hyperlink|BackButton)")

    def test_the_number_stands_below_the_claim(self):
        text = code(DECKS[0])
        for name in ("Headline", "Support"):
            self.assertRegex(frame(text, "This paper"), rf"(?s)\\Result{name}Slide.*\\Result{name}Number")
        # The conclusion says the claims again, not what stood below them.
        self.assertNotIn("Number", frame(text, "Conclusion"))
        self.assertNotRegex(code(TEMPLATES / "results.tex"), r"Slide\}\{\[[^]]*number")

    def test_paper_talk_supports_its_design_before_the_result(self):
        titles = [f["title"] for f in deck_frames(tex_tree(DECKS[0]))]
        order = [next(i for i, t in enumerate(titles) if word in t)
                 for word in ("We compare", "diagnostic", "main result", "second result")]
        self.assertEqual(order, sorted(order))

    def test_related_papers_are_one_button_from_the_question(self):
        text = code(DECKS[0])
        question = frame(text, r"\KeyQuestion")
        target = re.search(r"\\hypertarget\{([^}]+)\}", question).group(1)
        self.assertRegex(question, r"\\PlaceNav\{\\hyperlink\{app:literature\}")
        self.assertIn(rf"\BackButton{{{target}}}", frame(text, "Related literature"))

    def test_an_example_cannot_be_left_in_by_mistake(self):
        text = code(DECKS[0])
        for display in re.findall(r"\\\[(?!\d)(.*?)\\\]", text, re.S):
            self.assertRegex(display, r"\[Placeholder: ")
        self.assertRegex(text, r"\\newcommand\{\\SourceExhibitPlaceholder\}.*\n.*\[Placeholder: #2\]")
        table = re.search(r"\\midrule.*\\bottomrule",
                          frame(code(DECKS[2]), "Comment 2: [the comment as a question]"), re.S).group(0)
        self.assertNotRegex(re.sub(r"\[[^\]]*\]", "", table), r"\d")

    def test_discussion_comments(self):
        text = code(TEMPLATES / "discussion.tex")
        for n in (1, 2, 3):
            body = frame(text, f"Comment {n}: [the comment as a question]")
            self.assertRegex(body.strip().splitlines()[-1], r"\\Block\{Suggestion:\} \[one or two ")

    def test_no_starter_carries_the_argument_of_one_talk(self):
        # Words outside the prompts survive when the starter is filled.
        example = "Comment 2: [the comment as a question]"
        setup = "[The question behind Comment 1]"
        parts = [frame(code(DECKS[2]), example), frame(code(DECKS[2]), setup),
                 block(code(SCRIPTS[2]), example), block(code(SCRIPTS[2]), setup),
                 frame(code(DECKS[1]), "[A small example]"), block(code(SCRIPTS[1]), "[A small example]")]
        for text in parts:
            self.assertNotRegex(outside_prompts(text), r"(?i)average|expected|interesting|third case|"
                                                       r"both cases|the same in both|explanation")

    def test_title_page_prompts_are_what_belongs_there(self):
        results = code(TEMPLATES / "results.tex")
        for name in ("PaperTitle", "PaperAuthors", "VenueDate"):
            prompt = re.search(rf"\\newcommand\{{\\{name}\}}\{{\[(.*?)\]\}}", results).group(1)
            self.assertLessEqual(len(prompt), 20, prompt)

    def test_every_starter_can_mark_what_is_open(self):
        for path in DECKS + SCRIPTS:
            preamble = code(path).split(r"\begin{document}")[0]
            self.assertIn(r"\providecommand{\TODO}[1]{\textcolor{red}{TODO: #1}}", preamble, path.name)
        for path in THEMES.glob("*.sty"):    # a deck may define \TODO itself
            self.assertNotIn(r"\TODO", path.read_text(encoding="utf-8"), path.name)

    def test_scripts_return_to_the_questions(self):
        for script in SCRIPTS[:2]:
            text = code(script)
            close = block(text, "Conclusion")
            self.assertIn("[Take the questions you asked before the results", close)
            self.assertNotIn("HeadlineSpoken", close)
            self.assertRegex(close, r"\\ResultImplicationSpoken\.\s+Thank you")
            self.assertNotIn("little introduction", re.sub(r"\s+", " ", text))


class Sample(unittest.TestCase):
    def test_the_sample_presents_the_paper(self):
        text = code(SAMPLE / "conference-30min.tex") + code(SAMPLE / "results.tex")
        for banned in ("Implication:", "Limitation:", "Reading:", "Paper Figure",
                       "Paper Table", "Source issues", "inconsistenc", "Unresolved",
                       "require correction", "growing gains"):
            self.assertNotIn(banned, text)

    def test_a_slide_that_leans_on_intervals_says_what_they_are(self):
        text = code(SAMPLE / "conference-30min.tex")
        for body in re.findall(r"\\begin\{frame\}(.*?)\\end\{frame\}", text, re.S):
            if "interval" in body:
                self.assertRegex(body, r"\d+\\% intervals")
        self.assertRegex(code(SAMPLE / "script.tex"), r"\\Question\{What are the black lines")

    def test_model_column_says_why_phi_multiplies_the_wage(self):
        self.assertIn("in-house, same quality", frame(code(SAMPLE / "conference-30min.tex"),
                                                      "In the model, firms with more communication tasks gain more"))

    def test_axis_text_stands_at_the_tick_marks_of_the_paper(self):
        import pymupdf
        plots = re.findall(r"\\PaperPlot\{([^}]+)\}\s*\{([^}]*)\}\{([^}]*)\}\s*\{([^}]*)\}\s*\{([^}]*)\}",
                           code(SAMPLE / "conference-30min.tex"))
        self.assertEqual(len(plots), 3)
        for file, _, vertical, _, horizontal in plots:
            image = pymupdf.Pixmap(str(SAMPLE / file))
            width, height = image.width, image.height
            # The image ends with the tick marks: dark pixels in its first column and last row.
            marks = {"v": [(height - y) / height for y in range(height) if max(image.pixel(2, y)[:3]) < 90],
                     "h": [x / width for x in range(width) if max(image.pixel(x, height - 3)[:3]) < 90]}
            for side, ticks in (("v", vertical), ("h", horizontal)):
                at, value = zip(*((float(a), float(t.replace("$-$", "-")))
                                  for a, t in (tick.split("/") for tick in ticks.split(","))))
                for here in at:
                    self.assertLess(min(abs(here - mark) for mark in marks[side]), 0.003, (file, here))
                # One scale for all ticks: the text says what the position says.
                scale = (at[-1] - at[0]) / (value[-1] - value[0])
                for here, number in zip(at, value):
                    self.assertAlmostEqual(here, at[0] + scale * (number - value[0]), delta=0.003, msg=file)

    def test_figures_keep_clear_of_the_subtitle(self):
        import pymupdf
        with pymupdf.open(SAMPLE / "conference-30min.pdf") as deck:
            for page in deck:
                for image in page.get_image_info():
                    above = [s["origin"][1] for b in page.get_text("dict")["blocks"]
                             for line in b.get("lines", []) for s in line["spans"]
                             if s["text"].strip() and s["origin"][1] < image["bbox"][1]]
                    self.assertGreater(image["bbox"][1] - max(above), 8, page.number + 1)


@unittest.skipUnless(shutil.which("xelatex"), "needs XeLaTeX")
class Renders(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = Path(tempfile.mkdtemp(prefix="econ-slides-"))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir)

    def latex(self, name, source, engine="xelatex", runs=2, inputs=(THEMES, TEMPLATES), folder=None):
        folder = folder or self.dir
        (folder / f"{name}.tex").write_text(source, encoding="utf-8")
        env = dict(os.environ, TEXINPUTS=os.pathsep.join([".", *map(str, inputs), ""]))
        for _ in range(runs):
            proc = subprocess.run([engine, "-interaction=nonstopmode", "-halt-on-error",
                                   f"{name}.tex"], cwd=folder, env=env,
                                  capture_output=True, text=True, errors="replace")
        log = (folder / f"{name}.log").read_text(encoding="utf-8", errors="replace")
        return proc.returncode, log, folder / f"{name}.pdf"

    def spans(self, page):
        from theme_geometry import runs
        return [s for s in runs(page) if s["text"].strip()]

    CHART = r"""\documentclass[aspectratio=169]{beamer}
\usepackage{econ-slides-house}\usepackage{econ-slides-charts}
\newcommand{\Step}{%s}
\begin{document}\begin{frame}{T}
\begin{BarChart}{%s}\StartRow{[Energy]}{%s}\StepRow{Rent}{\Step}\TotalRow{Total}{%s}\end{BarChart}
\end{frame}\end{document}
"""

    def test_waterfall_must_add_up(self):
        cases = ((("0.90", "2.05", "1.00", "1.90"), True), (("0.90", "2.05", "1.00", "1.91"), True),
                 (("0.90", "2.05", "1.00", "2.05"), False),
                 (("2000", "32000", "30000", "32000"), True),    # beyond TeX's own limit
                 (("-0.5", "0", "0.80", "0.3"), False))          # no room for a bar
        for number, (values, good) in enumerate(cases):
            status, log, _ = self.latex(f"chart-{number}", self.CHART % values, runs=1)
            self.assertEqual(status == 0, good, values)
            self.assertEqual("Package econ-slides-charts Error" in log, not good, values)

    def test_chart_values_are_plain_numbers(self):
        cases = [("$-$0.50", "-0.50", "xelatex"), ("32,000", "32000", "xelatex"),
                 ("0,50", "0.50", "xelatex"), (r"50\%", "50", "xelatex"),
                 ("0.50 (0.02)", "a number", "xelatex"), ("\u22120.50", "-0.50", "xelatex")]
        if shutil.which("pdflatex"):
            cases += [("$-$0.50", "-0.50", "pdflatex"), ("\u22120.50", "-0.50", "pdflatex")]
        for typed, right, engine in cases:
            status, log, _ = self.latex("typed", self.CHART % (typed, "2.05", "0.80", "1.30"),
                                        engine=engine, runs=1)
            first = log[log.find("\n!") + 1:].split("\n\n", 1)[0].replace("\n", "")
            self.assertNotEqual(status, 0, (typed, engine))
            self.assertIn(f"Package econ-slides-charts Error: Write {right}", first, (typed, engine))

    def test_chart_rows_share_a_baseline(self):
        import fitz
        status, log, pdf = self.latex("rows", self.CHART % ("-0.35", "2.05", "0.80", "0.45"))
        self.assertEqual(status, 0, log[-600:])
        y = {s["text"].strip(): s["origin"][1] for s in self.spans(fitz.open(pdf)[0])}
        self.assertAlmostEqual(y["[Energy]"], y["0.80"], delta=0.1)
        self.assertAlmostEqual(y["Rent"], y["0.35"], delta=0.1)
        self.assertIn("\u2212", y)  # a real minus sign, not a hyphen

    GEOMETRY = r"""\documentclass[11pt,aspectratio=169]{beamer}
\usepackage{econ-slides-house}
\begin{document}
\begin{frame}{Test page}\hypertarget{here}{}%
\begin{itemize}\item ItemA\end{itemize}
\Takeaway{ItemB}
\PlaceNav{\hyperlink{here}{\beamergotobutton{Label}}}
\end{frame}
\end{document}
"""

    def test_script_after_a_deck_with_the_same_jobname(self):
        # Overleaf keeps one set of auxiliary files for the whole project.
        for engine in ("xelatex", "pdflatex"):
            self.latex("output", self.GEOMETRY, engine=engine)
            status, log, _ = self.latex("output", r"""\documentclass{article}
\usepackage{econ-slides-script}\begin{document}
\scriptopening{1 min}{Hello.}\end{document}""", engine=engine, runs=1)
            self.assertEqual(status, 0, log[-600:])

    def test_a_question_does_not_look_like_a_slide_title(self):
        import fitz
        status, log, pdf = self.latex("qa", r"""\documentclass{article}
\usepackage{econ-slides-script}\begin{document}\ScriptAppendix
\scriptframe{Slide}{if asked}{\Question{Why}{Because.}}\end{document}""", runs=1)
        self.assertEqual(status, 0, log[-600:])
        color = {s["text"].strip(): s["color"] for s in self.spans(fitz.open(pdf)[0])}
        self.assertNotEqual(color["Slide"], color["Why"])

    def test_the_header_names_every_file_to_upload(self):
        # A folder with the starter and the files its header names, nothing else.
        for path in DECKS + SCRIPTS:
            text = path.read_text(encoding="utf-8")
            named = re.findall(r"[\w-]+\.(?:sty|tex)",
                               re.search(r"% On Overleaf, upload (.*) beside", text).group(1))
            with self.subTest(starter=path.name), tempfile.TemporaryDirectory() as tmp:
                for name in named:
                    shutil.copy((THEMES if name.endswith(".sty") else TEMPLATES) / name, tmp)
                status, log, _ = self.latex("main", text, runs=1, inputs=(), folder=Path(tmp))
                self.assertEqual(status, 0, log[-600:])
                self.assertNotIn("Overfull", log)

    @unittest.skipUnless(shutil.which("pdflatex"), "needs pdfLaTeX")
    def test_starters_compile_with_pdflatex(self):
        for path in DECKS + SCRIPTS:
            with self.subTest(starter=path.name):
                status, log, _ = self.latex(f"pdf-{path.stem}", path.read_text(encoding="utf-8"),
                                            engine="pdflatex")
                self.assertEqual(status, 0, log[-600:])
                self.assertNotIn("Overfull", log)

    def test_todo_shows_in_red_also_when_the_author_defined_it(self):
        import fitz
        own = r"\newcommand{\TODO}[1]{\textit{#1 OPEN}}"
        for path, define in ((DECKS[2], ""), (SCRIPTS[2], ""), (DECKS[2], own)):
            text = path.read_text(encoding="utf-8").replace(r"\providecommand{\TODO}", define
                                                            + r"\providecommand{\TODO}")
            text = text.replace("[What they do]", r"\TODO{number}").replace("[main\n  result]", r"\TODO{number}")
            status, log, pdf = self.latex(f"todo-{path.stem}", text, runs=1)
            self.assertEqual(status, 0, log[-600:])
            found = {s["text"].strip(): s["color"] for page in fitz.open(pdf) for s in self.spans(page)
                     if "TODO" in s["text"] or "OPEN" in s["text"]}
            self.assertEqual(found, {"number OPEN": 0} if define else {"TODO: number": 0xFF0000})

    def test_optional_parts_compile(self):
        for parts in (("idx",),):
            with self.subTest(parts=parts), tempfile.TemporaryDirectory() as tmp:
                texts = {}
                for name in ("results", "paper-talk", "script"):
                    texts[name] = (TEMPLATES / f"{name}.tex").read_text(encoding="utf-8")
                    for part in parts:
                        self.assertTrue(name == "results" or part == "idx" or f"\n%{part} " in texts[name])
                        texts[name] = use(part, texts[name])
                (Path(tmp) / "results.tex").write_text(texts["results"], encoding="utf-8")
                for name in ("paper-talk", "script"):
                    status, log, pdf = self.latex(name, texts[name], folder=Path(tmp), inputs=(THEMES,))
                    self.assertEqual(status, 0, log[-600:])
                    self.assertNotIn("Overfull", log)
                self.assertRegex(texts["paper-talk"], r"(?m)^\\begin\{frame\}.*"
                                 + ("Backup slides" if parts == ("idx",) else "most of the gap"))

    def test_starters_fit_a_stock_theme(self):
        for path in DECKS[:2]:
            text = path.read_text(encoding="utf-8").replace(
                r"\usepackage{econ-slides-house}",
                r"\usetheme{Madrid}\usepackage{econ-slides-compat}")
            status, log, _ = self.latex(f"stock-{path.stem}", text, runs=1)
            self.assertEqual(status, 0, log[-600:])
            self.assertNotIn("Overfull", log, path.name)

    def test_stock_themes_keep_black_list_text(self):
        import fitz
        status, log, pdf = self.latex("stock", r"""\documentclass{beamer}\usetheme{Madrid}
\usepackage{econ-slides-compat}\begin{document}\begin{frame}{T}
\begin{itemize}\item ListText\end{itemize}\Takeaway{ReadingText}
\textcolor{cAccentBText}{Word}
\end{frame}\end{document}""")
        self.assertEqual(status, 0, log[-600:])
        for span in self.spans(fitz.open(pdf)[0]):
            if span["text"].strip() in ("ListText", "ReadingText"):
                self.assertEqual(span["color"], 0, span["text"])


if __name__ == "__main__":
    unittest.main()
