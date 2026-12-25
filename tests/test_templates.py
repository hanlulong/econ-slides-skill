"""What the starters must keep, and what 0.3.1 users rely on. Needs no TeX.

Structure only. Wording, layout, colors, bullets and the number of slides are
free: a starter that breaks a real rule is caught by check_deck.py, which the
"templates" section of run-tests.sh runs on every one of them.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "econ-slides"
TEMPLATES = SKILL / "templates"
SAMPLE = ROOT / "docs" / "sample-talk"
sys.path.insert(0, str(SKILL))

from scripts.check_script import deck_frames, script_blocks, tex_tree  # noqa: E402

ITEM = re.compile(r"\\item(?![A-Za-z@])")
TALKS = ("paper-talk.tex", "theory-talk.tex")
PAIRS = {"paper-talk.tex": "script.tex", "theory-talk.tex": "theory-script.tex",
         "discussion.tex": "discussion-script.tex"}


def bodies(deck: str) -> list[tuple[str, str]]:
    source = (TEMPLATES / deck).read_text(encoding="utf-8").split(r"\AppendixStart", 1)[0]
    return [(t.strip(), b) for t, b in re.findall(
        r"\\begin\{frame\}(?:<[^>]*>)?(?:\[[^]]*\])?\s*\{((?:[^{}]|\{[^{}]*\})*)\}(.*?)\\end\{frame\}",
        source, re.S)]


class StarterTest(unittest.TestCase):
    def test_script_blocks_follow_the_slides(self):
        for deck, script in PAIRS.items():
            frames = deck_frames(tex_tree(TEMPLATES / deck))
            _, blocks = script_blocks(tex_tree(TEMPLATES / script))
            main = [f["title"] for f in frames if not f["appendix"]]
            backups = [f["title"] for f in frames if f["appendix"]]
            spoken = [b["title"] for b in blocks if b["kind"] == "main"]
            answers = [b["title"] for b in blocks if b["kind"] == "qa"]
            with self.subTest(deck=deck):
                self.assertEqual(spoken, main)
                self.assertEqual([t for t in backups if t in answers], answers)

    def test_path_through_a_starter(self):
        for deck in TALKS:
            frames = bodies(deck)
            titles = [t.lower() for t, _ in frames]
            with self.subTest(deck=deck):
                opening = " ".join(t + b for t, b in frames[:2]).lower()
                self.assertTrue("question" in opening or "?" in opening,
                                "the question belongs on the first two slides")
                self.assertTrue(titles[-1].startswith("conclu"), titles[-1])
                for title, body in frames:
                    if re.match(r"(?:roadmap|outline)\b", title.lower()):
                        self.assertTrue(2 <= len(ITEM.findall(body)) <= 5, "roadmap")

    def test_title_and_numbers_come_from_one_place(self):
        for deck in TALKS:
            with self.subTest(deck=deck):
                self.assertIn(r"\title[\PaperShortTitle]{\PaperTitle}",
                              (TEMPLATES / deck).read_text(encoding="utf-8"))
        self.assertIn(r"\newcommand{\PaperTitle}", (TEMPLATES / "results.tex").read_text(encoding="utf-8"))


class CompatibilityTest(unittest.TestCase):
    """Names a 0.3.1 deck or a script around the tools may use. Add, never remove."""

    MACROS = r"""\AppendixStart \AuthorAffil \BackButton \Et \ExhibitReadingGap \ExhibitReadingGapRoomy
        \KeyIdea \PlaceNav \PlaceNavShift \RunIn \Takeaway \TakeawayWithNav \graycite ResultBox""".split()
    FLAGS = {
        "check_deck.py": "--allow-literal-marker --baseline-json --json --log --render-dir --tex",
        "check_script.py": "--deck --genre --json --slot-minutes --speaking-minutes --wpm",
        "compile_deck.py": "--build-dir --engine --json --output-directory --passes --themes-dir --timeout",
        "crop_figure.py": "--bbox --dpi --list --out --pad --page",
    }
    DECK_KEYS = """all_blockers allowed_literal_markers baseline blockers complete findings
        inherited_blockers new_blockers notes pages regression_score rendered resolved_blockers
        schema_version score skipped_checks undefined_refs verdict""".split()
    SCRIPT_KEYS = """blocks declared_minutes findings genre main_blocks planned_words qa_blocks
        qa_minutes qa_words slot_minutes speaking_minutes speech_window_minutes talking_minutes
        timing_mode unused_speaking_minutes warnings wpm""".split()

    def run_json(self, script: str, *args: str) -> dict:
        proc = subprocess.run([sys.executable, str(SKILL / "scripts" / script), *args, "--json"],
                              capture_output=True, text=True, encoding="utf-8")
        self.assertIn(proc.returncode, (0, 1), proc.stderr[-300:])
        return json.loads(proc.stdout)

    def test_theme_macros(self):
        for name in ("house", "clean", "boxed", "compat"):
            theme = SKILL / "themes" / f"econ-slides-{name}.sty"
            source = theme.read_text(encoding="utf-8")
            for macro in self.MACROS:
                with self.subTest(theme=theme.name, macro=macro):
                    self.assertRegex(source, r"\\(?:\w*command|newlength|newtcolorbox|\w*[eE]nvironment"
                                             r"|\w*DocumentCommand|def)\*?\s*\{?" + re.escape(macro)
                                             + r"(?![A-Za-z@])")

    def test_command_line_flags(self):
        for script, flags in self.FLAGS.items():
            source = (SKILL / "scripts" / script).read_text(encoding="utf-8")
            for flag in flags.split():
                with self.subTest(script=script, flag=flag):
                    self.assertIn(f'"{flag}"', source)

    def test_json_keys(self):
        deck, tex = SAMPLE / "conference-30min.pdf", SAMPLE / "conference-30min.tex"
        got = self.run_json("check_deck.py", str(deck), "--tex", str(tex))
        self.assertEqual(set(self.DECK_KEYS) - set(got), set())
        self.assertLessEqual({"check", "page", "detail"}, set(got["findings"][0]) if got["findings"]
                             else {"check", "page", "detail"})
        got = self.run_json("check_script.py", str(SAMPLE / "script.tex"), "--deck", str(tex),
                            "--slot-minutes", "30")
        self.assertEqual(set(self.SCRIPT_KEYS) - set(got), set())


if __name__ == "__main__":
    unittest.main()
