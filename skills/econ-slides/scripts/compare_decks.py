#!/usr/bin/env python3
"""Show what changed between two builds of a Beamer deck, slide by slide.

Usage:
    python3 <skill-dir>/scripts/compare_decks.py BEFORE.pdf AFTER.pdf
        [--slides 8,A14] [--allow numbers,figure] [--packet changes.pdf] [--json]
    python3 <skill-dir>/scripts/compare_decks.py --map DECK.pdf [--json]

Slides are matched by what is on them, not by page number, so an inserted or
deleted slide does not disturb the rest. Everything is read from the PDFs:
what is reported is what the audience would see.

Kinds of change:
  title, wording, numbers, math   text that differs, quoted before -> after;
            two numbers that change places count as numbers
  figure    another image or PDF is included, or its labels differ; a chart that
            the deck draws itself looks different; shapes were added or removed
            or changed colour, a line is dashed now, an arrow points the other
            way. A new figure file that looks the same is only named in a note
  builds    another number of overlay views, or text revealed at another step
  buttons   a button was lost or renamed, or opens another slide
  type      the same words in another size, weight or colour
  layout    nothing was added or removed, but text moved by more than 3pt or
            broke at another place, or something was drawn differently
  navigation  only buttons were added, or the footer text differs; such slides
            count as unchanged. A new button or link target may push the whole
            text up or down by at most 6pt.
  order     the slide changed places with other slides that were kept
  backup    a slide of the talk is now a backup, or the other way round
  added, removed
A new page number is not a change, nor is a counter in the headline or a progress
bar that moved on because slides came or went. The last line counts the slides:
kept unchanged, changed in words or numbers, layout only, now backup, new, gone.
In --json, "exhibit" says that a figure, a number in a table or chart, or a bar,
curve or dot that the deck draws is another one now, not only its colour or a
frame: then every sentence about it has to be read again.
"PDF p12, p14-15" names the pages of AFTER that look different.

--slides  slides you were asked to change, by the number PRINTED on them in
          BEFORE (8, A14, 17-22, A3-A6; p3 = PDF page 3 when no number is
          printed). Any change is accepted there.
--allow   kinds accepted on every slide, for example numbers,figure.
With either option, a change outside the request is marked "!" and the exit
status is 1; --slides "" means that nothing may change. Without them the
comparison is only a report.

--packet  writes a PDF for the author: before on the left, after on the right,
          one page per changed slide, changed words shaded; earlier views
          too when the change shows only there. Slides that only moved or got
          a button are left out, unless they are marked "!". An existing file
          is replaced only if it is a packet of an earlier run.
--map     lists the slides of one deck: printed number, PDF pages, title and
          the slide each button opens. "Slide 8" in a request means the
          printed 8, which is rarely PDF page 8.

Keep each build's .nav file beside its PDF: it says which pages belong to one
frame and where the backups start. Without it, pages are grouped by printed
number, title and text. If only one of the two PDFs has it, neither is read
with it, and a note says so.

Speaker scripts work too: compare their PDFs with --packet. Pages are paired,
not blocks, so a sentence that moved shows as gone and as new.

Two builds from one TeX engine are compared letter by letter, also accents,
hyphens and punctuation. Two engines print these differently, so there they
are left out, like type and figures; a note says so.

On a slide with another change, the drawing is compared by the number, colours,
dashes and arrow directions of its shapes in the last view: a shape that also
moved or got another size is not reported there.

A clean report means no visible difference was measured. It does not judge
whether a change is right, and it does not replace looking at the slides.

Exit status: 0 = compared (nothing outside the request); 1 = changes outside
--slides/--allow; 2 = could not run; 3 = the tool crashed.
"""

from __future__ import annotations

import argparse
from bisect import bisect_left
from collections import Counter
from dataclasses import dataclass, field
import difflib
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_deck import (  # noqa: E402
    ARROW_GLYPHS, AUTO_DEST_RE, BULLET_GLYPHS, COUNT_OF, MATH_FONT_RE, figure_fonts, fitz,
    font_id, nav_build_pages, open_pdf, pdf_frames)
from check_script import CJK, NUMBER_WORD  # noqa: E402
from tex_source import run_script  # noqa: E402

KINDS = ("title", "wording", "numbers", "math", "figure", "builds", "buttons",
         "type", "layout", "navigation", "order", "backup", "added", "removed")
TEXT = {"title", "wording", "numbers", "math"}
CONTENT = TEXT | {"figure", "builds"}
SAME_SLIDE = {"navigation", "order", "backup"}   # the slide itself is as it was
BOLD_FONT = re.compile(r"Bold|CMBX|CMSSBX|SFBX|SFSX", re.I)
DIGITS = r"(?:\d[\d,]*(?:\.\d+)?|\.\d+)"          # also .42
NUMBER = re.compile(rf"[(\[~≈<>$€£×]*[-+−–±]?{DIGITS}(?:[-–]{DIGITS})?(?:%|pp|x|×)?[)\],.;:*∗†‡]*")
# Accents that old fonts print as separate characters.
COMBINING = {0xB4: 0x301, 0xA8: 0x308, 0xB8: 0x327, 0x2C6: 0x302, 0x2C7: 0x30C,
             0x2DC: 0x303}
MARKERS = BULLET_GLYPHS + ARROW_GLYPHS
# A sentence with one of these states a result: 6 percent, 0.42, half, a third.
SIZE = re.compile(rf"(?i)(?:\d|\b{NUMBER_WORD})[\s-]*(?:%|pp\b|p(?:er|or|our|ro) ?[cz]i?ent|points?\b|times\b|fold\b)"
                  r"|\d[.,]\d|(?<!\w)\.\d|\b(?:half|twice|(?:one|two|three|an?) (?:third|quarter)s?|doubl\w+|tripl\w+"
                  r"|moiti\w+|(?:un|deux|trois) (?:tiers|quarts?)|(?:deux|trois|quatre|\d) fois"
                  r"|h\w+lfte|drittel|viertel|mitad|tercios?)\b"
                  r"|百分[之点點]|分之|一半|[\d一二两兩三四五六七八九十]\s*[倍成]")
MOVE_PT = 3.0          # unchanged words that move less are not reported
BUTTON_MOVE_PT = 6.0   # the same, for a slide that moved as a whole for a new button
DPI = 160              # at which two pages are compared
VISIBLE_PIXELS = 8     # fewer is the rounding of one letter in text that moved
LIGHT_AREA = 400       # pixels of one light colour that are another colour now
ENGINE_MOVE_PT = 8.0   # the same, when two TeX engines made the PDFs
PACKET = "econ-slides change packet"      # marks our own PDFs, see is_packet
FIGURES = "included figures"              # starts the note on a new figure file
REDRAWN = "same words, but something is drawn differently"


@dataclass
class Word:
    text: str
    kind: str                     # wording, numbers, math or title
    size: float
    bold: bool
    colour: int
    box: fitz.Rect
    y: float                      # baseline
    line: int
    raw: str                      # as printed, with the punctuation after a number
    broken: bool = False          # joined from two lines: its hyphen may be TeX's
    head: bool = False            # stands on a line of the title
    place: tuple = ()             # at the foot of the page: what repeats there

    @property
    def key(self) -> str:
        """Text for matching, without the parts that depend on the TeX engine:
        a hyphen inside a word, and accents (old fonts print them apart)."""
        if self.kind in ("numbers", "math"):
            return self.text
        plain = "".join(c for c in unicodedata.normalize("NFKD", self.text)
                        if not unicodedata.combining(c) and c not in "´`¨ˆ˜¸ ")
        return re.sub(r"(?<=\w)[-\u2010\u00ad](?=\w)", "", plain).replace("ı", "i")

    def same_as(self, other: Word, exact: bool) -> bool:
        """``exact`` also compares what ``key`` leaves out. Accents count, but
        not whether the font prints them before, after or on their letter."""
        def letters(word: Word) -> list[str]:
            text = unicodedata.normalize("NFKD", word.raw.replace("`", "\u0300"))
            return sorted(c for c in text.replace("ı", "i") if not c.isspace() and not (
                c in "-\u2010\u00ad" and (self.broken or other.broken)))
        return self.key == other.key and (
            not exact or self.raw == other.raw or letters(self) == letters(other))


@dataclass
class Slide:
    pages: list[int]              # 0-based PDF pages, one per overlay view
    number: str                   # printed number, or p<page>
    title: str
    views: list[list[Word]]
    links: list[dict]
    figures: Counter
    inside: Counter               # words inside the included figures
    shapes: Counter
    tips: list[tuple]             # where each arrowhead points
    outlines: list[list[float]]   # box and points of each shape that the deck draws itself
    data: list[list[float]]       # the same for bars, areas, curves and dots, wherever they stand
    labels: set[str] = field(default_factory=set)
    backup: bool = False
    footer: list[Word] = field(default_factory=list)
    counter: list[fitz.Rect] = field(default_factory=list)      # where the slide number stands

    @property
    def name(self) -> str:
        return self.title or " ".join(w.text for w in self.views[-1][:7]) or "(no text)"

    def words(self) -> list[Word]:
        """The last view, then words that only earlier views show."""
        out = list(self.views[-1])
        seen = Counter(w.key for w in out)
        for view in self.views[:-1]:
            here: Counter = Counter()
            for word in view:
                here[word.key] += 1
                if here[word.key] > seen[word.key]:
                    seen[word.key] += 1
                    out.append(word)
        return out

    def sentences(self, estimates: bool = True) -> list[list[Word]]:
        """The sentences of the deck itself, last view first: bullets and lines from five
        words up, from two if they state a size. Not the title, nor the rows of a table
        and the labels of a chart, whose words stand apart, nor an equation. ``estimates``:
        also a line that ends in a number with its interval or standard error, and a short
        one that ends in a bare number; both may be the row of a table."""
        def full(part: list[Word]) -> bool:
            text = _raw(part)
            return word_length(_raw([w for w in part if w.kind != "math"])) >= (
                2 if states_size(text) and (estimates or not re.search(r"\d[^\w%]*$", text)) else 5)
        parts: list[list[Word]] = [[]]
        for view in reversed(self.views):
            last, left = None, 0.0
            for w in (w for w in view if not w.head):
                em, down = (max(w.size, last.size), w.y - last.y) if last else (w.size, w.size)
                marker = w.text in MARKERS or down > em / 2 and not re.search(r"\w", w.raw)
                apart = marker or not last or (
                    w.box.x0 - last.box.x1 > 0.8 * em if abs(down) < em / 2        # another cell
                    else not 0 < down < 1.9 * w.size or w.box.x1 < left)           # the next row
                left = w.box.x0 if apart else min(left, w.box.x0)
                # "Blue: wet days. Orange: dry days." is one line of a legend, not two short sentences.
                if apart or len(parts[-1]) > 4 and re.search(r"[^\W_][.;!?]$", last.raw) and w.raw[:1].isupper() \
                        and full(parts[-1]):
                    parts.append([])
                parts[-1] += [] if marker else [w]
                last = w
        return [part for part in parts if part and not _is_row(part, estimates) and full(part)]

    def loose_numbers(self) -> list[str]:
        """The numbers outside title and sentences, of a table, a chart or a formula; also
        such as 11bn, 0.30a and 6.1/3.0. In a formula one digit alone is an index."""
        said = {id(w) for part in self.sentences(False) for w in part}
        return [w.text for w in self.words() if not w.head and id(w) not in said and (
            w.kind == "numbers" or re.search(r"\d[.,]?\d|\.\d" if w.kind == "math" else r"\d", w.text))]


def states_size(text: str) -> bool:
    """Not the levels below a table or a chart: p < 0.05, 95% confidence intervals."""
    return bool(SIZE.search(re.sub(r"(?i)\bp\s*[<=\u2264]\s*0?\.\d+|\b9\d(?:\.\d)?\s?(?:%|per ?cent)"
                                   r"(?=(?: \w+)? (?:intervals?|bands?|CIs?|level)\b)", "", text)))


def word_length(text: str) -> int:
    """Words of two letters or more; two Chinese characters of a phrase count as one."""
    return len(re.findall(rf"[^\W\d_{CJK}]{{2,}}", text)) + sum(
        len(run) // 2 for run in re.findall(rf"[{CJK}]{{4,}}", text))


def decimal_points(text: str) -> str:
    """Some math fonts give out a decimal point as ":" or an unknown sign, and the comma
    of 12,480 as ";"."""
    return re.sub(r"(?<=\d);(?=\d{3})", ",", re.sub(
        r"(?<=\d)[:\u00b7\u22c5\ufffd\ue000-\uf8ff](?=\d)", ".", text))


# --------------------------------------------------------------- reading ---

def _page_words(page: fitz.Page, links: list[dict]) -> tuple[list[Word], Counter]:
    """Words typeset by the deck itself, without the text of ``links``, and the
    words inside included figures."""
    figure = figure_fonts(page)
    buttons = [fitz.Rect(link["from"]) for link in links]
    words: list[Word] = []
    inside: Counter = Counter()
    run: list[tuple[dict, dict]] = []      # (character, its span)

    def end_word() -> None:
        if not run:
            return
        text = unicodedata.normalize("NFKC", "".join(c["c"] for c, _ in run)
                                     .translate(COMBINING))
        span = run[0][1]
        x0, y0, x1, y1 = zip(*(c["bbox"] for c, _ in run))
        box = fitz.Rect(min(x0), min(y0), max(x1), max(y1))
        math = any(MATH_FONT_RE.search(s["font"]) for _, s in run)
        y = run[0][0]["origin"][1]
        run.clear()
        if not text.strip() or not middle_in(box, page.rect) \
                or any(middle_in(box, b) for b in buttons):
            return
        text = decimal_points(text) if math else text
        kind, raw = "math" if math and text not in MARKERS else "wording", text
        if NUMBER.fullmatch(text):
            kind, text = "numbers", re.sub("[−–]", "-", text.rstrip(".,;:"))
        bold = bool(span["flags"] & 16 or BOLD_FONT.search(span["font"]))
        words.append(Word(text, kind, round(span["size"], 1), bold, span["color"],
                          box, y, line_no, raw))

    line_no = 0
    for block in page.get_text("rawdict", flags=fitz.TEXT_PRESERVE_WHITESPACE)["blocks"]:
        for line in block.get("lines", []):
            line_no += 1
            for span in line["spans"]:
                if font_id(span["font"]) in figure:
                    end_word()
                    inside.update("".join(c["c"] for c in span["chars"]).split())
                    continue
                for char in span["chars"]:
                    # "⇒So" is a marker and a word; a raised exponent or note
                    # mark is not part of the number before it
                    if char["c"].isspace() or char["c"] in MARKERS or (
                            run and run[-1][0]["c"].isdigit()
                            and span["size"] < 0.8 * run[0][1]["size"]):
                        end_word()
                    if not char["c"].isspace():
                        run.append((char, span))
                    if char["c"] in MARKERS:
                        end_word()
            end_word()
    return _join_hyphens(words), inside


def _join_hyphens(words: list[Word]) -> list[Word]:
    """Rejoin a word broken over two lines, so that a new wrap is not new text."""
    out: list[Word] = []
    for word in words:
        last = out[-1] if out else None
        if last and last.line != word.line and re.search(r"\w[-\u2010\u00ad]$", last.text) \
                and word.text[:1].islower() and last.kind == word.kind == "wording":
            last.text += word.text
            last.raw, last.broken = last.text, True
            continue
        out.append(word)
    return out


def nav_text(path: str) -> str:
    """The .nav file beside a PDF; empty when there is none of this build."""
    nav = Path(path).with_suffix(".nav")
    text = nav.read_text(encoding="utf-8", errors="replace") if nav.is_file() else ""
    with open_pdf(path) as doc:
        return "" if nav_build_pages(text, doc.page_count) is None else text


def _drawings(path: str) -> list[list[dict]]:
    """What the deck itself draws on each page. The figure files are emptied
    first, in a copy that is never saved, so that nothing inside them counts."""
    with open_pdf(path) as bare:
        for xref in {x[0] for i in range(len(bare)) for x in bare.get_page_xobjects(i)}:
            bare.update_stream(xref, b" ")
        return [page.get_cdrawings() for page in bare]


def _arrow(drawing: dict) -> tuple[float, float]:
    """Where a small shape has its weight, seen from its middle: an arrowhead
    turned round has it on the other side. (0, 0) for all other shapes."""
    points = [p for item in drawing["items"] if item[0] in "lc" for p in item[1:]]
    if len(drawing["items"]) < 2 or len(points) < 4:
        return 0.0, 0.0
    x, y = zip(*points)
    size = max(max(x) - min(x), max(y) - min(y))
    lean = [sum(v) / len(v) - (max(v) + min(v)) / 2 for v in (x, y)]
    return (lean[0], lean[1]) if size < 15 and max(map(abs, lean)) > 0.05 * size else (0.0, 0.0)


def read_deck(path: str, nav: str | None = None) -> tuple[fitz.Document, list[Slide], str]:
    """Return the document, its slides (one per frame) and the footer text.
    ``nav``: the .nav file to use instead of the one beside the PDF."""
    doc = open_pdf(path)
    frames = pdf_frames(doc, nav_text(path) if nav is None else nav)
    frame_of = {i: frame for frame in frames
                for i in range(frame["first"] - 1, frame["last"])}
    # What repeats is counted in slides: one slide may have many views.
    # Links to sections and pages, which Beamer makes itself, are the theme's
    # when they stand above the title, in the footer, or on many slides (a side
    # bar); the others are an outline and are read as text.
    found, titles = [], {}
    for page in doc:
        own, auto, words = [], [], page.get_text("words")
        for link in page.get_links():            # get_textbox reads the page again each time
            text = link["text"] = _text_in(words, link["from"])
            name = link.get("nameddest") or ""
            if text and not AUTO_DEST_RE.match(name):
                own.append(link)
            elif text and not name.startswith("cite."):
                spot = (text, round(link["from"].x0), round(link["from"].y0))
                titles.setdefault(spot, set()).add(frame_of[page.number]["title"])
                auto.append((link, spot))
        found.append((own, auto))
    pages = []
    for page, (own, auto) in zip(doc, found):
        H = page.rect.height
        theme = [link for link, spot in auto if len(titles[spot]) > 2
                 or link["from"].y1 < 0.12 * H or link["from"].y0 > 0.9 * H]
        frame = frame_of[page.number]
        words, inside = _page_words(page, own + theme)
        pages.append({"words": words, "inside": inside, "links": own, "height": H,
                      "slide": frame["first"], "number": frame["number"] or ""})
    footer = _split_footer(pages)
    _drop_headline_counter(pages)
    for p in pages:
        _mark_title(p)
    later = {i for f in frames for i in range(f["first"], f["last"])}
    labels: dict[int, set[str]] = {}
    for name, dest in doc.resolve_names().items():
        if not AUTO_DEST_RE.match(name) and dest.get("page", -1) >= 0:
            labels.setdefault(dest["page"], set()).add(re.sub(r"<\d+>$", "", name))
    # A link repeated at one place on most slides is the theme's, not a button.
    def spot(link: dict) -> tuple:
        return tuple(round(v) for v in link["from"]), link.get("nameddest")
    repeated = _slides_with(pages, lambda p: map(spot, p["links"]))
    digests: dict[int, str] = {}
    slides: list[Slide] = []
    for i, (page, p, drawn) in enumerate(zip(doc, pages, _drawings(path))):
        links = [{"text": link["text"],
                  "page": -1 if link.get("page") is None else link["page"],
                  "uri": link.get("uri", ""), "box": fitz.Rect(link["from"])}
                 for link in p["links"]
                 if repeated[spot(link)] <= max(3, 0.5 * len(frames))]
        figures: Counter = Counter()
        for xref in [x[0] for x in page.get_xobjects() + page.get_images(full=True)]:
            if xref not in digests:
                digests[xref] = hashlib.md5(doc.xref_stream(xref) or b"").hexdigest()
            figures[digests[xref]] += 1
        # Not a button's pill or a navigation symbol, and not a covered view
        # (Beamer parks those off the page).
        pills = _pills(page)
        drawn = [d for d in drawn if middle_in(d["rect"], page.rect)
                 and not any(middle_in(d["rect"], pill) for pill in pills)]
        shapes = Counter(
            (d["type"], str(d.get("fill")), str(d.get("color")), len(d["items"]) > 1,
             (d.get("dashes") or "[]").startswith("[]")) for d in drawn)
        tips = [_arrow(d) for d in drawn]
        outlines, data = _outlines(drawn, p)
        if i in later:                         # another view of the same frame
            slide = slides[-1]
            slide.pages.append(i)
            slide.views.append(p["words"])
            slide.figures |= figures
            slide.inside |= p["inside"]
            slide.shapes, slide.tips, slide.outlines, slide.data = shapes, tips, outlines, data
            known = {(m["text"], m["page"], m["uri"]) for m in slide.links}
            slide.links += [link for link in links
                            if (link["text"], link["page"], link["uri"]) not in known]
        else:
            slides.append(Slide([i], p["number"] or f"p{i + 1}", p["title"],
                                [p["words"]], links, figures, p["inside"], shapes, tips,
                                outlines, data, backup=frame_of[i]["appendix"]))
        slides[-1].labels |= labels.get(i, set())
        slides[-1].footer = p["footer"]
        slides[-1].counter += [w.box for w in p["counter"]]
    # Backups: after \appendix in the .nav, numbered A1 ..., after a divider, or
    # after the count starts again.
    highest, backup = 0, False
    for slide in slides:
        count = int(slide.number) if slide.number.isdigit() else highest
        words = slide.words()
        backup = backup or slide.backup or slide.number.startswith("A") or count < highest or (
            len(words) <= 4 and any(re.match("(?i)appendix|backup", w.text) for w in words))
        highest = max(highest, count)
        slide.backup = backup
    return doc, slides, footer


def _slides_with(pages: list[dict], things) -> Counter:
    """On how many slides each of ``things(page)`` stands."""
    return Counter(thing for thing, _ in {(t, p["slide"]) for p in pages for t in things(p)})


def _split_footer(pages: list[dict]) -> str:
    """Take the slide counter and the static footer text out of the words.

    Static text stands at one place on at least half of the slides, or, like
    the name of a section, on fewer slides but on the line of the counter and
    without a digit. A note that some slides share belongs to these slides.
    On the line of the counter only the height counts: a longer section name
    or a second digit pushes the words beside it.
    """
    for p in pages:
        p["foot"] = sorted((w for w in p["words"] if w.box.y0 > 0.9 * p["height"]),
                           key=lambda w: (round(w.y), w.box.x0))
        p["counter"] = _counter(p["foot"], p["number"])
        for w in p["foot"]:
            beside = any(abs(w.y - c.y) < 2 for c in p["counter"])
            w.place = (w.text, round(w.y)) + (() if beside else (round(w.box.x0),))
    count = len({p["slide"] for p in pages})
    repeated = _slides_with(pages, lambda p: [w.place for w in p["foot"]])
    for p in pages:
        out = {id(w) for w in p["counter"]}
        p["footer"] = [w for w in p["foot"] if id(w) not in out and repeated[w.place] >= max(
            4, count * (0.2 if len(w.place) == 2 and not re.search(r"\d", w.text) else 0.5))]
        out |= {id(w) for w in p["footer"]}
        p["words"] = [w for w in p["words"] if id(w) not in out]
    return Counter(_text(p["footer"]) for p in pages).most_common(1)[0][0]


def _counter(words: list[Word], number: str) -> list[Word]:
    """The words of the footer that print the slide number: 7, 7 / 18 or A3."""
    shown = re.compile(r"\W?" + number.replace("A", r"A\s?") + rf"(?:\s*{COUNT_OF}\s*A?\s?\d+)?\W?")
    for size in range(4 if number else 0, 0, -1):
        for k in range(len(words) - size, -1, -1):
            if shown.fullmatch(_text(words[k:k + size])):
                return words[k:k + size]
    return []


def _drop_headline_counter(pages: list[dict]) -> None:
    """The slide number may stand in the headline: small numbers on one line at the top
    that go up by one from slide to slide."""
    lines: dict[int, dict[int, int]] = {}
    first = [p for k, p in enumerate(pages) if p["slide"] == k + 1]
    for k, p in enumerate(first):
        largest = max((w.size for w in p["words"]), default=0)
        for w in p["words"]:
            number = re.match(r"\W?(\d+)", w.raw)
            if number and w.box.y1 < 0.15 * p["height"] and w.size < 0.9 * largest:
                lines.setdefault(round(w.y), {}).setdefault(k, int(number[1]))
    for y, found in lines.items():
        if sum(found.get(k + 1) == n + 1 for k, n in found.items()) >= max(3, 0.6 * len(first)):
            for p in pages:
                here = [w for w in p["words"] if round(w.y) == y
                        and re.fullmatch(rf"\W?A?\d+(?:{COUNT_OF}\d+)?\W?|{COUNT_OF}", w.raw)]
                p["counter"] = p["counter"] + here
                p["words"] = [w for w in p["words"] if w not in here]


def _text(words: list[Word]) -> str:
    return " ".join(w.text for w in words)


def _raw(words: list[Word]) -> str:
    return " ".join(w.raw for w in words)


def _is_row(words: list[Word], estimates: bool) -> bool:
    """A row of a narrow table ends in two numbers without a word between them. With
    ``estimates``, 6.1 (1.2), 6.1 [4.0, 8.2] and 6.1 ± 1.2 are one number."""
    letters = [k for k, w in enumerate(words) if re.search(r"[^\W\d_]", w.raw)]
    tail = _raw(words[max(letters, default=-1) + 1:])
    if estimates:
        tail = re.sub(r"\([^)]*\)|\[[^]]*\]|±\s*\S+", "", tail)
    return sum(bool(re.search(r"\d", word)) for word in tail.split()) > 1


def _text_in(words: list[tuple], area: fitz.Rect) -> str:
    """The text of a link, from ``page.get_text("words")``."""
    return " ".join(w[4] for w in words if middle_in(w[:4], area))


def _outlines(drawn: list[dict], p: dict) -> tuple[list[list[float]], list[list[float]]]:
    """The outlines of all shapes, without what the theme draws at the edge, and of those
    that show data: no thin line, box around words, bullet or arrow. A bar, an area or a
    curve is measured from its own corner, a dot from the first dot."""
    def small(d: dict) -> bool:
        x0, y0, x1, y1 = d["rect"]
        return max(x1 - x0, y1 - y0) < 8

    def tip(d: dict | None) -> bool:
        return bool(d) and (any(_arrow(d)) or small(d) and [i[0] for i in d["items"]] == ["c", "c"])

    every, data, dot = [], [], None
    for d, after in zip(drawn, [*drawn[1:], None]):
        box = fitz.Rect(d["rect"])
        x0, y0, x1, y1 = box
        if y1 <= 0.15 * p["height"] or y0 >= 0.9 * p["height"]:
            continue
        points = [v for item in d["items"] if item[0] in "lc" for point in item[1:] for v in point]
        every.append([x0, y0, x1, y1, *points])
        shaft = d["type"] == "s" and len(d["items"]) < 3 and tip(after)
        if min(x1 - x0, y1 - y0) <= 2 or shaft or tip(d) or any(
                middle_in(w.box, box) or small(d) and 0 < w.box.x0 - x1 < 12       # a bullet
                and w.box.y0 < (y0 + y1) / 2 < w.box.y1 for w in p["words"]):
            continue
        dot = dot or small(d) and (x0, y0) or None
        x, y = dot if small(d) else (x0, y0)
        data.append([x1 - x0, y1 - y0, *([x0 - x, y0 - y] if small(d) else [
            v - (y if k % 2 else x) for k, v in enumerate(points)])])
    return every, data


def _drawn_apart(one: list[list[float]], two: list[list[float]], slack: float = 0.5) -> bool:
    return len(one) != len(two) or any(len(p) != len(q) or any(
        abs(x - y) > slack for x, y in zip(p, q)) for p, q in zip(one, two))


def _share_footers(old: list[Slide], new: list[Slide]) -> None:
    """Text that stands in the footer of one deck is footer in the other too: a
    section name may be on too few of its slides to be recognised there."""
    for here, there in ((old, new), (new, old)):
        static = {w.place for s in there for w in s.footer}
        for slide in here:
            slide.footer = slide.footer + [w for w in slide.views[-1] if w.place in static]
            slide.views = [[w for w in view if w.place not in static] for view in slide.views]


def _pills(page: fitz.Page) -> list[fitz.Rect]:
    """Where buttons are drawn. A whole picture that is a link is no button."""
    return [fitz.Rect(link["from"]) + (-14, -5, 14, 5) for link in page.get_links()
            if link["from"].height < 0.1 * page.rect.height]


def middle_in(box: tuple, area: fitz.Rect) -> bool:
    """PyMuPDF calls a line's flat box empty, so test its middle instead."""
    x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return area.x0 <= x <= area.x1 and area.y0 <= y <= area.y1


def _mark_title(p: dict) -> None:
    top = [w for w in p["words"] if w.box.y0 < 0.2 * p["height"] and w.kind == "wording"]
    rest = sorted(w.size for w in p["words"] if w.box.y0 >= 0.2 * p["height"])
    p["title"] = ""
    if not top:
        return
    largest = max(w.size for w in top)
    if rest and largest < 1.04 * rest[len(rest) // 2]:
        return
    title = [w for w in top if w.size >= largest - 0.35]
    p["title"] = " ".join(w.text for w in p["words"] if w.size >= 0.68 * largest
                          and any(abs(w.y - t.y) < 3 for t in title))
    for word in p["words"]:
        word.head = any(abs(word.y - t.y) < 3 for t in title)
    for word in title:
        word.kind = "title"


# -------------------------------------------------------------- matching ---

def match_slides(old: list[Slide], new: list[Slide]) -> dict[int, int]:
    """Pair slides by shared label, title and text; the best pairs go first."""
    def bag(slide: Slide) -> Counter:
        count = Counter(w.key.lower() for w in slide.words())
        for digest in slide.figures:
            count[digest] = 8
        return count

    a, b = [bag(s) for s in old], [bag(s) for s in new]
    titles = Counter(s.title.lower() for s in old) + Counter(s.title.lower() for s in new)
    scores = []
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            total = sum(x.values()) + sum(y.values())
            alike = 2 * sum((x & y).values()) / total if total else 1.0
            title = bool(old[i].title) and old[i].title.lower() == new[j].title.lower()
            label = bool(old[i].labels & new[j].labels)
            if alike >= 0.5 or label or (
                    title and (alike >= 0.2 or titles[old[i].title.lower()] == 2)):
                near = 0.05 * abs(i / len(a) - j / len(b))
                scores.append((alike + 0.3 * title + 0.3 * label - near, i, j))
    pairs: dict[int, int] = {}
    for _, i, j in sorted(scores, reverse=True):
        if i not in pairs and j not in pairs.values():
            pairs[i] = j
    return pairs


def moved_slides(pairs: dict[int, int], old: list[Slide], new: list[Slide]) -> set[int]:
    """Old indexes of the slides that left the order the others kept.

    The others are the longest run of slides that stand in the same order in
    both decks, so a deleted slide moves nobody. A slide that went to or came
    from the backups has its own kind and does not count here.
    """
    stayed = [i for i in sorted(pairs) if old[i].backup == new[pairs[i]].backup]
    ends: list[int] = []                  # last slide of the best run of each length
    before: dict[int, int | None] = {}
    for i in stayed:
        length = bisect_left([pairs[k] for k in ends], pairs[i])
        before[i] = ends[length - 1] if length else None
        ends[length:length + 1] = [i]
    kept, at = set(), ends[-1] if ends else None
    while at is not None:
        kept.add(at)
        at = before[at]
    return set(stayed) - kept


# ------------------------------------------------------------- comparing ---

def _phrase(words: list[Word]) -> str:
    """Quote words; a formula extracts as noise, so it is only named."""
    out: list[str] = []
    for word in words:
        plain = "\ufffd" not in word.text and word.text.isprintable() and (
            word.kind != "math" or len(word.text) == 1)
        text = word.raw if plain else "[formula]"
        if text != "[formula]" or out[-1:] != ["[formula]"]:
            out.append(text)
    return " ".join(out)


def _kinds(gone: list[Word], came: list[Word], exact: bool) -> list[str]:
    """A kind of text changed when its own words are others or stand in another
    order. So two numbers that change places count as numbers, and a number
    that stays while the sentence around it is rewritten does not."""
    out = []
    for kind in ("title", "wording", "numbers", "math"):
        x, y = ([w for w in words if w.kind == kind] for words in (gone, came))
        if len(x) != len(y) or not all(
                v.same_as(w, exact and kind != "numbers") for v, w in zip(x, y)):
            out.append(kind)
    return out or ["wording"]


def _without_spaces(words: list[Word]) -> str:
    """The text of some words; a dash at which a line may break is left out."""
    return "".join(re.sub(r"(?<=\w)[-\u2010\u2013\u2212\u00ad](?=\w|$)", "", w.key)
                   for w in words)


def compare_words(a: list[Word], b: list[Word], exact: bool = False
                  ) -> tuple[list[dict], list[tuple]]:
    """Text differences, and the pairs of words that stayed. ``exact``: also
    accents, hyphens, spaces and the punctuation after a number (one engine)."""
    ops = difflib.SequenceMatcher(None, [w.key for w in a], [w.key for w in b],
                                  autojunk=False).get_opcodes()
    kept, parts = [], []
    for op, i1, i2, j1, j2 in ops:
        gone, came = a[i1:i2], b[j1:j2]
        if op == "equal":
            kept += zip(gone, came)
            parts += [(i, i + 1, j, j + 1) for i, j in zip(range(i1, i2), range(j1, j2))
                      if not a[i].same_as(b[j], exact)]
        elif _without_spaces(gone) != _without_spaces(came) or (
                # Only a space differs. In a formula, before a unit and where a
                # line breaks that is noise; inside a word it is a typing error.
                exact and all(w.kind != "math" and re.search(r"[^\W\d_]{2}", w.text)
                              for w in gone + came)
                and len({w.line for w in gone}) == len({w.line for w in came}) == 1):
            parts.append((i1, i2, j1, j2))
    if not parts:
        return [], kept
    gone = [w for i1, i2, _, _ in parts for w in a[i1:i2]]
    came = [w for _, _, j1, j2 in parts for w in b[j1:j2]]
    once, twice = (Counter((w.key, exact and w.raw) for w in side) for side in (gone, came))
    if gone and once == twice:
        kinds, was, now = {w.kind for w in gone}, _short(_phrase(gone)), _short(_phrase(came))
        return [{"kinds": [k for k in _kinds(a, b, exact) if k in kinds] or ["wording"],
                 "marks": (gone, came), "note": f"same words in another order: \"{was}\""
                 + (f" -> \"{now}\"" if now != was else " has moved")}], kept
    blocks: list[list[int]] = []
    for i1, i2, j1, j2 in parts:
        near = blocks and i1 - blocks[-1][1] <= 2 and j1 - blocks[-1][3] <= 2
        if near and len({w.kind == "title" for w in a[blocks[-1][0]:i2]
                         + b[blocks[-1][2]:j2]}) < 2:
            blocks[-1][1], blocks[-1][3] = i2, j2
        else:
            blocks.append([i1, i2, j1, j2])
    left, new = {id(w) for w in gone}, {id(w) for w in came}
    return [{"kinds": _kinds(a[i1:i2], b[j1:j2], exact),
             "lead": _phrase(b[max(0, j1 - 2):j1]),
             "before": _phrase(a[i1:i2]), "after": _phrase(b[j1:j2]),
             "marks": ([w for w in a[i1:i2] if id(w) in left],
                       [w for w in b[j1:j2] if id(w) in new])}
            for i1, i2, j1, j2 in blocks], kept


def compare_type(kept: list[tuple]) -> list[dict]:
    runs: list[dict] = []
    for x, y in kept:
        what = []
        if abs(x.size - y.size) >= 0.4:
            what.append(f"{x.size:g}pt -> {y.size:g}pt")
        if x.bold != y.bold:
            what.append("bold -> regular" if x.bold else "regular -> bold")
        if x.colour != y.colour:
            what.append(f"colour #{x.colour:06x} -> #{y.colour:06x}")
        sign = ", ".join(what)
        if sign and runs and runs[-1]["sign"] == sign and runs[-1]["open"]:
            runs[-1]["words"].append(y)
        elif sign:
            runs.append({"sign": sign, "words": [y], "open": True})
        elif runs:
            runs[-1]["open"] = False
    return [{"kinds": ["type"], "sign": r["sign"], "marks": ([], r["words"]),
             "note": f"{r['sign']}: \"{_phrase(r['words'])}\""} for r in runs]


def compare_buttons(a: Slide, b: Slide, old: list[Slide], new: list[Slide],
                    pairs: dict[int, int]) -> tuple[list[str], list[str]]:
    """What a viewer may miss (lost, renamed, redirected), and what is only new."""
    def targets(slide: Slide, deck: list[Slide], pair: dict | None) -> dict:
        out = {}
        for link in slide.links:
            home = next((k for k, s in enumerate(deck) if link["page"] in s.pages), None)
            if link["uri"]:
                goal, where, view = link["uri"], link["uri"], 0
            elif home is None:
                goal, where, view = "dead", "nothing (dead)", 0
            else:
                goal = pair.get(home, f"gone{home}") if pair is not None else home
                where, size = f"{deck[home].number} \"{_short(deck[home].name, 40)}\"", \
                    len(deck[home].pages)
                view = deck[home].pages.index(link["page"]) + 1
                where += f", view {view} of {size}" if size > 1 else ""
            out[link["text"], goal] = (where, view)
        return out

    was, now = targets(a, old, pairs), targets(b, new, None)
    lost = {k: v for k, v in was.items() if k not in now}
    extra, moved = {k: v for k, v in now.items() if k not in was}, []
    notes = [f"button \"{k[0]}\" opened {was[k][0]}, now {now[k][0]}"
             for k in was if k in now and was[k][1] != now[k][1]]
    for (text, goal), (where, _) in lost.items():
        same_text = next((k for k in extra if k[0] == text), None)
        same_goal = next((k for k in extra if k[1] == goal and goal != "dead"), None)
        if same_text:
            notes.append(f"button \"{text}\" opened {where}, now {extra.pop(same_text)[0]}")
        elif same_goal:
            extra.pop(same_goal)
            home = next((k for k, v in pairs.items() if v == goal), None)
            demoted = home is not None and new[goal].backup and not old[home].backup      # "Back to talk" is wrong now
            (moved if demoted else notes).append(f"button \"{text}\" is now called \"{same_goal[0]}\"" + (
                ", because its slide is a backup now" if demoted else ""))
        else:
            notes.append(f"button \"{text}\" (to {where}) is gone")
    return notes, moved + [f"new button \"{k[0]}\" to {v[0]}" for k, v in extra.items()]


def redrawn(x_page: fitz.Page, y_page: fitz.Page, moved: float = 0) -> bool:
    """Do two pages look different to a viewer?

    One text drawn twice may land on other fractions of a pixel, and all of it
    may move by ``moved`` points. A pixel therefore counts only when the other
    page has nothing like it close by, in red, green or blue; after a move, a
    thin stroke may fall on two pixels instead of one, at half the contrast.
    Text that did not move at all leaves no such noise. Within a flat area, such
    as a shaded table row, a small change of the colour is enough.
    Links and buttons (compare_buttons reads them) and the foot of the page
    are left out.
    """
    near, slack = 1 + round(moved * DPI / 72), 40 if moved < 0.05 else 110
    most = VISIBLE_PIXELS if moved >= 0.005 else 1
    x, y = (page.get_pixmap(dpi=DPI, colorspace=fitz.csRGB) for page in (x_page, y_page))
    if (x.width, x.height) != (y.width, y.height):
        return True
    wide, foot = x.stride, int(x.height * 0.93) * x.stride
    if x.samples[:foot] == y.samples[:foot]:
        return False
    for pill in _pills(x_page) + _pills(y_page):
        for pixels in (x, y):
            pixels.set_rect(fitz.IRect(pill * (DPI / 72)), (255, 255, 255))
    edge = b"\xff" * (max(near, 3) * wide)
    one, two = (edge + pixels.samples + edge for pixels in (x, y))
    seen: set[int] = set()
    steps = [row * wide + 3 * col for row, col in sorted(     # the closest first
        ((m, n) for m in range(-near, near + 1) for n in range(-near, near + 1)),
        key=lambda at: at[0] ** 2 + at[1] ** 2)]
    def recoloured(here: bytes, there: bytes, k: int) -> bool:
        """Is this pixel inside a flat area, and its colour nowhere close by there?"""
        pixel, up, down = here[k:k + 3], k - 3 * wide, k + 3 * wide
        if pixel == there[k:k + 3] or here[k - 15:k + 18] != 11 * pixel \
                or here[up:up + 3] != pixel or here[down:down + 3] != pixel:
            return False
        red, green, blue = pixel
        for at in map(k.__add__, steps):
            if -6 < there[at] - red < 6 and -6 < there[at + 1] - green < 6 \
                    and -6 < there[at + 2] - blue < 6:
                return False
        return True

    for here, there in ((one, two), (two, one)):
        last = area = 0                 # a line that moved did so by one distance
        for n, start in enumerate(range(len(edge), len(edge) + foot, wide)):
            row = here[start:start + wide]
            if row == there[start:start + wide]:
                continue
            if n % 3 == 0:              # every sixth pixel of every third row
                area += 18 * sum(recoloured(here, there, k)
                                 for k in range(start + 15, start + wide - 18, 18))
            if area > LIGHT_AREA:
                return True
            for k, value in enumerate(row, start):
                if abs(there[k + last] - value) <= slack:
                    continue
                darker = lighter = False
                for step in steps:
                    darker = darker or there[k + step] <= value + slack
                    lighter = lighter or there[k + step] >= value - slack
                    if darker and lighter:
                        last = step
                        break
                else:
                    seen.add(k // 3)
                    if len(seen) > most:
                        return True
    return False


def pushed(kept: list[tuple], a: Slide, b: Slide) -> bool:
    """Did a button or a link target on its own line move the text below the
    title as a whole, up or down by a few points? A theme that centres the
    text on the page does this; nobody changed the layout."""
    if not (b.labels - a.labels or len(b.links) > len(a.links)):
        return False
    title = [x.y for x, _ in kept if x.kind == "title"]    # with its numbers, if any
    down = [y.y - x.y for x, y in kept if not any(abs(x.y - t) < 3 for t in title)]
    still = [y.y - x.y for x, y in kept if any(abs(x.y - t) < 3 for t in title)]
    return bool(down) and max(map(abs, down)) <= BUTTON_MOVE_PT \
        and max(down) - min(down) < 1 and max(map(abs, still), default=0) < 1 \
        and all(abs(x.box.x0 - y.box.x0) < 1 for x, y in kept)


def compare_slide(a: Slide, b: Slide, docs: tuple, decks: tuple, pairs: dict[int, int],
                  move_pt: float, engines_differ: bool) -> list[dict]:
    def drawn_differently(moved: float) -> bool:
        return not engines_differ and any(
            redrawn(docs[0][i], docs[1][j], moved) for i, j in zip(a.pages, b.pages))

    changes, _ = compare_words(a.words(), b.words(), not engines_differ)
    kept = compare_words(a.views[-1], b.views[-1])[1]
    far = max((max(abs(x.box.x0 - y.box.x0), abs(x.y - y.y)) for x, y in kept), default=0)
    if not engines_differ:
        changes += compare_type(kept)
    # Another figure file may look the same; its labels are compared as text. A
    # shape counts as the PDF describes it: in the pixels, text that moved can
    # hide a thin rule or a new shade.
    def count(what: str, x: Counter, y: Counter) -> str:
        return f"{what}: {sum((x - y).values())} gone, {sum((y - x).values())} new"

    notes = []
    if a.figures != b.figures and not engines_differ:
        labels = [" ".join((x - y).elements()) for x, y in (
            (a.inside, b.inside), (b.inside, a.inside))]
        relabelled = a.inside and b.inside and len(
            {"".join(sorted("".join(s.inside.elements()))) for s in (a, b)}) > 1
        if relabelled or drawn_differently(min(far, move_pt)):
            notes.append(count(FIGURES, a.figures, b.figures) + (
                f"; labels \"{_short(labels[0])}\" -> \"{_short(labels[1])}\""
                if relabelled else ""))
    if a.shapes != b.shapes and not engines_differ:
        notes.append(count("drawn lines, boxes and shapes", a.shapes, b.shapes))
    elif not engines_differ and any(
            p[0] * q[0] + p[1] * q[1] < 0 for p, q in zip(a.tips, b.tips)):
        notes.append("an arrow points the other way")
    changes += [{"kinds": ["figure"], "note": note} for note in notes]
    if len(a.views) != len(b.views):
        changes.append({"kinds": ["builds"], "note":
                        f"{len(a.views)} view(s) -> {len(b.views)} view(s)"})
    elif len(a.views) > 1 and not any(c["kinds"][0] in CONTENT for c in changes) and any(
            Counter(_without_spaces(x)) != Counter(_without_spaces(y))
            for x, y in zip(a.views, b.views)):
        changes.append({"kinds": ["builds"],
                        "note": "the same text is revealed at another step"})
    lost, added = compare_buttons(a, b, *decks, pairs)
    changes += [{"kinds": ["buttons"], "note": note} for note in lost]
    wraps = sum((p[0].line == q[0].line) != (p[1].line == q[1].line)
                for p, q in zip(kept, kept[1:]))
    # New content moves its neighbours.
    settled = not any(k in CONTENT for c in changes for k in c["kinds"])
    if settled and far > move_pt and not wraps and not changes and pushed(kept, a, b):
        added.append(f"the text moved {far:.0f}pt for a new button or link target")
    elif settled and (far > move_pt or wraps):
        changes.append({"kinds": ["layout"], "note": f"text moved up to {far:.0f}pt"
                        + ("; lines break elsewhere" if wraps else "")})
    if not changes and drawn_differently(far):        # its own chart, or only the theme
        changes.append({"note": REDRAWN, "kinds": [
            "figure" if _drawn_apart(a.outlines, b.outlines, far + 0.5) else "layout"]})
    return changes + [{"kinds": ["navigation"], "note": note} for note in added]


def progress_bars(rows: list[tuple]) -> str:
    """When slides came or went, the progress bar of a theme differs on every slide: take
    that out of ``rows`` and return a note."""
    bars = [(changes, c) for _, _, changes in rows for c in changes
            if c["kinds"] == ["layout"] and c["note"] == REDRAWN]
    if len(bars) < 3:
        return ""
    for changes, c in bars:
        changes.remove(c)
    return (f"on {len(bars)} slides something is drawn differently. Slides came or went, so this is "
            "probably the progress bar of the theme; look at one of them")


def other_exhibit(a: Slide, b: Slide, changes: list[dict]) -> bool:
    """Is there another figure, another number in a table or a chart, or another bar, curve
    or dot? A sentence that was corrected, another colour, a frame or an arrow is no new
    exhibit."""
    kinds = {k for c in changes for k in c["kinds"]}
    return {"note": REDRAWN, "kinds": ["figure"]} in changes \
        or bool({"figure", "added"} & kinds) and a.figures != b.figures \
        or bool({"added", *TEXT} & kinds) and a.loose_numbers() != b.loose_numbers() \
        or bool(kinds - SAME_SLIDE) and _drawn_apart(a.data, b.data)


def changed_pages(a: Slide | None, b: Slide, docs: tuple, engines_differ: bool) -> list[int]:
    """The PDF pages of AFTER to look at: every view of the slide that differs."""
    if a and len(a.pages) == len(b.pages) > 1 and not engines_differ:
        return [j for i, j in zip(a.pages, b.pages)
                if redrawn(docs[0][i], docs[1][j])] or b.pages
    return b.pages


def merged_into(gone: Slide, rows: list[tuple]) -> Slide | None:
    """The new slide that took over most of the text of a slide that is gone."""
    def bag(slide: Slide | None) -> Counter:
        return Counter(w.key.lower() for w in slide.words()
                       if len(w.key) > 3 or w.kind == "numbers") if slide else Counter()
    words = bag(gone)
    if sum(words.values()) < 6:
        return None
    shared = [(sum((words & (bag(b) - bag(a))).values()), k) for k, (a, b, _) in enumerate(rows)]
    best, k = max(shared, default=(0, 0))
    return rows[k][1] if best >= 0.7 * sum(words.values()) else None


def named_slides(asked: set[str], deck: list[Slide], path: str) -> set[str]:
    """The printed numbers in ``--slides``; 17-22 and A3-A6 are ranges."""
    numbers = [s.number for s in deck]
    found, unknown = set(), []
    for item in asked:
        first, last = item, item
        if item not in numbers:
            ends = re.fullmatch(r"([Ap]?)(\d+)\s*[-–]\s*([Ap]?)(\d+)", item)
            if ends:
                first, last = ends[1] + ends[2], (ends[3] or ends[1]) + ends[4]
        unknown += [n for n in dict.fromkeys((first, last)) if n not in numbers]
        if unknown:
            continue
        start = numbers.index(first)
        if last not in numbers[start:]:
            raise ValueError(f"--slides {item}: slide {last} stands before slide {first}")
        found |= set(numbers[start:numbers.index(last, start) + 1])
    if unknown:
        raise ValueError(f"--slides: no slide {', '.join(sorted(unknown))} in {path}; "
                         "run --map to see the numbers")
    return found


def compare(before: str, after: str, slides: set[str] | None, allow: set[str] | None) -> dict:
    """None for both slides and allow: report only. Empty sets: nothing may change."""
    scoped = slides is not None or allow is not None
    allow = allow or set()
    navs = [nav_text(before), nav_text(after)]
    one_nav = bool(navs[0]) != bool(navs[1])
    if one_nav:                    # read alike, or every backup would be a change
        navs = ["", ""]
    old_doc, old, old_foot = read_deck(before, navs[0])
    new_doc, new, new_foot = read_deck(after, navs[1])
    _share_footers(old, new)
    slides = named_slides(slides or set(), old, before)
    pairs = match_slides(old, new)
    moved = moved_slides(pairs, old, new)
    differ = len({next((e for e in ("xdvipdfmx", "LuaTeX", "pdfTeX")
                        if e in ((d.metadata or {}).get("producer") or "")), "other")
                  for d in (old_doc, new_doc)}) > 1
    wide = [Counter(x.split()) - Counter(y.split())       # the same on every slide
            for x, y in ((old_foot, new_foot), (new_foot, old_foot))]
    rows = []
    for i, a in enumerate(old):
        if i not in pairs:
            continue
        b = new[pairs[i]]
        changes = compare_slide(a, b, (old_doc, new_doc), (old, new), pairs,
                                ENGINE_MOVE_PT if differ else MOVE_PT, differ)
        feet = [_text(s.footer) for s in (a, b)]
        words = [Counter(foot.split()) for foot in feet]
        if words[0] - words[1] - wide[0] or words[1] - words[0] - wide[1]:
            changes.append({"kinds": ["navigation"],
                            "note": f"footer \"{feet[0]}\" -> \"{feet[1]}\""})
        if i in moved:
            left = new[pairs[i] - 1].number if pairs[i] else None
            changes.append({"kinds": ["order"], "note":
                            f"moved; now {'after slide ' + left if left else 'first'}"})
        elif a.backup != b.backup:
            changes.append({"kinds": ["backup"], "note":
                            "now a backup" if b.backup else "now a slide of the talk"})
        rows.append((a, b, changes))
    bars = progress_bars(rows) if len(pairs) < max(len(old), len(new)) else ""
    rows += [(None, b, [{"kinds": ["added"]}]) for j, b in enumerate(new)
             if j not in pairs.values()]
    where = {id(b): j for j, b in enumerate(new)}
    ordered = [(where[id(b)], a, b, changes) for a, b, changes in rows]
    place = -1.0
    for i, a in enumerate(old):          # a slide that is gone follows its old neighbour
        if i in pairs:
            place = pairs[i]
            continue
        place += 0.01
        home = merged_into(a, rows)
        ordered.append((place, a, None, [{"kinds": ["removed"], "note": "" if home is None
                        else f"most of its text is now on slide {home.number}"}]))
    out = []
    for _, a, b, changes in sorted(ordered, key=lambda r: r[0]):
        kinds = {k for c in changes for k in c["kinds"]}
        outside: set[str] = set()
        if scoped and not (a and a.number in slides):
            outside = kinds - allow
        out.append({"before": a, "after": b, "changes": changes,
                    "kinds": sorted(kinds, key=KINDS.index),
                    "pages": changed_pages(a, b, (old_doc, new_doc), differ)
                    if b and kinds - SAME_SLIDE else [],
                    "outside": sorted(outside, key=KINDS.index),
                    "exhibit": bool(a and b) and other_exhibit(a, b, changes)})
    for one, two in zip(out, out[1:]):   # few words in common: one slide gone, one new
        if one["kinds"] + two["kinds"] in (["added", "removed"], ["removed", "added"]):
            gone, came = (one, two) if one["before"] else (two, one)
            came["exhibit"] = other_exhibit(gone["before"], came["after"], came["changes"])
    notes = ["only one of the two PDFs has the .nav file of its build beside it, so both "
             "were read without: a slide that became a backup may not be named. Keep the "
             ".nav with each copy"] if one_nav else []
    alike = {b.number: a.number for a, b, changes in rows if a and a.figures != b.figures
             and not any(c.get("note", "").startswith(FIGURES) for c in changes)}
    if differ:
        notes.append("the two PDFs come from different TeX engines: type, figures, "
                     "shapes, accents and hyphens are not compared, and movement below "
                     f"{ENGINE_MOVE_PT:g}pt is ignored. Build both with one engine "
                     "for a full comparison")
    elif alike:
        notes.append(f"slide {_short(', '.join(alike))}: another figure file is included, but "
                     "no difference was seen on the page; compare the two figures yourself")
    notes += [bars] if bars else []
    if old_foot != new_foot:
        notes.append(f"footer text: \"{old_foot}\" -> \"{new_foot}\"")
    was, now = ([title for _, title, _ in d.get_toc()] for d in (old_doc, new_doc))
    gone, came = ([t for t in here if t not in there] for here, there in ((was, now), (now, was)))
    if gone or came:                     # the theme's links to sections are not compared
        notes.append(f"names of sections: \"{', '.join(gone)}\" -> \"{', '.join(came)}\"; "
                     "some themes print them on every slide")
    return {"docs": (old_doc, new_doc), "old": old, "new": new, "rows": out,
            "notes": notes, "scoped": scoped, "but": (
                ", except the figures named in the notes" if not differ
                and "figure" not in allow and set(alike.values()) - slides else "") + (
                ", but the footer differs (see the note)"
                if old_foot != new_foot and "navigation" not in allow else "")}


# ------------------------------------------------------------- reporting ---

def _short(text: str, room: int = 90) -> str:
    return text if len(text) <= room else text[:room - 1].rstrip() + "…"


def _line(change: dict) -> str:
    if "before" not in change:
        return change.get("note", "")
    before, after = _short(change["before"]), _short(change["after"])
    if len(before.split()) == len(after.split()) == 1:       # "3" alone says little
        before, after = (f"{change['lead']} {text}".strip() for text in (before, after))
    if not before:
        return f"new: \"{after}\""
    return f"gone: \"{before}\"" if not after else f"\"{before}\" -> \"{after}\""


def _pages(pages: list[int]) -> str:
    """PDF pages as a reader opens them: p4, p6-8."""
    runs: list[list[int]] = []
    for page in pages:
        if runs and page == runs[-1][1] + 1:
            runs[-1][1] = page
        else:
            runs.append([page, page])
    return ", ".join(f"p{a + 1}" if a == b else f"p{a + 1}-{b + 1}" for a, b in runs)


def _tag(row: dict) -> str:
    a, b = row["before"], row["after"]
    if a and b:
        return a.number if a.number == b.number else f"{a.number} -> {b.number}"
    return a.number if a else b.number


# (name in --json, words in the summary). A slide counts once, in the first
# group that fits; groups marked * are left out when they are empty.
GROUPS = (("unchanged", "kept unchanged"), ("text", "changed in words or numbers"),
          ("other", "*changed in figures, builds or buttons"), ("layout", "layout only"),
          ("moved", "*moved only"), ("to_backup", "now backup"),
          ("to_talk", "*now in the talk"), ("new", "new"), ("gone", "gone"))


def group(row: dict) -> str:
    a, b, kinds = row["before"], row["after"], set(row["kinds"])
    if not (a and b):
        return "new" if b else "gone"
    if a.backup != b.backup:
        return "to_backup" if b.backup else "to_talk"
    return ("text" if kinds & TEXT else "other" if kinds & (CONTENT | {"buttons"})
            else "layout" if kinds & {"type", "layout"}
            else "moved" if "order" in kinds else "unchanged")


def summary(result: dict) -> str:
    rows = result["rows"]
    count = Counter(group(r) for r in rows)
    parts = [f"{count[key]} {words.strip('*')}" for key, words in GROUPS
             if count[key] or not words.startswith("*")]
    edited = sum(group(r) == "to_backup" and bool(set(r["kinds"]) & (CONTENT | {"buttons"}))
                 for r in rows)
    return ", ".join(parts).replace(
        "now backup", "now backup" + (f" ({edited} also changed)" if edited else ""))


# One line per slide is enough when the slide itself is as it was.
HEADINGS = {"layout": "Same content, moved or redrawn", "order": "Same slide, at another place",
            "backup": "Same slide, now a backup", "talk": "Same slide, now in the talk",
            "added": "New", "removed": "Gone",
            "navigation": "Same slide, only buttons added or another footer"}


def heading(kinds: set[str], slide: Slide) -> str | None:
    """The list a slide belongs to; None when its changes have to be quoted."""
    kinds = kinds - {"navigation"}
    if not kinds:
        return "navigation"
    if "backup" in kinds and kinds <= {"backup", "layout"}:
        return "backup" if slide.backup else "talk"
    return kinds.pop() if len(kinds) == 1 and kinds <= set(HEADINGS) else None


def _by_note(rows: list[dict]) -> dict[str, list[dict]]:
    """Slides whose footer changed in the same way; the others got buttons."""
    groups: dict[str, list[dict]] = {}
    for row in rows:
        note = next((c["note"] for c in row["changes"]
                     if c.get("note", "").startswith("footer")), "")
        groups.setdefault(note, []).append(row)
    return groups


def report(result: dict, before: str, after: str) -> None:
    rows, old, new = result["rows"], result["old"], result["new"]
    print(f"BEFORE {before}: {len(old)} slides, {sum(len(s.pages) for s in old)} pages")
    print(f"AFTER  {after}: {len(new)} slides, {sum(len(s.pages) for s in new)} pages")
    for note in result["notes"]:
        print(f"note: {note}")
    # The same type or drawing change on many slides is one change of the theme.
    def shared(change: dict) -> str:
        return change.get("sign") or (change["note"] if change["kinds"] == ["figure"] else "")
    spread = Counter(s for r in rows for s in {shared(c) for c in r["changes"]} if s)
    wide = {s for s, n in spread.items() if n >= max(5, 0.25 * len(rows))}
    for sign in sorted(wide):
        print(f"on {spread[sign]} slides: {sign}")
    short: dict[str, list[tuple[dict, str]]] = {key: [] for key in HEADINGS}
    for row in rows:
        shown = [c for c in row["changes"] if shared(c) not in wide]
        if not shown:
            continue
        slide = row["after"] or row["before"]
        key = heading({k for c in shown for k in c["kinds"]}, slide)
        if key:
            note = "; ".join(c["note"] for c in shown if c.get("note") and key != "backup"
                             and c["kinds"][0] in ("layout", key))
            note, title = _short(note, 160), _short(slide.name, 60)
            if key == "layout" and len(slide.pages) > 1:
                title += f" (PDF {_pages(row['pages'])})"
            short[key].append((row, f"{title}: {note}" if note else title))
            continue
        bare = [c for c in shown if {c.get("before"), c.get("after")} <= {"", "[formula]"}]
        if bare:                          # nothing readable to quote
            shown = [c for c in shown if c not in bare] + [
                {"kinds": ["math"], "note": f"{len(bare)} formula(s) differ"}]
        added = [c for c in shown if c["kinds"] == ["navigation"]]
        if len(added) > 1:
            shown = [c for c in shown if c not in added] + [
                {"kinds": ["navigation"], "note": f"{len(added)} new buttons"}]
        page = "" if slide.number == _pages(slide.pages) else f" (PDF {_pages(row['pages'])})"
        print(f"\n{'!' if row['outside'] else ' '} {_tag(row)}{page}  {_short(slide.name, 60)}"
              f"  [{', '.join(row['kinds'])}]")
        for change in shown[:8]:
            text = _line(change)
            if text:
                print(f"      {'/'.join(change['kinds'])}: {text}")
        if len(shown) > 8:
            print(f"      … and {len(shown) - 8} more (--json lists all)")
    for key, items in short.items():
        if not items:
            continue
        print(f"\n  {HEADINGS[key]}:")
        if key == "removed":
            items.sort(key=lambda item: item[0]["before"].pages)
        if key == "navigation" and len(items) > 5:
            for note, rows_ in _by_note([row for row, _ in items]).items():
                print(f"{'!' if any(r['outside'] for r in rows_) else ' '}   "
                      + ", ".join(map(_tag, rows_)) + (f"  {note}" if note else ""))
            continue
        for row, text in items:
            print(f"{'!' if row['outside'] else ' '}   {_tag(row)}  {text}")
    print(f"\n{summary(result)}.")
    if result["scoped"]:
        bad = [r for r in rows if r["outside"]]
        print(f"Nothing outside the request{result['but']}." if not bad else
              f"{len(bad)} slide(s) changed outside the request: "
              + "; ".join(f"{_tag(r)} ({', '.join(r['outside'])})" for r in bad)
              + ". Undo them or ask the author.")


def as_json(result: dict) -> dict:
    def slide(s: Slide | None) -> dict | None:
        return s and {"slide": s.number, "pages": [p + 1 for p in s.pages], "title": s.name}
    count = Counter(group(r) for r in result["rows"])
    return {"notes": result["notes"], "summary": {key: count[key] for key, _ in GROUPS},
            "slides": [
        {"before": slide(r["before"]), "after": slide(r["after"]), "kinds": r["kinds"],
         "changed_pages": [p + 1 for p in r["pages"]], "outside_request": r["outside"],
         "exhibit": r["exhibit"],
         "changes": [{k: v for k, v in c.items() if k in ("kinds", "before", "after", "note")}
                     for c in r["changes"]]} for r in result["rows"]]}


def is_packet(path: Path) -> bool:
    """A packet of an earlier run may be replaced; any other file may not."""
    try:
        with fitz.open(path) as doc:
            return (doc.metadata or {}).get("creator") == PACKET
    except Exception:  # noqa: BLE001  (not a PDF, empty or damaged)
        return False


def write_packet(result: dict, path: str) -> int:
    """Before | after, one page per changed slide. Earlier views are added when a
    change shows only there or the reveal itself changed."""
    old_doc, new_doc = result["docs"]
    size = max((d[0].rect for d in (old_doc, new_doc)), key=lambda r: r.width)
    W, H = size.width, size.height
    packet = fitz.open()
    for row in result["rows"]:
        a, b = row["before"], row["after"]
        if set(row["kinds"]) <= SAME_SLIDE and not row["outside"]:
            continue
        views = [(a.pages[-1] if a else None, b.pages[-1] if b else None)]
        marks = [[w for c in row["changes"] for w in c.get("marks", ([], []))[side]]
                 for side in (0, 1)]
        if a and b:
            for k in range(max(len(a.pages), len(b.pages)) - 1):
                early = [s.views[k] if k < len(s.views) - 1 else [] for s in (a, b)]
                if "builds" in row["kinds"] or any(
                        any(w is m for w in view for m in mark)
                        for view, mark in zip(early, marks)):
                    views.insert(-1, tuple(s.pages[k] if k < len(s.pages) else None
                                           for s in (a, b)))
        for left, right in views:
            page = packet.new_page(width=2 * W + 30, height=H + 48)
            head = f"Slide {_tag(row)}: {', '.join(row['kinds'])}".replace("->", "to")
            if row["outside"]:
                head += "   (NOT ASKED FOR)"
            page.insert_text((10, 17), head, fontsize=11)
            for x, doc, number, label, mark, ink in (
                    (10, old_doc, left, "BEFORE", marks[0], (0.90, 0.55, 0.0)),
                    (W + 20, new_doc, right, "AFTER", marks[1], (0.0, 0.35, 0.80))):
                spot = fitz.Rect(x, 38, x + W, 38 + H)
                page.insert_text((x, 33), label, fontsize=9, color=ink)
                page.draw_rect(spot, color=(0.6, 0.6, 0.6), width=0.5)
                if number is None:
                    page.insert_text((x + 12, 60), "(not in this version)", fontsize=10)
                    continue
                page.show_pdf_page(spot, doc, number)
                # The page is shown as large as fits, in the middle of its frame.
                w, h = doc[number].rect.width, doc[number].rect.height
                scale = min(W / w, H / h)
                place = fitz.Matrix(scale, 0, 0, scale, x + (W - scale * w) / 2,
                                    38 + (H - scale * h) / 2)
                here = (a if doc is old_doc else b)
                shown = here.views[here.pages.index(number)]
                for word in shown:
                    if any(word is m for m in mark):
                        page.draw_rect(word.box * place + (-1, -1, 1, 1), color=None,
                                       fill=ink, fill_opacity=0.25, overlay=True)
    pages = len(packet)
    if pages:
        packet.set_metadata({"creator": PACKET})
        try:
            packet.save(path, garbage=3, deflate=True)
        except Exception as exc:
            raise ValueError(f"--packet: cannot write {path}: {exc}") from exc
    return pages


# ------------------------------------------------------------- slide map ---

def slide_map(path: str) -> list[dict]:
    """Which slide is which: printed number, PDF pages, title, button targets."""
    _, slides, _ = read_deck(path)
    home = {p: s for s in slides for p in s.pages}
    rows = []
    for s in slides:
        goes = []
        for link in s.links:
            goal = home.get(link["page"])
            goes.append({"button": link["text"], "to": link["uri"] or (goal and goal.number),
                         "page": link["page"] + 1 if goal else None})
        rows.append({"slide": s.number, "pages": [p + 1 for p in s.pages],
                     "title": s.name, "backup": s.backup, "buttons": goes})
    return rows


def print_map(rows: list[dict]) -> None:
    for row in rows:
        first, last = row["pages"][0], row["pages"][-1]
        pages = f"p{first}" if first == last else f"p{first}-{last}"
        goes = "; ".join(f"{g['button']} -> {g['to'] or 'NOTHING'}" for g in row["buttons"])
        print(f"{row['slide']:>4}  {pages:<8} {_short(row['title'], 62)}"
              + (f"   [{_short(goes, 110)}]" if goes else ""))


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pdfs", nargs="*", metavar="PDF", help="BEFORE.pdf AFTER.pdf")
    parser.add_argument("--map", metavar="DECK.pdf")
    parser.add_argument("--slides", metavar="8,A3-A6")
    parser.add_argument("--allow", metavar="KINDS")
    parser.add_argument("--packet", metavar="OUT.pdf")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if bool(args.map) == bool(args.pdfs) or (args.pdfs and len(args.pdfs) != 2):
        parser.error("give BEFORE.pdf and AFTER.pdf, or --map DECK.pdf")
    slides, allow = (value if value is None else
                     {s.strip() for s in value.split(",") if s.strip()}
                     for value in (args.slides, args.allow))
    if set(allow or ()) - set(KINDS):
        parser.error(f"--allow takes: {', '.join(KINDS)}")
    if args.map and (args.packet or slides is not None or allow is not None):
        parser.error("--map lists one deck; it takes no other option than --json")
    try:
        if args.map:
            data = slide_map(args.map)
            print(json.dumps(data, indent=1)) if args.json \
                else print_map(data)
            return 0
        if Path(args.pdfs[0]).resolve() == Path(args.pdfs[1]).resolve():
            raise ValueError("BEFORE and AFTER are the same file; keep a copy of the "
                             "build made before the first edit")
        if args.packet:
            packet = Path(args.packet).resolve()
            if packet.suffix.lower() != ".pdf" or not packet.parent.is_dir() \
                    or packet.exists() and not is_packet(packet):
                raise ValueError(f"--packet {args.packet}: name a new file, such as "
                                 "changes.pdf, in an existing folder; only a packet of "
                                 "an earlier run is replaced")
        result = compare(*args.pdfs, slides, allow)
        pages = write_packet(result, args.packet) if args.packet else 0
    except (ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(as_json(result), indent=1))
    else:
        report(result, *args.pdfs)
    if args.packet:
        print(f"packet: {args.packet} ({pages} pages)" if pages else
              "packet: nothing changed, no file written"
              + (f"; {args.packet} is from an earlier run" if packet.exists() else ""),
              file=sys.stderr if args.json else sys.stdout)
    return 1 if any(r["outside"] for r in result["rows"]) else 0


if __name__ == "__main__":
    sys.exit(run_script(main, "compare_decks.py", "the decks"))
