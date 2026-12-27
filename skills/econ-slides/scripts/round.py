#!/usr/bin/env python3
"""Run one round of checks on a talk and list what is still open.

Usage:
    python3 <skill-dir>/scripts/round.py talk.tex [--plan structure-plan.md]
        [--before OLD.pdf [--slides 6,7] [--allow KINDS] [--packet OUT.pdf] [--full]]
        [--accepted TALK.pdf [TALK2.pdf ...]] [--style-of TALK.pdf]
        [--script script.tex (--speaking-minutes 20 | --slot-minutes 30 --genre seminar)
         [--wpm 120] [--ignore-macro NAME]] [--engine NAME] [--build-dir DIR]
    python3 <skill-dir>/scripts/round.py talk.tex --find "words" [--script script.tex]

A round compiles the deck, looks for visible faults, compares it with the earlier PDF,
searches slides and speech for decided words (rows "keep", "avoid", "replaced" of the
plan, "Avoid:" lines of talk-preferences.md) and times the script. It writes a reading
sheet, build/reading.txt: say there for each slide what it teaches, where a listener
stops, what looks wrong and whether it is true. An answer stays until its slide looks
different. With --before the sheet holds what the changes touch, and asks each sentence
that a new number or exhibit may have made false (--full: every slide, as in a new talk);
for an edit of one or two slides (--slides) it asks only what is still true. Keep the
.nav and .log of a build beside its earlier PDF.
--accepted: talks on this paper that the author stands behind. Lists the main slides that
all of them have and this deck has not. A row | cut | title | main talk | reason | of the
plan settles one. --style-of: the last talk of the person who speaks now, on any paper.
Compares boxes and tints, small notes, text beside something, and words per slide.
--find lists every slide and script block with a phrase. If the folder of the deck is
synced or shared, name a --build-dir outside it; give each deck of one folder its own.

Exit status: 0 = nothing open, which is not approval; 1 = something is open, or the deck
does not compile; 2 = could not run; 3 = the tool crashed.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
from typing import NamedTuple
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_script as cs  # noqa: E402
from check_deck import (  # noqa: E402
    ADVICE, LOOK, clipped_drawings, finding_signature, fitz as pymupdf, short_place)
from compare_decks import (  # noqa: E402
    SAME_SLIDE, Slide, decimal_points, match_slides, middle_in, read_deck, states_size, word_length)
from compile_deck import engine_from_directive, engine_from_evidence, pdf_engine  # noqa: E402
from tex_source import (  # noqa: E402
    command_calls, expand_macros, frames, plain_title, read_source, run_script, zero_arg_macros)

SHEET = """\
For the assistant, not the author: answer from the page images, not from memory, and run
round.py again. STOP and LOOK close with an answer that starts with "none" and has no "but".
POINT  what the slide teaches, in your own words
STOP   the first words a listener cannot follow, quoted, and why; or: none. Look up which
       slide explained each new word, symbol and mark
LOOK   {look}
TRUE?  {true}
What a round took off this sheet stands in round/reading-before.txt.

"""
WHOLE = {"look": """what the author would circle on this page: an exhibit squeezed beside text; a box,
       tint or gray note nobody needs; more points than one can keep; tiny labels; overlaps;
       uneven gaps; cramped or empty spots; something off center; or: none. If "on this
       page" lists something, write "none; " and, in four words or more,
       what each tells the room that plain text would not""",
         "true": """yes, and the table, panel or slide you judged it against; or: no, and what is
       false. Sentence by sentence, each on a line that starts with yes or no"""}
CHANGES = {"look": """what your change did to the page: tiny labels, uneven gaps, something squeezed or
       off center, a note nobody needs. What it left there: a title that the exhibit does
       not show at one look; two comparisons mixed in one legend. Or: none; after a changed
       exhibit "none; " and, in four words or more, what on it shows the title.
       What was so before you: name it, and offer the repair; the line may stay open""",
           "true": """yes; or: no and why, judged against the figure or table as it is now; or, for
       a result that only says again what the slide or the paper assumes: "no, assumed\""""}
ALL = "all of this slide"
GREEK = re.compile(r"\\(?:var)?(alpha|beta|gamma|delta|epsilon|zeta|eta|theta|iota|kappa|lambda|mu|nu|xi|pi|rho"
                   r"|sigma|tau|upsilon|phi|chi|psi|omega)(?![A-Za-z])")
CLOSING = re.compile(r"(?i)(?:(?:summary(?!\s+stat)|conclu\w+|(?:key )?take-?aways?)\b|\u7ed3\u8bba|\u603b\u7ed3|\u5c0f\u7ed3)")
NO_CONTENT = re.compile(r"(?i)(?:(?:selected |main )?references|bibliography|outline|road ?map|agenda|plan of (?:the )?"
                        r"talk|thank(?:s| you)\b.*|questions\??|appendix|backup(?: slides)?|\u63d0\u7eb2|\u76ee\u5f55|\u8c22\u8c22.*"
                        r"|\u53c2\u8003\u6587\u732e|\u9644\u5f55)\W*$")
NONE = re.compile(r"(?!.*\b(?:but|except|though)\b)(?:(?:none|nothing|n/?a)\b|no\s*(?:[.,;:(-]|$)|-+$)")
SIGN = cs.CJK + "\u0370-\u03ff"                    # each is a word: \u03bb in \u03bbt
TOKEN = re.compile(rf"[{SIGN}]|\d+(?:[.,]\d+)*|[^\W\d_{SIGN}]+|%")
START = rf"(?:(?<![^\W{SIGN}])(?<!\d[.,])|(?=[%{SIGN}]))"          # 3.4 is not in 13.45
END = rf"(?:(?![^\W{SIGN}])(?![.,]\d)|(?<=[%{SIGN}]))"
FORMAT = re.compile(r"(\\(?:(?:text|math)(?:bf|it|rm|sf|tt|sc|up|md|normal|color)?|emph|alert|structure"
                    r"|underline|mbox|bm|boldsymbol|color)(?![A-Za-z])\*?)(?:<[^>]*>)?")


class Stop(Exception):
    """The round could not run."""


def tool(name: str, *args, most: int = 1):
    """The --json output of another script of this skill."""
    done = subprocess.run([sys.executable, str(HERE / name), *map(str, args), "--json"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode > most or not done.stdout.strip():
        lines = done.stderr.strip().splitlines() or ["no result"]
        raise Stop(f"{name}: {lines[-1].replace('error: ', '', 1)}")
    return json.loads(done.stdout)


def short(text: str, room: int = 200) -> str:
    return textwrap.shorten(text, room, placeholder=" ...")


def show(path: Path) -> str:
    return os.path.relpath(path) if path.is_relative_to(Path.cwd()) else str(path)


# ------------------------------------------------- words on slides and in speech ---

def plain(text: str) -> str:
    """Without case, accents and line breaks; "percent" and "%" are one sign, .42 is 0.42."""
    text = unicodedata.normalize("NFKD", re.sub("[\u00b4`\u00a8\u02c6\u02dc\u00b8\u00ad]", "", text))
    text = "".join(c for c in decimal_points(text) if not unicodedata.combining(c))
    text = re.sub(r"(?<![\w.])\.(?=\d)", "0.", text.casefold().replace("\u0131", "i").replace("\u2206", "\u03b4"))
    return re.sub(r"\bper ?cent\b", "%", re.sub(r"\s+", " ", text)).strip()


def says_none(text: str) -> bool:
    """"None, but ..." is no such answer; "none; all but two dots lie above zero" is one."""
    return bool(NONE.match(re.sub(r"\ball but (?=(?:one|two|three|four|five|\d+)\b)", "all ", plain(text))))


def numbers(text: str) -> set[str]:
    """In digits, also "six"; 12,480 and 12 480 also as 12480."""
    text, words = plain(text), cs.ONES | cs.TENS
    return {re.sub(r"\D", "", n) for n in re.findall(r"(?<![\d.,])\d{1,3}(?:[ ,]\d{3})+(?![\d.,]*\d)", text)} | {
        str(words.get(t, t)) for t in TOKEN.findall(text) if t in words or t[0].isdigit()}


def forms(text: str) -> list[str]:
    """Twice: a hyphen at the end of a line may belong to the word or to the line."""
    return [plain(text), plain(re.sub(r"(?<=\w)[-\u2010\u00ad]\s*\n\s*(?=\w)", "", text))]


def pattern(words: str) -> re.Pattern | None:
    """Finds a phrase in ``forms``, whatever punctuation stands between its words."""
    text, out, end = plain(words), "", 0
    for m in TOKEN.finditer(text):
        joint = r"[\W_]+" if " " in text[end:m.start()] and m[0] != "%" else r"[\W_]*"
        out, end = out + (joint if out else "") + re.escape(m[0]), m.end()
    return re.compile(START + out + END) if out else None


class Decision(NamedTuple):
    kind: str            # keep, avoid or replaced
    words: str
    slides: bool         # where: on slides, in speech
    speech: bool
    but: str             # "except when ..." or "on slide 3": a reader has to judge
    new: str = ""        # what a row "old -> new" puts there


def decisions(path: Path) -> list[Decision]:
    """From the table rows keep, avoid and replaced, and from lines such as
    "Avoid: word, other word (speech; because ...; except when ...)"."""
    text = re.sub(r"(?s)<!--.*?-->", "", path.read_text(encoding="utf-8", errors="replace"))
    found, quotes = [], "\"\u201c\u201d\u201e"
    for line in re.sub(r"\n[ \t]+(?![-*+|\s])", " ", text).splitlines():
        cells = [c.strip(" \t*_`") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))] + ["", ""]
        kind, said, where = cells[0].lower(), cells[1], cells[2].lower()
        listed = re.match(r"\s*(?:[-*+]\s+)?\**avoid\**:\**\s*(.*?)\s*(?:\(((?:slides?|speech|spoken|script|both"
                          r"|all|because|except|unless)\b.*|[^()]*)\))?[.\s]*$", line, re.I)
        if listed:
            kind, said, where = "avoid", listed[1], (listed[2] or "").lower()
        elif "|" not in line or kind not in ("keep", "avoid", "replaced"):
            continue
        old, _, new = re.sub(r"\s*(?:-+>|=>|\u2192)\s*", "\n", said, count=1).partition("\n")
        said, new = (old, new) if old and kind == "replaced" else (said, "")     # "6 percent -> 2 percent"
        parts = re.findall(f"(?:[{quotes}][^{quotes}]*[{quotes}]|[^,;])+", said) if listed else [said]
        phrases = [p for part in parts for p in (re.findall(f"[{quotes}](.+?)[{quotes}]", part)
                                                 if part.strip()[:1] in tuple(quotes) else [part])]
        scope = re.split(r"[;:]|\b(?:because|since|except|unless)\b", where)[0].strip()
        speech, slides = bool(re.search("script|speech|spoken", scope)), "slide" in scope
        but = re.search(r"\b(?:except|unless)\b.+ .*", re.sub(r"\s*when\W*$", "", where))
        limit = but[0] if but else f"on {scope}" if re.search(r"slide.*\d", scope) else ""
        rules = [(p, limit) for p in phrases]
        if kind == "avoid" and phrases == [said] and not listed:          # one phrase, or several words?
            rules += [(p, "if its row lists single words; give each its own row")
                      for p in re.split("[,;]", said) if p != said]
        found += [Decision(kind, p.strip(" *_`"), slides or not speech, speech or not slides, limit, new)
                  for p, limit in rules if pattern(p) and not re.match(r"[\s*_`]*\[", p)]   # a prompt is no decision
    return found


def plan_rows(path: Path, kind: str) -> list[list[str]]:
    """The cells of the table rows of one kind, without the prompts of an empty form."""
    text = re.sub(r"(?s)<!--.*?-->", "", path.read_text(encoding="utf-8", errors="replace"))
    rows = [[c.strip(" \t*_`") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
            for line in text.splitlines() if line.lstrip().startswith("|")]
    return [row + [""] * (4 - len(row)) for row in rows if row[0].lower() == kind
            and len(row) > 1 and row[1] and not re.fullmatch(r"\[[^]]*\]", row[1])]


def filled(cell: str) -> bool:
    """Not empty, nor a prompt such as [...]."""
    return bool(re.search(r"[^\W\d_]{2}", re.sub(r"\[.*?\]", "", cell)))


def plan_open(path: Path, macros: dict[str, str], words: list[list[str]], whole: bool) -> list[str]:
    """Rows of the plan without an outcome: a note nobody answered, and what a part of the talk
    is there for ("studied", "why", "means", "ending") if its words stand on no main slide.
    ``whole``: a new talk, whose plan has to fill these rows."""
    still = [f"note \"{short(row[1], 80)}\": say in {path.name} what was done with it"
             for row in plan_rows(path, "note") if not filled(row[3])]
    whole = whole and "Why each part is there" in path.read_text(encoding="utf-8", errors="replace")
    for kind, asks in (("studied", "what is studied (an event, a policy, a choice, a market, a method), by slide 2"),
                       ("why", "why each part of the talk is needed, on its first slide"),
                       ("means", ""), ("ending", "the paper's own closing points")):
        rows = [row for row in plan_rows(path, kind) if filled(row[2]) or filled(row[3])]
        if not rows and asks and whole:
            still.append(f"{path.name} has no filled row \"{kind}\": {asks}. If the talk needs none, write none and why")
        for row in rows:
            where = f"{path.name}, {kind}, {short(row[1], 60)}"
            if any(re.match(r"(?i)none\b(?! of\b)", cell) for cell in row[2:4]):
                continue
            said = re.findall("[\"\u201c](.+?)[\"\u201d]", row[3]) or [row[3]]
            find = [pattern(printed(x, macros)) for x in said]
            if filled(row[3]) and None in find:
                still.append(f"{where}: was not searched; write the words as they print")
            elif not filled(row[3]) or not all(any(f.search(t) for texts in words for t in texts) for f in find):
                still.append(f"{where}: \"{short(' / '.join(said), 80)}\" stands on no main slide")
    return still


def printed(words: str, macros: dict[str, str]) -> str:
    r"""Words copied from the source as they print: \textbf{treated}, $\tau=0.5$. Nothing if
    a command is left that only TeX can read."""
    def greek(m: re.Match) -> str:
        size, name = "CAPITAL" if m[1][0].isupper() else "SMALL", m[1].upper().replace("LAMBDA", "LAMDA")
        try:
            return unicodedata.lookup(f"GREEK {size} LETTER {name}")
        except KeyError:
            return m[0]
    text = re.sub(r"\\(?:var)?([A-Za-z]+)\s*", greek, expand_macros(words, macros))
    return "" if re.search(r"\\[A-Za-z]", FORMAT.sub("", text)) else plain_title(FORMAT.sub(r"\1", text))


def spoken(path: Path, titles: list[str], macros: dict[str, str], notes: list[str]) -> list[tuple[str, list[str]]]:
    """(block, its words) of a script without its notes; one piece if no block is found."""
    if path.suffix.lower() not in (".tex", ".ltx"):
        try:
            return [("the script", forms(path.read_text(encoding="utf-8")))]
        except UnicodeDecodeError:
            raise Stop(f"{path.name} is not plain text; save it as .tex, .md or .txt") from None
    src = read_source(path).text
    opening, blocks = cs.script_blocks(src, titles, notes, macros)
    whole = cs.spoken_text(src.partition(r"\begin{document}")[2] or src, macros | zero_arg_macros(src),
                           cs.note_macros(src, notes))
    return [(f"script {b['title'][:50]!r}", forms(b["body"])) for b in (opening, *blocks) if b] \
        or [("the script", forms(whole))]


def statements(slide: Slide) -> list[str]:
    """What the slide says: its title, unless that is one word such as Data, and its sentences."""
    found = [slide.title] if word_length(slide.title) > 1 or states_size(slide.title) else []
    for text in (" ".join(w.raw for w in part) for part in slide.sentences()):
        found += [] if any(text in f for f in found) else [text]
    return found


# --------------------------------------------- what changed, and the reading sheet ---

def differences(old: Path, new: Path, slides: dict[int, Slide], *options) -> dict:
    """compare_decks.py, with ``page``, the first PDF page of each slide of ``new``: without
    .nav files it may take a view for a slide of its own."""
    diff = tool("compare_decks.py", old, new, *options)
    first = {p + 1: page for page, s in slides.items() for p in s.pages}
    for row in diff["slides"]:
        row["page"] = row["after"] and first[row["after"]["pages"][0]]
    return diff


def replaced(rows: list[dict], rounded: bool = True) -> set[str]:
    """The numbers that a change took off its slide. They may still stand elsewhere,
    ``rounded``: also 6.13 as 6.1 or 6. A word such as "two" that only went away is none."""
    gone = set()
    for was, now in ((c["before"], c["after"]) for r in rows for c in r["changes"] if "before" in c):
        sides = [numbers(text) for text in (was, now)]
        if rounded:                                  # but 0.62 is not 1
            sides = [{f"{float(n) + 1e-9:.{k}f}" for n in side if re.fullmatch(r"\d+\.\d+", n)
                      for k in range(n.startswith("0."), len(n.partition(".")[2]))} | side for side in sides]
        gone |= sides[0] - sides[1] if sides[1] or re.search(r"\d", was) else set()
    return gone


def answer(block: str, key: str) -> str:
    """However it was typed: "POINT: ...", "- **Point:** ...", on one or more lines."""
    key, stop = (rf"^[-*> \t]*{k}[* \t]*:" for k in (key, "(?:POINT|STOP|LOOK)"))
    found = re.findall(rf"(?ims){key}(.*?)(?={stop}|^(?:\W*\||\W*on this page\W*:[^\n]*\n\W*LOOK\b"
                       r"|Not asked, because)|\Z)", block)
    return re.sub(r"^(?:[-*>\u2022]\s+)+", "", " ".join(" ".join(found).split())).strip("* ")


def first_seen(slides: dict[int, Slide], title_page: int) -> dict[int, list[str]]:
    """The short forms and Greek letters that a listener meets first on each slide."""
    seen: set[str] = set()
    found = {}
    for page, s in slides.items():
        text = unicodedata.normalize("NFKC", " ".join(w.raw for w in s.words() if page != title_page))
        found[page] = [t for t in dict.fromkeys(re.findall(r"[\u0391-\u03c9]|\b[A-Z]{2,}\b", text)) if t not in seen]
        seen.update([] if s.backup else found[page])
    return found


def kept_answers(sheet: Path, read: Path, pdf: Path, slides: dict[int, Slide], title_page: int,
                 terms: dict[int, list[str]]) -> tuple[dict, dict, list[dict]]:
    """The answers that still hold, by page of ``pdf``, "" where one holds no more, and what
    changed since. ``read`` is the PDF the sheet was written for: compare_decks.py says
    which slides look the same as there."""
    points, true, rows = {}, {}, []
    if sheet.is_file() and read.is_file() and pdf_engine(read) == pdf_engine(pdf):
        old = {m[2] and int(m[2]) or m[1]: block for block in re.split(
            r"(?m)^(?=## )", sheet.read_text(encoding="utf-8", errors="replace"))
            if (m := re.match(r"## +(\w+)(?:.*?\(PDF p\. (\d+)\))?", block))}
        rows = [r for r in differences(read, pdf, slides)["slides"] if r["page"] not in (None, title_page)]
        stale, gone = any(r["exhibit"] for r in rows), replaced(rows)
        for page, row in ((r["page"], r) for r in rows if r["before"]):
            block = old.get(row["before"]["pages"][0]) or old.get(row["before"]["slide"], "")
            known = re.search("(?m)^first seen here:(.*)", block)
            point, stop, look = (answer(block, key) for key in ("POINT", "STOP", "LOOK"))
            same, said = set(row["kinds"]) <= SAME_SLIDE, " ".join(statements(slides[page]))
            if same and (point or stop or look):
                explained = not known or set(terms[page]) <= set(re.findall(r"[^\s,]+", known[1]))
                points[page] = point, stop if explained else "", look   # or the slide that explained a term is gone
            for x, a in re.findall(
                    r"(?ms)^\W*?\| ([^\n]*) \| \W*?TRUE\?(.*?)(?=^\W*?\| [^\n]* \| \W*?TRUE\?|"
                    r"^[-*> \t]*(?:POINT|STOP|LOOK)[* \t]*:|^Not asked, because|\Z)", block):
                over = not same or stale and states_size(said) or gone & numbers(said) if x == ALL \
                    else stale or gone & numbers(x)
                told = [re.sub(r"(?i)^\s*(?:[-*>\u2022]|\d+[.)](?=\s+\W*(?:yes|no)\b))\s+", "", line)
                        .strip().lstrip("*_`") for line in a.splitlines()]
                no = next((k for k, t in enumerate(told) if re.match(r"(?i)no\s*(?:[:;,.(-]|$)", t)), 0)
                true[page, x] = "" if over else " ".join(                          # a "no" comes first
                    filter(None, told[no:] + told[:no])).strip("*_`|. ")
    return points, true, rows


def extras(slide: Slide, page) -> str:
    """What a slide adds to plain text and one exhibit, so that somebody asks what it is for:
    boxes and tints behind words, small notes that are no source, text beside something."""
    words = [w for w in slide.views[-1] if not w.head]
    if not words:
        return ""
    wide, body = page.rect.width, sorted(w.size for w in words)[len(words) // 2]
    links = [pymupdf.Rect(link["from"]) for link in page.get_links()]

    def said(some: list) -> str:
        return " ".join(w.raw for w in some)

    def quoted(some: list) -> str:
        return f"\"{said(some[:4])}{' ...' if len(some) > 4 else ''}\""

    held = []
    for item, box in clipped_drawings(page):
        ink, path = [c for c in (item.get("fill"), item.get("color")) if c and min(c) < .985], item["items"]
        if not item.get("fill") and not any(i[0] in ("re", "qu") for i in path) \
                and abs(path[-1][-1] - path[0][1]) > 1:
            continue                                                           # a curve or an arrow is no box
        if ink and page.rect.contains(box + (-1, -1, 1, 1)) and not any(       # no bar of the theme, no button
                box.intersects(link) and box.width < 1.6 * link.width for link in links):
            inside = [w for w in words if box.contains((w.box.tl + w.box.br) / 2)]
            held += [inside] if word_length(said(inside)) > 1 else []
    boxes: list = []
    for inside in sorted(held, key=len, reverse=True):
        boxes += [] if any({*map(id, inside)} <= {*map(id, other)} for other in boxes) else [inside]
    lines = defaultdict(list)
    for w in words:
        lines[round(w.y)].append(w)
    notes, last = [], 0
    for y in sorted(lines):
        pale = [w for w in lines[y] if w.size < .7 * body or w.size < .85 * body and max(
            rgb := w.colour.to_bytes(3, "big")) - min(rgb) < 40 and 80 < sum(rgb) / 3 < 200]
        head = re.match(r"(?i)notes?\b", said(pale))
        if pale and not head and 0 < y - last < 1.6 * pale[0].size:            # the next line of a note
            last = y
        elif word_length(said(pale)) > 2:
            last = y
            if head or not re.search(r"(?i)^sources?\b|\b(?:19|20)\d\d\b", said(pale)):
                notes.append((y, pale))
    beside = []
    for part in slide.sentences():
        box = pymupdf.Rect(min(w.box.x0 for w in part), min(w.box.y0 for w in part),
                           max(w.box.x1 for w in part), max(w.box.y1 for w in part))
        left = [w.box for w in words] + [pymupdf.Rect(i["bbox"]) for i in page.get_image_info()]
        if word_length(said(part)) > 3 and box.x0 > .4 * wide and any(
                b.x1 < box.x0 + 8 and b.y0 < box.y1 and b.y1 > box.y0 for b in left):
            beside.append(part)
    found = (("box or tint", boxes), ("small note", [note for _, note in notes]), ("text beside something", beside[:1]))
    return "; ".join(f"{what}: {', '.join(map(quoted, some))}" for what, some in found if some)


def reading_sheet(sheet: Path, pdf: Path, slides: dict[int, Slide], names: dict[int, str], title_page: int,
                  rows: list[dict], near: set[int] | None, small: bool, doc) -> list[str]:
    """Write the sheet, keep the answers that hold, and return what is open on it.
    ``rows``: the comparison with the earlier deck; without one, what changed since the
    sheet was written counts, and its questions stay. ``near``: pages to read; None is a talk
    to read as a whole, with one TRUE? for each slide instead of one for each sentence.
    ``small``: only ask what is still true, and write no sheet without a question."""
    read, terms = sheet.parent / "round" / "read.pdf", first_seen(slides, title_page)
    points, true, since = kept_answers(sheet, read, pdf, slides, title_page, terms)
    asked = set() if rows else set(true)
    rows = [r for r in rows or since if r["page"] not in (None, title_page)]
    touched = {r["page"] for r in rows if r["exhibit"] or "numbers" in r["kinds"] or replaced([r])
               or rows and near is not None and not small and {"title", "wording", "added"} & set(r["kinds"])}
    elsewhere, gone, exact = any(r["exhibit"] for r in rows), replaced(rows), replaced(rows, False)
    usual = Counter(sum(s.shapes.values()) for s in slides.values()).most_common(1)[0][0]
    altered = {r["page"] for r in rows if not set(r["kinds"]) <= SAME_SLIDE}
    drawn = {r["page"] for r in rows if r["exhibit"] and (     # a number in a bullet or a formula is no exhibit
        (s := slides[r["page"]]).figures or s.data or len(s.loose_numbers()) > 3)}
    # The conclusion states results without their exhibit, often without a number.
    closing = max((page for page, s in slides.items() if elsewhere and page != title_page and not s.backup
                   and not NO_CONTENT.match(s.title) and any(x != s.title for x in statements(s))), default=0)
    still, blank, bare, against, unsaid, text = [], [], [], [], [], SHEET.format(**WHOLE if near is None else CHANGES)
    for page, s in ((page, s) for page, s in slides.items() if page != title_page):
        name, (point, stop, look) = names[page], points.get(page, ("", "", ""))
        divider = s.number == f"p{page}" and " ".join(w.text for w in s.words()) == s.name \
            and not s.figures and (sum(s.shapes.values()) <= usual or not s.data) and not states_size(s.name) \
            and not any(w.kind == "math" for w in s.words())      # no number and only a title
        bare += [name] if divider and not s.backup else []
        main = not (s.backup or divider) and (page in points or not small and (near is None or page in near))
        judged = {x: true.get((page, x), "") for x in statements(s) if page in touched or page == closing or (page, x) in asked
                  or states_size(x) and (elsewhere or gone & numbers(x))
                  or any(len(n) > 1 for n in exact & numbers(x))}
        if near is None and (main or judged or (page, ALL) in asked):
            judged = {ALL: true.get((page, ALL), "")}
        if not main and not judged:
            continue
        seen = main and (near is None or page in altered)            # nothing to look for on a neighbour
        more = "" if not main else extras(s, doc[s.pages[-1]]) if near is None else \
            "a changed exhibit" if page in drawn else ""
        unsaid += [name] if more and look and not small and says_none(look) and word_length(look) < 5 else []
        text += f"## {s.number} (PDF p. {page}): {s.name}\n" + (
            f"first seen here: {', '.join(terms[page]) or '-'}\nPOINT: {point}\nSTOP: {stop}\n" if main else "") \
            + (f"on this page: {more}\n" if more else "") \
            + (f"LOOK: {look}\n" if seen or look else "") \
            + "".join(f"| {x} | TRUE? {a}\n" for x, a in judged.items()) + "\n"
        main = main and not small
        if main and not (point and stop and (look or not seen)) or not all(judged.values()):
            blank.append(name)
        against += [name] if re.fullmatch(r"(?i)(?:still )?(?:yes|true|correct|ok)\W*", judged.get(ALL, "")) else []
        if main and point and difflib.SequenceMatcher(None, plain(point), plain(s.title)).ratio() > .85:
            still.append(f"{name}: POINT only repeats the title; say what the slide shows")
        still += [f"{name}: {what}: {short(said)}" + (" (nothing wrong: \"none\" first, and no \"but\", \"except\" or \"though\")" if re.match(
                      r"(?i)no|ok|fine|nothing|only|same", said) else "")
                  for what, said in (("a listener stops", stop), ("the page", look))
                  if main and said and not says_none(said)]
        still += [f"{name}: not true: {short(a)}" if x == ALL else
                  f"{name}: \"{short(x, 110)}\" only says an assumption again; propose to cut it"
                  if re.match(r"no\W+(?:only )?assumed", a.lower()) else
                  f"{name}: \"{short(x, 110)}\" is not true any more: {short(a, 110)}" for x, a in judged.items()
                  if a and not re.match(r"(?:still )?(?:yes|true|correct|ok)\b", a.lower())]
    if small and "| TRUE? " not in text:
        return []
    text += f"Not asked, because only a title stands there: {', '.join(bare)}\n" if bare else ""
    raw = sheet.read_bytes() if sheet.is_file() else b""
    was = raw.decode("utf-8", "replace")
    if set(was.splitlines()) - set(text.splitlines()) or was.encode("utf-8") != raw:
        with read.with_name("reading-before.txt").open("ab") as kept:          # as the author saved it
            kept.write(raw + b"\n")
    sheet.write_text(text, encoding="utf-8")
    for suffix in (".pdf", ".nav"):
        if pdf.with_suffix(suffix).is_file():
            shutil.copyfile(pdf.with_suffix(suffix), read.with_suffix(suffix))
    if unsaid:
        still.append(f"{show(sheet)}: write \"none; \" under LOOK and, in four words or more, what " + (
                         "each thing \"on this page\" tells the room, or make it plain text" if near is None else
                         "on the changed exhibit shows the title") + f": {', '.join(unsaid)}")
    if against:
        still.append(f"{show(sheet)}: name the table, panel or slide that TRUE? was judged against: "
                     f"{', '.join(against)}")
    return still + ([f"not answered in {show(sheet)}: {', '.join(blank)}"] if blank else [])


# -------------------------------------------------------------------------- round ---
# Each step prints what it saw and returns what is open; ``looks`` gets what a person or an
# agent has to judge.

def compiled(tex: Path, build: Path, engine: str | None, before: Path | None) -> dict:
    """Build with the engine of the earlier PDF, because figures are compared only
    between builds of one engine; without one, with that of the last round. The engine
    named in the source wins, and if the build fails, the deck's own is tried."""
    named = engine or engine_from_directive(tex.read_text(encoding="utf-8", errors="replace"))[0]
    last = before or (None if engine_from_evidence(tex) else build / f"{tex.stem}.pdf")
    old = pdf_engine(last) if last and not named else None
    for choice in [old, None] if old else [engine]:
        made = tool("compile_deck.py", tex, "--build-dir", build, *(["--engine", choice] if choice else []))
        if made["ok"]:
            break
    if not made["ok"] and "log" not in made:             # no engine, or no folder to write in
        raise Stop(f"{made['error']}; {made['hint']}")
    return made


def named_on(path: Path, page: int) -> tuple[list[str], set[str], list[set[str]]]:
    """The title and the authors that a PDF names, which of these words stand on the page, and
    the words of each line of text there."""
    with pymupdf.open(path) as doc:
        said = [plain((doc.metadata or {}).get(key) or "") for key in ("title", "author")]
        lines = [set(re.findall(r"\w+", plain(line))) for line in doc[page - 1].get_text().splitlines()]
    return said, {w for name in said for w in re.findall(r"\w+", name)} & set().union(*lines), lines


def title_page_news(row: dict, before: Path, pdf: Path, source: str, macros: dict) -> str:
    r"""What is new on the title page: "date" if both PDFs name the same title and authors, these
    stand there as before, each new word comes from \date, and only the old date made room for it
    (one line, or what the source beside the earlier PDF says); "today" if it prints the date of
    the day, whose words no source tells; otherwise nothing."""
    (said, there, lines), (now_said, now_there, now_lines) = (
        named_on(path, row[side]["pages"][-1]) for path, side in ((before, "before"), (pdf, "after")))
    given = {name: " ".join(expand_macros(call["args"][0], macros) for call in command_calls(source, name))
             for name in ("title", "subtitle", "author", "date")}
    daily = r"\today" in given["title"] + given["subtitle"] + given["author"]
    if (said, there) != (now_said, now_there) and not daily:
        return ""
    if r"\today" in source:
        return "today"
    date = plain(plain_title(given["date"]))
    texts = [[re.findall(r"\w+", plain(c.get(side) or "")) for side in ("before", "after")]
             for c in row["changes"] if {"wording", "numbers"} & set(c["kinds"])]
    gone, dated = {w for was, _ in texts for w in was}, set(re.findall(r"\w+", date))
    if {"with", "joint", "coauthor", "coauthors"} & (gone | dated):
        return ""                                        # a coauthor may stand there
    lost = [line for line in lines if line & gone and line not in now_lines]
    lost = [line for k, line in enumerate(lost)          # the short date of a footer is no second line
            if not any(line < other or line == other and k > n for n, other in enumerate(lost))]
    if len(lost) + any(line and line <= dated and line in now_lines for line in lines) > 1:
        tex = before.with_suffix(".tex")
        old = read_source(tex).text if tex.is_file() else ""
        known = zero_arg_macros(cs.local_packages(old, tex.parent) + "\n" + old)
        was = plain(" ".join(plain_title(c["args"][0], known) for c in command_calls(old, "date")))
        whole, was = set(re.findall(r"\w+", was)), re.sub(r"\W", "", was)
        if not all(w in whole or w[0].isdigit() and w in was for line in lost for w in line):       # 4th is "4 th" there
            return ""
    date = re.sub(r"\W", "", date)
    return "date" if texts and all(said) and all(
        now and all(w in date for w in now) for _, now in texts) else ""


def compared(before: Path, pdf: Path, slides: dict, names: dict, options: list[str], title_page: int,
             source: str, macros: dict, looks: list[str]) -> tuple[list, set, set, list]:
    """The rows of compare_decks.py, the pages of changed slides and their neighbours,
    the pages that look the same, and what is open."""
    diff = differences(before, pdf, slides, *options)
    rows, near, same, kinds, still = diff["slides"], set(), set(), defaultdict(list), []
    for at, row in enumerate(rows):
        page, changed = row["page"], [k for k in row["kinds"] if k != "navigation"]
        # A new date or venue belongs to every new talk; the title and the names do not change.
        venue = title_page_news(row, before, pdf, source, macros) if changed and page == title_page and set(
            changed) <= {"wording", "numbers", "layout"} else ""
        if venue:
            looks.append(f"{names[page]}: "
                         + ("prints the date of the day; did" if venue == "today" else "date and venue may change; did") +
                         " anything else change? " + "; ".join(
                             f"\"{c.get('before', '')}\" -> \"{c.get('after', '')}\"" for c in row["changes"]
                             if "before" in c or "after" in c))
            asked, number = dict(zip(options[::2], options[1::2])), row["before"]["slide"]
            if venue == "date" and row["outside_request"] and "--packet" in asked and not any(
                    r["outside_request"] and r["before"] and r["before"]["slide"] == number
                    for r in rows if r is not row):      # there too it is no fault
                asked["--slides"] = ",".join(filter(None, (asked.get("--slides"), number)))
                differences(before, pdf, slides, *(x for pair in asked.items() for x in pair))
            changed = row["outside_request"] = []
            kinds["date or venue"].append(names[page])
        name = names[page] if page else row["before"]["slide"]
        if row["outside_request"] in (["added"], ["removed"]):
            still.append(f"slide {name}{'' if page else ' of the earlier deck'} was {changed[0]}; undo it, propose "
                         f"it, or pass --allow {changed[0]} if it was asked for")
        elif row["outside_request"]:
            still.append(f"{name}: {', '.join(row['outside_request'])} changed outside the request; "
                         "undo it or propose it")
        if changed:
            kinds[", ".join(changed)].append(name)
            near |= {r["page"] for r in rows[max(at - 1, 0):at + 2] if r["page"]}
        elif page and not venue:
            same |= set(row["after"]["pages"])
    print(f"CHANGED   against {show(before)}:{'' if kinds else ' nothing'}")
    for kind, where in kinds.items():
        print(f"          {kind}{' (numbers of the earlier deck)' if kind == 'removed' else ''}: {', '.join(where)}")
    for note in diff["notes"]:
        if "different TeX engines" in note:
            still.append("figures and type were not compared, because another TeX engine made the earlier PDF; "
                         "pass its --engine, or compare them by eye and say so")
        else:
            print(f"NOTE      {short(note, 300)}")
    return rows, near, same, still


def visible_faults(pdf: Path, tex: Path, before: Path | None, same: set[int], looks: list[str]) -> list[str]:
    """Blocking faults are open, with ``before`` only new ones; prompts are printed."""
    args = [pdf, "--tex", tex, "--log", pdf.with_suffix(".log"), "--render-dir", pdf.parent / "pages"]
    if before:
        try:
            old = tool("check_deck.py", before, "--log", before.with_suffix(".log"))
        except Stop:                                     # no log, or one of another build
            old = tool("check_deck.py", before)
        baseline = pdf.parent / "round" / "before.json"
        baseline.write_text(json.dumps(old), encoding="utf-8")
        args += ["--baseline-json", baseline]
    deck, alike, prompts = tool("check_deck.py", *args), defaultdict(list), defaultdict(list)
    for f in deck["new_blockers"] if before else [f for f in deck["findings"] if f["check"] not in ADVICE]:
        # What only the log or the source shows is not new where the page looks as it did.
        if not before or f["check"] not in old["skipped_checks"] or f["page"] and f["page"] not in same:
            alike[finding_signature(f)].append(f)        # a fault of the footer is on every slide
        elif not f["page"]:
            looks.append(f"{short_place(f)}: {f['check']}: {short(f['detail'], 160)}. This may be older than "
                         "the edit; if it is, report it and leave it")
    for f in deck["new_prompts"] if before else [f for f in deck["findings"] if f["check"] in ADVICE]:
        # A button that moved to another slide changes where a backup should lead back to.
        if not before or f["page"] and (f["page"] not in same or f["check"] == "back-mismatch"):
            prompts[f["check"]].append(f)
    for check, group in sorted(prompts.items(), key=lambda item: list(ADVICE).index(item[0])):
        text = f"{short(', '.join(dict.fromkeys(map(short_place, group))), 60)}: {ADVICE[check]}"
        if check in LOOK:
            looks.append(f"{text} ({short(group[0]['detail'], 90)})")
        else:
            print(f"STYLE     {text}")
    # What no single page shows is named too when it is older than the edit.
    for check, what, better in (
            ("click-jump", "what stays moves at a click", "If the move has no purpose, offer a steady page"),
            ("back-mismatch", "the way back from this backup leads elsewhere", "Offer the repair")):
        named = [(f["page"], f["detail"]) for f in prompts[check]]
        older = [f for f in deck["findings"] if before and f["check"] == check and (f["page"], f["detail"]) not in named]
        if older:
            looks.append(f"{', '.join(dict.fromkeys(map(short_place, older)))}: {what}, as it did before your edit "
                         f"({short(older[0]['detail'], 90)}). {better}; in a small edit only say where; in an "
                         "unreviewed draft correct it")
    for note in deck["notes"]:
        print(f"NOTE      {short(note, 300)}")
    return [f"{', '.join(dict.fromkeys(map(short_place, group)))}: {group[0]['check']}: "
            + short(group[0]["detail"], 160) for group in alike.values()]


def decided_words(path: Path, macros: dict, slides: list[tuple], speech: list[tuple], looks: list[str]) -> list[str]:
    still, rules, searched = [], [r for r in decisions(path) if r.slides or speech], 0
    for r in rules:
        find, name = pattern(printed(r.words, macros)), f"\"{r.words}\""
        if not find:
            still.append(f"{name} ({r.kind}) was not searched; write the words in {path.name} as they print")
            continue
        searched += 1
        now = printed(r.new, macros)
        put, places = pattern(now), (slides if r.slides else []) + (speech if r.speech else [])
        new = put if put and find.search(plain(now)) else None      # "wages -> hourly wages" holds the old words
        hits = ", ".join(place for place, text in places
                         if any(find.search(new.sub(" ", t) if new else t) for t in text))
        if put and not hits and not any(put.search(t) for _, text in places for t in text):
            looks.append(f"\"{r.new}\" was to replace {name} but stands nowhere; was {name} only deleted?")
        if r.kind == "keep":
            still += [] if hits else [f"{name} is gone, but {path.name} says keep"]
        elif hits and r.but:
            looks.append(f"{hits}: {name} is to be avoided {r.but}")
        elif hits:
            still.append(f"{name} ({r.kind}) stands on {hits}")
    print(f"DECIDED   {searched} wording{'s' if searched != 1 else ''} of {path.name} searched" + (
        "" if rules else "; it needs rows such as | avoid | the words | slides |, or keep, or replaced"))
    return still


def checked_script(o: argparse.Namespace, tex: Path, pdf: Path, looks: list[str]) -> list[str]:
    timed = o.speaking_minutes or o.slot_minutes
    clock = [x for k in ("speaking_minutes", "slot_minutes", "genre", "wpm") if (v := getattr(o, k))
             for x in ("--" + k.replace("_", "-"), v)] + ([] if timed else ["--speaking-minutes", "9999"])
    clock += [x for name in o.ignore_macro for x in ("--ignore-macro", name)]
    talk = tool("check_script.py", o.script, "--deck", tex, f"--deck-pdf={pdf}", *clock, most=2)
    if "findings" not in talk:
        return ["script: " + talk["detail"]]
    print(f"SCRIPT    {talk['talking_minutes']} min at {talk['wpm']:g} words a minute" + (
        "" if timed else "; give --speaking-minutes or --slot-minutes to check it against the clock"))
    kinds = defaultdict(list)
    for text in talk["warnings"]:
        kinds[text.partition("]")[0]].append(text)
    for texts in kinds.values():
        looks.append(f"script: {short(texts[0], 260)}" + (f" (and {len(texts) - 1} more)" if texts[1:] else ""))
    return ["script: " + short(text, 300) for text in talk["findings"]]


def look_elsewhere(before: Path, slides: dict[int, Slide], names: dict, title_page: int,
                   rows: list[dict]) -> list[str]:
    """What the comparison of slide with slide does not show: a term whose explanation went
    away or comes later now, a replaced number in another table, chart or large type, and a
    sentence of a changed main slide that stands nowhere now."""
    was = {r["page"]: r["before"]["pages"][0] for r in rows if r["page"] and r["before"]}
    earlier = {s.pages[0] + 1: s for s in read_deck(str(before))[1]}
    old = first_seen(earlier, was.get(title_page, 0))
    known, looks, alone = {t for found in old.values() for t in found}, [], []
    for page, terms in first_seen(slides, title_page).items():
        met = [t for t in terms if t in known and t not in old.get(was.get(page), [])]
        if met and slides[page].backup:                                 # each is opened by itself
            alone.append(f"{names[page]} ({', '.join(met[:3])})")
        elif met:
            looks.append(f"{names[page]}: now the first slide with {', '.join(met[:5])}; is each still explained?")
    looks += [f"backups with a short form or symbol new to them; is each explained there? {', '.join(alone)}"
              ] if alone else []
    gone, changed = {n for n in replaced(rows, False) if len(n) > 2}, {r["page"] for r in rows if replaced([r])}
    left = {names[page]: gone & numbers("\n".join([*s.loose_numbers(), *s.inside]))
            - numbers("\n".join(statements(s))) for page, s in slides.items() if page not in changed}
    left = [f"{', '.join(sorted(found)[:5])} on {name}" for name, found in left.items() if found]
    talk = [set(TOKEN.findall(plain(" ".join(w.raw for w in s.words())))) for s in slides.values() if not s.backup]
    stayed = {was[page] for page in was if not slides[page].backup}
    lost = dict.fromkeys(f"{s.number} \"{short(x, 70)}\"" for page, s in earlier.items() if page in stayed and not s.backup
                         for x in statements(s) if x != s.title and (ours := set(TOKEN.findall(plain(x))))
                         and max(len(ours & theirs) for theirs in talk) < .6 * len(ours))
    looks += [f"lines that left the main talk, though their slide stayed: {'; '.join([*lost][:15])}"
              + (f" (and {len(lost) - 15} more)" if len(lost) > 15 else "") + ". Name in your message what the author "
              "may look for"] if lost else []
    return looks + ([f"replaced numbers still stand in a table, a chart or large type: {short('; '.join(left))}. "
                     "Are they the same results?"] if left else [])


def says_it_again(slides: dict[int, Slide], names: dict[int, str], title_page: int, same: set[int]) -> list[str]:
    """The last slide of the talk stands there during the questions. Does it only repeat an
    earlier one? Claims may return under their names; what stood below them may not."""
    talk = [(page, statements(s)) for page, s in slides.items() if not s.backup and page != title_page]
    if len(talk) < 3 or talk[-1][0] in same:
        return []
    last, lines = talk[-1][0], [plain(x) for x in talk[-1][1] if x != slides[talk[-1][0]].title]
    for page, others in talk[:-1]:
        there = [plain(x) for x in others]
        again = sum(any(x in y or difflib.SequenceMatcher(None, x, y).ratio() > .85 for y in there) for x in lines)
        if again > 2 and len(lines) - again < 2:
            return [f"{names[last]}: {again} of its {len(lines)} lines stand on {names[page]} too; the room has "
                    "now seen the evidence: what follows from it?"]
    return []


def talk_pdf(path: Path) -> tuple:
    try:
        return read_deck(str(path))
    except (ValueError, RuntimeError) as exc:
        raise Stop(f"{path.name}: {exc}") from None


def accepted_talks(paths: list[Path], deck: list[Slide], names: dict[int, str], plan: Path | None,
                   macros: dict[str, str], looks: list[str]) -> list[str]:
    """What every accepted talk on this paper kept in its main part is what the author
    thinks a room needs. Open: those slides that are a backup or gone here. A talk that shares
    little with this deck is only named: its slides have to be compared by eye."""
    here = [i for i, s in enumerate(deck) if not s.backup]
    related, met, paths = [], set(), list(dict.fromkeys(p.resolve() for p in paths))
    twins = len({p.stem for p in paths}) < len(paths)
    root = os.path.commonpath([p.parent for p in paths]) if twins and len({p.drive for p in paths}) == 1 else None
    calls = {p: p.stem if not twins else os.path.relpath(p.with_suffix(""), root) if root else str(p.with_suffix(""))
             for p in paths}
    for path in paths:
        old = talk_pdf(path)[1]
        pairs = match_slides(old, deck)
        met |= {pairs[i] for i in pairs}
        main = [i for i, s in enumerate(old) if not s.backup and s.pages[0] > 0]
        if len(main) < 2 or sum(i in pairs for i in main) * 3 < len(main):
            looks.append(f"{path.name}: too different for a comparison of slides by script. Open it beside this deck: "
                         "which of its slides does the same job better?")
        else:
            related.append((path, old, pairs, main))
    if not related:
        return []
    first = min(related, key=lambda r: len(r[3]))                # the shortest talk
    settled = [TOKEN.findall(plain(printed(row[1], macros) or row[1])) for row in plan_rows(plan, "cut")
               if filled(row[3])] if plan else []
    ends = any(CLOSING.match(deck[i].title) for i in here)
    titles = [plain(deck[i].title) for i in here if len(deck[i].title) > 20]
    others = {path: match_slides(first[1], old) for path, old, *_ in related if path != first[0]}
    lost = []
    for i in first[3]:
        slide, at = first[1][i], first[2].get(i)
        if at in here or not slide.title or TOKEN.findall(plain(slide.title)) in settled \
                or NO_CONTENT.match(slide.title) or ends and CLOSING.match(slide.title) \
                or any(difflib.SequenceMatcher(None, plain(slide.title), t).ratio() > .92 for t in titles):
            continue
        where = [f"{calls[first[0]]} {slide.number}"]
        for path, old, _, main in related:
            if path != first[0]:
                k = others[path].get(i)
                where += [f"{calls[path]} {old[k].number}"] if k in main else []
        if len(where) == len(related):
            name = slide.title.replace("|", "\\|")
            lost.append(f"\"{name}\" ({', '.join(where)}): "
                        + (f"backup {deck[at].number} here" if at is not None else "not in this deck"))
    only = [names[deck[i].pages[0] + 1] for i in here[1:] if i not in met]
    if only:
        print(f"NEW       main slides that no accepted talk has: {', '.join(only)}")
    bare = sum(not first[1][i].title and first[2].get(i) not in here
               and all(others[path].get(i) in main for path, _, _, main in related if path != first[0]) for i in first[3])
    print(f"ACCEPTED  main slides of {', '.join(calls[r[0]] for r in related)} that are not in the main part here: "
          f"{len(lost)}" + (f"; and {bare} without a title: compare by eye" if bare else ""))
    if len(related) < 2 or len(first[3]) > 1.4 * len(here):      # a much shorter talk has to cut
        looks += ["for your message, if they stay out: " + "; ".join(lost)] if lost else []
        return []
    return ["every accepted talk that was compared has these slides in its main part. Bring each back, or give it a "
            "row | cut | title | main talk | reason | in the plan. Reasons that count: the paper dropped it, the author "
            "moved it, a main slide shows the same in a form they accepted:" + "".join(f"\n      {x}" for x in lost)
            + ("\n    The minutes come from the slides that stand under NEW above" if only else "")] if lost else []


def style_of(path: Path, deck: list[Slide], doc, names: dict[int, str], plan: Path | None) -> list[str]:
    """Where the main slides depart from the look of the speaker's own last talk. The backups
    are only counted: many are older slides that nobody asked to redo."""
    def look(slides: list[Slide], pages, first: int) -> tuple[dict[str, list[Slide]], int, list[Slide]]:
        found = defaultdict(list)
        slides = [s for s in slides if s.pages[0] >= first and s.views[-1]]
        for s in slides:
            for what in re.findall(r"(?:^|; )(box or tint|small note|text beside something): ",
                                   extras(s, pages[s.pages[-1]])):
                found[what].append(s)
        counts = sorted(word_length(" ".join(w.raw for w in s.words())) for s in slides)
        return found, counts[len(counts) // 2] if counts else 0, slides
    own_doc, own, _ = talk_pdf(path)
    settled = "; ".join(plain(row[1]) for row in plan_rows(plan, "look") if filled(row[3])) if plan else ""
    still, told = [], []
    for part, name in ((False, "slides"), (True, "backups")):
        theirs, usual, old = look([s for s in own if s.backup == part], own_doc, 1)
        ours, words, new = look([s for s in deck if s.backup == part], doc, 1)
        if len(old) < 4 or len(new) < 4:
            continue
        for what in ("box or tint", "small note", "text beside something"):
            a, b = len(theirs[what]) / len(old), len(ours[what]) / len(new)
            told.append(f"{what} on {len(ours[what])} of {len(new)} {name} (there {len(theirs[what])} of {len(old)})")
            if not part and what not in settled and b > a + .15 and len(ours[what]) - a * len(new) >= 3:
                still.append(f"{told[-1]}: {', '.join(names[s.pages[0] + 1] for s in ours[what])}")
        if not part:
            told.append(f"{words} words on a middle slide (there {usual})")
            if "words" not in settled and words > 1.4 * usual and words - usual > 20:
                still.append(told[-1])
    print(f"STYLE OF  {path.name}: "
          + ("; ".join(told) or "not compared: one of the two has fewer than four main slides. Compare by eye"))
    return ["the speaker's own talk has less of what follows, or none. Use its plain form and fewer words. What has to stay "
            "gets a row | look | box or tint, small note, text beside something, or words | slides | what it shows "
            "that plain text would not | in the plan, and a line in your message:"
            + "".join(f"\n      {x}" for x in still)] if still else []


def by_name(source: str) -> str:
    """A script with its Greek letters as words, so that $\\beta$ counts as "beta"."""
    source = re.sub(r"(?<!\\)((?:\\\\)*)(?:\$(?:\\.|[^$\\])*\$|\\\(.*?\\\))",
                    lambda m: f"{m[1]} {' '.join(GREEK.findall(m[0]))} ", source)
    return re.sub("[\u03b1-\u03c9]", lambda m: f" {unicodedata.name(m[0]).split()[-1].lower().replace('lamda', 'lambda')} ",
                  source)


def symbols(source: str, macros: dict, said: dict[str, str]) -> list[str]:
    """Greek letters, from the source, because many PDFs lose them: those that stand on one
    slide of the talk only, and those that the script never names where they come first. Not
    those of a regression equation, one with an error term."""
    talk = [f | {"title": cs.clean_title(expand_macros(f["title"], macros))}
            for f in frames(cs.typeset_source(source)) if not f["appendix"]]
    texts = [expand_macros(f["body"], macros) for f in talk]
    error = re.compile(r"\+(?:\s|~|\\[,:;!> ]|\\q?quad(?![A-Za-z]))*(?:\\(?:var)?epsilon|[ue])\s*_")
    on = [set() if error.search(text) else set(GREEK.findall(text)) for text in texts]
    count, seen, looks, single = Counter(t for here in on for t in here), set(), [], []
    for frame, here in zip(talk, on):
        once = sorted(t for t in here if count[t] == 1)
        single += [f"{', '.join(once)} on \"{short(frame['title'], 50)}\""] if once else []
        speech = said.get(cs.title_key(frame["title"]), "")
        silent = sorted(t for t in here - seen if speech and not re.search(rf"(?i)(?<![a-z]){t}s?(?![a-z])", speech))
        looks += [f"{', '.join(silent)} on \"{short(frame['title'], 50)}\""] if silent else []
        seen |= here
    looks = [f"script: the speech never names {'; '.join(looks)}, where the room first sees it. Does it say in words "
             "what each stands for?"] if looks else []
    return looks + ([f"symbols that stand on one slide of the talk only: {'; '.join(single)}. What does the room do "
                     "with each? Nothing: take it out"] if single else [])


def closing_read_aloud(last: Slide, name: str, speech: str) -> list[str]:
    """Does the speech on the last slide only read it?"""
    spoken_words = TOKEN.findall(plain(speech))
    shown = TOKEN.findall(plain(" ".join(w.raw for part in last.sentences() for w in part)))
    same = sum(m.size for m in difflib.SequenceMatcher(None, spoken_words, shown, autojunk=False).get_matching_blocks()
               if m.size > 3)
    return [f"script, {name}: {same / len(shown):.0%} of the words on the last slide are read aloud in its own order. "
            "The room can read: say what the answers mean, and stop"] if len(shown) > 20 and same > len(shown) / 2 else []


def slide_text(page, counter: list) -> str:
    """The text of a page, line by line, without its slide number."""
    lines = defaultdict(list)
    for *box, word, block, line, _ in page.get_text("words"):
        if not any(middle_in(box, spot) for spot in counter):
            lines[block, line].append(word)
    return "\n".join(map(" ".join, lines.values()))


def one_round(o: argparse.Namespace) -> int:
    tex, before, plan = (path and path.resolve() for path in (o.deck, o.before, o.plan))
    build = (o.build_dir or tex.parent / "build").resolve()
    pdf = build / f"{tex.stem}.pdf"
    for path in filter(None, (tex, before, o.script, plan, o.style_of, *(o.accepted or []))):
        if not path.is_file():
            raise Stop(f"{path} not found")
    for flag, path in (("--before", o.before), ("--style-of", o.style_of), *(("--accepted", p) for p in o.accepted or [])):
        if path and path.resolve() == pdf:
            raise Stop(f"{flag} {path}: this round writes that file; name a copy of the earlier PDF and its .nav")
    if tex.suffix.lower() not in (".tex", ".ltx"):
        raise Stop(f"{tex.name}: name the .tex file of the deck")
    if o.find is not None and not pattern(o.find):
        raise Stop("--find needs a word or a number")
    made = compiled(tex, build, o.engine, before)
    if not made["ok"]:
        print(f"PDF       does not compile: {made['error']}\nNEXT      {made['hint']}\n          log: {made['log']}")
        return 1
    doc, deck, _ = read_deck(str(pdf))
    slides, source = {s.pages[0] + 1: s for s in deck}, read_source(tex).text
    if not frames(source) and doc[0].rect.height > doc[0].rect.width:
        raise Stop(f"{tex.name} has no frame, and its pages stand upright: this is not a deck")
    printed_numbers = [s.number for s in deck]
    names = {page: s.number if printed_numbers.count(s.number) == 1 else f"{s.number} (PDF p. {page})"
             for page, s in slides.items()}
    words = {page: [f for p in s.pages for f in forms(slide_text(doc[p], s.counter))] for page, s in slides.items()}
    macros = zero_arg_macros(cs.local_packages(source, tex.parent) + "\n" + source)
    speech = spoken(o.script, [s.title for s in deck], macros, o.ignore_macro) if o.script else []
    if o.find:
        found = [(max(len(pattern(o.find).findall(w)) for w in text), place) for place, text in [
            (f"slide {names[p]}: {short(slides[p].name, 70)}", text) for p, text in words.items()] + speech]
        print("\n".join(f"{n}x  {place}" for n, place in found if n) or f"\"{o.find}\" stands nowhere on the slides"
              + (" or in the script" if o.script else ""))
        return 0

    (build / "round").mkdir(exist_ok=True)
    print(f"PDF       {show(pdf)}; page images in {show(build / 'pages')}")
    title = re.search(r"\\(?:titlepage|maketitle)(?![A-Za-z])", source)
    first = sum(f["end"] <= title.start() for f in frames(source)) if title else len(deck)
    title_page, looks = ([*slides, 0])[min(first, len(deck))], []
    rows, near, same, still = compared(before, pdf, slides, names, [x for k in ("slides", "allow", "packet") if (
        v := getattr(o, k)) is not None for x in (f"--{k}", v)], title_page, source, macros,
        looks) if before else ([], None, set(), [])
    looks += look_elsewhere(before, slides, names, title_page, rows) if before else []
    looks += says_it_again(slides, names, title_page, same)
    if o.packet and any(r["outside_request"] or not set(r["kinds"]) <= SAME_SLIDE for r in rows):
        print(f"PACKET    {o.packet}: the changed slides, before and after, for the author")
    still += visible_faults(pdf, tex, before, same, looks)
    for path in dict.fromkeys(filter(None, (plan, tex.parent / "talk-preferences.md",
                                            Path.home() / ".config" / "econ-slides" / "talk-preferences.md"))):
        if path == plan or path.is_file() and decisions(path):
            still += decided_words(path, macros, [(names[p], text) for p, text in words.items()], speech, looks)
    still += plan_open(plan, macros, [text for page, text in words.items() if not slides[page].backup],
                       bool(o.accepted)) if plan else []
    still += accepted_talks(o.accepted, deck, names, plan, macros, looks) if o.accepted else []
    still += style_of(o.style_of, deck, doc, names, plan) if o.style_of else []
    still += checked_script(o, tex, pdf, looks) if o.script else []
    said = {}
    if o.script and o.script.suffix.lower() in (".tex", ".ltx"):
        text, titles, named = read_source(o.script).text, [s.title for s in deck], {}
        blocks, spelled = (cs.script_blocks(t, titles, o.ignore_macro, macros)[1] for t in (text, by_name(text)))
        for block, other in zip(blocks, spelled if len(spelled) == len(blocks) else blocks):
            if block["kind"] == "main":                        # two slides may share a title
                key = cs.title_key(block["title"])
                said[key], named[key] = (f"{d.get(key, '')} {b['body']}" for d, b in ((said, block), (named, other)))
        last = next((s for s in reversed(deck) if not s.backup), None)
        looks += closing_read_aloud(last, names[last.pages[0] + 1], said.get(cs.title_key(last.title), "")) if last else []
        said = named
    looks += symbols(source, macros, said) if said or o.accepted or not before else []
    asked = [re.findall(r"\d+", item) for item in (o.slides or "").split(",") if item.strip()]
    small = o.slides is not None and sum(int(n[-1]) - int(n[0]) + 1 for n in asked if n) <= 2
    still += reading_sheet(build / "reading.txt", pdf, slides, names, title_page, rows,
                           near if before and not o.full else None, small and not o.full, doc)
    for look in looks:
        print(f"LOOK      {look}")
    if not still:
        print(f"OPEN      nothing{', but judge the LOOK lines above' if looks else ''}. "
              "This is not approval: the author has not seen it.")
        return 0
    print("OPEN", *still, sep="\n  - ")
    print("NEXT      Look at the pages, correct faults and your own text, and run this again. Never change the\n"
          "          author's text to shorten this list: propose the change, or leave the point and report it.")
    return 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, usage=argparse.SUPPRESS,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    for flag in ("deck", "--before", "--plan", "--script", "--build-dir", "--style-of"):
        ap.add_argument(flag, type=Path, help=argparse.SUPPRESS)
    for flag in ("--slides", "--allow", "--packet", "--find", "--genre", "--engine"):
        ap.add_argument(flag, help=argparse.SUPPRESS)
    for flag in ("--speaking-minutes", "--slot-minutes", "--wpm"):
        ap.add_argument(flag, type=float, help=argparse.SUPPRESS)
    ap.add_argument("--accepted", type=Path, nargs="+", action="extend", help=argparse.SUPPRESS)
    ap.add_argument("--ignore-macro", action="append", default=[], help=argparse.SUPPRESS)
    ap.add_argument("--full", action="store_true", help=argparse.SUPPRESS)
    o = ap.parse_args()
    if not o.before and (o.slides, o.allow, o.packet) != (None, None, None):
        ap.error("--slides, --allow and --packet need --before OLD.pdf")
    try:
        return one_round(o)
    except Stop as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(run_script(main, "round.py", "the talk"))
