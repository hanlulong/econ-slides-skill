#!/usr/bin/env python3
"""List the numbers on the slides that the paper does not contain.

Usage:
    python3 <skill-dir>/scripts/check_numbers.py DECK.pdf PAPER [PAPER ...]
        [--all] [--json]

PAPER is the current paper, its appendix or an output file (.pdf, .tex, .txt,
.md, .csv). Prefer the compiled PDF: a .tex file is read as typed, without its
\\input files. For spoken numbers that no slide shows, see check_script.py.

What is checked: numbers with a decimal point (0.42 or .42), numbers like
3,214, and whole numbers followed by %, percent, percentage or basis points
(pp, bp), Prozent, Prozentpunkte, pour cent or points de pourcentage, in every
overlay view and at the foot of the slide. Whole numbers without such a unit
(years, counts, list numbers; also "25 Basispunkte") only get a line that names
those from 10 up, years aside, that the paper never prints: a sample may have
changed. Numbers inside included figures are not checked. A slide number matches if a number in the
paper rounds to it; signs are ignored; 24% also matches 0.24, but never 24 basis
points. Section, table and figure numbers are skipped.

Thousands may be written 3,214 or 3 214 or 3'214. Each file is read in its own
style: where most decimals have a comma, 4,1 and 0,214 are one number each,
18.204 is 18204, and 3,214 stays a whole number. Notes say so and name the
numbers on the slides that can be read in two ways, such as 3 214 or 18.204.

Every line is a prompt, not an error: a listed number may be out of date,
mistyped, derived on the slide, or rounded in another way. The reverse is
weaker than it looks: a number that is found may still be the wrong number, or
sit in another table. --all lists every number with the places where it occurs,
so that each one can be opened and confirmed.

Never replace a number because this list names it. Find its source first.

Exit status: 0 = the check ran, whatever it lists; 2 = could not run; 3 = the
tool crashed.
"""

from __future__ import annotations

import argparse
from bisect import bisect_left
from collections import defaultdict
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_deck import MATH_FONT_RE, fitz, open_pdf  # noqa: E402
from check_script import ONES, TENS  # noqa: E402
from compare_decks import read_deck  # noqa: E402
from tex_source import run_script, typeset_source  # noqa: E402

# Signs that no slide has. plain() writes them for a decimal comma and for a dot
# or a space between thousands; SHOWN turns them back.
POINT, DOT, SPACE = "\u066b\u066c\u066d"
SHOWN = str.maketrans({POINT: ",", DOT: ".", SPACE: " "})
GROUPS = f",'\u2019{DOT}{SPACE}"             # what may stand between thousands
# One number for sure: not $[120,180]$ or {100,200,500}.
GROUPED = re.compile("(?<![^\\s~$])\\d{1,3}[,'\u2019]\\d{3}(?!\\d|[,'\u2019]\\d)")
# A slash joins two numbers (0.42/0.24), but 3/18 and 12/05/2026 are no whole
# numbers to check, and a number after "x/" is part of an address.
NUMBER = re.compile(rf"(?<![\w.,])(?<![^\d%]/)(\d{{1,3}}(?:[{GROUPS}]\d{{3}})+(?:[.{POINT}]\d+)?|"
                    rf"\d*[.{POINT}]\d+(?:e[-+]?\d+)?|(?<!\d/)\d+(?:e[-+]\d+)?)"
                    r"(?!\d|[.,]\d)\s*(%|\\%|percentage points?\b|percent\b|per cent\b|"
                    r"pp\b|bps?\b|basis points?\b|Prozent(?:punkte?n?)?\b|pour cent\b|"
                    r"points? de pourcentage\b)?", re.I)
# A comma is part of a number only before exactly three digits and never after
# a decimal point: "(0.17,0.29)" holds two numbers.
COMMA = re.compile(r"(\.\d+),|,(?!\d{3}(?!\d))")
# 9 214,5 and 1 234 567. A PDF keeps no difference between a thin and a plain
# space, so 99 204 may also be two numbers: a note names it. "92 505-541" is a
# volume and its pages.
SPACED = re.compile(r"(?<![\w.,])[1-9]\d{0,2}(?:[ \u00a0\u2009\u202f]\d{3})+"
                    r"(?![-\u2013\u2212]?\d)")
# In a text with decimal commas: 4,1 and 0,214, and 3.214,5 and 1.234.567.
DECIMAL_COMMA = re.compile(rf"(?<![\w.,])(?:\d+,\d{{1,2}}|0,\d{{3,}}|[1-9]\d{{0,2}}"
                           rf"(?:[.'\u2019{SPACE}]\d{{3}})+(?:,\d+)?)(?!\d|[.,]\d)")
# N(0,1) and t = 1,2,... are no sign of either style.
PAIR = re.compile(r"[(\[{]\s*-?\d+,\d{1,2}\s*[)\]}]|\d+,\d+,\s*(?:\\[a-z]*dots|\.\.\.|\u2026)")
TWO_WAYS = re.compile(rf"[1-9]\d{{0,2}}[,{DOT}{SPACE}]\d{{3}}(?![{GROUPS}.{POINT}\d]).*")
DOI = re.compile(r"\b10\.\d{4,9}/\S+")
LENGTH = re.compile(r"[\d.]+(?:pt|em|ex|cm|mm|in|\\(?:text|line|column|paper)"
                    r"(?:width|height))\b")        # no space: "0.24 in small markets"
POINTER = re.compile(r"(?:Sections?|Sec\.|Tables?|Figures?|Fig\.|Equations?|Eq\.|Appendix|"
                     r"Chapter|Propositions?|§)\s*[~(]?$", re.I)
# The day of 16 April, April 16, 16th April and 12-14 May.
MONTH = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?"
         r"|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\b")
DAY = re.compile(rf"\b{MONTH}\.?\s*(?:\d\d?\s*[-\u2013]\s*)?[1-3]\d$")
DAY_FIRST = re.compile(rf"[1-3]\d(?:st|nd|rd|th)?(?:\s*[-\u2013]\s*[1-3]?\d(?:st|nd|rd|th)?)?\s+{MONTH}")
# Some math fonts give out the decimal point as ":" and the comma as ";".
MATH_SIGNS = str.maketrans(":;", ".,")
TEXT_FILES = {".tex", ".ltx", ".txt", ".md", ".csv", ".tsv"}


def numbers(text: str) -> list[tuple[str, float, float, str, int]]:
    """(as shown, value, half a unit of its last digit, unit, position)

    The unit is "%", "bp" or "". Bare whole numbers are left out on both sides:
    as page, section and item numbers they occur everywhere, so finding one
    proves nothing."""
    out = []
    for match in NUMBER.finditer(text):
        shown, said = match[1], match[2] or ""
        unit = said.lower()
        if shown.isdigit() and not unit \
                or POINTER.search(text[max(0, match.start() - 20):match.start()]):
            continue
        value = re.sub(f"[{GROUPS}]", "", shown.lower()).replace(POINT, ".")
        digits, _, power = value.partition("e")
        out.append((shown + ("%" if "%" in unit else f" {said}" if unit else ""),
                    float(value),
                    0.5 * 10.0 ** (int(power or 0) - len(digits.partition(".")[2])),
                    "bp" if unit[:1] == "b" else "%" if unit else "", match.start()))
    return out


def counts(text: str) -> list[str]:
    """Whole numbers from 10 up without a unit, such as 171 markets: no years, no 16 April, no
    Table 12, and not the sides of a tall bracket, which some fonts give out as 66664 and 77775."""
    return [m[1] for m in NUMBER.finditer(text) if m[1].isdigit() and not m[2]
            and len(m[1]) > 1 and not 1900 <= int(m[1]) <= 2100
            and not re.fullmatch("6{3,}4|7{3,}5", m[1])
            and not POINTER.search(text[max(0, m.start() - 20):m.start()])
            and not DAY.search(text[max(0, m.start() - 18):m.end(1)])
            and not DAY_FIRST.match(text[m.start(1):m.end(1) + 24])]


def in_words(text: str) -> set[str]:
    """Those that the paper spells out: twelve, twenty-five, two hundred."""
    ones, tens = (sorted(names, key=len, reverse=True) for names in (ONES, TENS))
    return {str(TENS.get(m[1].lower(), 0) + ONES.get((m[2] or "").lower(), 0) if m[1] else ONES[m[3].lower()])
            for m in re.finditer(rf"(?i)\b(?:({'|'.join(tens)})(?:[-\s]({'|'.join(ones)}))?|({'|'.join(ones)}))\b", text)
            } | {str(100 * ONES[w.lower()]) for w in re.findall(rf"(?i)\b({'|'.join(ones)})[-\s]hundred\b", text)}


def context(text: str, at: int) -> str:
    before, after = text[max(0, at - 99):at], text[at:at + 99]
    return " ".join(before.split()[-3:]) + (" " if before[-1:].isspace() else "") \
        + " ".join(after.split()[:4])


def plain(text: str, comma: bool) -> str:
    """The text with its numbers written so that NUMBER reads each as one."""
    text = DOI.sub(" ", text.replace("{,}", ",").replace("\u2212", "-"))
    text = SPACED.sub(lambda m: re.sub(r"\s", SPACE, m[0]), text).replace("\u2009", "")
    if comma:
        text = DECIMAL_COMMA.sub(
            lambda m: m[0].replace(".", DOT).replace(",", POINT), text)
    return COMMA.sub(r"\1, ", text)


def decimal_style(text: str) -> tuple[bool | None, list[str]]:
    """Does this text write 4,1 for 4.1? None when no number tells. Also the
    numbers that show it."""
    found = [n[0] for n in numbers(plain(PAIR.sub(" ", text), True))]
    commas = [n for n in found if POINT in n or n.count(DOT) > 1]
    points = [n for n in found if "." in n]
    return (len(commas) > len(points) if commas or points else None), commas


def with_points(text: str, comma: bool) -> str:
    """The same text with its numbers written as 3,214.5, for check_script.py."""
    return plain(text, comma).translate({ord(POINT): ".", ord(DOT): ",", ord(SPACE): ","})


def two_readings(text: str, comma: bool, commas: list[str]) -> list[str]:
    """The numbers that can be read in two ways, each with the way it is read."""
    unclear = {n.translate(SHOWN): "read as " + re.sub(f"[{GROUPS}]", "", n)
               for n, *_ in numbers(plain(text, comma))
               if TWO_WAYS.fullmatch(n) and (comma or SPACE in n)}
    if not comma:      # a few numbers like 4,1 or 1.234.567 in a text with points
        unclear |= {n.translate(SHOWN): "read as " + n.replace(DOT, ".").replace(POINT, " and ")
                    if POINT in n else "not read" for n in commas}
    return [f"{shown} ({how})" for shown, how in unclear.items()]


def source_text(path: Path) -> str:
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() in {".tex", ".ltx"}:
        text = LENGTH.sub(" ", typeset_source(text))
        for space in ("$", r"\,", "~"):
            text = text.replace(space, " ")
        # siunitx sets the thousands apart: \num{18204} prints 18 204
        text = re.sub(r"\\(?:num|SI|qty)\s*(?:\[[^]]*\])?\{\s*(\d{4,})",
                      lambda m: f" {int(m[1]):,}".replace(",", " "), text)
    elif path.suffix.lower() == ".csv" and ";" not in text.split("\n")[0]:
        # "3,214" in quotes is one number
        text = re.sub(r'("[^"\n]*")|,', lambda m: m[1] or "  ", text)
    return text


def pdf_text(page: fitz.Page) -> str:
    """Page text without raised digits, which would join a note mark to a number."""
    out = []
    for block in page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)["blocks"]:
        for line in block.get("lines", []):
            spans = [s for s in line["spans"] if s["text"].strip()]
            big = max((s["size"] for s in spans), default=0)
            out.append("".join(
                " " if s["size"] < 0.8 * big and s["flags"] & 1
                else s["text"].translate(MATH_SIGNS) if MATH_FONT_RE.search(s["font"])
                else s["text"] for s in line["spans"]))
    return "\n".join(out)


def read_source(path: Path) -> list[tuple[str, str]]:
    """The text of a source by place: a page or a line."""
    if path.suffix.lower() == ".pdf":
        with open_pdf(path) as doc:
            return [(f"p{page.number + 1}", pdf_text(page)) for page in doc]
    if path.suffix.lower() not in TEXT_FILES:
        raise ValueError(f"{path}: give a .pdf, .tex, .txt, .md or .csv file")
    return [(f"line {n}", line) for n, line in enumerate(source_text(path).split("\n"), 1)]


def view_text(words: list) -> str:
    """The words of one view. The cells of a table row, and an exponent and what
    follows it, stand on lines of their own: their numbers are never joined."""
    out, last = "", None
    for w in words:
        near = last and last.line == w.line and abs(last.y - w.y) < 1
        out += (" " if near else "\n") + (
            w.text.translate(MATH_SIGNS) if w.kind == "math" else w.text)
        last = w
    return out


class Source:
    def __init__(self, found: list[tuple[float, str, str]]):
        self.found = sorted(found, key=lambda f: f[0])
        self.values = [f[0] for f in self.found]

    def places(self, value: float, half: float, unit: str) -> list[str]:
        out: list[str] = []
        for scale in (1.0, 100.0) if unit == "%" else (1.0,):
            low, high = (value - half) / scale - 1e-9, (value + half) / scale + 1e-9
            for k in range(bisect_left(self.values, low), len(self.values)):
                if self.values[k] > high:
                    break
                if {unit, self.found[k][1]} != {"%", "bp"}:
                    out.append(self.found[k][2])
        return list(dict.fromkeys(out))


def check(deck: str, papers: list[str]) -> dict:
    _, slides, _ = read_deck(deck)
    # View by view, the last one first: a number and its unit stay together.
    views = [[view_text(view + slide.footer) for view in reversed(slide.views)]
             for slide in slides]
    whole = "\n".join(text for texts in views for text in texts)
    style, commas = decimal_style(whole)
    sources = [read_source(Path(paper)) for paper in papers]
    own = [decimal_style("\n".join(text for _, text in lines))[0] for lines in sources]
    # A file in which no number tells is read like the others.
    comma = next((s for s in (style, *own) if s is not None), False)
    notes = [f"this deck writes decimals with a comma: {commas[0].translate(SHOWN)} is "
             "read as one number"] if comma and commas else []
    # Whole numbers the paper prints, also as 18,204 or 18 204, but not the digits of 2.49, nor
    # the 204 of 18,204; in a .csv file a comma stands between two numbers.
    printed = {n for paper, lines, theirs in zip(papers, sources, own) for _, text in lines
               for form in (text if paper.lower().endswith(".csv") else GROUPED.sub(" ", text.replace("{,}", ",")),
                            re.sub(rf"(?<=\d)[{GROUPS}](?=\d{{3}})", "",
                                         plain(text, comma if theirs is None else theirs)))
               for n in re.findall(rf"(?<![\d.{POINT}])\d+(?!\d|[.{POINT}]\d*[1-9])", form)}
    printed |= {n for lines in sources for _, text in lines for n in in_words(text)}
    bare = defaultdict(list)
    for slide in slides:
        for n in dict.fromkeys(n for view in slide.views for n in counts(plain(view_text(view), comma))):
            if n not in printed:
                bare[n].append(slide.number)
    found: list[tuple[float, str, str]] = []
    for paper, lines, theirs in zip(papers, sources, own):
        theirs = comma if theirs is None else theirs
        if theirs != comma:
            sign, other = ("comma", "point") if theirs else ("point", "comma")
            notes.append(f"{Path(paper).name} writes decimals with a {sign}, the deck with a "
                         f"{other}: each is read in its own style")
        here = [(v, unit, place) for place, text in lines
                for _, v, _, unit, _ in numbers(plain(text, theirs))]
        if not here:
            raise ValueError(f"{paper}: no number could be read" + (
                " (a scanned PDF?)" if paper.lower().endswith(".pdf") else ""))
        name = Path(paper).name + " " if len(papers) > 1 else ""
        found += [(v, unit, name + place) for v, unit, place in here]
    source = Source(found)
    rows = []
    for slide, texts in zip(slides, views):
        seen, items = set(), []
        for text in (plain(text, comma) for text in texts):
            for label, value, half, unit, at in numbers(text):
                if (value, unit) not in seen:
                    seen.add((value, unit))
                    items.append({"number": label.translate(SHOWN),
                                  "context": context(text, at).translate(SHOWN),
                                  "places": source.places(value, half, unit)})
        rows.append({"slide": slide.number, "page": slide.pages[-1] + 1,
                     "title": slide.name, "backup": slide.backup,
                     "numbers": items})
    unclear = two_readings(whole, comma, commas)
    if unclear:
        notes.append(f"these can be read in two ways: {', '.join(unclear[:8])}"
                     + (f" and {len(unclear) - 8} more" if len(unclear) > 8 else ""))
    return {"paper_numbers": len(found), "notes": notes, "all_read": not unclear, "slides": rows,
            "counts_not_in_paper": bare}


def report(result: dict, show_all: bool) -> None:
    for note in result["notes"]:
        print(f"note: {note}")
    total = sum(len(r["numbers"]) for r in result["slides"])
    missing = 0
    for backup, heading in ((False, "Main slides"), (True, "Backup slides")):
        lines = []
        for row in result["slides"]:
            if row["backup"] != backup:
                continue
            todo = [n for n in row["numbers"] if show_all or not n["places"]]
            missing += sum(not n["places"] for n in row["numbers"])
            if todo:
                lines.append(f"  {row['slide']} (PDF p{row['page']})  {row['title'][:60]}")
            if len(todo) > 5 and not show_all:        # a table: no room for quotes
                lines.append(f"      {len(todo)} of {len(row['numbers'])}: "
                             + ", ".join(n["number"] for n in todo))
                continue
            for item in todo:
                place = ", ".join(item["places"][:6]) or "NOT FOUND"
                more = len(item["places"]) - 6
                lines.append(f"      {item['number']:<10} \"{item['context']}\""
                             + (f"  {place}" + (f" and {more} more" if more > 0 else "")
                                if show_all else ""))
        if lines:
            print(f"\n{heading}: " + ("every number with a decimal or a unit" if show_all else "not found in the paper"))
            print("\n".join(lines))
    print(f"\n{missing} of {total} numbers to trace by hand "
          f"({result['paper_numbers']} numbers read from the paper).")
    print("Not among them: whole numbers without a unit, such as the size of a sample. "
          + ("The paper never prints " + ", ".join(
              f"{n} (slide {', '.join(where)})" for n, where in result["counts_not_in_paper"].items())
             + ". Those below 10 and from 1900 to 2100 were not compared."
             if result["counts_not_in_paper"] else "Compare them by eye."))
    if not result["all_read"]:
        print("The numbers in the note above may be read wrongly: compare them by eye.")
    print("A number that was found may still be the wrong one: confirm headline "
          "numbers at their source (--all lists the places).")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("deck", metavar="DECK.pdf")
    parser.add_argument("paper", nargs="+", metavar="PAPER")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        for name in args.paper:               # the deck takes longer to read
            if not Path(name).is_file():
                raise ValueError(f"no such file: {name}")
        result = check(args.deck, args.paper)
    except (ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=1))
    else:
        report(result, args.all)
    return 0


if __name__ == "__main__":
    sys.exit(run_script(main, "check_numbers.py", "the numbers"))
