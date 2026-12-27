#!/usr/bin/env python3
"""Find visible faults in a compiled Beamer deck. It cannot judge a talk.

Usage:
    python3 <skill-dir>/scripts/check_deck.py build/talk.pdf
        --tex talk.tex --log build/talk.log [--render-dir pages]
        [--baseline-json before.json] [--waive NAME[@PAGE]] [--json]

A clean result means "no blocking faults found". It is not approval: open
every page image and read the slides. Report the faults and what was looked
at by eye; never report a score.

BLOCKING: a viewer would see it, or the build is broken
  compile-error       a TeX error in the .log
  missing-glyph       a character the font lacks, such as a typed β or ≥, or
                      ``\\mathbf{\\alpha}`` that prints "ff" on the page
  undefined-ref       an undefined citation or reference, or a visible [?],
                      (?) or ??; a deck that shows one on purpose declares
                      ``% econ-slides: allow-literal-marker ??``
  dead-link           a button or link whose target does not exist, read from
                      the PDF; the viewer lands on the first or last page
  lost-frame          ``\\begin{frame}[label=a:b]``: Beamer reads the colon as
                      an overlay specification and drops the slide silently
  edge-overflow       text cut by the paper edge, or printed outside it
  overfull            an overfull box on a page where text, a table or a
                      figure leaves the paper, or text is covered or printed
                      over other text (overfull-minor: the page shows no fault
                      but does not rule one out; a box less than 28pt too wide
                      on a page where all text and pictures stand clear is not
                      reported)
  nav-footer-overlap  a button drawn over text near the bottom of the page
  placeholder-text    "[Placeholder ...]", lorem ipsum, or a bracketed prompt
                      of a bundled starter that was never filled in
LOOK (often a fault; look at the slide)
  overfull-minor, text-overlap, small-text, shrunk-text,
  low-contrast, title-rule-gap, off-centre, doubled-word, skip-in-paragraph,
  back-mismatch, link-area, pointer-text, todo-placeholder, lost-char,
  click-jump
  Text over text is found by the letters and digits that meet. Not seen: rows
  of a formula pulled into each other, or a sign or bracket over other text.
STYLE (house defaults; an author's own choice wins)
  wrapped-title, wrapped-bullet, density, layout-balance, body-size,
  terminal-stop, exhibit-reading, arrow-bullet, pause-chain,
  emphasis-overuse, prose-columns, backup-unlinked

LOOK and STYLE findings never change the verdict. Waive one with a comment
``% econ-slides: waive NAME -- reason`` (inside a frame: that frame only) or
with ``--waive NAME[@PAGE]``: the slide on that PDF page, with all its
overlays. A blocking measurement (edge-overflow, overfull, nav-footer-overlap,
placeholder-text) can be waived for one frame or slide only; the other
blocking faults cannot be waived.

Scoped edit: save the untouched deck's --json output first and pass it with
--baseline-json. Blocking faults that were already there stay visible but do
not fail the edit; new ones do. LOOK and STYLE findings already present are
counted, not listed: leave them alone unless asked. An overfull box counts as
inherited only from one at least as large. An undefined reference always fails.

--log must be the log of the build that made the PDF; another file stops the
check with exit 2. Without --tex or --log the run is partial, lists what was
skipped, and is "incomplete". Pages are named by the number printed on the
slide, then the PDF page. --render-dir writes page-NN.png at 200 DPI.

Exit status: 0 = full check, no blocking fault; 1 = faults to fix, or an
incomplete run; 2 = the check could not run; 3 = the checker crashed.
In --json, ``verdict`` keeps the 0.3 words ("ship", "must fix",
"incomplete"); "ship" means only that no blocking fault was found, and
``score`` is kept for old callers and measures nothing about quality.

Requires PyMuPDF (requirements.txt). If this Python lacks it, use a venv
or ``uv run --with pymupdf python ...`` rather than ``pip install --user``.
"""

from __future__ import annotations

import argparse
import functools
from collections import Counter, defaultdict, deque
from difflib import SequenceMatcher
from itertools import combinations
import json
import os
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import unquote

# Sibling helpers imported by path so the script runs from any directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from compile_deck import (  # noqa: E402  (no PyMuPDF)
        dead_destinations, missing_characters, read_log_text,
        undefined_references, unwrap_log)
    import tex_source as tex  # noqa: E402  (standard library only)
    from tex_source import tex_tree  # noqa: E402,F401  (0.3 name)
except ImportError as exc:  # pragma: no cover
    print(f"error: check_deck.py cannot import its sibling scripts ({exc}). "
          "Keep the files of the skill's scripts/ folder together.",
          file=sys.stderr)
    sys.exit(2)

fitz = tex.load_pymupdf()
# Keep the "ABCDEF+" tag of an embedded font: it tells the fonts of an included
# figure from the deck's own, also when both use the same typeface.
if hasattr(fitz.TOOLS, "set_subset_fontnames"):
    fitz.TOOLS.set_subset_fontnames(True)

# NOTE: en/em dashes are deliberately NOT markers — they appear as empty
# table cells ("---") and would false-positive the bullet checks.
BULLET_GLYPHS = "•▪■◦‣⋆★✓✔▶►▸"
ARROW_GLYPHS = "⇒→↳"
TITLE_ZONE = 0.18          # top fraction of the page that can hold the title
FOOTER_ZONE = 0.93         # below this fraction of the page: footer
# The limits below are looser than the guides on purpose: a false alarm costs
# more than a missed fault.
MAX_BULLETS = 5            # more top-level bullets in one list: density
MAX_TEXT_LINES = 20        # more prose lines on one slide: density
MIN_CONTENT_BOTTOM = 0.68  # content ending above this: layout-balance
MIN_LAYOUT_LINES = 2       # title + one short content line is enough to judge
# Text sizes are compared on a standard Beamer page, 90 mm (255.1 pt) high.
PAGE_HEIGHT_PT = 255.1
SMALL_TEXT_PT = 6.0        # slide text below this, 40 characters or more
SMALL_FIGURE_TEXT_PT = 4.2  # text inside a figure, 20 characters or more
SHRUNK_PT = 0.6            # a line this much smaller than its siblings
SHRUNK_TITLE_PT = 0.4      # a title this much smaller than the usual title
BODY_SIZE_PT = 0.75        # a slide this much below the deck's usual body size
MIN_CONTRAST = 3.0         # WCAG ratio for large text
OVERLAP_SHARE = 0.20       # of the height of the letters: text over text
OFF_CENTRE_SHARE = 0.15    # left minus right margin, as a share of the width
MOVED_PT = 2.0             # a line this far from its place on the view before
NEAR_EDGE_PT = 5.0         # text this close to the side edge: overfull-minor

DEDUCT = {"compile-error": 15, "missing-glyph": 10, "undefined-ref": 10,
          "dead-link": 10, "lost-frame": 15, "edge-overflow": 15,
          "overfull": 5, "nav-footer-overlap": 5, "placeholder-text": 10}
HARD_BLOCKERS = set(DEDUCT)
LOOK = ("text-overlap", "click-jump", "pointer-text", "shrunk-text", "back-mismatch", "link-area",
        "small-text",
        "doubled-word", "skip-in-paragraph", "title-rule-gap", "off-centre",
        "low-contrast", "overfull-minor", "todo-placeholder", "lost-char")
STYLE = ("body-size", "wrapped-title", "wrapped-bullet",
         "density", "exhibit-reading", "terminal-stop", "layout-balance",
         "arrow-bullet", "pause-chain", "emphasis-overuse", "prose-columns",
         "backup-unlinked")
DEDUCT.update({name: 0 for name in (*LOOK, *STYLE)})
# Blockers that a --baseline-json comparison never treats as inherited: an
# unresolved [?] or ?? is visible to the audience whoever introduced it.
NON_WAIVABLE_BLOCKERS = {"undefined-ref"}
# Blocking measurements that a waiver may silence on one frame or page.
PAGE_WAIVABLE = {"edge-overflow", "overfull", "nav-footer-overlap",
                 "placeholder-text"}
# Checks that need an input the PDF alone cannot supply.
TEX_ONLY_CHECKS = ("lost-frame", "arrow-bullet",
                   "exhibit-reading", "pause-chain", "emphasis-overuse", "prose-columns",
                   "skip-in-paragraph")
LOG_ONLY_CHECKS = ("compile-error", "missing-glyph", "overfull",
                   "undefined-ref (log warnings)")
# What to do, printed once per check.
ADVICE = {
    "text-overlap": "text overlaps other text, or a picture hides part of it",
    "click-jump": "what stays on the slide moves at a click, so the room "
                  "loses its place; keep it where it stands on every view, "
                  "unless the move is the point",
    "shrunk-text": "set smaller than its neighbours; cut words instead of "
                   "shrinking a line",
    "back-mismatch": "the way back from a backup does not lead to where the "
                     "reader came from",
    "link-area": "a click on the button misses, because the clickable area does "
                 "not cover its text; if \\smash stands around the link, write "
                 "\\smash{\\hbox{...}}",
    "small-text": "too small to read from the back of a room",
    "doubled-word": "a word is typed twice",
    "skip-in-paragraph": "\\bigskip, \\medskip or \\smallskip inside a "
                         "paragraph opens a gap in mid-sentence; put a blank "
                         "line before it",
    "title-rule-gap": "a rule touches the frame title; add space above the table",
    "off-centre": "the exhibit is not centred and nothing stands beside it",
    "low-contrast": "text is hard to read on its background",
    "overfull-minor": "TeX reports a box that is too large; look whether "
                      "something is cut, covered or crowded there",
    "todo-placeholder": "something the author must supply; do not invent it, "
                        "take it off the page and ask for it in your message",
    "lost-char": "a dropped character, usually harmless",
    "pointer-text": "the audience has no paper open and slide numbers move; "
                    "say what the exhibit shows",
    "body-size": "main text is smaller than on the other slides",
    "wrapped-title": "TeX broke the title at a chance word; cut words, or "
                     "break it yourself at a phrase",
    "wrapped-bullet": "one or two words stand alone on the last line, or the "
                      "bullet has three lines or more; it is read at a "
                      "glance, so cut articles and filler first",
    "density": "more than the room can read while you talk; move detail to "
               "the script or a backup, or split the slide",
    "exhibit-reading": "neither the title nor a line says what the exhibit "
                       "shows",
    "terminal-stop": "some bullets end with a full stop and others do not; "
                     "one form looks intended",
    "layout-balance": "content ends early; enlarge the exhibit or merge a "
                      "repeated slide; one that makes one point may stay short",
    "arrow-bullet": "an arrow says 'therefore'; on the last line it marks "
                    "what follows, on every line it says nothing",
    "pause-chain": "many clicks on one slide; show together what is compared, "
                   "and keep a click for a step of the argument",
    "emphasis-overuse": "if two things on a slide are stressed, neither is",
    "prose-columns": "two columns of text; right for short lists that are "
                     "compared, otherwise one path is easier to follow",
    "backup-unlinked": "no button leads to these backups; fine if deliberate",
}
VERDICT_TEXT = {"ship": "no blocking faults found", "incomplete": "incomplete",
                "must fix": "blocking faults to fix"}
SCHEMA_VERSION = 3
EXIT_SHIP, EXIT_NOT_READY, EXIT_CANNOT_RUN = 0, 1, 2   # 3: run_script
# What LaTeX, natbib, and the standard styles print for an unresolved key:
# [?] or [?, ?] (\cite), (?) (natbib), and a bold ?? (\ref). ``What??`` in
# prose is not matched because the marker must stand alone.
UNRESOLVED_MARKER_RE = re.compile(
    r"\[\?(?:\s*,\s*\?)*\]|\(\?(?:\s*[,;]\s*\?)*\)|(?<![\w?])\?\?(?![\w?])")
# A deck that shows one of those markers as literal text (a quiz slide, a
# "(?)" in a reproduced questionnaire) declares it in its source:
#   % econ-slides: allow-literal-marker (?) ??
ALLOW_MARKER_RE = re.compile(r"%\s*econ-slides:\s*allow-literal-marker\b([^\n]*)")
# A log is trusted only if it is a TeX log for this PDF: an engine banner
# ("This is pdfTeX", "This is XeTeX", "This is LuaHBTeX", MiKTeX's pdfTeX ...)
# and an "Output written on <stem>.pdf|.xdv|.dvi (N pages" line.
TEX_BANNER_RE = re.compile(r"This is [\w.\u03b5-]*TeX\b")
OUTPUT_WRITTEN_RE = re.compile(
    r"Output written on\s+(.+?)\s+\(\s*([\d\s]+?)\s*pages?\b", re.S)
# TeX errors start a line with "!" ("! Undefined control sequence.",
# "!pdfTeX error: ..."). The fatal-error and emergency-stop lines only
# restate an earlier error, so they are reported only when nothing else is.
TEX_ERROR_RE = re.compile(r"^!\s?(\S.*)$", re.M)
TEX_ERROR_ECHO_RE = re.compile(r"^(?:\s*==> Fatal error occurred|Emergency stop)")
MAX_COMPILE_ERRORS = 10
OVERFULL_RE = re.compile(
    r"^Overfull \\([hv])box \(([\d.]+)pt too \w+\)[^\n]*?"
    r"(?:lines? (\d+)[-\d]*)?$", re.M)
ECHO_RE = re.compile(
    r"^((?:Over|Under)full \\hbox [^\n]*\n)(?:[^\n]+\n)+(?=\n)", re.M)
SHIPPED_PAGE_RE = re.compile(r"\[(\d+)(?=[\s\]{<])")
MIN_OVERFULL_PT = 2.0
WIDE_BOX_PT = 28.0         # Beamer's side margin: a wider box is never left out
# Destinations that Beamer and hyperref create themselves.
AUTO_DEST_RE = re.compile(
    r"^(?:Navigation\d+|Outline[\d.]+|Doc-Start|page\.\w+|(?:sub)*section[.*]\S*"
    r"|cite\.\S*|Hfootnote\S*|(?:equation|table|figure|Item)\.\S*)$")
PLACEHOLDER_RE = re.compile(
    r"\[\s*(?:placeholder|tbd|todo|insert)\b[^\]]*\]?"
    r"|\bsuggested content\s*:|\blorem ipsum\b|\bplaceholder text\b", re.I)
PROMPT_RE = re.compile(r"\[([^\[\]\\{}=]{5,})\]")   # "[The main result as a finding]"
POINTER_RE = re.compile(
    r"(?:\b(?:Tables?|Figures?|Fig\.|(?:Online )?Appendix)"
    # "Section 8 vouchers" is a law; "see Section 4" is a pointer.
    r"|(?:\b(?:[Ii]n|[Ss]ee)\s+|\()(?:Sections?|Sec\.))\s*~?"
    r"[A-Z]?\.?\d+[a-z]?(?:\.\d+)*|\b[Ss]lides? \d+(?:\s*[–-]\s*\d+)?")
# Credit for somebody else's exhibit is no pointer: "Smith (2019), Figure 3" and
# "Figure 3 in Smith (2019)". A year alone, "Table 5 (2010-2019 sample)", is none.
CREDIT_BEFORE_RE = re.compile(
    r"[A-Z][\w'\u2019-]+(?: et al\.?)?,? \(?(?:19|20)\d\d[a-z]?\)?[,:;]?\s*$")
CREDIT_AFTER_RE = re.compile(
    r"\s*(?:in|of|from) [A-Z][^()\d]{0,60}\(?(?:19|20)\d\d[a-z]?\b")
DISCUSSION_RE = re.compile(r"\bdiscussion by\b|\bdiscussant\b", re.I)
DOUBLED_RE = re.compile(r"\b([^\W\d_]{2,})\s+\1\b")
FINAL_STOP_RE = re.compile(r"[a-z0-9)%\u201d\"]\.$")
ABBREVIATION_RE = re.compile(r"\b(?:et al|etc|e\.g|i\.e|vs|s\.e|p\.p|resp|approx)\.$")


def normalize_marker(marker: str) -> str:
    """Collapse whitespace so ``[?,?]`` and ``[?, ?]`` compare equal."""
    return re.sub(r"\s*([,;])\s*", r"\1 ", re.sub(r"\s+", " ", marker.strip()))


def parse_allowed_markers(values: list[str]) -> set[str]:
    """Validate literal-marker allowances; raise ValueError on anything else."""
    allowed = set()
    for value in values:
        leftover = UNRESOLVED_MARKER_RE.sub(" ", value).strip()
        markers = UNRESOLVED_MARKER_RE.findall(value)
        if leftover or not markers:
            raise ValueError(
                f"allow-literal-marker {value.strip()!r} is not a list of "
                "unresolved-key markers; use ??, (?), [?] or [?, ?]")
        allowed.update(normalize_marker(marker) for marker in markers)
    return allowed


MATH_FONT_RE = re.compile(r"CMMI|CMSY|CMEX|CMBSY|MSBM|MSAM|Math|rsfs|stmary"
                          r"|(?:tx|px)(?:mi|sy|ex)|Kp--?(?:M|Sy|Ex)", re.I)
ENUM_MARKER_RE = re.compile(r"^\d{1,2}\.$")


def finding(check: str, page: int | None, detail: str, **extra) -> dict:
    return {"check": check, "page": page, "detail": detail, **extra}


# --- reading a page --------------------------------------------------------

def input_problem(path: Path) -> str | None:
    """Say why an input file cannot be read, or return None."""
    if not path.exists():
        return "does not exist"
    if not path.is_file():
        return "is not a regular file"
    if not os.access(path, os.R_OK):
        return "is not readable"
    return None


def open_pdf(path: Path) -> fitz.Document:
    """Open a PDF that has pages; ValueError says why it cannot be used.

    PyMuPDF also opens pictures and text files, on which later calls crash.
    """
    path = Path(path)
    if not path.exists():
        raise ValueError(f"no such file: {path}")
    if input_problem(path):
        raise ValueError(f"{path} {input_problem(path)}")
    try:
        doc = fitz.open(path)
    except Exception as exc:
        raise ValueError(f"cannot open {path}: {exc}") from exc
    if not doc.is_pdf:
        raise ValueError(f"{path} is not a PDF")
    if doc.needs_pass:
        raise ValueError(f"{path} is password-protected")
    if doc.page_count == 0:
        raise ValueError(f"{path} has no pages")
    return doc


def font_id(name: str) -> str:
    """A name that a page's font list and its text spans share.

    An embedded subset has its own tag ("ABCDEF+"). Spans cut a name after 31
    characters and leave out the encoding that XeTeX's font list adds.
    """
    tag, plus, _ = name.partition("+")
    return tag if plus else re.sub(r"-Identity-[HV]$", "", name)[:31]


def _is_gray(srgb: int) -> bool:
    """Mid-gray text (roadmap/transition slides gray out completed items)."""
    r, g, b = (srgb >> 16) & 255, (srgb >> 8) & 255, srgb & 255
    return abs(r - g) < 12 and abs(g - b) < 12 and 90 <= (r + g + b) / 3 <= 200


def _is_marker_token(token: str) -> bool:
    """A span/line head that is a list marker: bullet glyph, arrow, or '1.'."""
    return (bool(token) and token[0] in BULLET_GLYPHS + ARROW_GLYPHS) \
        or bool(ENUM_MARKER_RE.match(token))


def _cached(page: fitz.Page, name: str, make):
    """Compute once per page; the cache lives with the open document."""
    doc = page.parent
    if doc is None:
        return make()
    if not hasattr(doc, "_econ_slides_cache"):
        doc._econ_slides_cache = {}
    key = (page.number, name)
    if key not in doc._econ_slides_cache:
        doc._econ_slides_cache[key] = make()
    return doc._econ_slides_cache[key]


def figure_fonts(page: fitz.Page) -> set[str]:
    """Fonts that only an included figure uses: they tell its labels from
    slide text."""
    own, inside = set(), set()
    for font in page.get_fonts(full=True):
        # Ghostscript drops the name of a Type 3 font, as in matplotlib figures;
        # the text then has one of two names, by the version of PyMuPDF.
        names = [font[3]] if font[3] else ["Unnamed-T3", f"Type3 ({font[0]} 0 R)"]
        (inside if font[6] else own).update(map(font_id, names))
    return inside - own


def all_lines(page: fitz.Page) -> list[dict]:
    """Every text line, also outside the paper, with size, colour and font, and
    the place of each letter."""
    return _cached(page, "lines", lambda: _extract_lines(page))


def _extract_lines(page: fitz.Page) -> list[dict]:
    inside = figure_fonts(page)
    flags = fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES
    # Text wholly below the paper is dropped by default; it is lost content.
    flags &= ~getattr(fitz, "TEXT_MEDIABOX_CLIP", 64)
    # Beamer parks covered overlay material thousands of points away, so one
    # page size around the paper is wide enough.
    W, H = page.rect.width, page.rect.height
    around = fitz.Rect(-W, -H, 2 * W, 2 * H)
    lines = []
    for block in page.get_textpage(clip=around, flags=flags).extractRAWDICT()["blocks"]:
        if block.get("type") != 0:
            continue
        for line in block["lines"]:
            spans, letters = [], {}
            for s in line["spans"]:
                chars = s.pop("chars")
                s["text"] = "".join(c["c"] for c in chars)
                letters.update({tuple(round(v, 1) for v in c["origin"]): c["c"]
                                for c in chars})
                # PyMuPDF 1.27 and later start a new span at every word gap
                # when the PDF has no space characters, as XeTeX writes it.
                last = spans[-1] if spans else None
                if last and all(last[k] == s[k] for k in ("font", "size", "color", "flags")) \
                        and abs(last["origin"][1] - s["origin"][1]) < 0.1:
                    last["text"] += s["text"]
                    last["bbox"] = tuple(fitz.Rect(last["bbox"]) | fitz.Rect(s["bbox"]))
                else:
                    spans.append(s)
            text = "".join(s["text"] for s in spans)
            if not text.strip():
                continue
            shown = [s for s in spans if s["text"].strip()]
            lines.append({
                "text": text, "bbox": fitz.Rect(line["bbox"]), "spans": shown,
                "letters": letters,
                "size": max(s["size"] for s in spans),
                "math": any(MATH_FONT_RE.search(s["font"]) for s in shown
                            if not _is_marker_token(s["text"].strip())),
                "gray": all(_is_gray(s.get("color", 0)) for s in spans),
                "figure": all(font_id(s["font"]) in inside for s in shown),
                "level": abs(line.get("dir", (1, 0))[0] - 1) < 0.01,
                "x_text": next((fitz.Rect(s["bbox"]).x0 for s in shown
                                if not _is_marker_token(s["text"].strip())),
                               fitz.Rect(spans[0]["bbox"]).x0),
            })
    lines.sort(key=lambda l: (l["bbox"].y0, l["bbox"].x0))
    return lines


def page_lines(page: fitz.Page) -> list[dict]:
    """The text lines that show on the paper."""
    return [l for l in all_lines(page) if l["bbox"].intersects(page.rect)]


def page_drawings(page: fitz.Page) -> list[dict]:
    """``page.get_drawings()``, read once per page (slow on vector figures)."""
    return _cached(page, "drawings", page.get_drawings)


def is_marker_line(line: dict) -> bool:
    """A line that starts a list item: bullet/arrow glyph or a '1.' label.

    The glyph may extract with or without a following space, so no separator
    is required. Dashes are not in the glyph set (see note above), which is
    what keeps '---' table cells out of the bullet checks.
    """
    head = line["text"].lstrip()
    if not head:
        return False
    if head[0] in BULLET_GLYPHS + ARROW_GLYPHS:
        return True
    return bool(re.match(r"^\d{1,2}\.(\s|$)", head))


def words(text: str) -> list[str]:
    return re.findall(r"[^\W\d_]{2,}", text)


def body_lines(page: fitz.Page) -> list[dict]:
    limit = page.rect.height * FOOTER_ZONE
    return [l for l in page_lines(page) if l["bbox"].y1 < limit]


def prose_lines(page: fitz.Page) -> list[dict]:
    """Slide text of three words or more: no title, label, tick or button."""
    top = page.rect.height * 0.15
    return [l for l in body_lines(page) if l["bbox"].y0 > top
            and not l["figure"] and len(words(l["text"])) >= 3]


def table_rules(page: fitz.Page) -> list[fitz.Rect]:
    """Horizontal rules spanning real width (booktabs draws two or more)."""
    W = page.rect.width
    return [d["rect"] for d in page_drawings(page)
            if d["rect"].width > 0.30 * W and d["rect"].height < 2.5]


def footer_key(page: fitz.Page, footer_zone: float = FOOTER_ZONE) -> str:
    """The footer text (frame number) — overlay builds of one frame share it."""
    H = page.rect.height
    return " ".join(l["text"].strip() for l in page_lines(page)
                    if l["bbox"].y0 >= H * footer_zone)


def title_lines(page: fitz.Page) -> list[dict]:
    """The lines of the frame title: the largest text in the title zone."""
    H = page.rect.height
    top = [l for l in page_lines(page) if l["bbox"].y0 < H * TITLE_ZONE
           and l["text"].strip()[:1] not in tuple(BULLET_GLYPHS + ARROW_GLYPHS)]
    # A large number in a figure is not the title when words are there.
    top = [l for l in top if words(l["text"])] or top
    if not top:
        return []
    largest = max(l["size"] for l in top)
    return [l for l in top if l["size"] >= largest - 0.35]


def shown_title(page: fitz.Page) -> str:
    title = " ".join(l["text"].strip() for l in title_lines(page))
    return re.sub(r"\s+", " ", title).strip()


def frame_title_key(page: fitz.Page) -> str:
    """The title in lower case, used to tell adjacent frames apart.

    Overlay pages share both a frame counter and title. A following
    ``noframenumbering`` frame can share the counter but has a different title.
    """
    return shown_title(page).lower()


# --- frames of the PDF -----------------------------------------------------

FRAMEPAGES_RE = re.compile(r"\\beamer@framepages\s*\{(\d+)\}\{(\d+)\}")
APPENDIXPAGES_RE = re.compile(r"\\beamer@appendixpages\s*\{(\d+)\}")


def nav_build_pages(nav_text: str, page_count: int) -> set[int] | None:
    """Return the 1-based pages that Beamer's .nav marks as non-final builds.

    Each frame writes ``\\beamer@framepages{first}{last}``; every page before
    ``last`` is an intermediate overlay build. An allowframebreaks frame
    writes one entry per continuation page, all with the same first page
    ({4}{4}, {4}{5} ...); those pages are separate slides, so entries whose
    first page repeats contribute nothing. Returns None when the file has no
    entries or ends on another page count than the PDF (a stale .nav).
    """
    entries = [(int(a), int(b)) for a, b in FRAMEPAGES_RE.findall(nav_text)]
    if not entries or max(b for _, b in entries) != page_count:
        return None
    starts = Counter(a for a, _ in entries)
    builds: set[int] = set()
    for first, last in entries:
        if starts[first] == 1 and last > first:
            builds.update(range(first, last))
    return builds


# "7 / 23", "7 of 23", "7 | 23", "7 - 23" with a dash or "7 (23)", but no part of 12/25/2026
# and no month of 5/2026.
COUNT_OF = r"(?:/|of|\||[\u2013\u2014]|\()"
RATIO_RE = re.compile(rf"(?<![\w/.-])(\d{{1,3}})\s*{COUNT_OF}\s*(\d{{1,3}})(?![\w/-])")


def printed_numbers(doc: fitz.Document) -> list[str | None]:
    """The slide number at the foot of each page ("7", "A3"), or None.

    A number alone at the end of the footer counts only when most pages have
    one and it rises, with one new start for the backups: otherwise it is the
    day of a date or part of a name. It goes before "n / m" when those two
    numbers are the same on every page: that is a date, such as 5/12.
    """
    feet = [footer_key(page) for page in doc]
    ratios = [RATIO_RE.findall(foot) for foot in feet]
    dates = set.intersection(*map(set, ratios))
    alone = [re.search(r"(?:^|\s)(\d{1,3})$", foot) for foot in feet]
    counts = [int(match[1]) for match in alone if match]
    falls = sum(b < a for a, b in zip(counts, counts[1:]))
    counted = len(counts) > 0.6 * len(feet) and falls <= 1 and len(set(counts)) > 1
    numbers = []
    for foot, match, pairs in zip(feet, alone, ratios):
        backup = re.findall(r"\bA\s?(\d+)\b", re.sub(rf"\b(A\s?\d+)\s*{COUNT_OF}\s*A\s?\d+", r"\1", foot))
        ratio = [n for n, m in pairs if not counted or (n, m) not in dates]
        numbers.append(f"A{backup[-1]}" if backup else ratio[-1] if ratio
                       else match[1] if match and counted else None)
    return numbers


def same_slide(a: fitz.Page, b: fitz.Page, numbered: bool) -> bool:
    """Without a .nav: are two neighbours with one number builds of a slide?

    Pages of one frame share the title. Without a printed number and a title,
    nearly all words of the first page must come back on the second.
    """
    if frame_title_key(a) != frame_title_key(b):
        return False
    if numbered and frame_title_key(a):
        return True
    old, new = (Counter(word for line in body_lines(page)
                        for word in line["text"].split()) for page in (a, b))
    kept = sum((old & new).values())
    return kept > 3 and kept >= 0.9 * sum(old.values())


def pdf_frames(doc: fitz.Document, nav_text: str = "") -> list[dict]:
    """Group the pages into slides; compare_decks.py uses the same groups.

    Each item has ``first``, ``last`` (PDF pages, 1-based), ``title``,
    ``number`` (as printed on the slide, or None) and ``appendix``. The
    build's .nav file is exact; without it, neighbours that share the printed
    number and the title are one slide (see ``same_slide``).
    """
    count = doc.page_count
    numbers = printed_numbers(doc)
    spans = []
    if nav_build_pages(nav_text, count) is not None:
        entries = [(int(a), int(b)) for a, b in FRAMEPAGES_RE.findall(nav_text)]
        starts = Counter(a for a, _ in entries)
        # allowframebreaks writes one entry per page, all with one start.
        spans = [(a if starts[a] == 1 else b, b) for a, b in entries]
        spans = sorted(set(spans))
        covered = {p for a, b in spans for p in range(a, b + 1)}
        spans += [(p, p) for p in range(1, count + 1) if p not in covered]
        spans.sort()
    else:
        first = 1
        for page in range(1, count + 1):
            if page < count and numbers[page - 1] == numbers[page] and same_slide(
                    doc[page - 1], doc[page], bool(numbers[page])):
                continue
            spans.append((first, page))
            first = page + 1
    match = APPENDIXPAGES_RE.search(nav_text)  # the first appendix page
    result = []
    for first, last in spans:
        number = numbers[last - 1]
        result.append({"first": first, "last": last,
                       "title": shown_title(doc[last - 1]), "number": number,
                       "appendix": first >= int(match.group(1)) if match
                       else (number or "").startswith("A")})
    return result


def _title_words(text: str) -> Counter:
    return Counter(w.lower() for w in words(text))


def _likeness(a: Counter, b: Counter) -> float:
    total = sum(a.values()) + sum(b.values())
    return 2 * sum((a & b).values()) / total if total else 0.0


def match_frames(source: list[dict], shown: list[dict],
                 names: dict | None = None) -> list[int | None]:
    """For each source frame, the index of its slide in the PDF, or None.

    The order is kept and titles are matched by shared words; a frame label
    that is a PDF destination settles its frame. Between two matched
    neighbours, equally many leftovers are paired in order when one title has
    no words (a formula). Counting alone would be wrong for a deck with a
    dropped frame and an automatic outline page.
    """
    result: list[int | None] = [None] * len(source)
    places = [i for i, f in enumerate(source) if not f["lost"]]
    source = [source[i] for i in places]
    page_of = {}
    for index, frame in enumerate(shown):
        for page in range(frame["first"], frame["last"] + 1):
            page_of[page] = index
    a = [_title_words(f["plain"]) for f in source]
    b = [_title_words(f["title"]) for f in shown]

    def gain(i: int, j: int) -> float:
        label = source[i]["label"]
        target = (names or {}).get(f"{label}<1>") if label else None
        if target and not source[i]["again"]:
            return 3.0 if page_of.get(target.get("page", -1) + 1) == j else 0.0
        if not a[i] and not b[j]:
            return 0.4  # two titles made of symbols
        like = _likeness(a[i], b[j])
        return like if like >= 0.4 else 0.0

    rows, cols = len(a), len(b)
    best = [[0.0] * (cols + 1) for _ in range(rows + 1)]
    for i in range(rows - 1, -1, -1):
        for j in range(cols - 1, -1, -1):
            best[i][j] = max(best[i + 1][j], best[i][j + 1],
                             gain(i, j) + best[i + 1][j + 1])
    pairs: list[int | None] = [None] * rows
    i = j = 0
    while i < rows and j < cols:
        value = gain(i, j)
        if value and abs(best[i][j] - value - best[i + 1][j + 1]) < 1e-9:
            pairs[i] = j
            i, j = i + 1, j + 1
        elif best[i + 1][j] >= best[i][j + 1]:
            i += 1
        else:
            j += 1
    known = [(-1, -1)] + [(i, j) for i, j in enumerate(pairs) if j is not None] \
        + [(rows, cols)]
    for (i0, j0), (i1, j1) in zip(known, known[1:]):
        if i1 - i0 == j1 - j0:
            for step in range(1, i1 - i0):
                if not a[i0 + step] or not b[j0 + step] \
                        or i0 + step == j0 + step == 0:  # the title page
                    pairs[i0 + step] = j0 + step
    for i, j in zip(places, pairs):
        result[i] = j
    return result


# --- checks on one page ----------------------------------------------------

def wraps(line: dict, following: dict, left: float, width: float,
          right: float | None = None) -> bool:
    """True when ``following`` is a TeX line break, not the author's ``\\\\``.

    TeX only breaks where the next word no longer fits. If that word would
    have fitted on ``line``, the author broke the line on purpose.
    """
    if following["bbox"].y0 <= line["bbox"].y0 + 2:
        return False
    parts = following["text"].split()
    if not parts:
        return False
    share = len(parts[0]) / max(1, len(following["text"]))
    need = following["bbox"].width * share + 3
    if right is None and abs(line["bbox"].x0 + line["bbox"].x1 - width) < 8:
        return line["bbox"].width + need > width - 44  # centred title
    right = width - max(6.0, min(left, 24.0)) if right is None else right
    return line["bbox"].x1 + need > right - 4


def _pale(color: tuple | None) -> bool:
    """White or nearly white: plotting programs draw frames nobody sees."""
    return color is not None and min(color) > 0.95


def clipped_drawings(page: fitz.Page) -> list[tuple[dict, fitz.Rect]]:
    """Every drawing with its box, cut to the clip path that is active."""
    found, clips = [], []
    for item in page.get_drawings(extended=True):
        level = item.get("level", 0)
        while clips and clips[-1][0] >= level:
            clips.pop()
        if item["type"] == "clip":
            box = fitz.Rect(item["scissor"])
            clips.append((level, box & clips[-1][1] if clips else box))
        elif item["type"] != "group":
            box = fitz.Rect(item["rect"]) + (0, 0, 0.1, 0.1)
            found.append((item, box & clips[-1][1] if clips else box))
    return found


def letters_box(line: dict) -> fitz.Rect:
    """The box of the printed letters, measured from the baseline.

    A font's own box leaves room below the baseline that most lines do not
    use; a footer that ends exactly at the paper edge is not cut.
    """
    box = fitz.Rect(line["bbox"])
    if line["level"]:
        baseline = max(s["origin"][1] for s in line["spans"])
        deep = re.search(r"[gjpqy,;()\[\]Q]", line["text"])
        box.y1 = min(box.y1, baseline + (0.2 * line["size"] if deep else 0))
        box.y0 = max(box.y0, baseline - 0.75 * line["size"])
    return box


def off_page(page: fitz.Page) -> list[str]:
    """Descriptions of what the paper edge cuts or hides on this page."""
    W, H = page.rect.width, page.rect.height
    beyond = defaultdict(list)
    for l in all_lines(page):
        box = letters_box(l)
        side = "right" if box.x1 > W + 1 else "left" if box.x0 < -1 \
            else "bottom" if box.y1 > H + 1 else "top" if box.y0 < -1 else None
        if side is None:
            continue
        lost = not box.intersects(page.rect)
        # A trimmed picture keeps the text of its hidden part, so a label
        # inside a figure counts only when ink shows at the edge.
        # Under a picture that fills the slide, a label outside is no loss.
        backdrop = l["figure"] and any(fills_page(page, b) for _, b in figure_boxes(page))
        if not lost and _ink_at_edge(page, box, side) if backdrop \
                else _ink_beyond(page, box, side):
            beyond[side].append((lost, box, l["text"].strip()))
    found = []
    for side, lines in beyond.items():
        lost, box, text = lines[0]
        what = "text lies outside the page" if lost else "text is cut" \
            if side != "right" else f"text reaches x={box.x1:.0f} of {W:.0f}"
        more = f", {len(lines)} lines" if len(lines) > 1 else ""
        found.append(f"{what} ({side} edge{more}): {text[:60]!r}")
    return found


def fills_page(page: fitz.Page, box: fitz.Rect) -> bool:
    """A background: it covers the paper, but for a small margin."""
    return box.contains(page.rect + (8, 8, -8, -8))


def edge_passed(page: fitz.Page, box: fitz.Rect, slack: float) -> str | None:
    """The edge of the paper that cuts or hides this picture or drawing."""
    W, H = page.rect.width, page.rect.height
    over = {"left": -box.x0, "top": -box.y0, "right": box.x1 - W, "bottom": box.y1 - H}
    side = max(over, key=over.get)
    # Beamer parks what an overlay hides more than one page away.
    if over[side] <= slack or fills_page(page, box) \
            or not box.intersects(page.rect + (-W, -H, W, H)):
        return None
    lost = not box.intersects(page.rect)
    return side if lost or _ink_at_edge(page, box, side) else None


def figures_off_page(page: fitz.Page) -> list[tuple]:
    """Pictures and drawings that pass an edge: (side, box, number of the
    picture in the PDF, or 0 for a drawing).

    Not a fault alone: a bleed or a theme's rule may be meant. It explains an
    overfull box that TeX reports on the same page. Shapes that are only filled
    are left out, unless all of the shape is lost: designers let circles and
    bands run off the paper on purpose. The axes, lines and arrows of a real
    figure are stroked. White strokes and areas do not show.
    """
    boxes = figure_boxes(page) + [
        (0, box) for item, box in clipped_drawings(page)
        if (not _pale(item.get("color")) if "s" in item["type"] else
            not _pale(item.get("fill")) and not box.intersects(page.rect))]
    found = [(edge_passed(page, box, 2), box, xref) for xref, box in boxes
             if not box.is_empty]
    return [(side, tuple(round(v) for v in box), xref) for side, box, xref in found if side]


def _ink_at_edge(page: fitz.Page, box: fitz.Rect, side: str) -> bool:
    """Is there anything but plain background where ``box`` meets the edge?

    The strip reaches a little beyond the box, so that a line or a filled
    area that covers all of its own box still differs from what is around it.
    """
    W, H = page.rect.width, page.rect.height
    box = (box + (-6, -6, 6, 6)) & page.rect
    strip = {"left": fitz.Rect(0, box.y0, 1.5, box.y1),
             "right": fitz.Rect(W - 1.5, box.y0, W, box.y1),
             "top": fitz.Rect(box.x0, 0, box.x1, 1.5),
             "bottom": fitz.Rect(box.x0, H - 1.5, box.x1, H)}[side]
    pix = page.get_pixmap(clip=strip, dpi=144, alpha=False, colorspace=fitz.csRGB)
    return not pix.is_unicolor


def _ink_beyond(page: fitz.Page, box: fitz.Rect, side: str) -> bool:
    """Is the part of ``box`` outside the paper drawn at all? A copy of the page
    on larger paper shows it, unless a clip path hides it, as in a map or under
    a zoom lens."""
    W, H = page.rect.width, page.rect.height

    def on_larger_paper() -> fitz.Document:
        copy = fitz.open()
        copy.insert_pdf(page.parent, from_page=page.number, to_page=page.number,
                        links=False, annots=False)
        copy[0].set_mediabox(copy[0].mediabox + (-W, -H, W, H))
        return copy
    near = 0.6    # more than a pixel: the background of the slide ends at the edge
    outside = {"left": fitz.Rect(box.x0, box.y0, min(box.x1, -near), box.y1),
               "right": fitz.Rect(max(box.x0, W + near), box.y0, box.x1, box.y1),
               "top": fitz.Rect(box.x0, box.y0, box.x1, min(box.y1, -near)),
               "bottom": fitz.Rect(box.x0, max(box.y0, H + near), box.x1, box.y1)}[side]
    outside = (outside + (W, H, W, H)) & fitz.Rect(0, 0, 3 * W, 3 * H)
    if outside.is_empty:
        return True
    # With alpha, the white text of a dark slide is ink outside the paper too.
    return not _cached(page, "larger", on_larger_paper)[0].get_pixmap(
        clip=outside, dpi=144, alpha=True, colorspace=fitz.csRGB).is_unicolor


def in_line(line: dict, letter: str, x: float, y: float) -> bool:
    """Is the letter drawn at this place a letter of the line? The i of an "fi"
    has the place of the f."""
    return line["letters"].get((round(x, 1), round(y, 1)), "") in (letter, "f")


def letters_met(page: fitz.Page) -> list[tuple[dict, dict, int]]:
    """Pairs of lines on the slide with the number of letters that stand on a
    letter of the other line.

    Text that is hidden or has opacity 0, letters typed twice for a bold look,
    and the many copies that ``\\contour`` draws around a word do not count.
    """
    hidden = [l["bbox"] for l, lost, _ in covered_text(page) if lost]
    lines = [l for l in page_lines(page) if l["level"] and not l["figure"]
             and re.search(r"[^\W_]", l["text"]) and l["bbox"] not in hidden]
    near = [(a, b) for a, b in combinations(range(len(lines)), 2)
            if lines[a]["bbox"].intersects(lines[b]["bbox"])
            and lines[a]["text"] != lines[b]["text"]]
    letters = []                                   # (letter, x, baseline, box)
    for span in page.get_texttrace() if near else ():
        if span["type"] == 3 or not span["opacity"] or abs(span["dir"][0] - 1) > 0.01:
            continue
        for code, _, (x, y), (x0, _, x1, _) in span["chars"]:
            # The wide hat of some fonts is a "modifier letter" (Lm).
            if chr(code).isalnum() and unicodedata.category(chr(code)) != "Lm":
                side = 0.2 * (x1 - x0)
                letters.append((chr(code), x, y, fitz.Rect(
                    x0 + side, y - 0.68 * span["size"], x1 - side, y)))
    copies = defaultdict(list)
    for letter, x, y, _ in letters:
        copies[letter].append((x, y))
    letters = [item for item in letters if sum(
        abs(item[1] - x) < 2 and abs(item[2] - y) < 2 for x, y in copies[item[0]]) < 5]
    own = {k: [item for item in letters if in_line(lines[k], *item[:3])]
           for k in {k for pair in near for k in pair}}

    def meet(one: tuple, two: tuple) -> bool:
        a, b = one[3], two[3]
        both = a & b
        twice = one[0] == two[0] and max(abs(a.x0 - b.x0), abs(a.y0 - b.y0)) < 1
        return not twice and both.width > 0.3 * min(a.width, b.width) \
            and both.height > OVERLAP_SHARE * min(a.height, b.height)
    counts = [(lines[a], lines[b], sum(any(meet(one, two) for two in own[b])
                                       for one in own[a])) for a, b in near]
    return [item for item in counts if item[2]]


def text_overlaps(page: fitz.Page) -> list[tuple[str, str]]:
    return [(a["text"].strip(), b["text"].strip()) for a, b, _ in lines_overlap(page)]


def lines_overlap(page: fitz.Page) -> list[tuple[dict, dict, int]]:
    """Pairs of lines on the slide that are printed over each other.

    Two letters or more must meet: the sub- and superscripts of a formula come
    back as lines of their own, and one of them may touch its neighbour. A table
    comes back cell by cell, so outside formulas the pairs count together.
    """
    met = letters_met(page)
    plain = [n for a, b, n in met if not a["math"] and not b["math"]]
    return [(a, b, n) for a, b, n in met
            if n >= 2 or sum(plain) >= 2 and not a["math"] and not b["math"]]


def page_marks(page: fitz.Page) -> list[tuple[int, fitz.Rect, dict]]:
    """Pictures and drawings: (place in the drawing order, box, drawing)."""
    log = page.get_bboxlog()
    # get_drawings() does not count a path without content, such as a space in
    # the Type 3 font of a matplotlib figure; the lists of text and boxes do.
    counted = [n for n, (kind, box) in enumerate(log)
               if not (kind.endswith("-path") and box[0] > box[2])]
    marks = [(counted[item["seqno"]], box, item) for item, box in clipped_drawings(page)
             if "seqno" in item and not box.is_empty]
    return marks + [(n, fitz.Rect(box), {}) for n, (kind, box) in enumerate(log)
                    if kind.startswith("fill-") and "text" not in kind
                    and kind != "fill-path"]


def figure_boxes(page: fitz.Page) -> list[tuple[int, fitz.Rect]]:
    """The pictures on the page, bitmaps and pages of PDF figures: (number in
    the PDF, box). A bitmap inside a PDF figure is a part of that figure."""
    # PyMuPDF has applied the form's own /Matrix to its box.
    known = {item[1]: (item[0], fitz.Rect(item[3]))
             for item in page.get_xobjects() if not item[2]}
    known.update({item[7]: (item[0], fitz.Rect(0, 0, 1, 1))
                  for item in page.get_images(full=True) if not item[9]})
    source = re.sub(rb"\((?:\\.|[^()\\])*\)", b"", page.read_contents(), flags=re.S)
    boxes, place, saved = [], fitz.Matrix(1, 1), []
    for step in re.finditer(rb"(?<!\S)(?:(q)|(Q)|((?:[-+.\d]+\s+){6})cm|/(\S+)\s+Do)(?!\S)",
                            source):
        if step[1]:
            saved.append(place)
        elif step[2]:
            place = saved.pop() if saved else place
        elif step[3]:
            place = fitz.Matrix(*map(float, step[3].split())) * place
        elif step[4].decode("latin-1") in known:
            xref, box = known[step[4].decode("latin-1")]
            boxes.append((xref, box * place * page.transformation_matrix))
    return boxes


def covered_text(page: fitz.Page) -> list[tuple[dict, float, bool]]:
    """Lines that something drawn later reaches: (line, number of letters that
    it hides, whether one shape reaches over the whole line). The number is 0
    when the page still shows them all.

    A letter is hidden when the page looks the same without it where it stands
    on the baseline; so a transparent picture, or a white margin beside the
    letters, hides nothing. It counts half when its upper part still shows.
    """
    return _cached(page, "covered", lambda: _covered_text(page))


def _covered_text(page: fitz.Page) -> list[tuple[dict, float, bool]]:
    marks = page_marks(page)
    last = max((n for n, *_ in marks), default=-1)
    letters, views, zoom = [], [], 4   # (letter, x, y, 0 or 0.5 or 1, place)

    def shows(part: fitz.Rect) -> bool:
        if not views:
            bare = fitz.open()
            bare.insert_pdf(page.parent, from_page=page.number, to_page=page.number)
            bare[0].add_redact_annot(bare[0].rect, fill=False)
            bare[0].apply_redactions(images=0, graphics=0)
            views.extend(p.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False,
                                      colorspace=fitz.csRGB) for p in (page, bare[0]))
        x0, x1 = int(part.x0 * zoom) + 1, int(part.x1 * zoom)
        rows = range(int(part.y0 * zoom) + 1, int(part.y1 * zoom))
        if x1 <= x0 or not rows:
            return True
        return any(abs(a - b) > 24 for y in rows for a, b in zip(*(
            view.samples_mv[y * view.stride + 3 * x0:y * view.stride + 3 * x1]
            for view in views)))

    for span in page.get_texttrace():
        if span["seqno"] > last or span["type"] == 3 or not span["opacity"] \
                or abs(span["dir"][0] - 1) > 0.01:
            continue
        size, base = span["size"], span["chars"][0][2][1]
        body = fitz.Rect(span["bbox"][0], base - 0.7 * size, span["bbox"][2], base)
        over = [box for n, box, _ in marks if n > span["seqno"] and box.intersects(body)]
        for code, _, (x, y), box in span["chars"] if over else ():
            tall = fitz.Rect(box[0], y - 0.7 * size, box[2], y) & page.rect
            lost = -1.0
            for mark in over:
                part = mark & tall
                if part.is_empty:
                    continue
                # A shading may have no known extent; then it proves nothing.
                lost = max(lost, -1 if mark.contains(page.rect) else 0)
                part.y0 = max(part.y0, y - 0.45 * size)
                if chr(code).isalnum() and part.height >= 0.05 * size \
                        and part.width >= 0.5 * tall.width and not shows(part):
                    lost = max(lost, 1 if mark.y0 < tall.y0 + 1 else 0.5)
            if lost >= 0:
                letters.append((chr(code), x, y, lost, span["seqno"]))
    found = []
    for line in page_lines(page):
        own = [item for item in letters if in_line(line, *item[:3])]
        if own:
            box, place = letters_box(line), max(item[4] for item in own)
            whole = any(n > place and mark.contains(box) and not mark.is_infinite
                        for n, mark, _ in marks)
            found.append((line, sum(item[3] for item in own), whole))
    return found


def partly_hidden(page: fitz.Page) -> list[str]:
    """Slide text of which a part is covered.

    Text that is hidden as a whole was replaced on purpose, on a click.
    """
    return [line["text"].strip() for line, lost, _ in covered_text(page)
            if not line["figure"] and words(line["text"]) and 0.03 < lost / len(
                re.findall(r"[^\W_]", line["text"])) < 0.9]


def main_size(line: dict) -> float | None:
    """The size of most of a line's words, leaving out marker and maths."""
    sizes: Counter = Counter()
    for s in line["spans"]:
        text = s["text"].strip()
        if _is_marker_token(text) and len(text) < 4 \
                or MATH_FONT_RE.search(s["font"]):
            continue
        sizes[round(s["size"], 1)] += len(text)
    return sizes.most_common(1)[0][0] if sizes else None


def check_edges(page: fitz.Page, pno: int) -> list[dict]:
    """What a viewer sees cut off; also run on every overlay build."""
    return [finding("edge-overflow", pno, text) for text in off_page(page)]


def top_level_run(page: fitz.Page, body: list[dict]) -> int:
    """Length of the longest list of first-level items on the page."""
    W = page.rect.width
    markers = sorted((l for l in body if is_marker_line(l)),
                     key=lambda l: l["bbox"].x0)
    if not markers:
        return 0
    # Split marker indents at column-sized gaps; within each column the
    # shallowest indent is the first level.
    groups = [[markers[0]]]
    for line in markers[1:]:
        if line["bbox"].x0 - groups[-1][-1]["bbox"].x0 > W * 0.20:
            groups.append([line])
        else:
            groups[-1].append(line)
    longest = 0
    for group in groups:
        left = min(l["bbox"].x0 for l in group)
        tops = sorted((l for l in group if l["bbox"].x0 < left + 5),
                      key=lambda l: l["bbox"].y0)
        run = 0
        previous = None
        for line in tops:
            # A heading left of the bullets starts a new list.
            if previous is not None and any(
                    previous["bbox"].y1 - 1 < o["bbox"].y0 < line["bbox"].y0 - 1
                    and o["bbox"].x0 < left - 2 and not is_marker_line(o)
                    for o in body):
                run = 0
            run += 1
            longest = max(longest, run)
            previous = line
    return longest


def bullet_wraps(page: fitz.Page, body: list[dict]) -> list[tuple[dict, list[dict]]]:
    """List items that TeX broke, with their continuation lines."""
    W, H = page.rect.width, page.rect.height
    found = []
    for i, l in enumerate(body):
        if not is_marker_line(l):
            continue
        same = [q for q in body if abs(q["bbox"].y1 - l["bbox"].y1) < 3
                and l["bbox"].x0 <= q["bbox"].x0 < l["bbox"].x1 + 40]
        head = {**l, "bbox": fitz.Rect(l["bbox"].x0, l["bbox"].y0,
                                       max(q["bbox"].x1 for q in same),
                                       l["bbox"].y1)}
        column = max((q["bbox"].x1 for q in body
                      if abs(q["x_text"] - l["x_text"]) < 30
                      and q["bbox"].y0 > H * 0.15), default=0)
        right = max(column, W - 22 if l["bbox"].x0 < W / 2 and column > W * 0.6
                    else 0)
        rest, previous = [], head
        for m in body[i + 1:]:
            if m["bbox"].y0 - previous["bbox"].y1 > 2.2 * l["size"] \
                    or is_marker_line(m):
                break
            # beamer indents wrapped lines up to ~6pt right of the text start
            if -2.5 < m["x_text"] - l["x_text"] < 8.5 \
                    and m["bbox"].y0 > previous["bbox"].y0 + 2:
                if not wraps(previous, m, l["bbox"].x0, W, right):
                    break
                rest.append(m)
                previous = m
        if rest:
            found.append((l, rest))
    return found


def _alone(text: str) -> str:
    """Say when a last line holds only one or two words."""
    n = len(text.split())
    return f", leaving {text.strip()!r} alone" if n <= 2 else ""


def check_page(page: fitz.Page, pno: int, footer_zone: float = FOOTER_ZONE,
               final: bool = True) -> list[dict]:
    """Checks that need one page only. ``final``: the last overlay build."""
    findings = check_edges(page, pno)
    if not final:
        return findings
    W, H = page.rect.width, page.rect.height
    body = body_lines(page)
    is_title_page = pno == 1 and not footer_key(page, footer_zone)

    # --- title ---
    title = [l for l in title_lines(page) if l["bbox"].y1 < H * footer_zone]
    below = sorted(l["size"] for l in body if l["bbox"].y0 >= H * TITLE_ZONE)
    usual = below[len(below) // 2] if below else 11.0
    if title and title[0]["size"] < max(usual * 1.04, 11.0):
        title = []  # no real title: the largest text on top is body text
    if len(title) > 1 and not is_title_page:
        left = min(l["bbox"].x0 for l in title)
        if any(wraps(a, b, left, W) for a, b in zip(title, title[1:])):
            findings.append(finding(
                "wrapped-title", pno,
                f"frame title spans {len(title)} lines"
                f"{_alone(title[-1]['text'])}: {title[0]['text'][:50]!r}"))

    # --- lists and lines ---
    longest = top_level_run(page, body)
    if longest > MAX_BULLETS:
        findings.append(finding("density", pno, f"{longest} top-level bullets "
                                f"(review threshold {MAX_BULLETS})"))
    for l, rest in bullet_wraps(page, body):
        alone = len(rest[-1]["text"].split()) <= 2
        wide = max(m["bbox"].x1 for m in [l, *rest]) - l["bbox"].x0 > W / 2
        # Two full lines are ordinary in finished decks, and in a column
        # beside a figure every item wraps.
        if wide and (alone or len(rest) > 1):
            findings.append(finding(
                "wrapped-bullet", pno, f"bullet runs to {len(rest) + 1} lines"
                f"{_alone(rest[-1]['text'])}: {l['text'].strip()[:60]!r}",
                alone=alone))
    # Tick labels, panel titles and equation fragments are not prose.
    prose = [l for l in body if len(words(l["text"])) >= 3]
    math_share = sum(1 for l in body if l["math"]) / max(1, len(body))
    if len(prose) > MAX_TEXT_LINES and len(table_rules(page)) < 2 \
            and math_share < 0.25:
        findings.append(finding("density", pno, f"{len(prose)} lines of text "
                                f"(review threshold {MAX_TEXT_LINES})"))
    for l in body:
        doubled = DOUBLED_RE.search(l["text"])
        if doubled and len(l["text"].split()) >= 4 \
                and doubled.group(1).lower() not in {"that", "had"}:
            findings.append(finding("doubled-word", pno, "repeated word "
                                    f"{doubled.group(0)!r}: "
                                    f"{l['text'].strip()[:60]!r}"))
    for text in partly_hidden(page)[:3]:
        findings.append(finding("text-overlap", pno,
                                f"something drawn later hides part of {text[:60]!r}"))
    for a, b in text_overlaps(page)[:3]:
        findings.append(finding("text-overlap", pno,
                                f"{a[:40]!r} is printed over {b[:40]!r}"))

    # --- sizes ---
    scale = PAGE_HEIGHT_PT / H
    slide_text, figure_text = [], []
    for l in page_lines(page):
        if not H * 0.13 < l["bbox"].y0 < H * footer_zone:
            continue
        for s in l["spans"]:
            text, size = s["text"].strip(), s["size"] * scale
            if l["figure"] and len(text) > 1 and size < SMALL_FIGURE_TEXT_PT:
                figure_text.append((size, text))
            elif not l["figure"] and len(text) > 2 \
                    and size < SMALL_TEXT_PT - 0.05 \
                    and not MATH_FONT_RE.search(s["font"]):
                slide_text.append((size, text))
    for found, least, where in ((slide_text, 40, "text on the slide"),
                                (figure_text, 20, "labels inside a figure")):
        if sum(len(t) for _, t in found) >= least:
            size, text = min(found)
            findings.append(finding("small-text", pno, f"{where} at "
                                    f"{size:.1f}pt, e.g. {text[:40]!r}"))
    siblings = defaultdict(list)
    for l in body:
        size = main_size(l) if is_marker_line(l) and not l["figure"] else None
        if size and l["bbox"].y0 > H * 0.15:
            siblings[round(l["bbox"].x0 / 4)].append((size, l))
    for group in siblings.values():
        largest = max(size for size, _ in group)
        for size, l in group:
            if size < largest - SHRUNK_PT:
                findings.append(finding(
                    "shrunk-text", pno, f"a list item is set at {size:g}pt "
                    f"beside items at {largest:g}pt: "
                    f"{l['text'].strip()[:50]!r}"))

    findings += check_centring(page, pno, body)
    findings += check_balance(page, pno, body, is_title_page, footer_zone)
    return findings


def check_centring(page: fitz.Page, pno: int, body: list[dict]) -> list[dict]:
    """A table or picture that stands alone but not in the middle."""
    W, H = page.rect.width, page.rect.height
    rules = [d["rect"] for d in page_drawings(page)
             if d["rect"].width > 0.20 * W and d["rect"].height < 2.5
             and H * TITLE_ZONE < d["rect"].y0 < H * 0.90
             and d["rect"].x0 > -1 and not _pale(d.get("color"))]
    boxes = [fitz.Rect(i["bbox"]) for i in page.get_image_info()]
    boxes = [b for b in boxes if 0.20 * W < b.width < 0.98 * W
             and b.height > 0.15 * H]
    if len(rules) >= 2:
        boxes += rules
    if not boxes:
        return []
    x0, y0 = min(b.x0 for b in boxes), min(b.y0 for b in boxes)
    x1, y1 = max(b.x1 for b in boxes), max(b.y1 for b in boxes)
    beside = any(y0 < (l["bbox"].y0 + l["bbox"].y1) / 2 < y1
                 and (l["bbox"].x0 > x1 - 2 or l["bbox"].x1 < x0 + 2)
                 for l in body)
    shift = (x0 - (W - x1)) / W
    if beside or abs(shift) < OFF_CENTRE_SHARE:
        return []
    return [finding("off-centre", pno, "the exhibit has a margin of "
                    f"{x0:.0f}pt on the left and {W - x1:.0f}pt on the right")]


def check_balance(page: fitz.Page, pno: int, body: list[dict],
                  is_title_page: bool, footer_zone: float) -> list[dict]:
    """Content that ends very early: a prompt, never a target to fill.

    Title pages, roadmaps and gray transitions are exempt.
    """
    W, H = page.rect.width, page.rect.height
    gray_share = sum(1 for l in body if l["gray"]) / max(1, len(body))
    content = [l for l in body if l["bbox"].y1 <= H * 0.85]  # no nav pills
    top_text = " ".join(l["text"] for l in body
                        if l["bbox"].y0 < H * TITLE_ZONE).lower()
    if (is_title_page or len(content) < MIN_LAYOUT_LINES or gray_share >= 0.4
            or re.search(r"roadmap|outline|agenda|plan of the talk", top_text)):
        return []
    has_markers = any(is_marker_line(l) for l in body)
    bottom = max(l["bbox"].y1 for l in content)
    for info in page.get_image_info():
        rect = fitz.Rect(info["bbox"])
        share = rect.width * rect.height / max(1, W * H)
        if 0.005 < share < 0.65 or (share >= 0.65 and not has_markers
                                    and len(content) <= 3):
            bottom = max(bottom, min(rect.y1, H * 0.85))
    # TikZ and other vector figures are drawings rather than images. Count
    # diagrams and axes, but ignore tiny rules, backgrounds and footer bars.
    for drawing in page_drawings(page):
        rect = fitz.Rect(drawing["rect"])
        share = rect.width * rect.height / max(1, W * H)
        starts_in_content = H * TITLE_ZONE < rect.y0 < H * 0.85
        if rect.width > 20 and rect.height > 20 and starts_in_content \
                and (0.003 < share < 0.65 or rect.y1 >= H * 0.88):
            bottom = max(bottom, min(rect.y1, H * 0.88))
        elif (rect.width > W * 0.20 and rect.height < 2
              and H * TITLE_ZONE < rect.y1 < H * 0.88) \
                or (rect.height > H * 0.10 and rect.width < 2
                    and rect.y0 > H * TITLE_ZONE and rect.y1 < H * 0.88):
            bottom = max(bottom, rect.y1)
    if bottom / H >= MIN_CONTENT_BOTTOM:
        return []
    return [finding("layout-balance", pno, f"content stops at {bottom / H:.0%} "
                    "of page height")]


def inner_links(page: fitz.Page) -> list[dict]:
    """The deck's own buttons: no web links, no Beamer navigation symbols."""
    outside = (fitz.LINK_URI, fitz.LINK_GOTOR, fitz.LINK_LAUNCH)
    return [link for link in page.get_links() if link["kind"] not in outside
            and not AUTO_DEST_RE.match(link.get("nameddest") or "")]


def link_label(page: fitz.Page, area: fitz.Rect) -> tuple[dict, fitz.Rect] | None:
    """The span a link was made for, and the box of its letters.

    It lies within the width of the link and, of several, nearest to its
    middle. ``area`` may miss its label: see ``check_nav_overlap``.
    """
    found = []
    for line in page_lines(page):
        for span in line["spans"] if line["level"] else ():
            box = letters_box({**line, "spans": [span], "text": span["text"],
                               "bbox": span["bbox"], "size": span["size"]})
            inside = min(box.x1, area.x1) - max(box.x0, area.x0)
            apart = max(box.y0 - area.y1, area.y0 - box.y1)
            if words(span["text"]) and inside > 0.8 * box.width and apart < span["size"]:
                found.append((abs(box.y0 + box.y1 - area.y0 - area.y1), len(found), span, box))
    return min(found)[2:] if found else None


def check_nav_overlap(page: fitz.Page, pno: int) -> list[dict]:
    """A button must not be drawn over text near the bottom of the page, and
    its clickable area must cover its own label.

    Beamer draws the pill about 1pt inside the clickable rectangle, so the
    rectangle is used as it is. In pdfTeX a \\smash around the link leaves a
    rectangle of almost no height; then the label says where the button is.
    A web address in a source note is not a button.
    """
    H = page.rect.height
    lines = defaultdict(list)
    for word in page.get_text("words"):
        if word[1] > H * 0.78:
            lines[word[5:7]].append(word)
    low, findings = list(lines.values()), []
    for link in inner_links(page):
        button = fitz.Rect(link["from"])
        label = link_label(page, button)
        if label:
            span, box = label
            covered = min(box.y1, button.y1) - max(box.y0, button.y0)
            if covered < 0.6 * box.height:
                findings.append(finding(
                    "link-area", pno, f"{span['text'].strip()[:40]!r}: the clickable "
                    f"area is {button.height:.1f}pt high and covers "
                    f"{max(0, covered) / box.height:.0%} of the letters"))
                button = box
        # Text in one line does not run over itself, so the words of the link's
        # own line count only where the button reaches a word beside it.
        inside = [line for line in low if any(button.contains(
            fitz.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2)) for w in line)]
        shown = set(label[0]["text"].split()) if label else set()
        own = min(inside, default=None, key=lambda line: (
            not shown <= {w[4] for w in line},
            abs(line[0][1] + line[0][3] - button.y0 - button.y1)))
        for line in low:
            boxes = [fitz.Rect(w[:4]) for w in line]
            covered = [button & box for box in boxes]
            if line is not own and sum(c.width for c in covered if not c.is_empty) \
                    > 0.8 * sum(box.width for box in boxes):
                continue  # a label of several lines
            hit = next((both for box, both in zip(boxes, covered) if not both.is_empty
                        and both.width > 1 and both.height > 0.5
                        and (line is not own or both.width < 0.5 * box.width)), None)
            if hit:
                text = " ".join(w[4] for w in line)
                findings.append(finding(
                    "nav-footer-overlap", pno, "button overlaps footer text "
                    f"{text[:20]!r} by {hit.width:.1f}x{hit.height:.1f}pt"))
                break
    return findings


def check_unresolved_markers(page: fitz.Page, pno: int,
                             allowed: set[str] | frozenset[str] = frozenset(),
                             ) -> list[dict]:
    """Flag the rendered placeholders of undefined citations and references.

    Markers the deck declares as literal text come back flagged
    ``allowed_literal``; main() waives them only when the log is clean.
    """
    markers = [normalize_marker(m)
               for m in UNRESOLVED_MARKER_RE.findall(page.get_text())]
    findings = []
    blocked = [m for m in markers if m not in allowed]
    permitted = [m for m in markers if m in allowed]
    if blocked:
        shown = ", ".join(sorted(set(blocked)))
        findings.append({
            "check": "undefined-ref", "page": pno,
            "detail": f"unresolved marker {shown} "
                      f"x{len(blocked)} in the PDF text — define the key "
                      "or remove it; if meant, add the line % econ-slides: "
                      f"allow-literal-marker {' '.join(sorted(set(blocked)))}"})
    if permitted:
        shown = ", ".join(sorted(set(permitted)))
        findings.append({
            "check": "undefined-ref", "page": pno, "allowed_literal": True,
            "detail": f"marker {shown} x{len(permitted)} is declared literal "
                      "text (allow-literal-marker); pass --log so a clean log "
                      "can waive it"})
    return findings


@functools.lru_cache(maxsize=1)
def template_prompts() -> frozenset[str]:
    """The bracketed prompts of the bundled deck starters, as plain words.

    The optional argument of a command is no prompt, and "[Case 1]" may be the
    author's own label. An optional slide is typed as comments, "%idx ..."."""
    found = set()
    for path in (Path(__file__).resolve().parent.parent / "templates").glob("*.tex"):
        if "script" in path.name:
            continue  # its prompts are spoken words, not slide text
        source = re.sub(r"(?m)^(?:%(?:gap|idx) )+", "", path.read_text(encoding="utf-8"))
        source = re.sub(r"\s+", " ", re.sub(r"(?<!\\)%.*", "", source))
        source = re.sub(r"(\\begin\{\w+\}|\\[A-Za-z@]+\*?)\[[^\[\]]*\]", r"\1", source)
        found |= {_prompt_key(text) for text in PROMPT_RE.findall(source)}
    return frozenset(key for key in found if not re.match(r"\d|\w+ \d+$", key))


def _prompt_key(text: str) -> str:
    """Words only; NFKC because a PDF may hold "ffi" as one character."""
    return re.sub(r"[\W_]+", " ", unicodedata.normalize("NFKC", text)).strip().lower()


def check_placeholders(page: fitz.Page, pno: int) -> list[dict]:
    """Text that marks a gap in the draft; also run on every overlay build."""
    text = page.get_text()
    prompts = {_prompt_key(m.group(1)): m for m in PROMPT_RE.finditer(text)}
    left = [m for key, m in prompts.items() if key in template_prompts()]
    # An author may write [Outcome] too; two such prompts on a slide, a longer
    # one, or one on the title page come from the starter.
    short = pno > 1 and len(left) == 1 and len(_prompt_key(left[0].group(1)).split()) < 3
    for match in [*PLACEHOLDER_RE.finditer(text), *left]:
        shown = re.sub(r"\s+", " ", match.group(0))[:60]
        if short and match is left[0]:
            return [finding("todo-placeholder", pno, f"the page shows {shown!r}, "
                            "as a starter does; fill it unless it is your own text")]
        # \\TODO{...} prints "TODO: ..." and is reported as a source finding.
        return [finding("placeholder-text", pno, f"the page shows {shown!r}; fill "
                        "it from the paper, or leave it out and tell the author")]
    return []


def check_visible_words(page: fitz.Page, pno: int, with_tex: bool,
                        pointers: bool = True) -> list[dict]:
    """Leftovers of drafting, and pointers the audience cannot follow."""
    findings = check_placeholders(page, pno)
    if not with_tex and re.search(r"\bTODO:", page.get_text()):
        findings.append(finding("todo-placeholder", pno,
                                "the page shows a TODO: placeholder"))
    limit = page.rect.height * FOOTER_ZONE
    for l in page_lines(page) if pointers else ():  # a discussant may point
        match = next((m for m in POINTER_RE.finditer(l["text"])
                      if not CREDIT_BEFORE_RE.search(l["text"][:m.start()])
                      and not CREDIT_AFTER_RE.match(l["text"], m.end())), None)
        if match and not l["figure"] and l["bbox"].y0 < limit:
            findings.append(finding("pointer-text", pno, f"{match.group(0)!r} in "
                                    f"{l['text'].strip()[:60]!r}"))
            break
    return findings


def _luminance(rgb: int) -> float:
    parts = [((rgb >> shift) & 255) / 255 for shift in (16, 8, 0)]
    r, g, b = (v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
               for v in parts)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: int, b: int) -> float:
    high, low = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def low_contrast(page: fitz.Page) -> list[tuple[int, int, float, str]]:
    """(text colour, background, ratio, words) below MIN_CONTRAST.

    The background is the most common pixel behind the words. Button labels
    are left out: their colours belong to the theme.
    """
    pix = _cached(page, "pixels", lambda: page.get_pixmap(
        dpi=72, alpha=False, colorspace=fitz.csRGB))
    data, stride, n = pix.samples, pix.stride, pix.n
    buttons = [fitz.Rect(link["from"]) for link in page.get_links()]
    tried: Counter = Counter()
    found = {}
    for l in page_lines(page):
        for s in l["spans"]:
            text, box = s["text"].strip(), fitz.Rect(s["bbox"]) & page.rect
            if len(re.findall(r"\w", text)) < 3 or tried[s["color"]] >= 6 \
                    or box.is_empty or box.width < 4 \
                    or any(b.intersects(box) for b in buttons):
                continue
            tried[s["color"]] += 1
            pixels: Counter = Counter()
            for y in range(int(box.y0), min(pix.height, int(box.y1) + 1)):
                row = y * stride
                for x in range(int(box.x0), min(pix.width, int(box.x1) + 1)):
                    at = row + x * n
                    pixels[data[at:at + 3]] += 1
            if not pixels:
                continue
            behind = int.from_bytes(pixels.most_common(1)[0][0], "big")
            ratio = contrast_ratio(s["color"], behind)
            if ratio < MIN_CONTRAST:
                found.setdefault((s["color"], behind),
                                 (s["color"], behind, ratio, text))
    return list(found.values())


# --- checks on the whole deck ----------------------------------------------

def check_deck_level(doc: fitz.Document, slides: list[dict]) -> list[dict]:
    """Consistency across slides: title size, body size, stops, contrast."""
    findings = []
    finals = [(slide, doc[slide["last"] - 1]) for slide in slides]
    content = [(s, p) for s, p in finals
               if not (s["last"] == 1 and not footer_key(p))]  # no title page

    titles = {}
    for slide, page in content:
        lines = [l for l in title_lines(page) if not l["figure"]]
        if lines:
            titles[slide["last"]] = round(max(l["size"] for l in lines), 1)
    if titles:
        usual = Counter(titles.values()).most_common(1)[0]
        for slide, page in content:
            size = titles.get(slide["last"], 0)
            # Only when most titles agree: a deck may have no fixed size.
            if usual[1] > len(titles) / 2 and usual[0] * 0.75 < size \
                    < usual[0] - SHRUNK_TITLE_PT:
                findings.append(finding(
                    "shrunk-text", slide["last"], f"the title is set at "
                    f"{size:g}pt, other titles at {usual[0]:g}pt: "
                    f"{slide['title'][:50]!r}"))

    gaps = {}
    for slide, page in content:
        bottom = max((l["bbox"].y1 for l in title_lines(page)), default=None)
        below = [r.y0 - bottom for r in table_rules(page)
                 if bottom is not None and -4 < r.y0 - bottom < 12]
        if below:
            gaps[slide["last"]] = min(below, key=abs)
    # A rule under most titles is drawn by the theme.
    if len(gaps) <= max(2, 0.3 * len(content)):
        for page, gap in gaps.items():
            if gap < 2:
                findings.append(finding("title-rule-gap", page, "a horizontal "
                                f"rule starts {gap:.1f}pt below the frame title"))

    sizes = {}
    for slide, page in content:
        if slide["appendix"]:
            continue
        chars: Counter = Counter()
        for l in prose_lines(page):
            for s in l["spans"]:
                if not MATH_FONT_RE.search(s["font"]):
                    chars[round(s["size"] * 2) / 2] += len(s["text"].strip())
        if sum(chars.values()) >= 60:
            # The largest size with a real share: nested bullets are smaller.
            sizes[slide["last"]] = max(
                size for size, n in chars.items() if n >= 0.25 * sum(chars.values()))
    if sizes:
        usual = Counter(sizes.values()).most_common(1)[0][0]
        small = {page: size for page, size in sizes.items()
                 if usual - size >= BODY_SIZE_PT}
        # On many slides it is how the author sets the deck.
        for page, size in small.items() if len(small) <= max(2, 0.3 * len(sizes)) else ():
            findings.append(finding("body-size", page, f"{size:g}pt here, "
                                    f"{usual:g}pt on most main slides"))

    with_stop, without = [], 0
    for slide, page in content:
        body = [l for l in body_lines(page) if not l["figure"]
                and l["bbox"].y0 > page.rect.height * 0.15]
        for i, l in enumerate(body):
            if not is_marker_line(l):
                continue
            last = l
            for m in body[i + 1:]:
                if is_marker_line(m) or m["bbox"].y0 - last["bbox"].y1 > l["size"]:
                    break
                if m["bbox"].x0 >= l["bbox"].x0 + 3:
                    last = m
            text = last["text"].rstrip()
            if len(words(l["text"])) < 2:
                continue
            if FINAL_STOP_RE.search(text) and not ABBREVIATION_RE.search(text):
                with_stop.append((slide["last"], text))
            else:
                without += 1
    if with_stop and without:
        few_stop = len(with_stop) <= without
        for page, text in (with_stop if few_stop else with_stop[:1]):
            findings.append(finding(
                "terminal-stop", page, f"{len(with_stop)} bullets end with a "
                f"full stop, {without} do not: {text[-40:]!r}"))

    for slide, page in content:
        if any(l["gray"] for l in body_lines(page)) and re.search(
                r"roadmap|outline|agenda", slide["title"], re.I):
            continue  # finished modules are grayed out on purpose
        for color, behind, ratio, text in low_contrast(page):
            findings.append(finding(
                "low-contrast", slide["last"], f"#{color:06X} on "
                f"#{behind:06X} is {ratio:.1f}:1, e.g. {text[:40]!r}"))
    return findings


def moved_by_click(before: fitz.Page, after: fitz.Page) -> tuple[float, str] | None:
    """How far a click moves text that both views show, and the text that moves
    farthest. None if every line keeps its place, or if the click changes most
    of the slide: a new picture under the old caption is no jump."""
    limit, scale = before.rect.height * FOOTER_ZONE, PAGE_HEIGHT_PT / before.rect.height
    pictures = [[(x, box) for x, box in figure_boxes(page) if not fills_page(page, box)] for page in (before, after)]
    swapped = {x for x, _ in pictures[0]} ^ {x for x, _ in pictures[1]}
    # The labels of a picture that only one view shows are its own.
    old, new = ([w for w in page.get_text("words") if w[3] < limit and not any(
        x in swapped and box.contains(fitz.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2)) for x, box in some)]
        for page, some in zip((before, after), pictures))
    # A word that still stands at its place has not moved, also if the click shows
    # the same word again before it: "Yes" in the next column of a table.
    there, places = defaultdict(list), {}
    for j, w in enumerate(new):
        there[w[4]].append(j)
    for i, w in enumerate(old):
        j = next((j for j in there[w[4]] if max(abs(new[j][n] - w[n]) for n in (0, 3)) * scale < 1), None)
        if j is not None:
            there[w[4]].remove(j)
            places[i] = (0, 0)
    rest = [i for i in range(len(old)) if i not in places]
    free = sorted(j for some in there.values() for j in some)
    for i, j, size in SequenceMatcher(None, [old[i][4] for i in rest], [new[j][4] for j in free],
                                      autojunk=False).get_matching_blocks():
        places.update({rest[i + k]: tuple((new[free[j + k]][n] - old[rest[i + k]][n]) * scale
                                          for n in (0, 3)) for k in range(size)})
    if 2 * len(places) < len(old):
        return None
    lines = defaultdict(list)
    for i, word in enumerate(old):
        lines[word[5:7]].append(i)
    # A picture that both views show once, by its box; the small ones are bullets.
    one, two = ({x: box for x, box in some if box.width > 40 and [y for y, _ in some].count(x) == 1} for some in pictures)
    moved = [(far, 3, "a picture") for x in one.keys() & two.keys()
             if (far := scale * max(abs(one[x][n] - two[x][n]) for n in range(4))) >= MOVED_PT]
    for line in lines.values():
        by = [places.get(i) for i in line]
        # The whole line, in one piece: a word set in bold pushes only the rest of its line.
        if None not in by and all(max(abs(a - b) for a, b in zip(one, by[0])) < 1 for one in by):
            far = max(map(abs, by[0]))
            text = " ".join(old[i][4] for i in line)
            if far >= MOVED_PT and re.search(r"[^\W\d_]", text):       # a value over a bar is no text
                # Chinese has no spaces: two characters count as a word.
                moved.append((far, len(line) + len(re.findall("[\u3040-\u30ff\u4e00-\u9fff]", text)) // 2, text))
    if sum(count for _, count, _ in moved) < 2:
        return None
    far, _, text = max(moved, key=lambda m: (m[1] > 2, m[0]))
    return far, text


def check_clicks(doc: fitz.Document, slides: list[dict]) -> list[dict]:
    """One finding for each click that moves text."""
    found = []
    for slide in slides:
        for page in range(slide["first"], slide["last"]):
            if jump := moved_by_click(doc[page - 1], doc[page]):
                far, text = jump
                view = page - slide["first"] + 1
                found.append(finding("click-jump", page + 1, f"view {view} to {view + 1}, by "
                                     f"{far:.0f}pt, e.g. '{text[:50]}'"))
    return found


def utf8_name(name: str) -> str:
    """The name of a link target as typed, as in the list of targets.

    In a link, PyMuPDF reads the bytes of an accented or Chinese name as
    Latin-1; older versions write them, and a colon, as in a web address.
    """
    try:
        return unquote(name).encode("latin-1").decode("utf-8")
    except UnicodeError:
        return unquote(name)


def check_links(doc: fitz.Document, slides: list[dict],
                log_text: str | None) -> list[dict]:
    """Missing targets, and backups whose way back leads somewhere else.

    XeTeX leaves a missing name unresolved. pdfTeX and LuaTeX invent a
    destination on the first or last page, of type /Fit where real Beamer
    targets carry a position, and name it in the log.
    """
    names = doc.resolve_names() if hasattr(doc, "resolve_names") else {}
    slide_of = {p: i for i, s in enumerate(slides)
                for p in range(s["first"], s["last"] + 1)}
    # pdfTeX writes a space inside a name as \040.
    invented = {utf8_name(re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)),
                                 name)) for name in dead_destinations(log_text or "")}
    fit = {n for n, d in names.items() if d.get("dest") == "/Fit"}
    if log_text is None and len(fit) * 2 < len(names):
        invented |= fit
    dead: dict[str, int | None] = {}
    buttons = defaultdict(set)   # (from slide, to slide) -> pages it shows on
    landing = {}                 # (from slide, to slide) -> page it opens
    for page in doc:
        for link in inner_links(page):
            name = utf8_name(link.get("nameddest") or "")
            target = link.get("page", names.get(name, {}).get("page", -1))
            if name and (name in invented or names and name not in names):
                dead.setdefault(name, page.number + 1)
            elif target is not None and target >= 0:
                a, b = slide_of.get(page.number + 1), slide_of.get(target + 1)
                if a is not None and b is not None and a != b:
                    buttons[a, b].add(page.number + 1)
                    landing[a, b] = target + 1
    for name in invented - set(dead):
        if not AUTO_DEST_RE.match(name):
            dead[name] = None
    # An undefined \ref or \hyperref is reported from the log already.
    undefined = undefined_references(log_text or "")
    for item in undefined["items"] + undefined["hyper"]:
        dead.pop(item["key"], None)
    findings = [finding("dead-link", page, f"navigation target {name!r} is not "
                        "defined") for name, page in sorted(dead.items())]

    reached = defaultdict(set)
    for a, b in buttons:
        reached[b].add(a)
    linked = [i for i, s in enumerate(slides) if s["appendix"] and reached[i]]
    for i, slide in enumerate(slides):
        if not slide["appendix"] or not linked:
            continue
        origins = {a for a in reached[i] if not slides[a]["appendix"]}
        returns = {b for a, b in landing if a == i and not slides[b]["appendix"]}
        if not reached[i]:
            if slide["title"] and slide["number"]:
                findings.append(finding("backup-unlinked", slide["last"],
                                        slide["title"][:50]))
        elif origins and returns and not origins & returns:
            findings.append(finding(
                "back-mismatch", slide["last"], "opened from "
                f"{names_of(slides, origins)} but returns to "
                f"{names_of(slides, returns)}"))
        for b in origins & returns:
            opens = landing[i, b]
            if opens not in buttons[b, i]:
                findings.append(finding(
                    "back-mismatch", slide["last"], "returns to build "
                    f"{opens - slides[b]['first'] + 1} of "
                    f"{names_of(slides, {b})}, where its button does not show"))
    return findings


def slide_name(slide: dict) -> str:
    """``slide 14 (PDF p. 22)``: the printed number, then the PDF page."""
    pages = (f"{slide['first']}-{slide['last']}"
             if slide["last"] > slide["first"] else str(slide["last"]))
    return f"slide {slide['number']} (PDF p. {pages})" if slide["number"] \
        else f"PDF p. {pages}"


def names_of(slides: list[dict], indexes: set[int]) -> str:
    return ", ".join(slide_name(slides[i]) for i in sorted(indexes))


# --- checks on the log -----------------------------------------------------

def read_log(log_path: Path, pdf_path: Path, pdf_pages: int) -> tuple[str, list[str]]:
    """Return the text of a log that belongs to this PDF, plus notes.

    Raises ValueError when the file is not a TeX log, records no output, or
    names a different file or page count than the PDF, so that an empty or
    foreign log can never stand in for a clean one.
    """
    text = read_log_text(log_path)
    head = [line.strip() for line in text.lstrip("\ufeff").splitlines()[:3]]
    if not any(TEX_BANNER_RE.match(line) for line in head):
        raise ValueError(
            f"{log_path} is not a TeX log (its first line has no "
            "'This is ...TeX' banner); pass the .log written by the build "
            f"that made {pdf_path.name}")
    flat = tex.plain_errors(unwrap_log(text))
    outputs = OUTPUT_WRITTEN_RE.findall(flat)
    if not outputs:
        error = TEX_ERROR_RE.search(flat)
        reason = f" (it stops at {error.group(0).strip()!r})" if error else ""
        raise ValueError(
            f"{log_path} records no output{reason}, so {pdf_path.name} comes "
            "from an earlier build; fix the error, recompile, and pass the "
            "new log")
    name, pages = outputs[-1]
    written = re.split(r"[\\/]", name.strip().strip('"'))[-1]
    written_stem = written.rsplit(".", 1)[0] if "." in written else written
    pages = int(re.sub(r"\s+", "", pages))
    if unicodedata.normalize("NFC", written_stem) \
            != unicodedata.normalize("NFC", pdf_path.stem):
        raise ValueError(
            f"{log_path} was written for {written}, not {pdf_path.name}; pass "
            "the log from the build that made this PDF")
    if pages != pdf_pages:
        raise ValueError(
            f"{log_path} records {pages} page(s) but {pdf_path.name} has "
            f"{pdf_pages}; the log is from another build, so recompile and "
            "pass its log")
    notes = []
    age = pdf_path.stat().st_mtime - log_path.stat().st_mtime
    if age > 120:
        notes.append(
            f"{log_path.name} is {age / 60:.0f} min older than {pdf_path.name}; "
            "make sure it comes from the build that made this PDF")
    return text, notes


def compile_errors(text: str) -> list[dict]:
    """Report the TeX errors (``! ...`` lines) recorded in a log."""
    flat = tex.plain_errors(unwrap_log(text))
    matches = list(TEX_ERROR_RE.finditer(flat))
    errors = []
    for index, m in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(flat)
        # The line before "l.7 ..." may be 79 wide, and is joined to it then.
        line_m = re.search(r"(?:^|\.\.\.)l\.(\d+) ",
                           flat[m.end():min(end, m.end() + 2000)], re.M)
        errors.append((m.group(0).strip(), line_m.group(1) if line_m else None))
    real = [e for e in errors if not TEX_ERROR_ECHO_RE.match(e[0].lstrip("! "))]
    findings = []
    for message, line in (real or errors)[:MAX_COMPILE_ERRORS]:
        where = f" (source line {line})" if line else ""
        findings.append({
            "check": "compile-error", "page": None,
            "detail": f"TeX error {message!r}{where} — the build did not "
                      "finish cleanly; fix it and recompile "
                      "(compile_deck.py prints a hint)"})
    return findings


def missing_character_findings(text: str) -> list[dict]:
    """Report characters the font lacks; no page numbers, so a baseline matches."""
    findings = []
    for item in missing_characters(text):
        shown = repr(item["char"])
        code = f" ({item['code']})" if item["code"] else ""
        if item["kind"] == "glyph":
            findings.append({
                "check": "missing-glyph", "page": None,
                "detail": f"{shown}{code} is missing from font {item['font']} "
                          "and does not render — use math mode or a font "
                          "that has it"})
        elif item["kind"] == "nullfont":
            findings.append({
                "check": "lost-char", "page": None,
                "detail": f"a character ({shown}) typed inside a TikZ/PGF "
                          "picture outside a node was dropped — check that "
                          "picture for a stray character"})
        else:
            findings.append({
                "check": "lost-char", "page": None,
                "detail": f"invisible character {item['code']} is not in font "
                          f"{item['font']} — usually harmless; remove it from "
                          "the source"})
    return findings


def foot_place(line: dict) -> tuple[int, int]:
    return round(line["bbox"].y1), round(line["size"])


def theme_places(doc: fitz.Document, slides: list[dict], boxed=None) -> Counter:
    """How many slides have a shape or the same picture past the same edge, or
    a line of text at the same height near the foot.

    ``boxed``: the pages with an overfull box. A picture that also stands on a
    slide without one was put there on purpose, so it counts as on every slide.
    """
    places: Counter = Counter()
    for slide in slides:
        page = doc[slide["last"] - 1]
        shapes = {*figures_off_page(page)}
        meant = boxed and not boxed & {0, *range(slide["first"], slide["last"] + 1)}
        places.update({shape: len(slides) if meant else 1 for shape in shapes})
        places.update({foot_place(l) for l in page_lines(page)
                       if l["bbox"].y1 > page.rect.height * FOOTER_ZONE})
    return places


def cuts_table(page: fitz.Page, line: dict, wide: float) -> bool:
    """Is the hidden line a cell in the part of a table that sticks out of its
    column, by ``wide`` at most, while its row still shows to the left? The cells
    of a row stand at one height, over or under the same horizontal rule."""
    box, gone = line["bbox"], [l["bbox"] for l, lost, _ in covered_text(page) if lost]
    row = [l["bbox"] for l in page_lines(page) if l["bbox"] not in gone
           and l["bbox"].x1 <= box.x0 and abs(l["bbox"].y1 - box.y1) < 2]
    return any(rule.x0 < cell.x1 and box.x1 - 1 < rule.x1 < box.x0 + wide
               for rule in table_rules(page) for cell in row)


def covered_on_purpose(page: fitz.Page, line: dict, wide: float) -> bool:
    """For a line that one shape hides as a whole: is it a label painted over in
    a picture, or a line that the build before shows, replaced on a click?"""
    # Where two pictures overlap, the upper one may hide a label by accident.
    if line["figure"] and sum(box.contains(letters_box(line))
                              for _, box in figure_boxes(page)) < 2:
        return True
    earlier = page.parent[page.number - 1] if page.number else None
    if earlier is None or frame_title_key(earlier) != frame_title_key(page) \
            or cuts_table(page, line, wide):
        return False
    hidden = [l["bbox"] for l, lost, _ in covered_text(earlier) if lost]
    return any(l["text"] == line["text"] and abs(l["bbox"].y0 - line["bbox"].y0) < 1
               and l["bbox"] not in hidden for l in page_lines(earlier))


def lifted_by_click(page: fitz.Page, line: dict, wide: float, whole: bool) -> bool:
    """Is the line under a box that comes or goes with a click, such as a pop-up
    or a white area over the columns that are shown next? The build before or
    after shows the line clear. A picture over a line is judged elsewhere."""
    if cuts_table(page, line, wide) or any(
            box.intersects(line["bbox"]) for _, box in figure_boxes(page)):
        return False
    doc, at = page.parent, line["bbox"]
    # What peeps out from under a white area is a fault, beside a coloured box not.
    if not whole and not any("f" in item.get("type", "") and not _pale(item.get("fill"))
                             and box.intersects(at) and not fills_page(page, box)
                             for _, box, item in page_marks(page) if item):
        return False
    for n in (page.number - 1, page.number + 1):
        if not 0 <= n < doc.page_count or frame_title_key(doc[n]) != frame_title_key(page):
            continue
        reached = [l["bbox"] for l, *_ in covered_text(doc[n])]
        if any(l["text"] == line["text"] and l["bbox"] not in reached
               and max(abs(l["bbox"].x0 - at.x0), abs(l["bbox"].y0 - at.y0)) < 1
               for l in page_lines(doc[n])):
            return True
    return False


def box_fault(page: fitz.Page, places: Counter, slides: int,
              wide: float = 0) -> str | None:
    """What a viewer sees go wrong on a page with an overfull box, or None.
    ``wide``: how much wider than its column an ``\\hbox`` is."""
    for text in off_page(page):
        return text
    covered = [(line, lost) for line, lost, whole in covered_text(page)
               if lost and not (whole and covered_on_purpose(page, line, wide))
               and not lifted_by_click(page, line, wide, whole)]
    if sum(lost for _, lost in covered) >= 2:
        line = max(covered, key=lambda item: item[1])[0]
        return f"{quote(line)} is covered by something drawn over it"
    under = {tuple(l["bbox"]): whole for l, _, whole in covered_text(page)}
    for a, b, _ in lines_overlap(page):
        if not any(tuple(l["bbox"]) in under and lifted_by_click(
                page, l, wide, under[tuple(l["bbox"])]) for l in (a, b)):
            return f"{a['text'].strip()[:40]!r} is printed over {b['text'].strip()[:40]!r}"
    for shape in figures_off_page(page):
        # What half of the slides show belongs to the theme.
        if places[shape] <= max(1, 0.5 * slides):
            return f"a picture or drawing passes the {shape[0]} edge"
    return None


def box_doubt(page: fitz.Page, kind: str, places: Counter, slides: int) -> str | None:
    """Why the page does not prove that an overfull box does no harm, or None.

    Proof: text and pictures lie inside the paper, text keeps away from the
    edge that the box can reach, pictures do not overlap, and no line touches
    another line, a picture, or a drawing other than the box it stands in.
    Buttons and single letters, as in a diagram, are left out. In formulas only
    letters and digits are compared, so an operator over a letter is not seen.
    """
    W, H = page.rect.width, page.rect.height
    foot = H * FOOTER_ZONE
    # Neither a bullet that is a picture nor a background.
    figures, drawings, filled = (
        [box for box in boxes if max(box.width, box.height) > 12 and not fills_page(page, box)]
        for boxes in ([box for _, box in figure_boxes(page)],
                      [box for _, box, item in page_marks(page) if item],
                      [box for _, box, item in page_marks(page) if "f" in item.get("type", "")]))

    # A ball or a number in a ball: what runs into the next column hits it first. A
    # list in the table's own column, between two tables, has its balls at the left.
    balls = [box for _, box in figure_boxes(page) if 2 < max(box.width, box.height) <= 12]
    rules = table_rules(page) if kind == "h" and balls else []
    if any(ball.intersects(fitz.Rect((one.x0 + one.x1) / 2, one.y0, one.x1, two.y1))
           for ball in balls
           for one, two in combinations(rules, 2)
           if one.y0 < two.y0 and abs(one.x0 - two.x0) + abs(one.x1 - two.x1) < 1):
        return "a table touches the bullets of the next column"

    def inside(a: fitz.Rect, b: fitz.Rect) -> bool:
        return (b + (-1, -1, 1, 1)).contains(a)
    # A figure has filled areas of its own, and may stand in a coloured box.
    filled = [box for box in filled if not any(inside(box, figure) for figure in figures)]
    if any((a & b).get_area() > 0.2 * a.get_area() and not inside(a, b)
           for a in figures for b in filled):
        return "a figure and a filled box overlap"

    links = [fitz.Rect(link["from"]) + (-2, -2, 2, 2) for link in page.get_links()]
    reached = [l["bbox"] for l, *_ in covered_text(page)]
    lines = [(l, letters_box(l)) for l in page_lines(page)
             if l["level"] and not l["figure"] and re.search(r"[^\W_]{2}", l["text"])
             and not any(link.contains(l["bbox"]) for link in links)]
    for l, own in lines:
        if l["bbox"] in reached:
            return f"{quote(l)} touches something drawn over it"
        if places[foot_place(l)] > max(2, 0.5 * slides):
            continue
        if kind == "h" and (own.x0 < NEAR_EDGE_PT or own.x1 > W - NEAR_EDGE_PT):
            return f"{quote(l)} comes close to the edge"
        if kind == "v" and own.y1 > foot:
            return f"{quote(l)} stands at the foot of the page"

    for box in figures + drawings:
        side = edge_passed(page, box, 1)
        if side:
            return f"a picture or drawing passes the {side} edge"
        if kind == "v" and box.y1 > foot and 1 < box.y0 < 0.8 * H:
            return "a picture or drawing runs down to the foot of the page"
    for l, own in lines:
        # A rule may touch the descenders, and in a formula it is a fraction bar.
        own = fitz.Rect(own.x0, own.y0, own.x1, min(own.y1, max(
            s["origin"][1] for s in l["spans"])))
        if any(own.intersects(box) for box in figures) or any(
                own.intersects(box) and not box.contains(own)
                and not (l["math"] and box.height < 2.5) for box in drawings):
            return f"{quote(l)} touches a picture or drawing"
    for l, m, _ in letters_met(page):
        return f"{quote(l)} touches {quote(m)}"

    def meet(a: fitz.Rect, b: fitz.Rect, width: float, height: float) -> bool:
        both = a & b
        return not both.is_empty and both.width > width and both.height > height
    if any(meet(a, b, 2, 2) and not a.contains(b) and not b.contains(a)
           for a, b in combinations(figures, 2)):
        return "two pictures overlap"
    plain = [(l, own) for l, own in lines if not l["math"]]
    return next((f"{quote(l)} touches {quote(m)}"
                 for (l, a), (m, b) in combinations(plain, 2) if meet(a, b, 4, 1)), None)


def quote(line: dict) -> str:
    return repr(line["text"].strip()[:40])


def check_log(text: str, doc: fitz.Document | None = None,
              slides: list[dict] | None = None) -> list[dict]:
    """Findings from the TeX log.

    An overfull box blocks when a page of ``doc`` shows the fault. It is left
    out only when every page that holds it proves it harmless and it is not very
    wide; else it is a prompt to look. Without ``doc`` nothing can be proved, so
    it blocks.
    """
    findings = compile_errors(text) + missing_character_findings(text)
    # TeX prints the words of a box next, up to an empty line; a citation such
    # as [1] among them is not a page.
    text_only = ECHO_RE.sub(r"\1", text)
    shipped = [(m.start(), int(m.group(1))) for m in SHIPPED_PAGE_RE.finditer(text_only)]
    if doc is not None and len(shipped) == doc.page_count:
        # The order is certain; the deck may have set its page counter back.
        shipped = [(at, n) for n, (at, _) in enumerate(shipped, start=1)]
    boxes: dict[tuple, list[int]] = defaultdict(list)   # every page, so each build
    for m in OVERFULL_RE.finditer(text_only):
        if float(m.group(2)) > MIN_OVERFULL_PT:
            boxes[m.group(1), float(m.group(2)), m.group(3)].append(
                next((n for at, n in shipped if at > m.start()), 0))
    if doc is not None and boxes:
        slides = slides or pdf_frames(doc)
        places = theme_places(doc, slides, {n for pages in boxes.values() for n in pages})
    for (kind, size, line), pages in boxes.items():
        check, page, why = "overfull", None, None
        if doc is not None:
            known = [n for n in dict.fromkeys(pages) if 1 <= n <= doc.page_count]
            faults = {n: box_fault(doc[n - 1], places, len(slides),
                                   size if kind == "h" else 0) for n in known}
            if not any(faults.values()):
                check = "overfull-minor"
                faults = {n: box_doubt(doc[n - 1], kind, places, len(slides))
                          for n in known}
            page = next((n for n in known if faults[n]), None)
            why = faults.get(page, "the log does not say on which page")
            if known and page is None:
                if kind == "v" or size < WIDE_BOX_PT:
                    continue  # the box is larger than TeX wants, and harms nothing
                page = known[-1]
                why = "no fault seen, but so wide a box leaves its column; look at " \
                      "what stands beside it"
        findings.append(finding(
            check, page, f"\\{kind}box {size:.1f}pt too {'wide' if kind == 'h' else 'tall'}"
            + (f" at source line {line}" if line else "") + (f": {why}" if why else ""),
            size=size))
    undefined = undefined_references(text)
    for item in undefined["items"]:
        findings.append(finding(
            "undefined-ref", None, f"undefined {item['kind']} {item['key']!r} "
            f"(log, TeX page {item['page']}) — renders as [?] or ??"))
    for item in undefined["hyper"]:
        findings.append(finding("dead-link", None, "navigation target "
                                f"{item['key']!r} is not defined"))
    if not undefined["items"] and undefined["biber_rerun"]:
        findings.append(finding(
            "undefined-ref", None, "biblatex asks for a Biber run — citations "
            "are unresolved; compile with compile_deck.py"))
    elif not undefined["items"] and not undefined["hyper"] \
            and undefined["summary"]:
        findings.append(finding(
            "undefined-ref", None, "the log reports undefined references — "
            "rerun LaTeX or fix the missing keys"))
    return findings


# --- checks on the source --------------------------------------------------

EXHIBIT_ENV = r"tabular\*?|tabularx|tabulary|longtable|tblr|axis|tikzpicture|pgfpicture"
BLOCK_ENV_RE = re.compile(r"\\begin\s*\{(?:block|alertblock|exampleblock"
                          r"|tcolorbox|ResultBox)\}")
SKIP_LINE_RE = re.compile(r"^\s*\\(?:big|med|small)skip\b\s*(.*)$")


def figure_macros(src: str) -> set[str]:
    """The deck's own commands whose definition includes a picture."""
    found = {"includegraphics"}
    for match in re.finditer(r"\\(?:new|renew|provide)command\*?\s*\{?\s*"
                             r"\\([A-Za-z@]+)\}?(?:\s*\[[^]]*\])*\s*(?=\{)", src):
        if r"\includegraphics" in tex.braced_argument(src, match.end()):
            found.add(match.group(1))
    return found


def has_exhibit(body: str, pictures: set[str]) -> bool:
    names = "|".join(map(re.escape, pictures))
    return bool(re.search(rf"\\(?:{names})(?![A-Za-z@])"
                          rf"|\\begin\s*\{{(?:{EXHIBIT_ENV})\}}", body))


def words_outside_exhibits(body: str) -> int:
    """Words the audience can read besides the exhibit, title and sources."""
    text = re.sub(rf"\\begin\s*\{{({EXHIBIT_ENV})\}}.*?\\end\s*\{{\1\}}", " ",
                  body, flags=re.S)
    text = re.sub(r"\\(?:frametitle|framesubtitle|hyperlink|hypertarget|label"
                  r"|input|includegraphics|vspace|hspace|setlength|color"
                  r"|beamer\w*button|BackButton)\*?\s*(?:<[^>]*>)?"
                  r"(?:\[[^]]*\])?\s*\{[^{}]*\}", " ", text)
    text = re.sub(r"(?im)^.*\b(?:sources?|notes?)\s*:.*$", " ", text)
    text = re.sub(r"\\(?:begin|end)\s*\{[^{}]*\}(?:\[[^]]*\])?(?:\{[^{}]*\})?",
                  " ", text)
    text = re.sub(r"\\[A-Za-z@]+\*?(?:\[[^]]*\])?", " ", text)
    return len(re.findall(r"[^\W\d_]{3,}", text))


def check_frame(frame: dict, pictures: set[str]) -> list[tuple[str, str]]:
    """(check, detail) for one source frame."""
    body, title = frame["body"], frame["plain"]
    found = []
    pauses = len(re.findall(r"\\pause(?![A-Za-z@])", body))
    if pauses >= 3:
        found.append(("pause-chain", f"{pauses} \\pause in one frame"))
    primary = len(re.findall(r"\\KeyIdea(?![A-Za-z@])", body))
    if primary > 1:  # a framed proposition is structure, not emphasis
        found.append(("emphasis-overuse", f"{primary} key phrases on one slide"))
    exhibit = has_exhibit(body, pictures)
    split = r"\begin{columns}" in body or len(re.findall(
        r"\\begin\s*\{minipage\}", body)) >= 2
    if split and not exhibit and len(BLOCK_ENV_RE.findall(body)) < 2 \
            and not re.search(r"\\input\b", body):
        found.append(("prose-columns", "text-only split layout"))
    arrows = re.findall(
        r"\\item\s*(?:<[^>]*>)?\s*\[\s*\{?\s*(?:\$?\s*\\(?:Rightarrow|rightarrow"
        r"|Longrightarrow|longrightarrow|to|implies|leadsto)(?![A-Za-z@])|[⇒→])",
        body)
    if len(arrows) > 1:
        found.append(("arrow-bullet", f"{len(arrows)} list items marked with "
                                      "an arrow"))
    if exhibit and not frame["appendix"] and words_outside_exhibits(body) < 4 \
            and len(words(title)) < 5:  # a sentence title is the reading
        found.append(("exhibit-reading", "no text beside, above or below the "
                                         "exhibit"))
    return found


def skips_in_paragraph(path: Path) -> list[tuple[Path | None, int | None, str]]:
    """Vertical skips TeX delays until the current output line has ended.

    A comment-only line does not end a paragraph, so those lines are taken
    out before looking at neighbours.
    """
    def clean(src: str) -> str:
        # Keep "%" on comment-only lines: TeX sees no blank line there.
        marked = re.sub(r"(?m)^[ \t]*%[^\n]*$", "\\\\relax", src)
        return tex.typeset_source(marked)

    source = tex.read_source(path, clean)
    start = max(source.text.find(r"\begin{document}"), 0)
    lines, offset = [], 0
    for text in source.text.split("\n"):
        if offset >= start and text.strip() != r"\relax":
            lines.append((offset, text.strip()))
        offset += len(text) + 1

    def prose(text: str) -> bool:
        return bool(re.match(
            r"(?:[A-Za-z`'(\"$]|\\(?:textbf|emph|textit|textcolor|alert|small"
            r"|footnotesize|normalsize|scriptsize)\b)", text)) \
            and bool(re.search(r"[A-Za-z]{3,}", re.sub(r"\\[A-Za-z@]+", "", text)))

    found = []
    for (_, before), (at, line), (_, after) in zip(lines, lines[1:], lines[2:]):
        skip = SKIP_LINE_RE.match(line)
        ended = re.search(r"(?:\\\\(?:\[[^]]*\])?|\\par)[\s}]*$", before)
        if skip and not ended and prose(before) \
                and prose(skip.group(1).strip() or after):
            found.append((*source.where(at), before[-40:]))
    return found


def source_deck(path: Path) -> tuple[tex.Source, list[dict], list[dict]]:
    """The typeset source, its frames, and the waivers written in it."""
    source = tex.read_source(
        path, lambda src: tex.typeset_source(tex.mark_waivers(src)))
    source.text, waivers = tex.take_waivers(source.text)
    frames = tex.frames(source.text)
    for waiver in waivers:
        waiver["frame"] = next((i for i, f in enumerate(frames)
                                if f["start"] <= waiver["at"] < f["end"]), None)
    return source, frames, waivers


def check_tex(tex_path: Path, deck=None) -> list[dict]:
    """Checks that need the source. Each finding names its ``frame`` index."""
    source, frames, _ = deck or source_deck(Path(tex_path))
    pictures = figure_macros(source.text)
    findings = []

    def add(check: str, detail: str, at: int, index: int | None, **extra):
        path, line = source.where(at)
        findings.append(finding(
            check, None, detail, frame=index,
            source=f"{path.name}:{line}" if path else None, **extra))

    for index, frame in enumerate(frames):
        if frame["lost"]:
            add("lost-frame", "Beamer drops this slide without an error: the "
                f"option {frame['options'][:40]!r} holds a colon; write "
                "[label={a:b}] or use a hyphen", frame["start"], index)
        if frame["again"]:
            continue
        for check, detail in check_frame(frame, pictures):
            add(check, detail, frame["start"], index)
    # \TODO{...} marks a number the materials do not supply. Its definition,
    # \newcommand{\TODO}[1]{...}, does not match.
    for match in re.finditer(r"\\TODO\s*(?=\{)", source.text):
        argument = re.sub(r"\s+", " ", tex.braced_argument(
            source.text, match.end())).strip()
        index = next((i for i, f in enumerate(frames)
                      if f["start"] <= match.start() < f["end"]), None)
        add("todo-placeholder", f"\\TODO{{{argument[:40]}}}", match.start(), index)
    for path, line, text in skips_in_paragraph(Path(tex_path)):
        index = next((i for i, f in enumerate(frames)
                      if source.where(f["start"])[0] == path
                      and source.where(f["start"])[1] <= line
                      <= source.where(f["end"])[1]), None)
        findings.append(finding("skip-in-paragraph", None, f"after {text!r}",
                                frame=index, source=f"{path.name}:{line}"))
    return findings


# --- source and page together ----------------------------------------------

# With mathpazo, eulervm and others, \mathbf{\alpha} prints what stands at the
# place of alpha in the text font: "ff". (letter, in an OT1 font, in a T1 font)
WRONG_GREEK = dict(zip(
    "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi pi "
    "rho sigma tau upsilon phi chi omega varepsilon vartheta varpi varrho "
    "varsigma varphi".split(), zip(
        "αβγδεζηθικλμνξπρστυφχωεθπρςφ",
        "ff fi fl ffi ffl ı ȷ ` ´ ˇ ˘ ¯ ˚ ¸ ß æ œ ø Æ Œ Ø ! ” # $ % & ’".split(),
        "¸ ˛ ‚ ‹ › “ ” „ « » – — ? ? ı ȷ ff fi fl ffi ffl ! \" # $ % & ’".split())))
COMMON_MARKS = set("!\"#$%&?`–—“”„‚’«»‹›")  # a slide may hold them for another reason
TEXT_ALPHABETS = ["mathbf", "mathrm", "mathsf", "mathit", "mathtt"]


def _one_form(text: str) -> str:
    """No spaces, one form for each ligature and Greek letter; accents stay."""
    return "".join(c if c in "¸˛´˘¯˚`" else unicodedata.normalize("NFKC", c)
                   for c in text if not c.isspace())


def greek_commands(src: str) -> list[str]:
    r"""\mathbf and its kin, and the deck's own ``\newcommand{\vc}[1]{\mathbf{#1}}``."""
    return TEXT_ALPHABETS + re.findall(
        r"\\(?:new|renew|provide)command\*?\s*\{?\s*\\([A-Za-z@]+)\s*\}?\s*\[1\]"
        r"\s*\{[^\n]*?\\math(?:bf|rm|sf|it|tt)\s*\{?\s*#1", src)


def check_greek(body: str, commands: list[str], doc: fitz.Document,
                slide: dict) -> list[dict]:
    r"""``\mathbf{\alpha}`` in a frame whose page shows "ff" instead of alpha.

    The source alone proves nothing: most fonts print a plain letter. It is a
    finding only when a word on the page is exactly the wrong text.
    """
    calls = [(c["args"][0], body[c["start"]:c["end"]]) for name in commands
             for c in tex.command_calls(body, name)]
    calls += [(m[1], m[0]) for m in re.finditer(
        rf"\\(?:{'|'.join(map(re.escape, commands))})\s*(\\[a-z]+)", body)]
    findings = {}
    for argument, typed in calls:
        names = re.findall(r"\\([A-Za-z]+)", argument)
        if not names or not set(names) <= set(WRONG_GREEK) \
                or not re.fullmatch(r"(?:\w|\s|\\)+", argument):
            continue
        right, *wrong = (_one_form(re.sub(
            r"\\([a-z]+)", lambda m: WRONG_GREEK[m[1]][k], argument)) for k in range(3))
        for page in (doc[p - 1] for p in range(slide["last"], slide["first"] - 1, -1)):
            spans = [(_one_form(s["text"]), s["font"]) for l in page_lines(page)
                     for s in l["spans"]]
            text = "".join(t for t, _ in spans)
            shown = next((t for t, font in spans if t in wrong
                          and not MATH_FONT_RE.search(font)), None)
            if shown and (not set(shown) <= COMMON_MARKS or re.search("[α-ω]", text)
                          and not set(right) & set(text)):
                findings.setdefault(typed, finding(
                    "missing-glyph", page.number + 1, f"{typed} prints {shown!r}: the "
                    "font has no Greek letters; write \\bm{...} (package bm) instead"))
    return list(findings.values())


# --- verdict ---------------------------------------------------------------

def score_findings(findings: list[dict]) -> int:
    """The 0.3 number: 100 minus the blocking faults. Not a quality score."""
    return max(0, 100 - sum(DEDUCT.get(f["check"], 0) for f in findings))


def finding_signature(finding: dict) -> str:
    """Build a page-stable identity for one finding.

    A page number is presentation order, not defect identity, so it is never
    part of the signature. Geometry measurements are similarly volatile after
    a nearby edit. Context that identifies the affected object is retained:
    the overflowing text, footer label or navigation target.
    Matching is performed as a multiset, so a second identical defect is new.
    """
    check = str(finding.get("check", "")).strip()
    detail = re.sub(r"\s+", " ", str(finding.get("detail", ""))).strip()

    if check == "edge-overflow":
        # ``text reaches x=... of ...: 'semantic text'``; 0.3 cut the text
        # at the paper edge, so only its beginning is compared.
        context = detail.split(":", 1)[1].strip(" '\"")[:20] \
            if ":" in detail else detail
    elif check == "nav-footer-overlap":
        # Retain the footer object, not the overlap dimensions.
        match = re.search(r"footer text (.+?) by [\d.]+x[\d.]+pt$", detail)
        context = match.group(1) if match else detail
    elif check in ("overfull", "overfull-minor"):
        # The log does not name the box; its size is compared separately.
        match = re.search(r"\\([hv])box\b", detail)
        context = f"\\{match.group(1)}box" if match else "box"
    elif check == "dead-link":
        match = re.search(r"navigation target (.+?) is not defined$", detail)
        context = match.group(1) if match else detail
    elif check == "compile-error":
        # Keep the error message; the source line moves with nearby edits.
        context = re.sub(r" \(source line \d+\)", "", detail.split(" — ", 1)[0])
    elif check == "undefined-ref":
        # Key the log findings by kind and key; PDF markers by marker text.
        context = re.sub(r" \(log, TeX page \d+\)", "", detail.split(" — ", 1)[0])
        context = re.sub(r" x\d+ in the PDF text$", "", context)
    elif check == "terminal-stop" and (match := re.match(
            r"(\d+) bullets end with a full stop, (\d+) do not", detail)) \
            and int(match.group(1)) > int(match.group(2)):
        context = "most bullets"  # one prompt for the deck; the quote is an example
    elif check in LOOK or check in STYLE:
        # The quoted words, or the slide's title when nothing is quoted.
        quoted = re.search(r"['\"](.{6,})['\"]", detail)
        context = quoted.group(1) if quoted else str(finding.get("title", ""))
    else:
        context = detail

    # Ignore explicit geometry measurements without erasing meaningful
    # numbers in titles or labels.
    context = re.sub(r"\b[\d.]+(?:pt|%)(?!\w)", "<measure>", context)
    context = re.sub(r"\s+", " ", context).strip().casefold()
    return f"{check}|{context}"


def box_size(finding: dict) -> float:
    """Size of an overfull box; 0.3 baselines hold it only in the text."""
    if "size" in finding:
        return float(finding["size"])
    match = re.search(r"box ([\d.]+)pt", str(finding.get("detail", "")))
    return float(match.group(1)) if match else 0.0


# These speak of a whole slide, so the words they quote are only an example.
SLIDE_PROMPTS = {"click-jump", "small-text", "body-size", "off-centre", "title-rule-gap", "density",
                 "layout-balance", "exhibit-reading",
                 "pause-chain", "emphasis-overuse", "prose-columns", "arrow-bullet"}


def slide_pairs(old: list[dict], new: list[dict]) -> dict[int, int]:
    """Which slide of the baseline is which now, as {new index: old index}.

    By title; between two slides that kept theirs, equally many others are
    paired in order, and the rest by the words of their titles.
    """
    a, b = ([str(s.get("title", "")).lower() for s in deck] for deck in (old, new))
    pairs, left_a, left_b = {}, [], []
    for _, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if i2 - i1 == j2 - j1:
            pairs.update(zip(range(j1, j2), range(i1, i2)))
        else:
            left_a += range(i1, i2)
            left_b += range(j1, j2)
    for j in left_b:
        like = {i: _likeness(_title_words(a[i]), _title_words(b[j])) for i in left_a}
        best = max(like, key=like.get, default=None)
        if best is not None and like[best] >= 0.5:
            pairs[j] = best
            left_a.remove(best)
    return pairs


def got_worse(old: dict, new: dict) -> bool:
    """Small type that is smaller now, or a jump that is longer, is a new prompt."""
    if new["check"] not in ("small-text", "body-size", "shrunk-text", "click-jump"):
        return False
    before, now = (re.search(r"([\d.]+)pt", str(f.get("detail"))) for f in (old, new))
    if not before or not now:
        return False
    change = float(now[1]) - float(before[1])
    return change > 3 if new["check"] == "click-jump" else change < -0.3


def same_prompt(old: dict, new: dict) -> bool:
    """Is it the prompt that this slide had before, apart from new numbers or a
    few other words?"""
    if new["check"] not in SLIDE_PROMPTS:
        one, two = (re.sub(r"[\d.,]*\d", "0", finding_signature(f)) for f in (old, new))
        return SequenceMatcher(None, one, two, autojunk=False).ratio() >= 0.7
    one, two = (re.sub(r"[\d.]+", "0", f["detail"].split(", e.g. ")[0])
                for f in (old, new))
    return one == two


def split_by_baseline(findings: list[dict], baseline: list[dict], same_slide=None,
                      ) -> tuple[list[dict], list[dict], list[dict]]:
    """Multiset match by signature: (already there, new, gone).

    An overfull box is inherited only from one at least as large (2pt slack),
    so a fixed small box cannot hide a new large one. With ``same_slide(old,
    new)``, a finding that has no exact match may take one that is alike and on
    the same slide; only prompts are matched this way, never blocking faults.
    """
    pool: dict[str, deque[dict]] = defaultdict(deque)
    for old in baseline:
        signature = finding_signature(old)
        pool[signature].append({**old, "signature": signature})
    inherited, new = [], []
    for item in findings:
        signature = finding_signature(item)
        queue, match = pool[signature], None
        if queue and item["check"].startswith("overfull"):
            fits = [o for o in queue if box_size(o) + 2 >= box_size(item)]
            match = min(fits, key=box_size) if fits else None
        else:
            match = next((o for o in queue if not got_worse(o, item)), None)
        if match is not None:
            queue.remove(match)
        (inherited if match is not None else new).append(
            {**item, "signature": signature})
    gone = [f for queue in pool.values() for f in queue]
    for item in list(new) if same_slide else ():
        match = next((old for old in gone if old["check"] == item["check"]
                      and same_slide(old, item) and same_prompt(old, item)
                      and not got_worse(old, item)), None)
        if match is not None:
            gone.remove(match)
            new.remove(item)
            inherited.append(item)
    return inherited, new, gone


def classify_blocker_regressions(
        findings: list[dict], baseline_findings: list[dict],
) -> tuple[list[dict], list[dict], list[dict]]:
    """Split current blockers into inherited/new and baseline blockers resolved.

    A non-waivable blocker (``NON_WAIVABLE_BLOCKERS``) is always returned with
    the failing ``new`` list, flagged ``"non_waivable": True`` and
    ``"in_baseline"`` when the baseline already had it, so an inherited
    ``[?]`` still fails the edit.
    """
    inherited, new, resolved = split_by_baseline(
        [f for f in findings if f.get("check") in HARD_BLOCKERS],
        [f for f in baseline_findings if f.get("check") in HARD_BLOCKERS])
    kept = []
    for item, seen in [(f, True) for f in inherited] + [(f, False) for f in new]:
        if item["check"] in NON_WAIVABLE_BLOCKERS:
            kept.append({**item, "non_waivable": True, "in_baseline": seen})
        elif not seen:
            kept.append(item)
    inherited = [f for f in inherited if f["check"] not in NON_WAIVABLE_BLOCKERS]
    return inherited, kept, resolved


def load_baseline(path: Path) -> dict:
    """Load and validate prior ``check_deck.py --json`` output."""
    try:
        result = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read baseline JSON {path}: {exc}") from exc
    if not isinstance(result, dict) or not isinstance(result.get("findings"), list):
        raise ValueError(
            f"baseline JSON {path} is not check_deck.py output: "
            "expected an object with a findings list"
        )
    for index, finding in enumerate(result["findings"], start=1):
        if not isinstance(finding, dict) or not isinstance(finding.get("check"), str):
            raise ValueError(
                f"baseline JSON {path} has an invalid finding at position {index}"
            )
    return result


def verdict_for(blockers: list[str], complete: bool) -> str:
    """The JSON verdict: any blocking fault fails; a partial run never ships."""
    return "must fix" if blockers else "ship" if complete else "incomplete"


# --- waivers ---------------------------------------------------------------

def parse_waive_flags(values: list[str]) -> list[dict]:
    """Read ``--waive NAME[@PAGE][,NAME...]``; ValueError on a bad one."""
    result = []
    for value in values:
        for part in tex.waiver_names(value):
            name, _, page = part.partition("@")
            if name not in DEDUCT:
                raise ValueError(f"--waive {part!r}: no check is called {name!r}; "
                                 "--help lists the names")
            if page and not page.isdigit():
                raise ValueError(f"--waive {part!r}: the page must be a PDF page")
            if waiver_problem(name, bool(page)):
                raise ValueError(f"--waive {part!r}: "
                                 f"{waiver_problem(name, bool(page))}")
            result.append({"name": name, "page": int(page) if page else None,
                           "slide": None, "from": "--waive"})
    return result


def waiver_problem(name: str, scoped: bool) -> str | None:
    if name in HARD_BLOCKERS - PAGE_WAIVABLE:
        return f"{name} cannot be waived"
    if name in PAGE_WAIVABLE and not scoped:
        return (f"{name} can be waived for one slide only; put the comment "
                "inside that frame or write NAME@PAGE")
    return None


def apply_waivers(findings: list[dict], waivers: list[dict],
                  ) -> tuple[list[dict], list[dict], list[str]]:
    """Return (kept, waived, notes about waivers that did nothing).

    A deck-wide ``--waive`` flag usually repeats the author's preferences, so
    it may match nothing without a note.
    """
    kept, waived, used = [], [], set()
    for item in findings:
        hit = next((k for k, w in enumerate(waivers)
                    if w["name"] == item["check"]
                    and (w["page"] is None or w["page"] == item["page"])
                    and (w["slide"] is None or w["slide"] == item.get("slide_index"))),
                   None)
        if hit is None:
            kept.append(item)
        else:
            used.add(hit)
            waived.append({**item, "waived_by": waivers[hit]["from"]})
    idle = [f"the waiver for {w['name']} ({w['from']}) matches nothing; remove it"
            for k, w in enumerate(waivers) if k not in used
            and (w["page"] or w["slide"] is not None or w["from"] != "--waive")]
    return kept, waived, idle


# --- report ----------------------------------------------------------------

def place(item: dict) -> str:
    where = item.get("slide") or (f"PDF p. {item['page']}" if item["page"]
                                  else "log")
    if item.get("source"):
        where += f", {item['source']}"
    return where


def short_place(item: dict) -> str:
    slide = item.get("slide") or ""
    number = re.match(r"slide (\S+)", slide)
    return number.group(1) if number else (
        f"p{item['page']}" if item["page"] else item.get("source") or "log")


def print_faults(findings: list[dict], every: bool, note: str = "") -> None:
    """One line per cause: a fault of the footer is on every slide."""
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for f in findings:
        same = finding_signature(f) if f["check"] in (
            "nav-footer-overlap", "edge-overflow") else re.sub(
            r" at source line \d+", "", f["detail"])
        groups[f["check"], same, f.get("source"),
               len(groups) if every else None].append(f)
    for (name, *_), items in groups.items():
        places = list(dict.fromkeys(short_place(f) for f in items))
        where = place(items[0]) if len(places) == 1 else \
            f"{len(places)} slides ({_some(places, 30)})"
        print(f"  [{name}] {note}{where}: {items[0]['detail']}")


def _some(places: list[str], most: int = 10) -> str:
    more = f" and {len(places) - most} more" if len(places) > most else ""
    return ", ".join(places[:most]) + more


def print_prompts(title: str, order: tuple[str, ...], findings: list[dict],
                  every: bool) -> None:
    groups = [(name, [f for f in findings if f["check"] == name])
              for name in order]
    groups = [(name, items) for name, items in groups if items]
    if not groups:
        return
    print(title)
    for name, items in groups:
        if every:
            for f in items:
                print(f"  [{name}] {place(f)}: {f['detail']}")
            continue
        places = list(dict.fromkeys(short_place(f) for f in items))
        # The example an author would fix first: a word left alone on a line.
        example = next((f for f in items if f.get("alone")), items[0])
        print(f"  [{name}] {len(items)}: {ADVICE[name]}\n"
              f"      on {_some(places)}; e.g. {short_place(example)}: "
              f"{example['detail'][:150]}")


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf", type=Path)
    ap.add_argument("--tex", type=Path, default=None)
    ap.add_argument("--log", type=Path, default=None)
    ap.add_argument("--render-dir", type=Path, default=None,
                    help="write page-NN.png at 200 DPI for the visual pass")
    ap.add_argument(
        "--baseline-json", type=Path, default=None,
        help=("--json output for the untouched deck; faults that were already "
              "there stay visible, only new ones fail"),
    )
    ap.add_argument(
        "--allow-literal-marker", action="append", default=[], metavar="MARKER",
        help=("a ??, (?), [?] or [?, ?] that the deck shows as literal text; "
              "repeatable. Same as a source comment "
              "'%% econ-slides: allow-literal-marker MARKER'. Waived only "
              "when --log reports no undefined citation or reference"))
    ap.add_argument(
        "--waive", action="append", default=[], metavar="NAME[@PAGE]",
        help=("leave one kind of finding out, on one PDF page or everywhere; "
              "repeatable or comma-separated. Same as a source comment "
              "'%% econ-slides: waive NAME'"))
    ap.add_argument("--all", action="store_true",
                    help="print every finding instead of one line per check")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    for label, path in (("TeX source", args.tex), ("log", args.log),
                        ("baseline JSON", args.baseline_json)):
        problem = input_problem(path) if path is not None else None
        if problem:
            print(f"error: supplied {label} {path} {problem}", file=sys.stderr)
            return EXIT_CANNOT_RUN
    baseline = None
    try:
        waivers = parse_waive_flags(args.waive)
        if args.baseline_json is not None:
            baseline = load_baseline(args.baseline_json)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_CANNOT_RUN
    if not args.pdf.exists():
        print(f"error: {args.pdf} not found — compile the deck first",
              file=sys.stderr)
        return EXIT_CANNOT_RUN
    try:
        doc = open_pdf(args.pdf)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_CANNOT_RUN
    log_text, notes, nav_text = None, [], ""
    deck = None
    try:
        if args.log:
            log_text, notes = read_log(args.log, args.pdf, doc.page_count)
        nav = next((nav for nav in (
            path.with_suffix(".nav") for path in (args.log, args.pdf) if path)
            if nav.is_file()), None)
        if nav:
            nav_text = nav.read_text(encoding="utf-8", errors="replace")
        declared = list(args.allow_literal_marker)
        if args.tex:
            deck = source_deck(args.tex)
            declared += [m.group(1) for m in ALLOW_MARKER_RE.finditer(
                tex.read_source(args.tex, clean=None).text)]
            built = args.pdf.stat().st_mtime
            later = [p.name for p in deck[0].files if p.stat().st_mtime > built + 2]
            if later:
                notes.append(f"saved after {args.pdf.name} was built: "
                             f"{', '.join(later[:4])}; recompile")
        allowed_markers = parse_allowed_markers(declared)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_CANNOT_RUN

    slides = pdf_frames(doc, nav_text)
    pointers = not DISCUSSION_RE.search(doc[0].get_text())
    findings: list[dict] = []
    for slide in slides:
        seen = set()
        for pno in range(slide["last"], slide["first"] - 1, -1):
            page, final = doc[pno - 1], pno == slide["last"]
            items = check_page(page, pno, final=final)
            items += check_nav_overlap(page, pno)
            items += check_unresolved_markers(page, pno, allowed_markers)
            items += check_visible_words(page, pno, bool(args.tex), pointers) \
                if final else check_placeholders(page, pno)
            for item in items:
                # An earlier build adds only blocking faults that the last
                # build does not show already.
                key = finding_signature(item)
                if final or item["check"] in HARD_BLOCKERS and key not in seen:
                    findings.append(item)
                seen.add(key)
    early = [f for f in findings if f["check"] == "layout-balance"]
    if len(slides) >= 10 and len(early) > 0.3 * len(slides):  # the deck's habit
        findings = [f for f in findings if f not in early]
    findings += check_deck_level(doc, slides)
    findings += check_clicks(doc, slides)
    findings += check_links(doc, slides, log_text)
    if log_text is not None:
        findings += check_log(log_text, doc, slides)
    # A declared literal marker is waived only when the log shows that no
    # citation or reference is actually undefined.
    log_clean = args.log is not None and not any(
        f["check"] == "undefined-ref" and f["page"] is None for f in findings)
    waived_markers = [f for f in findings if f.get("allowed_literal")] \
        if log_clean else []
    if waived_markers:
        findings = [f for f in findings if not f.get("allowed_literal")]
    elif args.log is not None:
        for f in findings:
            if f.get("allowed_literal"):
                f["detail"] = f["detail"].split(";", 1)[0] + (
                    "; it still blocks because the log reports an undefined "
                    "citation or reference")

    matched: list[int | None] = []
    if deck:
        _, frames, marks = deck
        names = doc.resolve_names() if hasattr(doc, "resolve_names") else {}
        matched = match_frames(frames, slides, names)
        for f in check_tex(args.tex, deck):
            index = f.pop("frame")
            at = matched[index] if index is not None else None
            if index is not None and at is None and f["check"] != "lost-frame":
                continue  # not in the PDF: switched off by a condition
            if at is not None and f["check"] != "lost-frame":
                f["page"] = slides[at]["last"]
            elif index is not None:
                f["title"] = frames[index]["plain"]
            findings.append(f)
        macros = tex.zero_arg_macros(deck[0].text)
        commands = greek_commands(deck[0].text)
        for frame, at in zip(frames, matched):
            if at is not None and not frame["again"]:
                findings += check_greek(tex.expand_macros(
                    frame["title"] + frame["body"], macros), commands, doc, slides[at])
        absent = [f["plain"][:50] for f, at in zip(frames, matched)
                  if at is None and not f["lost"]]
        if absent:
            notes.append(f"{len(absent)} frames of the source have no page in "
                         "the PDF (a condition, or titles too different to "
                         "match) and were not checked: "
                         + "; ".join(repr(t) for t in absent[:6]))
        for mark in marks:
            for name in mark["names"]:
                at = matched[mark["frame"]] if mark["frame"] is not None else None
                problem = (f"no check is called {name!r}; --help lists the names"
                           if name not in DEDUCT
                           else waiver_problem(name, mark["frame"] is not None))
                if problem:
                    notes.append(f"waiver comment ignored: {problem}")
                elif mark["frame"] is None or at is not None:
                    waivers.append({"name": name, "page": None, "slide": at,
                                    "from": "source comment"})

    slide_of = {p: i for i, s in enumerate(slides)
                for p in range(s["first"], s["last"] + 1)}
    for f in findings:
        index = slide_of.get(f["page"]) if f["page"] else None
        f["slide_index"] = index
        if index is not None:
            f["slide"] = slide_name(slides[index])
            f["title"] = slides[index]["title"]
        f["severity"] = ("blocker" if f["check"] in HARD_BLOCKERS else
                         "look" if f["check"] in LOOK else "style")
    for waiver in waivers:   # the report names a slide by all its pages
        if waiver["page"]:
            waiver.update(page=None, slide=slide_of.get(waiver["page"], -1))
    findings, waived, idle = apply_waivers(findings, waivers)
    notes += idle
    for f in findings + waived:
        f.pop("slide_index", None)

    if args.render_dir:
        try:
            args.render_dir.mkdir(parents=True, exist_ok=True)
            for stale in args.render_dir.glob("page-*.png"):
                stale.unlink()
            digits = max(2, len(str(doc.page_count)))
            for page in doc:
                page.get_pixmap(dpi=200).save(
                    args.render_dir / f"page-{page.number + 1:0{digits}d}.png")
        except (OSError, RuntimeError) as exc:
            print(f"error: cannot write renders to {args.render_dir}: {exc}",
                  file=sys.stderr)
            return EXIT_CANNOT_RUN

    skipped_checks = ([] if args.tex else list(TEX_ONLY_CHECKS)) \
        + ([] if args.log else list(LOG_ONLY_CHECKS))
    complete = not skipped_checks
    score = score_findings(findings)
    all_blockers = sorted({f["check"] for f in findings
                           if f["check"] in HARD_BLOCKERS})
    prompts = [f for f in findings if f["check"] not in HARD_BLOCKERS]
    failing = [f for f in findings if f["check"] in HARD_BLOCKERS]
    inherited = new = resolved = regression_score = baseline_meta = None
    old_prompts: list[dict] = []
    if baseline is not None:
        inherited, new, resolved = classify_blocker_regressions(
            findings, baseline["findings"])
        before = baseline.get("slides")  # none before schema 3
        before = before if isinstance(before, list) else []
        pairs = slide_pairs(before, slides)
        was_on = {p: i for i, s in enumerate(before)
                  for p in range(s["first"], s["last"] + 1)}

        def same_slide(old: dict, now: dict) -> bool:
            here = slide_of.get(now["page"])
            return here in pairs and pairs[here] == was_on.get(old.get("page"))

        old_prompts, prompts, _ = split_by_baseline(
            prompts, [f for f in baseline["findings"]
                      if f["check"] not in HARD_BLOCKERS], same_slide)
        failing = new
        if baseline.get("schema_version", 0) < SCHEMA_VERSION:
            notes.append("the baseline comes from an older version of this "
                         "script; write it again from the untouched deck")
        regression_score = score_findings(new)
        baseline_meta = {
            "path": str(args.baseline_json), "pages": baseline.get("pages"),
            "objective_blocker_occurrences": sum(
                f.get("check") in HARD_BLOCKERS for f in baseline["findings"])}
    blockers = sorted({f["check"] for f in failing})
    verdict = verdict_for(blockers, complete)
    summary = VERDICT_TEXT[verdict]
    if verdict == "must fix":
        n = len(failing)
        summary = f"{n} {'new ' if baseline else ''}blocking fault" \
                  f"{'s' if n > 1 else ''} to fix"
    elif verdict == "ship" and baseline is not None:
        summary = "no new blocking faults found"

    result = {"schema_version": SCHEMA_VERSION,
              "pages": doc.page_count, "slides": slides, "score": score,
              "regression_score": regression_score,
              "verdict": verdict, "summary": summary,
              "complete": complete,
              "skipped_checks": skipped_checks,
              "blockers": blockers,
              "all_blockers": all_blockers,
              "baseline": baseline_meta,
              "inherited_blockers": inherited,
              "new_blockers": new,
              "resolved_blockers": resolved,
              "new_prompts": prompts if baseline is not None else None,
              "undefined_refs": sum(f["check"] == "undefined-ref"
                                    for f in findings),
              "allowed_literal_markers": [
                  {"page": f["page"], "detail": f["detail"]}
                  for f in waived_markers],
              "waived": waived,
              "findings": findings,
              "notes": notes,
              "rendered": str(args.render_dir) if args.render_dir else None}
    if args.json:
        print(json.dumps(result, indent=2))
        return EXIT_SHIP if verdict == "ship" else EXIT_NOT_READY

    print(f"{args.pdf.name}: {len(slides)} slides on {doc.page_count} pages "
          f"— {summary}")
    if skipped_checks:
        missing = " and ".join(flag for flag, given in
                               (("--tex", args.tex), ("--log", args.log))
                               if not given)
        print(f"  partial check: pass {missing} to run "
              f"{', '.join(skipped_checks)}; a partial run never passes")
    if failing:
        print("FIX (a viewer would see it, or the build is broken)")
        print_faults(failing, args.all)
    if baseline is not None:
        print(f"  compared with the baseline: {len(inherited)} blocking faults "
              f"were already there, {len(new)} are new, {len(resolved)} are "
              f"gone; {len(old_prompts)} other findings are unchanged and not "
              "listed. Leave them alone unless asked.")
        print_faults(inherited, args.all, "already there, ")
    print_prompts("LOOK (often a fault)", LOOK, prompts, args.all)
    print_prompts("STYLE (house defaults; the author's own choice wins)",
                  STYLE, prompts, args.all)
    for name, count in Counter(f["check"] for f in waived).items():
        print(f"  waived: {name} x{count}")
    for f in waived_markers:
        print(f"  note p{f['page']}: literal marker waived — the deck "
              "declares it and the log has no undefined key")
    for note in notes:
        print(f"  note: {note}")
    print("This is not approval. The check does not read the argument, the "
          "wording or the look of a page: open every page image.")
    return EXIT_SHIP if verdict == "ship" else EXIT_NOT_READY


if __name__ == "__main__":
    sys.exit(tex.run_script(main, "check_deck.py", "the deck"))
