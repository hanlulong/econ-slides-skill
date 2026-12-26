#!/usr/bin/env python3
"""Compile the decks in tests/decks/, run check_deck.py, compare with the deck's own notes.

    python3 tests/deck_cases.py [name ...]      # default: every deck

A deck states what the checker must say in comments, so a new regression test
is one new .tex file. Lines at the top of the file:

    % case: engines pdflatex xelatex     engines to build with (default xelatex)
    % case: blockers none                the exact set of blocking checks
    % case: finds missing-glyph β        a finding of this check whose text holds the rest
    % case: silent overfull edge-near    no finding of these checks
    % case: ignore layout-balance        leave these out of the "expect" lines
    % case: max-findings 8               at most this many findings in all
    % case: pages 23                     the exact number of PDF pages
    % case: colors 0072B2 009E73         words are printed in each of these colors

Inside a frame, all findings of that slide (its title must be unique):

    % expect: edge-overflow overfull
    % expect: clean          nothing is reported for this slide
    % expect: unseen         a defect no check can see yet; the test fails when
                             it is reported, so that the list stays true

Prints one PASS or FAIL line per deck and engine. Exit 1 on any failure.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "econ-slides" / "scripts"
DECKS = ROOT / "tests" / "decks"
BUILD = ROOT / "tests" / "build-suite" / "decks"
CASE_RE = re.compile(r"^%\s*case:\s*(\S+)\s+(.+?)\s*$", re.M)
FRAME_RE = re.compile(
    r"\\begin\{frame\}(?:<[^>]*>)?(?:\[[^]]*\])?\{((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}"
    r"(.*?)\\end\{frame\}", re.S)
EXPECT_RE = re.compile(r"^\s*%\s*expect:\s*(.+?)\s*$", re.M)
KEYS = {"engines", "blockers", "finds", "silent", "ignore", "max-findings", "pages", "colors"}


def run_json(script: str, *args: str) -> tuple[int, dict]:
    proc = subprocess.run([sys.executable, str(SCRIPTS / script), *args, "--json"],
                          capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    try:
        return proc.returncode, json.loads(proc.stdout)
    except json.JSONDecodeError:
        return proc.returncode, {"error": proc.stderr[-400:] or "no JSON"}


def plain(title: str) -> str:
    """A frame title as it reads on the slide."""
    title = re.sub(r"\\\\(?:\[[^]]*\])?", " ", title)
    title = re.sub(r"\\(?:scalebox|resizebox|textcolor)\s*(?:\{[^{}]*\})", "", title)
    return " ".join(re.sub(r"\\[A-Za-z]+\*?|[{}]", " ", title).split())


def pages_by_title(pdf: Path, titles: list[str]) -> dict[str, set[int]]:
    pages: dict[str, set[int]] = {title: set() for title in titles}
    with pymupdf.open(pdf) as doc:
        for number, page in enumerate(doc, 1):
            text = re.sub(r"\s+", " ", page.get_text())
            for title in titles:
                if title in text:
                    pages[title].add(number)
    return pages


def text_colors(pdf: Path) -> tuple[int, set[str]]:
    """The number of pages, and the colors that words are printed in."""
    with pymupdf.open(pdf) as doc:
        return doc.page_count, {f"{span['color']:06X}" for page in doc
                                for block in page.get_text("dict")["blocks"]
                                for line in block.get("lines", [])
                                for span in line["spans"] if span["text"].strip()}


def check_deck(tex: Path, engine: str) -> list[str]:
    source = tex.read_text(encoding="utf-8")
    build = BUILD / f"{tex.stem}-{engine}"
    status, built = run_json("compile_deck.py", str(tex), "--engine", engine,
                             "--build-dir", str(build))
    if not built.get("ok"):
        return [f"does not compile: {built.get('error') or built.get('hint') or status}"]
    pdf = build / f"{tex.stem}.pdf"
    status, result = run_json("check_deck.py", str(pdf), "--tex", str(tex),
                              "--log", str(pdf.with_suffix(".log")))
    if "findings" not in result:
        return [f"the checker gave no result (exit {status}): {result.get('error')}"]
    findings, problems = result["findings"], []
    show = [f"{f['check']} p{f['page']}: {f['detail'][:90]}" for f in findings]
    for key, value in CASE_RE.findall(source):
        words = value.split()
        if key == "blockers":
            want = set() if words == ["none"] else set(words)
            if set(result["blockers"]) != want:
                problems.append(f"blockers {result['blockers']}, expected {sorted(want)}")
                problems += [s for s in show if s.split()[0] in set(result["blockers"]) - want]
            if (status == 0) != (not want):
                problems.append(f"exit status {status}")
        elif key == "finds":
            rest = value[len(words[0]):].strip()
            if not any(f["check"] == words[0] and rest in f["detail"] for f in findings):
                problems.append(f"no {words[0]} finding with {rest!r}")
        elif key == "silent":
            problems += [f"unwanted {s}" for s in show if s.split()[0] in words]
        elif key == "max-findings":
            if len(findings) > int(words[0]):
                problems.append(f"{len(findings)} findings, at most {words[0]} expected")
                problems += show
        elif key == "pages":
            if text_colors(pdf)[0] != int(words[0]):
                problems.append(f"{text_colors(pdf)[0]} pages, expected {words[0]}")
        elif key == "colors":
            lost = sorted(set(words) - text_colors(pdf)[1])
            if lost:
                problems.append(f"no words are printed in {' '.join(lost)}")
        elif key not in KEYS:
            problems.append(f"unknown case key {key!r}")
    ignored = {w for key, value in CASE_RE.findall(source) if key == "ignore" for w in value.split()}
    expected = [(plain(title), EXPECT_RE.search(body).group(1).split())
                for title, body in FRAME_RE.findall(source) if EXPECT_RE.search(body)]
    pages = pages_by_title(pdf, [title for title, _ in expected])
    for title, want in expected:
        got = {f["check"] for f in findings
               if f["page"] in pages[title] or f.get("title") == title
               or (f["page"] is None and title[:40] in f["detail"])} - ignored
        if not pages[title] and not got:
            problems.append(f"slide {title!r} is not in the PDF and nothing reports it")
        elif want == ["unseen"] and got:
            problems.append(f"{title!r} is now reported ({' '.join(sorted(got))}): change 'unseen' "
                            "here and the README's list of what no check sees")
        elif want in (["clean"], ["unseen"]):
            if got:
                problems.append(f"control {title!r} is reported: {' '.join(sorted(got))}")
        elif got != set(want):
            problems.append(f"{title!r}: expected {' '.join(want)}, got {' '.join(sorted(got)) or 'nothing'}")
    return problems


def main(names: list[str]) -> int:
    decks = sorted(DECKS.glob("*.tex"))
    unknown = set(names) - {deck.stem for deck in decks}
    if unknown:
        print(f"error: no deck {', '.join(sorted(unknown))} in {DECKS}", file=sys.stderr)
        return 2
    failed = 0
    for tex in decks:
        if names and tex.stem not in names:
            continue
        cases = dict(CASE_RE.findall(tex.read_text(encoding="utf-8")))
        for engine in cases.get("engines", "xelatex").split():
            problems = check_deck(tex, engine)
            failed += bool(problems)
            print(f"  {'FAIL' if problems else 'PASS'}  {tex.stem} [{engine}]")
            for problem in problems:
                print(f"          {problem}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
