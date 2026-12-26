"""The guides, README and scripts must not drift apart. Needs no TeX.

Nothing here judges wording or style. Each test fails only when two files
disagree, a pointer leads nowhere, a tool is announced nowhere, private
material slipped in, or the required reading grew back.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "econ-slides"
sys.path.insert(0, str(SKILL))

from scripts import check_deck  # noqa: E402

GUIDES = [SKILL / "SKILL.md", *sorted((SKILL / "references").glob("*.md")),
          SKILL / "themes" / "README.md"]
PUBLIC_DOCS = [ROOT / "README.md", ROOT / "README.zh-CN.md", ROOT / "CONTRIBUTING.md",
               ROOT / "evals" / "README.md", *sorted((ROOT / "docs").rglob("*.md")), *GUIDES]
SCRIPTS = sorted((SKILL / "scripts").glob("*.py"))
COMMANDS = [p for p in SCRIPTS if 'if __name__ == "__main__"' in p.read_text(encoding="utf-8")]


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def flat(path: Path) -> str:
    return re.sub(r"\s+", " ", text(path))


def name(path: Path) -> str:
    return str(path.relative_to(ROOT))


def options(script: Path) -> set[str]:
    """The long options a script accepts."""
    return set(re.findall(r"[\"'](--[a-z][\w-]*)[\"']", text(script)))


class NumbersTest(unittest.TestCase):
    """A number stated in a guide equals the constant the checker uses."""

    STATED = {
        r"(\d+)\s+(?:extracted\s+)?text\s+lines": "MAX_TEXT_LINES",
        r"more\s+than\s+(\d+)\s+bullets": "MAX_BULLETS",
        r"(?:under|below)\s+(\d+(?:\.\d+)?)\s*pt\s+as\s+displayed": "SMALL_TEXT_PT",
    }

    def test_stated_limits_match_the_checker(self):
        for path in PUBLIC_DOCS:
            for pattern, constant in self.STATED.items():
                for value in re.findall(pattern, text(path)):
                    with self.subTest(file=name(path), constant=constant):
                        self.assertEqual(float(value), float(getattr(check_deck, constant)))

    def test_readme_lists_exactly_the_blocking_checks(self):
        for file, heading in (("README.md", "What blocks a deck"),
                              ("README.zh-CN.md", "哪些问题会阻止交付")):
            section = re.search(rf"^#+ {heading}\n(.*?)(?=^#+ |\Z)", text(ROOT / file), re.M | re.S)
            with self.subTest(file=file):
                self.assertIsNotNone(section, f"no section {heading!r}")
                listed = set(re.findall(r"^\| `([a-z-]+)` \|", section.group(1), re.M))
                self.assertEqual(listed, set(check_deck.HARD_BLOCKERS))


class ReadmeTest(unittest.TestCase):
    def test_every_guide_and_command_is_listed(self):
        for file in ("README.md", "README.zh-CN.md"):
            for path in [*(SKILL / "references").glob("*.md"), *COMMANDS]:
                with self.subTest(file=file, name=path.name):
                    self.assertIn(path.name, text(ROOT / file))

    def test_both_languages_have_the_same_sections(self):
        def levels(file: str) -> list[int]:
            body = re.sub(r"```.*?```", "", text(ROOT / file), flags=re.S)
            return [len(marks) for marks in re.findall(r"^(#+) ", body, re.M)]
        self.assertEqual(levels("README.md"), levels("README.zh-CN.md"))


class PointerTest(unittest.TestCase):
    """Every file, section and option named in a document exists."""

    def test_relative_links(self):
        for path in PUBLIC_DOCS:
            for target in re.findall(r"\]\((?!https?:|mailto:|#)([^)\s]+)\)", text(path)):
                with self.subTest(file=name(path), link=target):
                    self.assertTrue((path.parent / target.split("#")[0]).exists())

    def test_named_files_exist(self):
        own = {"structure-plan.md", "talk-preferences.md", "README.md", "SKILL.md"}
        known = {p.name for p in GUIDES} | own
        for path in GUIDES:
            for ref in re.findall(r"`(?:references/)?([\w-]+\.md)`", text(path)):
                with self.subTest(file=name(path), ref=ref):
                    self.assertIn(ref, known)
            for ref in re.findall(r"`((?:scripts|templates|themes|references)/[\w.-]+\.\w+)`", text(path)):
                with self.subTest(file=name(path), ref=ref):
                    self.assertTrue((SKILL / ref).exists())

    def test_section_pointers_start_with_a_heading(self):
        for path in GUIDES:
            for ref, rest in re.findall(r"`([\w-]+\.md)`,? §(.{1,80})", flat(path)):
                heads = re.findall(r"^#+ (.+)$", text(SKILL / "references" / ref), re.M)
                with self.subTest(file=name(path), pointer=f"{ref} §{rest[:40]}"):
                    self.assertTrue(any(rest.startswith(h) for h in heads))

    def test_every_guide_is_routed(self):
        named = set(re.findall(r"`([\w-]+\.md)`", text(SKILL / "SKILL.md")))
        self.assertEqual({p.name for p in (SKILL / "references").glob("*.md")} - named, set())

    def test_options_named_with_a_script_exist(self):
        known = {p.name: options(p) for p in SCRIPTS}
        for path in PUBLIC_DOCS:
            code = re.findall(r"```.*?```|`[^`]+`", text(path), re.S)
            for command in (c for block in code
                            for c in re.split(r"(?<!\\)\n|&&|;|\|", block.replace("\\\n", " "))):
                script = re.search(r"\b(\w+\.py)\b(.*)", command)
                if not script or script.group(1) not in known:
                    continue
                for flag in re.findall(r"(?<!\S)(--[a-z][\w-]*)", script.group(2)):
                    with self.subTest(file=name(path), script=script.group(1), flag=flag):
                        self.assertIn(flag, known[script.group(1)] | {"--help"})


class AnnouncedTest(unittest.TestCase):
    """Agents read the guides, not --help: a tool named in no guide is never used."""

    # The options of 0.3.1, on any script. Do not add to this list.
    OLD = set("""--allow-literal-marker --baseline-json --bbox --build-dir --deck --dpi --engine
        --genre --json --list --log --out --output-directory --pad --page --passes --render-dir
        --slot-minutes --speaking-minutes --tex --themes-dir --timeout --wpm""".split())

    def test_every_script_and_new_option_is_named_in_a_guide(self):
        sections = [part for path in GUIDES for part in re.split(r"(?m)^#+ ", text(path))]
        for script in COMMANDS:
            about = [part for part in sections if script.name in part]
            with self.subTest(script=script.name):
                self.assertTrue(about, "no guide names this script")
            for option in sorted(options(script) - self.OLD):
                with self.subTest(script=script.name, option=option):
                    self.assertTrue(
                        any(re.search(rf"(?<![\w-]){option}(?![\w-])", part) for part in about),
                        "no section of SKILL.md or a guide names this option with its script")


class OwnerTest(unittest.TestCase):
    """A rule with a number or a fixed term stands in one guide; others point to it.

    Moving a rule is free. A reworded rule shows as skipped: change its pattern here.
    """

    RULES = (r"4\.5:1", r"under 6 pt", r"\\scalebox", r"\\vfill", r"exp\(b\)", r"crop_figure\.py",
             r"Goodman-Bacon", r"1\.5.2 minutes per content slide", r"--baseline-json",
             r"\*\*Mixed papers\.\*\*")

    def test_no_rule_stands_in_two_guides(self):
        guides = {p.name: flat(p) for p in GUIDES if p.parent.name == "references"}
        for pattern in self.RULES:
            with self.subTest(rule=pattern):
                found = [guide for guide, body in guides.items() if re.search(pattern, body)]
                self.assertLess(len(found), 2, "keep the rule in one guide and point to it")
                if not found:
                    self.skipTest(f"no guide has {pattern!r}")


class ReadingBudgetTest(unittest.TestCase):
    """What a job makes an agent read stays at most two thirds of version 0.3.1, in words.

    A row that names a section, or a card of design-checks.md, counts that part only."""

    SHARE = 2 / 3
    BEFORE = {      # start of the job's row in SKILL.md: words to read for it in 0.3.1
        "New talk": 14810, "More of an existing deck": 14631, "Shorter, longer": 18237,
        "Discussant slides": 12110, "Speaker script": 6727}

    def reading(self) -> dict[str, set[tuple[str, str]]]:
        """Job: guides its row names, each with the section named for it, if any.
        "Same as above" repeats the last cell above."""
        jobs, above = {}, ""
        for job, first, then in re.findall(r"^\| (.+?) \| (.+?) \| *(.*?) *\|$", text(SKILL / "SKILL.md"), re.M):
            above = above if then == "same as above" else then
            jobs[job] = set(re.findall(r'`([\w-]+\.md)`(?:, section "([^"]+)")?', first + "; " + above))
        return jobs

    def words(self, guide: str, section: str) -> int:
        body = text(SKILL / "references" / guide)
        parts = re.split(r"(?m)^## ", body)
        if guide == "design-checks.md":     # one card: count the longest
            return len(parts[0].split()) + max(len(p.split()) for p in parts[1:] if not p.startswith("References"))
        if section:
            named = [p for p in parts if p.startswith(section + "\n")]
            self.assertEqual(len(named), 1, f"{guide} has no section {section!r}")
            return len(named[0].split())
        return len(body.split())

    def test_skill_file_is_short(self):
        self.assertLessEqual(len(text(SKILL / "SKILL.md").splitlines()), 230)

    def test_words_per_job(self):
        jobs = self.reading()
        for start, before in self.BEFORE.items():
            with self.subTest(job=start):
                rows = [guides for job, guides in jobs.items() if job.startswith(start)]
                self.assertEqual(len(rows), 1, "SKILL.md has no single row for this job")
                self.assertTrue(rows[0], "the row names no guide")
                words = len(text(SKILL / "SKILL.md").split()) + sum(self.words(*g) for g in rows[0])
                self.assertLessEqual(words, self.SHARE * before)


class UserFilesTest(unittest.TestCase):
    def test_templates_the_user_fills_in_stay_short(self):
        preferences = text(SKILL / "templates" / "talk-preferences.md")
        self.assertLessEqual(len(preferences.splitlines()), 45)
        self.assertIn("% econ-slides: waive", preferences)
        plan = text(SKILL / "templates" / "structure-plan.md")
        self.assertLess(plan.index("## Decisions"), plan.index("## Log"))


class PrivacyTest(unittest.TestCase):
    """Nothing in the public files points at private decks, papers or machines.

    Names and titles from private work must not be written here either. Keep
    them in a file outside the repository, one per line, and run with
    ECON_SLIDES_PRIVATE_WORDS=/path/to/that/file before a release.
    """

    TELLTALE = [r"/Users/[a-z]", r"/home/(?!runner)[a-z]", r"CloudStorage", r"Apps/Overleaf"]
    BINARY = {".png", ".pdf", ".jpg", ".ico"}

    @staticmethod
    def files() -> list[Path]:
        listed = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-co", "--exclude-standard", "-z"],
                                capture_output=True, text=True, encoding="utf-8")
        if listed.returncode == 0:
            paths = [ROOT / p for p in listed.stdout.split("\0") if p]
        else:
            paths = [p for p in ROOT.rglob("*") if p.is_file() and not p.is_relative_to(ROOT / ".git")
                     and "build-" not in str(p.relative_to(ROOT)) and p.suffix != ".pyc"]
        return [p for p in paths if p.exists() and p != Path(__file__).resolve()]

    def contents(self, path: Path) -> str:
        if path.suffix == ".pdf":
            import pymupdf
            with pymupdf.open(path) as doc:
                return " ".join([*(str(v) for v in doc.metadata.values()), *(p.get_text() for p in doc)])
        return "" if path.suffix in self.BINARY else path.read_text(encoding="utf-8", errors="replace")

    def scan(self, patterns: list[str]) -> list[str]:
        hits = []
        for path in self.files():
            body = re.sub(r"\s+", " ", self.contents(path))
            hits += [f"{name(path)}: pattern {n}" for n, p in enumerate(patterns, 1)
                     if re.search(p, body, re.I)]
        return hits

    def test_no_telltale_phrases(self):
        self.assertEqual(self.scan(self.TELLTALE), [])

    def test_local_word_list(self):
        words = os.environ.get("ECON_SLIDES_PRIVATE_WORDS")
        if not words:
            self.skipTest("ECON_SLIDES_PRIVATE_WORDS is not set")
        lines = [w.strip() for w in Path(words).read_text(encoding="utf-8").splitlines()]
        patterns = [rf"(?<!\w){re.escape(w)}(?!\w)" for w in lines if w and not w.startswith("#")]
        self.assertTrue(patterns, "the word list is empty")
        # Report line numbers of the list, never the words themselves.
        self.assertEqual(self.scan(patterns), [])


if __name__ == "__main__":
    unittest.main()
