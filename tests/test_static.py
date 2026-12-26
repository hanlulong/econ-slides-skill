"""Checks that need Python and PyMuPDF but no TeX installation.

Run from the repository root:
    python -m unittest discover -s tests -p "test_*.py"

The full suite, which compiles decks, is tests/run-tests.sh.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "econ-slides"
SCRIPTS = SKILL / "scripts"
SAMPLE = ROOT / "docs" / "sample-talk"
sys.path.insert(0, str(SCRIPTS))


def run(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPTS / script), *args],
                          capture_output=True, text=True, cwd=ROOT)


class PackagingTest(unittest.TestCase):
    def test_manifests_skill_and_changelog_agree(self):
        claude = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())
        codex = json.loads((ROOT / ".codex-plugin/plugin.json").read_text())
        front = (SKILL / "SKILL.md").read_text().split("---", 2)[1]
        version = re.search(r'^  version: "([^"]+)"$', front, re.M).group(1)
        self.assertEqual(claude["version"], version)
        self.assertEqual(codex["version"], version)
        self.assertEqual({k: v for k, v in codex.items() if k != "interface"},
                         claude)
        self.assertIn(f"## {version} ", (ROOT / "CHANGELOG.md").read_text())
        prompts = codex["interface"]["defaultPrompt"]
        self.assertTrue(1 <= len(prompts) <= 3)
        self.assertTrue(all(len(p) <= 128 and "econ-slides" in p for p in prompts))
        self.assertEqual(claude["name"], "econ-slides")
        self.assertRegex(front, r"(?m)^name: econ-slides$")
        self.assertEqual((claude["skills"], claude["license"]), ("./skills/", "MIT"))
        # One copy of the skill: no SKILL.md or themes/ at the top, one below skills/.
        self.assertFalse((ROOT / "SKILL.md").exists() or (ROOT / "themes").exists())
        self.assertEqual([p.parent.name for p in ROOT.glob("skills/*/SKILL.md")], ["econ-slides"])

    def test_description_follows_the_frontmatter_limits(self):
        front = (SKILL / "SKILL.md").read_text().split("---", 2)[1]
        description = json.loads(
            re.search(r"^description: (.+)$", front, re.M).group(1))
        self.assertLessEqual(len(description), 1024)
        self.assertNotRegex(description, r"[<>]")
        for boundary in ("Beamer", "PowerPoint", "econ-write", "econ-review"):
            self.assertIn(boundary, description)

    def test_long_reference_files_have_contents(self):
        for path in sorted((SKILL / "references").glob("*.md")):
            text = path.read_text()
            if text.count("\n") > 100:
                self.assertIn("## Contents", text, path.name)


@unittest.skipUnless(shutil.which("bash"), "bash is not installed")
class RunnerTest(unittest.TestCase):
    """run-tests.sh with short sections in place of its own must notice every loss."""

    LISTED = "one:2 two-words:2"
    GOOD = {"one": "ok a; ok b", "two-words": "ok c; skip 'no such tool'"}
    CRASH = """count_lines python3 -c 'print("  PASS  a"); print("  PASS  b"); raise SystemExit(1)'"""
    CASES = {   # name: (SECTIONS, changed sections, exit status, text in the output)
        "good": (LISTED, {}, 0, "3 passed, 0 failed, 1 skipped in 2 sections"),
        "a skip is named": (LISTED, {}, 0, "not run here:\n  two-words: no such tool"),
        "a check fails": (LISTED, {"one": "ok a; bad b"}, 1, "2 passed, 1 failed"),
        "a section stops": (LISTED, {"one": "ok a; ok b; exit 0"}, 1, "section one"),
        "a check is lost": (LISTED, {"one": "ok a"}, 1, "reported 1 checks, SECTIONS says 2"),
        "a check is not listed": (LISTED, {"one": "ok a; ok b; ok c"}, 1, "SECTIONS says 2"),
        "a section runs twice": (LISTED, {"one": 'ok a; ok b; echo "one 2 0 0 0" >> "$TALLY"'},
                                 1, "section one ran 2 times"),
        "a Python check crashes": (LISTED, {"one": CRASH}, 1, "stopped with status 1"),
        "a section is not listed": ("one:2", {}, 2, "sec_ functions differ"),
        "a listed section is gone": (LISTED + " three:1", {}, 2, "sec_ functions differ"),
    }

    def run_stub(self, case: str, jobs: str) -> tuple[int, str]:
        listed, changed, _, _ = self.CASES[case]
        head, rest = (ROOT / "tests/run-tests.sh").read_text(encoding="utf-8").split("# ---- sections", 1)
        head, found = re.subn(r'^SECTIONS="[^"]*"', f'SECTIONS="{listed}"', head, flags=re.M)
        self.assertEqual(found, 1)
        body = "".join(f"\nsec_{name.replace('-', '_')}() {{\n{code}\n}}\n"
                       for name, code in {**self.GOOD, **changed}.items())
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp, "repo", "tests", "run-tests.sh")
            script.parent.mkdir(parents=True)
            script.write_text(head + body + "# ---- run" + rest.split("# ---- run", 1)[1], encoding="utf-8")
            Path(tmp, "work").mkdir()
            path = os.path.dirname(sys.executable) + os.pathsep + os.environ.get("PATH", "")
            done = subprocess.run(["bash", str(script), "--jobs", jobs], stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                  env={**os.environ, "PATH": path, "TMPDIR": str(Path(tmp, "work"))})
        return done.returncode, done.stdout

    def test_every_loss_fails_the_run(self):
        runs = [(case, jobs) for case in self.CASES for jobs in ("1", "2")]
        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(lambda run: self.run_stub(*run), runs))
        for (case, jobs), (status, output) in zip(runs, results):
            with self.subTest(case=case, jobs=jobs):
                self.assertEqual(status, self.CASES[case][2], output)
                self.assertIn(self.CASES[case][3], output)


class DeckCasesTest(unittest.TestCase):
    """deck_cases.py reports a deck that does not do what its comments say."""

    def problems(self, *cases: str, expect: str = "clean", findings: tuple = ()) -> list[str]:
        import deck_cases
        import pymupdf

        def tool(script, *_):
            blockers = sorted({f["check"] for f in findings} & {"dead-link"})
            return (int(bool(blockers)) if script == "check_deck.py" else 0,
                    {"ok": True, "findings": list(findings), "blockers": blockers})

        with tempfile.TemporaryDirectory() as tmp:
            tex, build = Path(tmp, "deck.tex"), Path(tmp, "deck-xelatex")
            tex.write_text("".join(f"% case: {c}\n" for c in cases)
                           + f"\\begin{{frame}}{{Rents rise}}\n  % expect: {expect}\n\\end{{frame}}\n")
            build.mkdir()
            doc = pymupdf.open()
            doc.new_page().insert_text((50, 50), "Rents rise", color=(0, 0, 1))
            doc.save(build / "deck.pdf")
            doc.close()
            with mock.patch.multiple(deck_cases, BUILD=Path(tmp), run_json=tool):
                return deck_cases.check_deck(tex, "xelatex")

    def test_each_comment_can_fail(self):
        link = {"check": "dead-link", "page": 1, "detail": "no target 'x'"}
        good = ("blockers none", "pages 1", "colors 0000FF", "silent density", "max-findings 0")
        self.assertEqual(self.problems(*good), [])
        for case in ("blockers dead-link", "pages 2", "colors 0000FF 009E73", "finds density x",
                     "colour 0000FF"):
            with self.subTest(case=case):
                self.assertEqual(len(self.problems(case)), 1 + (case == "blockers dead-link"))
        for case in good[:1] + good[3:]:
            case = case.replace("density", "dead-link")
            with self.subTest(case=case):
                self.assertTrue(self.problems(case, expect="dead-link", findings=(link,)))
        self.assertTrue(self.problems(expect="clean", findings=(link,)))
        self.assertTrue(self.problems(expect="unseen", findings=(link,)))
        self.assertTrue(self.problems(expect="overfull"))
        self.assertEqual(self.problems("blockers dead-link", expect="dead-link", findings=(link,)), [])


class ScriptTimingTest(unittest.TestCase):
    def timing(self, *args: str) -> tuple[int, dict]:
        proc = run("check_script.py", str(SAMPLE / "script.tex"), "--deck",
                   str(SAMPLE / "conference-30min.tex"), "--json", *args)
        self.assertIn(proc.returncode, (0, 1), proc.stderr)
        return proc.returncode, json.loads(proc.stdout)

    def test_sample_script_fits_its_30_minute_session(self):
        status, result = self.timing("--slot-minutes", "30")
        self.assertEqual(status, 0, result["findings"])
        self.assertEqual(result["genre"], "conference")

    def test_sample_readme_quotes_the_checker(self):
        _, result = self.timing("--slot-minutes", "30")
        readme = (SAMPLE / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"{result['planned_words']:,} prepared words", readme)
        self.assertIn(f"about {result['talking_minutes']} minutes", readme)
        self.assertIn(f"about {round(result['talking_minutes'])} minutes",
                      (ROOT / "README.md").read_text(encoding="utf-8"))

    def test_only_an_overrun_fails(self):
        # A conference session leaves at least 20% for questions, a seminar 30%.
        spoken = self.timing("--slot-minutes", "30")[1]["talking_minutes"]
        full = spoken / 0.80
        under, _ = self.timing("--slot-minutes", str(round(full) + 5))
        over, _ = self.timing("--slot-minutes", str(int(0.85 * full)))
        seminar, _ = self.timing("--slot-minutes", str(round(spoken / 0.65)), "--genre", "seminar")
        self.assertEqual((under, over, seminar), (0, 1, 0))


class BannedPhraseTest(unittest.TestCase):
    def test_documented_list_matches_the_checker(self):
        from check_script import BANNED
        text = (SKILL / "references/speaker-script.md").read_text(encoding="utf-8")
        rule = re.split(r"\n- |\n\n", text.split("**No stock phrases**", 1)[1], maxsplit=1)[0]
        documented = set(re.findall(r'"([^"]+)"', rule))
        self.assertTrue(documented)
        self.assertLessEqual(documented, set(BANNED))

    def test_ordinary_words_are_not_flagged(self):
        from check_script import banned_phrases
        for text in ("the pivotal voter sets the tax rate", "the crucial assumption",
                     "the landscape around the city", "most notably in winter"):
            self.assertEqual(banned_phrases(text), [], text)
        self.assertEqual(banned_phrases("a groundbreaking result"), ["groundbreaking"])
        self.assertEqual(banned_phrases("Now we delve."), ["delve"])


class CheckerUnitTest(unittest.TestCase):
    def test_source_checks_fire_without_a_pdf(self):
        from check_deck import check_tex
        found = {f["check"] for f in check_tex(ROOT / "tests/violations-test.tex")}
        for check in ("arrow-bullet", "exhibit-reading", "pause-chain"):
            self.assertIn(check, found)

    def test_literal_marker_allowance_is_validated(self):
        from check_deck import parse_allowed_markers
        self.assertEqual(parse_allowed_markers([" (?) ??", "[?,?]"]),
                         {"(?)", "??", "[?, ?]"})
        with self.assertRaises(ValueError):
            parse_allowed_markers(["what"])

    def test_wrapped_undefined_keys_are_read(self):
        from compile_deck import undefined_references
        log = ("Package natbib Warning: Citation `thisisaveryveryveryveryverylong"
               "citationkeynam\ne2024abc' on page 1 undefined on input line 6.\n")
        keys = {item["key"] for item in undefined_references(log)["items"]}
        self.assertIn("thisisaveryveryveryveryverylongcitationkeyname2024abc", keys)

    def test_missing_file_hints(self):
        from compile_deck import find_error, missing_file_hint
        self.assertNotIn("tlmgr", missing_file_hint("figures/fig2"))
        self.assertIn("tlmgr search", missing_file_hint("needspace.sty"))
        # A figure named with its extension, as XeTeX and pdfTeX report it.
        for log in ("! Unable to load picture or PDF file 'figs/plot.png'.\n",
                    "! Package pdftex.def Error: File `figs/plot.png' not found:"
                    " using draft setting.\n"):
            self.assertIn("Missing file figs/plot.png", find_error(log)[1])

    def test_log_must_belong_to_the_pdf(self):
        from check_deck import compile_errors, read_log
        import pymupdf
        pdf = SAMPLE / "conference-30min.pdf"
        with pymupdf.open(pdf) as doc:
            pages = doc.page_count
        banner = "This is XeTeX, Version 3.141592653-2.6-0.999997 (TeX Live 2025)\n"
        cases = {
            "good": banner + f"Output written on build/conference-30min.pdf ({pages} pages).\n",
            "empty": "",
            "pages": banner + f"Output written on conference-30min.pdf ({pages - 1} pages).\n",
            "other": banner + f"Output written on talk.pdf ({pages} pages).\n",
            "none": banner + "! Emergency stop.\nNo pages of output.\n",
        }
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in cases.items():
                log = Path(tmp) / f"{name}.log"
                log.write_text(text)
                if name == "good":
                    self.assertEqual(read_log(log, pdf, pages)[0], text)
                else:
                    with self.assertRaises(ValueError, msg=name):
                        read_log(log, pdf, pages)
        errors = compile_errors(banner + "! Undefined control sequence.\n"
                                "l.19 \\undefinedmacro\n"
                                "!  ==> Fatal error occurred, no output PDF file produced!\n")
        self.assertEqual(len(errors), 1)
        self.assertIn("source line 19", errors[0]["detail"])

    def test_tracked_sample_pdf_has_no_pdf_blockers(self):
        proc = run("check_deck.py", str(SAMPLE / "conference-30min.pdf"),
                   "--tex", str(SAMPLE / "conference-30min.tex"), "--json")
        self.assertIn(proc.returncode, (0, 1), proc.stderr)
        result = json.loads(proc.stdout)
        # No log in the repository, so the run is partial and never "ship".
        self.assertEqual(result["verdict"], "incomplete")
        self.assertEqual(result["blockers"], [])
        self.assertNotIn("todo-placeholder",
                         {f["check"] for f in result["findings"]})


def source_checks(body: str) -> set[str]:
    """Run check_tex on a one-off deck written to a temporary folder."""
    from check_deck import check_tex
    deck = ("\\documentclass{beamer}\n\\begin{document}\n" + body
            + "\n\\end{document}\n")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "deck.tex"
        path.write_text(deck, encoding="utf-8")
        return {f["check"] for f in check_tex(path)}


class HouseRuleTitleTest(unittest.TestCase):
    BUTTON = ("\\hyperlink{bk}{\\beamergotobutton{Backup}}\n\\end{frame}\n"
              "\\begin{frame}{Backup}\\hypertarget{bk}{}Detail\\end{frame}")

    def frame(self, title: str, inner: str) -> str:
        return f"\\begin{{frame}}{{{title}}}\n{inner}"

    def test_a_button_on_the_conclusion_is_the_authors_choice(self):
        for title in ("Conclusion", "Concluding remarks", "Summary"):
            self.assertEqual(source_checks(self.frame(title, self.BUTTON)), set(), title)

    def test_todo_placeholder_is_listed_without_a_deduction(self):
        from check_deck import check_tex, score_findings
        deck = ("\\documentclass{beamer}\n"
                "\\newcommand{\\TODO}[1]{\\textbf{TODO: #1}}\n"
                "\\begin{document}\n\\begin{frame}{Main result}\n"
                "Effect: 0.12 (s.e.\\ \\TODO{need SE for col 3})\n"
                "\\end{frame}\n\\end{document}\n")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "deck.tex"
            path.write_text(deck, encoding="utf-8")
            findings = check_tex(path)
            todo = [f for f in findings if f["check"] == "todo-placeholder"]
            self.assertEqual(len(todo), 1)
            self.assertIn("\\TODO{need SE for col 3}", todo[0]["detail"])
            self.assertEqual(score_findings(findings),
                             score_findings([f for f in findings if f not in todo]))
            # The definition alone is not a placeholder.
            path.write_text(deck.replace("\\TODO{need SE for col 3}", "0.03"),
                            encoding="utf-8")
            self.assertNotIn("todo-placeholder",
                             {f["check"] for f in check_tex(path)})

    def test_violations_fixture_still_fires(self):
        from check_deck import check_tex
        found = {f["check"] for f in check_tex(ROOT / "tests/violations-test.tex")}
        self.assertIn("prose-columns", found)

    def test_one_box_does_not_make_two_columns_of_text_right(self):
        column = "\\begin{column}{.48\\textwidth}%s\\end{column}\n"
        box = "\\begin{block}{A case}Shops close at noon on Sundays\\end{block}"
        for left, right, asked in (("Shops close early", box, True), (box, box, False)):
            body = "\\begin{columns}\n" + column % left + column % right + "\\end{columns}"
            self.assertEqual("prose-columns" in source_checks(self.frame("Two kinds of shops", body)), asked)


class OverlayBuildTest(unittest.TestCase):
    def test_nav_build_pages(self):
        from check_deck import nav_build_pages
        nav = "".join(
            f"\\headcommand {{\\beamer@framepages {{{a}}}{{{b}}}}}\n"
            for a, b in ((1, 3), (4, 4), (4, 5), (4, 6), (4, 7), (8, 9)))
        self.assertEqual(nav_build_pages(nav, 9), {1, 2, 8})
        self.assertIsNone(nav_build_pages(nav, 10))  # stale .nav
        self.assertIsNone(nav_build_pages("", 9))


class LayoutBalanceTest(unittest.TestCase):
    W, H = 364.0, 273.0

    def page(self, draw):
        from check_deck import fitz
        doc = fitz.open()
        page = doc.new_page(width=self.W, height=self.H)
        page.insert_text((20, 30), "A frame title", fontsize=14)
        page.insert_text((20, 70), "One line of text above the figure.",
                         fontsize=11)
        page.insert_text((20, 85), "A second line of text.", fontsize=11)
        draw(page, fitz)
        return doc, page

    def layout(self, draw) -> bool:
        from check_deck import check_page
        doc, page = self.page(draw)
        found = {f["check"] for f in check_page(page, 2)}
        doc.close()
        return "layout-balance" in found

    def test_a_diagram_running_off_the_slide_is_not_sparse(self):
        def draw(page, fitz):
            page.draw_rect(fitz.Rect(20, 0.30 * self.H, 200, 1.02 * self.H),
                           color=(0, 0, 0))
        self.assertFalse(self.layout(draw))

    def test_a_footer_logo_does_not_fill_a_sparse_slide(self):
        def draw(page, fitz):
            page.draw_rect(fitz.Rect(300, 0.90 * self.H, 325, 0.90 * self.H + 25),
                           color=(0, 0, 0))
        self.assertTrue(self.layout(draw))


class MissingGlyphTest(unittest.TestCase):
    # Four lines from a real XeTeX log of a house-theme deck with ≥ and β in
    # text, wrapped at 79 columns as TeX writes them.
    WRAPPED = (
        "Missing character: There is no ≥ (U+2265) in font [lmsans10-regular]:mapping=te\n"
        "x-text;!\n"
        "Missing character: There is no β (U+03B2) in font [lmsans10-regular]:mapping=te\n"
        "x-text;!\n")

    def checks(self, log: str) -> list[str]:
        from check_deck import check_log
        return [f["check"] for f in check_log(log)]

    def test_wrapped_xetex_lines_are_blockers(self):
        from check_deck import check_log
        findings = check_log(self.WRAPPED)
        self.assertEqual([f["check"] for f in findings],
                         ["missing-glyph", "missing-glyph"])
        self.assertIn("'≥' (U+2265) is missing from font lmsans10-regular",
                      findings[0]["detail"])
        self.assertIn("'β' (U+03B2)", findings[1]["detail"])
        self.assertTrue(all(f["page"] is None for f in findings))

    def test_harmless_losses_are_notes(self):
        self.assertEqual(self.checks(
            'Missing character: There is no ; ("3B) in font nullfont!\n'),
            ["lost-char"])
        self.assertEqual(self.checks(
            "Missing character: There is no \u200b (U+200B) in font "
            "[lmroman10-regular]:mapping=tex-text;!\n"), ["lost-char"])

    def test_pdftex_form_and_clean_log(self):
        self.assertEqual(self.checks(
            "Missing character: There is no ^^b2 in font cmr10!\n"),
            ["missing-glyph"])
        self.assertEqual(self.checks("Overfull \\hbox (0.5pt too wide)\n"), [])

    def test_weights(self):
        from check_deck import HARD_BLOCKERS, NON_WAIVABLE_BLOCKERS, score_findings
        self.assertEqual(score_findings([{"check": "missing-glyph"}]), 90)
        self.assertEqual(score_findings([{"check": "lost-char"}]), 100)
        self.assertIn("missing-glyph", HARD_BLOCKERS)
        self.assertNotIn("missing-glyph", NON_WAIVABLE_BLOCKERS)

    def test_inherited_glyph_is_waived_by_a_baseline(self):
        from check_deck import check_log, classify_blocker_regressions
        findings = check_log(self.WRAPPED)
        inherited, new, _ = classify_blocker_regressions(findings, findings)
        self.assertEqual((len(inherited), new), (2, []))

class CropFigureTest(unittest.TestCase):
    PDF = str(SAMPLE / "conference-30min.pdf")

    def test_list_and_crop(self):
        self.assertEqual(run("crop_figure.py", self.PDF, "--page", "2",
                             "--list").returncode, 0)
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("a.png", "b.JPG"):
                out = Path(tmp) / "c" / name
                proc = run("crop_figure.py", self.PDF, "--page", "2",
                           "--bbox", "50,60,400,200", "--out", str(out))
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertGreater(out.stat().st_size, 0)

    def test_usage_errors_exit_2_without_a_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "d"
            cases = (
                ("--page", "2", "--bbox", "50,60,400,200",
                 "--out", str(folder / "a.pdf")),
                ("--page", "99", "--list"),
                ("--page", "2"),
            )
            for args in cases:
                proc = run("crop_figure.py", self.PDF, *args)
                self.assertEqual(proc.returncode, 2, args)
                self.assertNotIn("Traceback", proc.stderr)
            self.assertFalse(folder.exists())
            self.assertIn(".png, .jpg or .jpeg",
                          run("crop_figure.py", self.PDF, *cases[0]).stderr)


class CompileDeckTest(unittest.TestCase):
    def test_engine_directive(self):
        from compile_deck import engine_from_directive
        cases = {
            "% !TEX program = pdflatex\n\\documentclass{beamer}": ("pdflatex", None),
            "% !TEX program = xelatex\n": ("xelatex", None),
            "%!TEX program=lualatex\n": ("lualatex", None),
            "% !TEX TS-program = xelatex\n": ("xelatex", None),
            "% !TeX Program = LuaLaTeX\n": ("lualatex", None),
            "% !TEX program = latexmk\n": (None, "latexmk"),
            "\n" * 24 + "% !TEX program = pdflatex\n": (None, None),
            "\\documentclass{beamer}\n% just a comment\n": (None, None),
        }
        for text, expected in cases.items():
            self.assertEqual(engine_from_directive(text), expected, text)

    def test_pdftex_only_primitive(self):
        from compile_deck import pdftex_only_primitive
        log = ("! Undefined control sequence.\n"
               "l.7 \\pdfglyphtounicode\n"
               "                       {A}{0041}\n")
        self.assertEqual(pdftex_only_primitive(log), "\\pdfglyphtounicode")
        self.assertIsNone(pdftex_only_primitive(
            "! Undefined control sequence.\nl.19 \\undefinedmacro\n"))
        self.assertIsNone(pdftex_only_primitive("! Missing $ inserted.\n"))

    def test_text_mode_subprocesses_name_an_encoding(self):
        # text=True alone decodes TeX output in the locale's code page, which
        # crashed under GBK on a UTF-8 log.
        import ast
        for path in sorted(SCRIPTS.glob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if not (isinstance(node, ast.Call)
                        and isinstance(node.func, ast.Attribute)
                        and node.func.attr == "run"
                        and isinstance(node.func.value, ast.Name)
                        and node.func.value.id == "subprocess"):
                    continue
                keywords = {k.arg: k.value for k in node.keywords}
                text = keywords.get("text")
                if isinstance(text, ast.Constant) and text.value is True:
                    self.assertIn("encoding", keywords,
                                  f"{path.name}:{node.lineno}")


class NoNeedlessStepTest(unittest.TestCase):
    """What a script or the README can settle itself is not asked of the author."""

    def test_nobody_has_to_type_a_doubled_name_or_an_unfilled_path(self):
        for name in ("README.md", "README.zh-CN.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn("econ-slides:econ-slides", text, name)
            self.assertNotIn("<skill-dir>", text, name)
        for path in (*(SKILL / "templates").glob("*.tex"), *(SKILL / "templates").glob("*.md")):
            self.assertNotIn("<skill-dir>", path.read_text(encoding="utf-8"), path.name)

    @unittest.skipIf(os.name == "nt", "uses a shell script as the venv's Python")
    def test_scripts_find_the_venv_of_the_install_step(self):
        deck = str(SAMPLE / "conference-30min.pdf")
        spoken = [str(SAMPLE / "script.tex"), "--deck", str(SAMPLE / "conference-30min.tex"),
                  "--deck-pdf", deck, "--slot-minutes", "30"]
        with tempfile.TemporaryDirectory() as tmp:
            home, hidden = Path(tmp) / "home", Path(tmp) / "hidden"
            hidden.mkdir()
            for module in ("pymupdf", "fitz"):
                (hidden / f"{module}.py").write_text("raise ImportError('hidden')\n")
            env = {**os.environ, "HOME": str(home), "PYTHONPATH": str(hidden)}

            def ask(script="check_deck.py", *args):
                return subprocess.run([sys.executable, str(SCRIPTS / script), *(args or [deck])],
                                      capture_output=True, text=True, env=env, cwd=ROOT)
            missing = ask()
            self.assertEqual(missing.returncode, 2, missing.stderr)
            self.assertIn("where these scripts look for it", missing.stderr)
            own = home / ".venvs" / "econ-slides" / "bin" / "python"
            own.parent.mkdir(parents=True)
            own.write_text(f"#!/bin/sh\nunset PYTHONPATH\nHOME='{Path.home()}' exec '{sys.executable}' \"$@\"\n")
            own.chmod(0o755)
            found, plain = ask(), run("check_deck.py", deck)
            self.assertEqual((found.returncode, found.stdout), (plain.returncode, plain.stdout), found.stderr)
            # So do the two scripts that can do without PyMuPDF, but then see less.
            found, plain = ask("check_script.py", *spoken), run("check_script.py", *spoken)
            self.assertEqual((found.returncode, found.stdout), (plain.returncode, plain.stdout), found.stderr)
            texbin = Path(tmp) / "texbin"
            texbin.mkdir()
            for engine in ("xelatex", "pdflatex", "lualatex"):
                (texbin / engine).write_text("#!/bin/sh\nexit 1\n")
                (texbin / engine).chmod(0o755)
            env["PATH"] = f"{texbin}:/usr/bin:/bin"
            shutil.copy(deck, Path(tmp) / "talk.pdf")
            shutil.copy(SAMPLE / "conference-30min.tex", Path(tmp) / "talk.tex")
            found = ask("compile_deck.py", str(Path(tmp) / "talk.tex"))
            self.assertIn("talk.pdf beside the source", found.stdout + found.stderr)
            # A venv that does not start is "could not run", not a verdict.
            own.write_text("#!/no/such/python\n")
            broken = ask()
            self.assertEqual(broken.returncode, 2, broken.stderr)
            self.assertNotIn("Traceback", broken.stderr)
            # A venv without PyMuPDF gets the message once; the script does not call itself forever.
            own.write_text(f"#!/bin/sh\nexec '{sys.executable}' \"$@\"\n")
            again = ask()
            self.assertEqual((again.returncode, again.stderr.count("not importable")), (2, 1), again.stderr)

    @unittest.skipIf(os.name == "nt", "uses a shell script as the TeX engine")
    def test_a_tex_installation_that_is_not_on_path_is_used(self):
        import compile_deck
        with tempfile.TemporaryDirectory() as tmp:
            engine = Path(tmp) / "texbin" / "xelatex"
            engine.parent.mkdir()
            engine.write_text("#!/bin/sh\nexit 1\n")
            engine.chmod(0o755)
            deck = Path(tmp) / "talk.tex"
            deck.write_text("\\documentclass{beamer}\n\\begin{document}\n\\end{document}\n")
            with mock.patch.dict(os.environ, {"PATH": str(Path(tmp) / "empty")}), \
                    mock.patch.object(compile_deck, "installed_engine", lambda name: engine), \
                    mock.patch.object(sys, "argv", ["compile_deck.py", str(deck)]), \
                    mock.patch("sys.stdout"), mock.patch("sys.stderr"):
                self.assertNotEqual(compile_deck.main(), 0)
                self.assertEqual(shutil.which("xelatex"), str(engine))

    def test_a_marker_meant_as_text_is_told_the_way_out(self):
        import check_deck
        import pymupdf
        page = pymupdf.open().new_page()
        page.insert_text((72, 72), "2, 4, 8, ??")
        detail = check_deck.check_unresolved_markers(page, 1)[0]["detail"]
        self.assertIn("% econ-slides: allow-literal-marker ??", detail)
        self.assertLessEqual(len(detail), 160)  # round.py prints no more


if __name__ == "__main__":
    unittest.main()
