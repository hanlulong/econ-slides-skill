#!/usr/bin/env python3
"""Check a speaker script against its deck, clock, and oral standard.

Usage:
    python3 <skill-dir>/scripts/check_script.py script.tex --deck talk.tex
        (--slot-minutes TOTAL | --speaking-minutes ALLOCATION)
        [--genre conference|seminar|job-talk|discussant] [--wpm 135]
        [--frames FIRST..LAST] [--qa-sheet FILE] [--ignore-macro NAME]
        [--deck-pdf build/talk.pdf] [--waive NAME] [--json]
    python3 <skill-dir>/scripts/check_script.py script.tex --own SOURCE [SOURCE ...]
    python3 <skill-dir>/scripts/check_script.py script.tex --was OLD_SCRIPT

With --own, nothing else is checked: it counts the sentences of the script that
come from the speaker and lists the others, and the numbers of the source that the
talk no longer says. SOURCE is a transcript or an earlier script (.txt, .md, .tex).
--was lists the sentences of the earlier script, from six words up, that are
reworded (more than a number) or gone, and new lines to learn by heart (\\Memo, or
a macro of yours that is defined with \\hl).

Script blocks are \\scriptframe{Title}{1.5 min}{...} calls or, in a script
without them, headings: \\subsection*{Slide 3: Title}, \\subsection*{A2 ---
Title}, or a heading that is the frame title. Titles are compared by their
words, so case, punctuation, line breaks and value macros do not matter, and a
slightly changed title is paired and reported. Material that TeX does not
typeset (comments, \\iffalse blocks, text after \\end{document}) is ignored in
both files. A script in any other format stops with exit 2.

Clicks may count key presses (the first is Click 1) or name the build that
appears (the first is Click 2), the same way throughout one script.

Planned speech is the opening plus main-deck blocks. Conditional Q&A is
reported separately. With ``--slot-minutes``, planned speech is compared with
a genre window of the total session:

  conference   75--80 percent (20--25 percent for questions)
  seminar,     60--70 percent (30--40 percent for interruptions and
  job-talk     questions; Piazzesi plans to talk 1 hour of a 1.5-hour slot)
  discussant   at most 80 percent, with no floor

Only an overrun fails. A script below 90 percent of the window's lower end
gets a warning: a scope decision, never filler. Between that and the window it
is not too short, since a live talk usually takes longer than its word count.
With ``--speaking-minutes``, the stated allocation is
a ceiling for prepared speech, with a warning above 90 percent of it, and the
question period is outside this check. Text in \\Optional{...} is counted but
may be skipped: only the talk without it must fit. ``--wpm`` (default 135) is
the speaking pace; time a rehearsal and pass the speaker's own rate, which is
often slower in a second language.

Spoken numbers are looked up in the compiled deck: --deck-pdf, else
build/<deck>.pdf, else <deck>.pdf beside the source, if it is newer than the
source. The report names the file it used. Slide counters are left out. Where a
script or a deck writes decimals with a comma, 4,1 is one number here; only the
prompt on many spoken numbers still counts it as two.

Findings, which give exit 1, are a block or slide without its counterpart, a
wrong click mark, and a timing overrun. Everything else is a warning: a
missing opening, a script without click marks, quoted slide numbers that went
stale, spoken numbers no slide shows, and sentence and number counts. Exit 2:
an input is missing or cannot be read, or the script format is not recognised.
Exit 3: the script crashed.
"""

from __future__ import annotations

import argparse
from collections import Counter
from difflib import SequenceMatcher
import json
import math
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

# The sibling module is imported by path so the script runs from any directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from tex_source import (  # noqa: E402  (standard library only)
    braced, command_calls, expand_macros, frames as tex_frames, load_pymupdf, mark_waivers,
    optional, read_source, run_script, skill_version, take_waivers, tex_tree,
    typeset_source, waiver_names, zero_arg_macros)

# Phrases that nobody says aloud. Ordinary words do not belong here.
BANNED = [
    "delve", "multifaceted", "novel insights", "shed light on",
    "it is worth noting", "groundbreaking",
]
# Main-frame explanations are paper dependent: a theorem, design, or central
# exhibit may deserve materially more time than a transition slide.  Fixed word
# ceilings turn into accidental content rules and can encourage padding short
# blocks.  These absolute bounds are therefore used only when no minute budget
# is supplied.  Timed blocks are evaluated against their own delivery budget.
MAIN_UNTIMED_REVIEW_MIN, MAIN_UNTIMED_REVIEW_MAX = 8, 400
TIMED_BLOCK_TOLERANCE_SHARE = 0.20
TIMED_BLOCK_TOLERANCE_MINUTES = 0.25
ROADMAP_REVIEW_MAX = 60
# Many good openings are only thanks, coauthors, and a disclaimer.
OPENING_REVIEW = {"discussant": (15, 70)}
OPENING_REVIEW_DEFAULT = (20, 100)
LONG_SENTENCE_WORDS = 35
# A prompt: listeners keep one or two results per slide. Years, sample sizes and
# other counts from 1,000 up are left out.
SPOKEN_NUMBERS_MAX = 5
# A live talk usually runs longer than its word count, so leave some room.
SPEAKING_PLAN_SHARE = 0.90
# Planned speech as a share of a total session, by genre: (floor, ceiling).
# Conference slots keep 20--25% for questions. Seminars and job talks expect
# interruptions: Piazzesi plans 60 of 90 minutes; Startz says to leave time for
# them. A discussant has a ceiling only; shorter discussions are common.
# Piazzesi, on 90 minutes: "Stopping early is fine ... but not by more than 10
# min". For shorter slots the same share, but never under five minutes, is this
# skill's own choice.
EARLY_END_SHARE = 1 / 9
EARLY_END_MINUTES = 5.0
SPEECH_SHARE = {
    "conference": (0.75, 0.80),
    "seminar": (0.60, 0.70),
    "job-talk": (0.60, 0.70),
    "discussant": (0.0, 0.80),
}


# total-time is not here: a longer talk needs a larger --speaking-minutes.
WAIVABLE = ("title-sync", "click-sync", "slide-number", "unseen-number",
            "opening", "word-budget", "time-label", "oral-tells")


def banned_phrases(text: str) -> list[str]:
    """Return the stock phrases in ``text``."""
    low = text.lower()
    return [phrase for phrase in BANNED
            if re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", low)]


def clean_title(value: str) -> str:
    """Return a synchronization key without purely visual TeX wrappers.

    A deck may color a recurring concept inside a frame title while the
    rehearsal script keeps the same words in plain text.  Those are the same
    spoken title and should synchronize.  Unknown semantic macros are kept so
    paper-specific title commands such as ``\\KeyQuestion`` still have to match.
    """
    wrappers = {
        "textcolor": (2, 1),
        "colorbox": (2, 1),
        "alert": (1, 0),
        "textbf": (1, 0),
        "textit": (1, 0),
        "emph": (1, 0),
        "underline": (1, 0),
        "texorpdfstring": (2, 0),
    }
    for _ in range(5):
        previous = value
        for name, (nargs, keep) in wrappers.items():
            for call in reversed(command_calls(value, name, nargs)):
                value = value[:call["start"]] + call["args"][keep] + value[call["end"]:]
        if value == previous:
            break
    value = re.sub(r"\\\\(?:\[[^]]*\])?", " ", value)
    value = re.sub(LAYOUT_SWITCH, "", value)
    value = value.replace(r"\&", "&").replace("~", " ").replace("\\ ", " ")
    return re.sub(r"\s+", " ", value).strip()


# Commands that change only how a title looks.
LAYOUT_SWITCH = (r"\\(?:raggedright|centering|bfseries|mdseries|itshape|normalfont"
                 r"|tiny|scriptsize|footnotesize|small|normalsize|large|Large"
                 r"|LARGE|huge|Huge|hfill)(?![A-Za-z@])\s*")


def title_key(title: str) -> str:
    """Compare titles by their words: case, punctuation and breaks aside."""
    return " ".join(re.findall(r"[^\W_]+", clean_title(title).casefold()))


# What may stand between < and >: "2-", "+(1)-", "alert@3", "handout:0".
SPEC = r"[\w+\-.,|:@() ]*"
SPEC_PART_RE = re.compile(r"(?:[a-z]+\s*[:@]\s*)*[\d+\-.,() ]*|[a-z]+")


def talk_parts(spec: str) -> list[str]:
    """The parts of an overlay specification that count in the talk itself.

    ``2-|handout:0`` gives ``["2-"]``. A bare ``beamer`` means every view.
    Text that is no specification, such as ``1, x`` in ``$\alpha<1, x>0$``,
    gives nothing.
    """
    parts = []
    for part in map(str.strip, spec.split("|")):
        if not SPEC_PART_RE.fullmatch(part):
            return []
        mode, colon, views = part.rsplit("@", 1)[-1].partition(":")
        if mode.strip() in ("beamer", "presentation", "all"):
            parts.append(views.strip() if colon else "1-")
        elif not re.match(r"[a-z]", mode):
            parts.append(mode)
    return [part for part in parts if part]


def overlay_specs(body: str) -> list[str]:
    """Extract Beamer overlay specs from overlay-bearing TeX contexts.

    Searching for every ``<...>`` pair mistakes ordinary math such as
    ``0 < x < 2`` for presentation builds. Overlay specs follow commands,
    environments, items, or Beamer's list-wide ``[<+->]`` option.
    """
    return re.findall(
        r"\\(?:begin\s*\{[^{}]+\}\s*(?:\[\s*)?|[A-Za-z@]+\*?\s*(?:[+.]\s*)?)"
        rf"<({SPEC})>", body)


OVERLAY_TOKEN_RE = re.compile(
    rf"\\begin\s*\{{(?P<open>[^{{}}]+)\}}\s*(?:\[\s*<(?P<default>{SPEC})>\s*\]"
    rf"|<(?P<envspec>{SPEC})>)?"
    r"|\\end\s*\{(?P<close>[^{}]+)\}"
    r"|\\pause(?![A-Za-z@])\s*(?:\[(?P<pause>\d+)\])?"
    rf"|\\item(?![A-Za-z@])\s*(?:\[(?!\s*<)[^]]*\]\s*)?(?:<(?P<item>{SPEC})>)?"
    rf"|\\[A-Za-z@]+\*?\s*<(?P<spec>{SPEC})>")


def overlay_max(body: str, default: str = "") -> int:
    """Count the slides a frame body produces, as Beamer does.

    Follows Beamer's ``beamerpauses`` counter: \\pause advances it, ``+``
    uses and advances it, ``.`` repeats it, and a list-wide ``[<+->]`` applies
    to every \\item in the list. Handout-only specs are not builds.
    """
    counter, top = 1, 1
    defaults = [default]

    def apply(spec: str | None) -> None:
        nonlocal counter, top
        relative = False
        for part in talk_parts(spec or ""):
            for sign, offset in re.findall(r"([+.])(?:\((-?\d+)\))?", part):
                relative = relative or sign == "+"
                top = max(top, counter - (sign == ".") + int(offset or 0))
            fixed = re.sub(r"[+.](?:\(-?\d+\))?", " ", part)
            top = max([top] + [int(n) for n in re.findall(r"\d+", fixed)])
        counter += relative

    for token in OVERLAY_TOKEN_RE.finditer(body):
        text = token[0]
        if token["open"] is not None:
            defaults.append(token["default"] or defaults[-1])
            apply(token["envspec"])
        elif token["close"] is not None:
            if len(defaults) > 1:
                defaults.pop()
        elif re.match(r"\\pause(?![A-Za-z@])", text):
            counter = int(token["pause"]) if token["pause"] else counter + 1
            top = max(top, counter)
        elif re.match(r"\\item(?![A-Za-z@])", text):
            apply(token["item"] if token["item"] is not None else defaults[-1])
        else:
            apply(token["spec"])
    return top


def frame_builds(spec: str, body_builds: int) -> int:
    """Views left when \\begin{frame}<spec> restricts the frame.

    0 means that the talk does not have the slide: ``<0>``, ``<beamer:0>``,
    or only another mode, ``<handout>``.
    """
    parts = talk_parts(spec)
    if not parts:
        only_elsewhere = any(re.fullmatch(r"[a-z]+", part.strip())
                             for part in spec.split("|"))
        return 0 if only_elsewhere else body_builds
    shown: set[int] = set()
    for low, dash, high in re.findall(r"(\d*)(-?)(\d*)", ",".join(parts)):
        if not (low or high):
            continue
        first = int(low or 1)
        last = int(high) if high else (max(first, body_builds) if dash else first)
        shown.update(range(max(first, 1), last + 1))
    return len(shown) if re.search(r"\d", "".join(parts)) else body_builds


def has_semantic_build(body: str) -> bool:
    """False when the only overlay specifications are bullet reveals."""
    lists = r"(\\begin\s*\{(?:itemize|enumerate|description)\})"
    without_items = re.sub(r"\\item\s*<[^>]*>", r"\\item", body)
    # Beamer's list-wide reveal shorthand is still just bullet sequencing:
    #   \begin{itemize}[<+->] ...
    without_items = re.sub(lists + r"\s*(?:\[\s*<[^>]*>\s*\]|<[^>]*>)", r"\1",
                           without_items)
    # Spotlighting a term is a semantic transition; so are relative overlays
    # such as <+->. Only ordinary bullet reveals are intentionally ignored.
    return any(re.search(r"\d|\+", part) for spec in overlay_specs(without_items)
               for part in talk_parts(spec))


COUNTER_RE = re.compile(
    r"\\(set|addto)counter\s*\{framenumber\}\s*\{(-?\d+)\}"
    r"|\\(maketitle)(?![A-Za-z@])")


def deck_frames(deck_src: str, macros: dict[str, str] | None = None
                ) -> list[dict[str, Any]]:
    """Parse the titled Beamer frames of the document body in source order.

    ``number`` is the slide number the audience sees ("7", "A3"), or None for
    an unnumbered frame and wherever the source does not settle it.
    """
    src = typeset_source(deck_src)
    preamble, found, body = src.partition(r"\begin{document}")
    if not found:
        preamble, body = "", src
    macros = zero_arg_macros(preamble) | (macros or {})
    # A frame kept in a macro (a repeated roadmap) appears where it is called.
    body = expand_macros(body, {
        name: value for name, value in macros.items()
        if r"\begin{frame}" in value or r"\frame{" in value})
    # \AtBeginSection frames and frame breaks add slides the source cannot count.
    countable = not re.search(
        r"\\AtBegin(?:Sub)?[Ss]ection.*?\\(?:begin\s*\{frame\}|frame\b)",
        preamble, re.S)
    restarts = bool(re.search(r"appendixnumberbeamer|econ-slides-"
                              r"|\\appendix\b[^\n]*(?:\n[^\n]*){0,6}framenumber",
                              preamble))
    listed = tex_frames(body)
    # \maketitle makes a frame of its own, but not inside one.
    events = sorted([(frame["start"], frame) for frame in listed]
                    + [(match.start(), match) for match in COUNTER_RE.finditer(body)
                       if not (match[3] and any(f["start"] < match.start() < f["end"]
                                                for f in listed))],
                    key=lambda event: event[0])
    frames: list[dict[str, Any]] = []
    counter, appendix = 0, False
    for start, event in events:
        if isinstance(event, re.Match):
            if event[1] == "set":
                counter, countable = int(event[2]), True
            else:  # \addtocounter or \maketitle
                counter += int(event[2] or 1)
            continue
        if event["appendix"] and not appendix:
            appendix = True
            if restarts:
                counter, countable = 0, True
        default = re.search(r"<([^<>]*)>", event["options"])
        builds = overlay_max(event["body"], default[1] if default else "")
        views = frame_builds(event["overlay"], builds)
        numbered = "noframenumbering" not in event["options"]
        if not views:  # not in the talk; Beamer still counts it, except for <0>
            counter += numbered and event["overlay"].strip() != "0"
            continue
        number = None
        if numbered:
            counter += 1
            if not appendix:
                number = str(counter)
            elif restarts:
                number = f"A{counter}"
        if "allowframebreaks" in event["options"]:
            countable = False
        title = clean_title(expand_macros(event["title"], macros))
        if title:
            frames.append({
                "title": title, "start": start, "appendix": appendix,
                "overlays": views,
                "semantic_build": views != builds
                or has_semantic_build(event["body"]),
                "number": number if countable else None,
                "unnumbered": not numbered,
            })
    return frames


def remove_command_with_arg(text: str, name: str, nargs: int = 1) -> str:
    """Remove a command and its balanced arguments."""
    for call in reversed(command_calls(text, name, nargs)):
        text = text[:call["start"]] + " " + text[call["end"]:]
    return text


# Notes to the speaker: printed in the script, never spoken.
NOTE_MACROS = ("Cue", "Watch", "BeforeYouStart", "footnote", "marginpar", "TODO")
# Leading arguments that are names or lengths, not words.
SILENT_ARGS = {
    "textcolor": 1, "color": 1, "colorbox": 1, "vspace": 1, "hspace": 1,
    "label": 1, "ref": 1, "hyperlink": 1, "hypertarget": 1, "href": 1,
    "fontsize": 2, "setlength": 2, "setcounter": 2, "addtocounter": 2,
    "rule": 2, "scriptframe": 2, "scriptopening": 1, "Needspace": 1, "needspace": 1, "includegraphics": 1, "url": 1,
}
# Formulas are read aloud in other words; they are left out of the count.
FORMULA_RE = re.compile(
    r"\\begin\s*\{(equation|align|alignat|flalign|gather|multline|eqnarray"
    r"|displaymath|math)(\*?)\}.*?\\end\s*\{\1\2\}"
    r"|(?<!\\)\$\$.*?\$\$|(?<!\\)\$(?:\\.|[^$\\])*\$"
    r"|(?<!\\)\\\(.*?\\\)|(?<!\\)\\\[.*?\\\]", re.S)
# An accent typed as a command: na\"ive, Se\~nor, \c{c}.
ACCENT_RE = re.compile(r"""\\(?:["'`^~=.]\s*|[cvuHkrbd](?=\s*\{)\s*)\{?\\?([A-Za-z])\}?""")
CLICK_RE = re.compile(r"\[\s*Click\s*(\d+)\s*\]|\\Click\s*\{(\d+)\}", re.I)


def drop_notes(body: str, notes: dict[str, int]) -> str:
    """Remove speaker notes; ``notes`` maps a macro to its argument count."""
    for name, nargs in notes.items():
        body = remove_command_with_arg(body, name, nargs)
    return body


def spoken_text(body: str, macros: dict[str, str] | None = None,
                notes: dict[str, int] | None = None) -> str:
    """Reduce a script body to words that are intended to be spoken."""
    text = drop_notes(body, notes or {name: 1 for name in NOTE_MACROS})
    text = CLICK_RE.sub(" ", text)
    # A new paragraph or list item ends a sentence, with or without a stop.
    text = re.sub(r"\n\s*\n|\\item(?![A-Za-z@])", " . ", text)
    text = re.sub(r"\\Pause(?![A-Za-z@])", " ", text, flags=re.I)
    text = re.sub(r"\[\s*(?:pause|beat|breathe)\b[^]]*\]", " ", text, flags=re.I)
    text = expand_macros(text, macros or {})
    text = ACCENT_RE.sub(r"\1", FORMULA_RE.sub(" ", text))
    text = re.sub(r"\\(?:begin|end)\s*\{[^{}]*\}", " ", text)
    for name, nargs in SILENT_ARGS.items():
        text = re.sub(rf"(\\{name})\*?(?:\[[^]]*\])?(?=\s*\{{)", r"\1", text)
        text = remove_command_with_arg(text, name, nargs)
    text = text.replace("{,}", ",").replace(r"\,", " ")      # 9{,}400 is one number
    text = text.replace(r"\&", "and").replace("~", " ").replace("\\ ", " ")
    # Keep arguments of ordinary formatting commands; discard command names.
    text = re.sub(r"\\[A-Za-z@]+\*?(?:\[[^]]*\])?", " ", text)
    text = re.sub(r"[{}]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


# Chinese and Japanese are not written in words.
CJK = "\u3040-\u30ff\u3400-\u9fff"


def word_count(text: str) -> int:
    return len(re.findall(rf"[^\W_{CJK}]+(?:['\u2019-][^\W_{CJK}]+)*",
                          unicodedata.normalize("NFC", text)))


def time_minutes(hint: str) -> float | None:
    """Minutes in a label: "1.5 min", "1:30", "45 sec", "1 min 30 sec", "1m30s".

    In "1.4 min, to 3:10" the clock is where the talk stands after the slide;
    "0:30 to 2:00" is a range, not a length."""
    hint = re.sub(r"(?<![\d\s])\s*\bto\s+\d+:[0-5]\d(?![\d:])", " ", hint)
    clocks = re.findall(r"(?<![\d:])(\d+):([0-5]\d)(?![\d:])", hint)
    if clocks:
        minutes, seconds = clocks[0]
        return int(minutes) + int(seconds) / 60 if len(clocks) == 1 else None
    total, found = 0.0, False
    for unit, share in ((r"min|m\b|m(?=\s*\d+\s*s)", 1), (r"sec|s\b", 60)):
        match = re.search(rf"(?<![\d./:])(\d+(?:\.\d+)?|\.\d+)\s*-?\s*(?:{unit})",
                          hint, re.I)
        if match:
            total, found = total + float(match[1]) / share, True
    return total if found else None


def opening_block(src: str, macros: dict[str, str],
                  notes: dict[str, int]) -> dict[str, Any] | None:
    calls = command_calls(src, "scriptopening", 2)
    if calls:
        hint, body = calls[0]["args"]
        return make_block("Opening", hint, body, calls[0]["start"], "opening",
                          macros, notes)

    # Backward-compatible fallback for older templates.
    match = re.search(r"\\section\*?\{Opening[^}]*\}", src, re.I)
    if not match:
        return None
    end_match = re.search(r"\\section\*?\{Main deck[^}]*\}", src[match.end():], re.I)
    end = match.end() + end_match.start() if end_match else len(src)
    return make_block("Opening", "unlabeled", src[match.end():end],
                      match.start(), "opening", macros, notes)


def qa_start(src: str) -> int:
    # Search only the document body. The official template defines
    # \ScriptAppendix in the preamble and that definition itself contains a
    # literal "Q&A appendix" section; treating either as the split point makes
    # every real main block look conditional.
    document = src.find("\\begin{document}")
    start = document if document >= 0 else 0
    positions = []
    for match in re.finditer(r"\\ScriptAppendix\b", src[start:]):
        absolute = start + match.start()
        prefix = src[max(start, absolute - 60):absolute]
        if re.search(r"\\(?:new|renew|provide)command\s*\{\s*$", prefix):
            continue
        positions.append(absolute)
    if positions:
        return min(positions)
    qsec = re.search(
        r"\\section\*?\{[^}]*Q\s*\\?&\s*A[^}]*\}", src[start:], re.I
    )
    if qsec:
        positions.append(start + qsec.start())
    return min(positions, default=len(src) + 1)


def note_macros(src: str, extra: list[str] | None = None) -> dict[str, int]:
    """Argument counts of the macros that hold notes, from their definitions."""
    notes = {name: 1 for name in (*NOTE_MACROS, *(extra or []))}
    lowered = {name.lower() for name in notes}
    for name, nargs in re.findall(
            r"\\(?:new|renew|provide)command\*?\s*\{?\s*\\([A-Za-z@]+)\s*\}?"
            r"\s*\[(\d)\]", src):
        if name.lower() in lowered:
            notes[name] = int(nargs)
    return notes


def counted_macros(src: str, notes: dict[str, int]) -> list[str]:
    """The script's own macros whose text is counted as speech."""
    body = src.partition(r"\begin{document}")[2] or src
    known = set(notes) | {"Click", "click", "scriptframe", "scriptopening",
                          "Optional", "Memo", "memo"}
    used = []
    for name, nargs in re.findall(
            r"\\(?:new|renew|provide)command\*?\s*\{?\s*\\([A-Za-z@]+)\s*\}?"
            r"\s*\[(\d)\]", src):
        count = len(command_calls(body, name, int(nargs)))
        if name not in known and count >= 3:
            used.append(f"\\{name} ({count}x)")
    return used


def make_block(title: str, hint: str, body: str, start: int, kind: str,
               macros: dict[str, str], notes: dict[str, int],
               number: str | None = None) -> dict[str, Any]:
    text = spoken_text(body, macros, notes)
    optional = " ".join(call["args"][0]
                        for call in command_calls(body, "Optional", 1))
    return {
        "title": clean_title(expand_macros(title, macros)),
        "time": clean_title(hint),
        "minutes_hint": time_minutes(hint), "words": word_count(text),
        "optional_words": word_count(spoken_text(optional, macros, notes)),
        "clicks": [int(m[1] or m[2])
                   for m in CLICK_RE.finditer(drop_notes(body, notes))],
        "body": text, "start": start, "kind": kind, "number": number,
    }


HEADING_LEVELS = {"section": 1, "subsection": 2, "subsubsection": 3}
SLIDE_PREFIX_RE = re.compile(
    r"(?:(?:appendix|backup)\s*[:/-]*\s*)?(?:(?:slide|frame)\s+(A?\d+)|(A\d+))"
    r"\s*(?::|\.(?!\d)|-{1,3}|[–—])\s*(?=\S)", re.I)
CONDITIONAL_HEADING_RE = re.compile(
    r"\b(?:questions?|q\s*&\s*a|appendix|backups?|if asked|cues?)\b", re.I)


def heading_blocks(src: str, frame_keys: set[str], macros: dict[str, str],
                   notes: dict[str, int]
                   ) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Read a script whose blocks are \\section or \\subsection headings.

    A heading starts a block when it reads "Slide 3: Title" or "A2 --- Title",
    or when its text is a frame title. Other headings at that level in the
    main part are blocks too, so a retitled slide is reported and not lost.
    Everything after a heading such as "Likely questions" or "Appendix" is
    conditional.
    """
    offset = max(src.find(r"\begin{document}"), 0)
    headings = []
    for match in re.finditer(r"\\((?:sub){0,2}section)\*?(?![A-Za-z@])", src):
        if match.start() < offset:
            continue
        short = optional(src, match.end())
        parsed = braced(src, short[1] if short else match.end())
        if not parsed:
            continue
        title = clean_title(expand_macros(parsed[0], macros))
        # "Roadmap (after slide 2, no number)": a note about the place.
        title = re.sub(r"\s*\([^()]*\bslide\b[^()]*\)$", "", title, flags=re.I)
        prefix = SLIDE_PREFIX_RE.match(title)
        number = None
        if prefix and title_key(title) not in frame_keys:
            title, number = title[prefix.end():], (prefix[1] or prefix[2]).upper()
        headings.append({"level": HEADING_LEVELS[match[1]], "title": title,
                         "number": number, "start": match.start(),
                         "text": parsed[1],
                         "slide": bool(number) or title_key(title) in frame_keys})
    slides = [h["level"] for h in headings if h["slide"]]
    if not slides:
        return None, []
    block_level = Counter(slides).most_common(1)[0][0]
    opening: dict[str, Any] | None = None
    blocks: list[dict[str, Any]] = []
    kind, bodies = "main", []
    for index, head in enumerate(headings):
        end = (headings[index + 1]["start"] if index + 1 < len(headings)
               else len(src))
        body = src[head["text"]:end].replace(r"\end{document}", " ")
        if not head["slide"]:
            if head["title"].lower().startswith("opening") and not blocks:
                opening = make_block("Opening", "unlabeled", body,
                                     head["start"], "opening", macros, notes)
                continue
            if CONDITIONAL_HEADING_RE.search(head["title"]):
                kind = "qa"
            if kind == "main" and bodies and head["level"] > block_level:
                bodies[-1][-1] += " " + body  # a subheading inside a block
                continue
            if kind == "main" and (not bodies or head["level"] < block_level):
                continue  # "Main deck script", notes before the first slide
        bodies.append([head, kind, body])
    for head, kind, body in bodies:
        block = make_block(head["title"], "unlabeled", body, head["start"],
                           kind, macros, notes, head["number"])
        block["synced"] = head["slide"] or kind == "main"
        if block["synced"] or block["words"]:  # not a bare group heading
            blocks.append(block)
    return opening, blocks


def script_blocks(script_src: str, frame_titles: list[str] | None = None,
                  extra_notes: list[str] | None = None,
                  macros: dict[str, str] | None = None
                  ) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Read \\scriptframe blocks, or headings when the script has none."""
    src = typeset_source(script_src)
    macros = (macros or {}) | zero_arg_macros(src)
    notes = note_macros(src, extra_notes)
    calls = command_calls(src, "scriptframe", 3)
    if not calls:
        opening, blocks = heading_blocks(
            src, {title_key(t) for t in frame_titles or []}, macros, notes)
        if command_calls(src, "scriptopening", 2):
            opening = opening_block(src, macros, notes)
        return opening, blocks
    qpos = qa_start(src)
    blocks = [make_block(*call["args"], call["start"],
                         "qa" if call["start"] > qpos else "main",
                         macros, notes) for call in calls]
    # \Question{asked}{answer} alone has no backup slide, so it is not a "qa" block.
    for question in command_calls(src, "Question", 2):
        at = question["start"]
        if at > qpos and not any(c["start"] < at < c["end"] for c in calls):
            title, answer = question["args"]
            blocks.append(make_block(title, "if asked", answer, at, "question",
                                     macros, notes))
    return opening_block(src, macros, notes), blocks


def occurrences(items: list[dict[str, Any]]) -> dict[tuple[str, int], int]:
    """Index items by (title key, occurrence), since titles may repeat."""
    seen: Counter[str] = Counter()
    result: dict[tuple[str, int], int] = {}
    for index, item in enumerate(items):
        key = title_key(item["title"])
        seen[key] += 1
        result[(key, seen[key])] = index
    return result


NEAR_TITLE = 0.6


def title_similarity(a: str, b: str) -> float:
    """1 for the same words, 0.9 when one title only adds words at the end."""
    a, b = title_key(a), title_key(b)
    if a and b and a != b and (f"{b} ".startswith(f"{a} ")
                               or f"{a} ".startswith(f"{b} ")):
        return 0.9
    return SequenceMatcher(None, a, b).ratio()


def match_blocks(blocks: list[dict[str, Any]], frames: list[dict[str, Any]]
                 ) -> tuple[dict[int, int], list[tuple[int, int]]]:
    """Pair script blocks with frames: same words first, then near titles.

    Returns ``({block: frame}, [(block, frame) near matches])`` as indices.
    """
    where = occurrences(frames)
    pairs = {index: where[key] for key, index in occurrences(blocks).items()
             if key in where}
    near: list[tuple[int, int]] = []
    for index, block in enumerate(blocks):
        if index in pairs:
            continue
        free = [f for f in range(len(frames)) if f not in pairs.values()]
        scored = [(title_similarity(block["title"], frames[f]["title"])
                   + (0.2 if block["number"]
                      and block["number"] == frames[f]["number"] else 0), -f)
                  for f in free]
        if scored and max(scored)[0] >= NEAR_TITLE:
            pairs[index] = -max(scored)[1]
            near.append((index, pairs[index]))
    return pairs, near


def click_base(pairs: list[tuple[dict[str, Any], dict[str, Any]]]) -> int:
    """1 when the script counts key presses, 2 when it names the build."""
    score = {1: 0, 2: 0}
    for block, frame in pairs:
        for base in score:
            score[base] += block["clicks"] == list(
                range(base, base + frame["overlays"] - 1)) != []
    if score[1] != score[2]:
        return 1 if score[1] > score[2] else 2
    marks = [click for block, _ in pairs for click in block["clicks"]]
    return 1 if marks and min(marks) <= 1 else 2


def frame_range(frames: list[dict[str, Any]], spec: str) -> list[dict[str, Any]]:
    """Frames from FIRST to LAST; each end is a slide number, a title or empty."""
    first, dots, last = spec.partition("..")
    if not dots:
        raise ValueError("--frames needs FIRST..LAST")

    def locate(end: str, default: int) -> int:
        if not end.strip():
            return default
        for index, frame in enumerate(frames):
            if end.strip() == frame["number"] \
                    or title_key(end) == title_key(frame["title"]):
                return index
        raise ValueError(f"--frames: no main-deck frame {end.strip()!r}")

    low, high = locate(first, 0), locate(last, len(frames) - 1)
    if low > high:
        raise ValueError("--frames: FIRST comes after LAST")
    return frames[low:high + 1]


# "slide 7", "A3", each optionally followed by the quoted title it points to.
SLIDE_REF_RE = re.compile(
    r"(?<![\w-])(?:slides?[~\s]+(?P<main>\d+)|(?P<backup>A\d+))(?![\w-])"
    r"(?:\s*[,:(—–-]*\s*(?:``|[\"“])(?P<title>[^\"”']{4,}?)(?:''|[\"”]))?", re.I)
# "Table A3" and "Proposition A1" are the paper's numbering, not the deck's.
PAPER_LABEL_RE = re.compile(
    r"(?:tables?|figures?|figs?\.?|panels?|propositions?|lemmas?|equations?|eqs?\.?"
    r"|sections?|appendix|assumptions?|theorems?|columns?)[~\s]*$", re.I)


def stale_slide_numbers(text: str, frames: list[dict[str, Any]]) -> list[str]:
    """Slide numbers quoted in ``text`` that no longer fit the deck.

    Reports a number the deck does not have, and a number whose quoted title
    belongs to another slide.
    """
    titles = {f["number"]: f["title"] for f in frames if f["number"]}
    unknown = [f["appendix"] for f in frames
               if f["number"] is None and not f["unnumbered"]]
    if False in unknown:
        return []  # the source does not settle the main slide numbers
    last_main = max([int(n) for n in titles if n.isdigit()], default=0)
    has_backup = any(number.startswith("A") for number in titles)
    problems = []
    for match in SLIDE_REF_RE.finditer(text):
        number = match["main"] or match["backup"].upper()
        if match["backup"] and (not has_backup or PAPER_LABEL_RE.search(
                text[max(0, match.start() - 20):match.start()])):
            continue
        if match["main"] and unknown and int(number) > last_main:
            continue  # a backup slide in a deck that numbers straight through
        label = f"slide {number}" if match["main"] else number
        quoted = clean_title(match["title"] or "")
        best = max(titles, key=lambda n: title_similarity(quoted, titles[n])) \
            if quoted else None
        if best and title_similarity(quoted, titles[best]) < NEAR_TITLE:
            best = None
        if best and best != number:
            problems.append(f"{label} {quoted!r} is now {best}")
        elif number not in titles:
            problems.append(f"{label} does not exist")
        elif quoted and not best:
            problems.append(f"{label} is now {titles[number]!r}, not {quoted!r}")
    return list(dict.fromkeys(problems))


ONES = {word: value for value, word in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve "
    "thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {word: 10 * value for value, word in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
NUMBER_WORD = "(?:" + "|".join([*TENS, *reversed(ONES), "hundred"]) + ")"
SPOKEN_NUMBER_RE = re.compile(
    r"(?<![\w.])\d+(?:,\d{3})*(?:\.\d+)?"
    rf"|\b{NUMBER_WORD}(?:[ -]{NUMBER_WORD})*(?: point(?: {NUMBER_WORD})+"
    r"|(?=\s+(?:percent|percentage|basis)\b))", re.I)


def spoken_numbers(text: str) -> list[tuple[str, float, int]]:
    """Numbers said aloud as (words, value, decimals).

    Digits always count; number words count before "percent", "percentage
    points" or "basis points", and around "point" ("two point zero six").
    """
    def value(words: list[str]) -> int:
        total = 0
        for word in words:
            total = (max(total, 1) * 100 if word == "hundred"
                     else total + ONES.get(word, TENS.get(word, 0)))
        return total

    numbers = []
    for match in SPOKEN_NUMBER_RE.finditer(text):
        said = match[0]
        if said[0].isdigit():
            digits = said.replace(",", "")
        else:
            whole, _, decimals = re.sub(r"[-\s]+", " ", said.lower()).partition(
                " point ")
            digits = str(value(whole.split()))
            if decimals:
                digits += "." + "".join(str(value([w])) for w in decimals.split())
        numbers.append((said, float(digits), len(digits.partition(".")[2])))
    return numbers


def unseen_numbers(text: str, shown: set[float]) -> list[str]:
    """Spoken numbers that no slide shows, allowing for rounding."""
    return [said for said, value, decimals in spoken_numbers(text)
            if not any(abs(x * scale - value) <= 0.5 * 10 ** -decimals + 1e-9
                       for x in shown for scale in (1, 100))]


def pdf_numbers(pdf: Path) -> set[float] | None:
    """Every number in the text of the compiled deck, also inside its figures,
    but not the slide counter; None without PyMuPDF.

    Some math fonts give out a decimal point as ":" or an unknown sign and a
    comma as ";", so "4:31%" also counts as 4.31. ValueError or RuntimeError
    when the PDF cannot be read.
    """
    pymupdf = load_pymupdf(needed=False)
    if pymupdf is None:
        return None
    pymupdf.TOOLS.mupdf_display_errors(False)     # they go to stdout, into the --json
    # These two need PyMuPDF, and this script does not.
    from check_numbers import decimal_style, view_text, with_points
    from compare_decks import decimal_points, read_deck
    text = "\n".join(part for slide in read_deck(str(pdf))[1] for part in (
        *(view_text(view + slide.footer) for view in slide.views), *slide.inside))
    text = with_points(text, bool(decimal_style(text)[0]))
    return {float(n.replace(",", "")) for n in re.findall(
        r"(?<![\w.])\.\d+|\d+(?:,\d{3})*(?:\.\d+)?", f"{text} {decimal_points(text)}")}


def local_packages(src: str, folder: Path) -> str:
    """Read .sty files kept beside the deck; they may define its numbers."""
    names = [name.strip() for group in re.findall(
        r"\\(?:usepackage|RequirePackage)\s*(?:\[[^]]*\])?\s*\{([^{}]+)\}", src)
        for name in group.split(",")]
    return "\n".join(tex_tree(folder / f"{name}.sty") for name in names)


# --- the speaker's own sentences ---------------------------------------------

OWN_MIN_WORDS = 6      # shorter sentences ("Thank you.") prove nothing
OWN_SHARE = 0.6        # of the words, in the speaker's order
OWN_PIECE = 40         # words; a transcript without full stops is read in such pieces


def no_slide(title: str) -> bool:
    """A heading of questions or backups; "Research question" is a slide."""
    slide = r"(?i)\bresearch questions\b|\bquestion\b(?!\s*(?:\d|\\?&|period|time|session)|[\s-]+and[\s-]+answer)"
    return bool(CONDITIONAL_HEADING_RE.search(re.sub(slide, " ", title)))


def spoken_parts(path: Path, planned: bool, notes: list[str]) -> list[tuple[str, str]]:
    """(block title, its words). ``planned``: without questions and backups."""
    if path.suffix.lower() not in (".tex", ".ltx"):
        text = re.split(r"(?m)^(?:#+|=+)[ \t]+(.*)$", "# \n" + path.read_text(encoding="utf-8"))
        parts = list(zip(text[1::2], text[2::2]))           # Markdown headings
        return parts[:next((i for i, (title, _) in enumerate(parts) if planned
                            and no_slide(title)), None)]
    src = read_source(path).text
    body = src.partition(r"\begin{document}")[2] or src
    if planned:         # without the deck, every heading that is no question is a slide
        titles = [clean_title(call["args"][0])
                  for name in HEADING_LEVELS for call in command_calls(src, name)]
        opening, blocks = script_blocks(
            src, [t for t in titles if not no_slide(t)], notes)
        found = [(b["title"], b["body"]) for b in (opening, *blocks)
                 if b and b["kind"] in ("opening", "main")]
        if found:
            return found
        body = body[:qa_start(body)]
    # An unfinished sentence ends with its block.
    body = re.sub(r"(?=\\(?:scriptframe|scriptopening|ScriptAppendix|(?:sub){0,2}section)(?![A-Za-z@]))", "\n\n", body)
    for name in HEADING_LEVELS:
        body = remove_command_with_arg(body, name)
    return [("", spoken_text(body, zero_arg_macros(src), note_macros(src, notes)))]


def long_sentences(text: str, least: int = OWN_MIN_WORDS) -> list[tuple[str, list[str]]]:
    """(sentence, its words) without times such as [12:30], click marks and numbers. In
    Chinese and Japanese each character counts as a word."""
    text = re.sub(r"(?i)\[\s*(?:click|pause|beat|breathe)\b[^]]*\]"
                  r"|\[?\b\d{1,2}(?::\d\d){1,2}(?:[.,]\d+)?\b\]?(?:\s*-->)?", " ", text)
    found = []
    for sentence in re.split(r"(?<=[.!?])[\"'\u201d\u2019)\]]*\s+|(?<=[\u3002\uff01\uff1f])",
                             re.sub(r"\s+", " ", text)):
        words = re.findall(rf"[{CJK}]|[^\W\d_{CJK}]+(?:'[^\W\d_{CJK}]+)*",
                           unicodedata.normalize("NFC", sentence).lower().replace("\u2019", "'"))
        if len(words) >= least:
            found.append((sentence.strip(), words))
    return found


def to_learn(script: Path, notes: list[str]) -> list[tuple[str, list[str]]]:
    """The sentences marked to be learned word for word: \\Memo, or a macro made with \\hl
    whose name does not say that it marks open work."""
    if script.suffix.lower() not in (".tex", ".ltx"):
        return []
    src = read_source(script).text
    marks = ({"Memo", "memo"} | {
        m[1] for m in re.finditer(r"\\(?:re)?newcommand\*?\{?\\(\w+)\}?\[1\]\{\\hl\{", src)
        if not re.search(r"(?i)todo|note|fix|check|new|chang|ask|open", m[1])}) - note_macros(src, notes).keys()
    body, macros = src.partition(r"\begin{document}")[2] or src, zero_arg_macros(src)
    return [found for name in sorted(marks) for call in command_calls(body, name)
            for found in long_sentences(spoken_text(call["args"][0], macros), 1)]


def since(script: Path, old: Path, notes: list[str]) -> int:
    """Which sentences of an earlier script are gone or reworded, and which lines to learn are new."""
    number_words = ONES.keys() | TENS.keys() | {"hundred", "thousand", "point"}

    def without_numbers(words: list[str]) -> tuple[str, ...]:
        return tuple(w for w in words if w not in number_words)

    def sentences(path: Path) -> list[tuple[str, str, tuple[str, ...]]]:
        places = {without_numbers(words): title for title, text in spoken_parts(path, True, notes)
                  for _, words in long_sentences(text)}
        return [(places.get(key := without_numbers(words), "questions, backups"), sentence, key)
                for _, text in spoken_parts(path, False, notes) for sentence, words in long_sentences(text)]

    was, now = sentences(old), sentences(script)
    if not was or not now:
        print(f"error: no sentence of {OWN_MIN_WORDS} words or more in {script if was else old}", file=sys.stderr)
        return 2
    before, after = {words for *_, words in was}, {words for *_, words in now}
    fresh, changed, gone, left = [x for x in now if x[2] not in before], [], [], []
    talk = {words for title, _, words in now if title != "questions, backups"}
    was = list({words: (title, sentence, words) for title, sentence, words in reversed(was)}.values())[::-1]
    for title, sentence, words in was:
        if words in after:
            if title != "questions, backups" and words not in talk:
                left.append(f"  {title[:40] + ': ' if title else ''}{sentence}")
            continue
        near = [(SequenceMatcher(None, words, new, autojunk=False).ratio() - .15 * (there != title),
                 s + " (now only under questions or backups)" * (there == "questions, backups" != title))
                for there, s, new in fresh if 2 * len(set(words) & set(new)) > .5 * (len(set(words)) + len(set(new)))]
        share, new = max(near, default=(0, ""))
        where = title[:40] + ": " if title else ""
        if share > .5:                       # on another slide only if it is much alike
            changed.append(f"  {where}{sentence}\n      now: {new}")
        else:
            gone.append(f"  {where}{sentence}")
    print(f"{len(was) - len(changed) - len(gone)} of {len(was)} sentences of {old.name} (from {OWN_MIN_WORDS} words up) "
          "stand word for word, numbers aside, "
          f"{len(changed)} are reworded, {len(gone)} are gone" + (
              ". Put back each one that no new slide, number or note changes, and tell the speaker the others:"
              if changed or gone else "."))
    for name, lines in (("Reworded:", changed), ("Gone:", gone), ("Now only under questions or backups:", left)):
        print(*([name, *lines] if lines else []), sep="\n", end="\n" if lines else "")
    learned = {without_numbers(words) for _, words in to_learn(old, notes)}
    new = [sentence for sentence, words in to_learn(script, notes) if without_numbers(words) not in learned]
    if new:
        print(f"New lines to learn by heart: {len(new)}; marked in {old.name}: {len(learned)}")
        print(*(f"  {sentence}" for sentence in new), sep="\n")
    return 0


def own_words(script: Path, sources: list[Path], notes: list[str]) -> int:
    """Count the sentences that come from the speaker and list the others."""
    pieces = [words[i:i + OWN_PIECE] for path in sources for _, text in spoken_parts(path, False, notes)
              for _, words in long_sentences(text)
              for i in range(0, max(len(words) - OWN_PIECE // 2, 1), OWN_PIECE // 2)]
    known = [(set(piece), SequenceMatcher(b=piece, autojunk=False)) for piece in pieces]

    def said(words: list[str]) -> bool:
        need = math.ceil(OWN_SHARE * len(words))
        for bag, matcher in known:
            if sum(word in bag for word in words) < need:
                continue
            matcher.set_seq1(words)
            at = [m.b + k for m in matcher.get_matching_blocks() for k in range(m.size)]
            if any(b - a < 1.5 * len(words) for a, b in zip(at, at[need - 1:])):
                return True        # close together, not scattered over a long piece
        return False

    checked = [(title, sentence, said(words)) for title, text in spoken_parts(script, True, notes)
               for sentence, words in long_sentences(text)]
    if not known or not checked:
        empty = script if known else ", ".join(map(str, sources))
        print(f"error: no sentence of {OWN_MIN_WORDS} words or more in {empty}", file=sys.stderr)
        return 2
    others = [(title, sentence) for title, sentence, own in checked if not own]
    learned = [(sentence, words) for sentence, words in to_learn(script, notes) if len(words) >= OWN_MIN_WORDS]
    new = [sentence for sentence, words in learned if not said(words)]
    if new:
        print(f"To learn by heart, but not in the speaker's words ({len(new)} of {len(learned)}); take what they "
              "said on that slide:")
        print(*(f"  {sentence[:160]}" for sentence in new), sep="\n")
    print(f"{len(checked) - len(others)} of {len(checked)} sentences come from the speaker"
          + (". The others, each of which needs a reason:" if others else "."))
    for title, sentence in others:
        print(f"  {title[:40] + ': ' if title else ''}{sentence[:160]}")
    says = {value for _, text in spoken_parts(script, True, notes) for _, value, _ in spoken_numbers(text)}
    parts = [spoken_parts(path, True, notes) for path in sources]
    gone = dict.fromkeys(number for part in parts for title, text in part
                         if title or len(part) == 1               # not the head of a transcript
                         for sentence, _ in long_sentences(text)          # without its time marks
                         for number, value, decimals in spoken_numbers(sentence)
                         if (value > 3 or decimals) and value not in says)
    if gone:
        print(f"Numbers of the source that the script no longer says: {', '.join(gone)}. Say what was dropped.")
    return 0


def own_main() -> int:
    """``--own`` and ``--was`` need neither the deck nor a clock."""
    ap = argparse.ArgumentParser(usage="check_script.py script.tex --own SOURCE [SOURCE ...] | "
                                 "--was OLD_SCRIPT  [--ignore-macro NAME]")
    ap.add_argument("script", type=Path)
    against = ap.add_mutually_exclusive_group(required=True)
    against.add_argument("--own", type=Path, nargs="+", metavar="SOURCE")
    against.add_argument("--was", type=Path, metavar="OLD_SCRIPT")
    ap.add_argument("--ignore-macro", action="append", default=[], metavar="NAME")
    args = ap.parse_args()
    try:
        for path in (args.script, *(args.own or [args.was])):
            path.stat()        # read_source passes over a file that is missing
        return since(args.script, args.was, args.ignore_macro) if args.was else \
            own_words(args.script, args.own, args.ignore_macro)
    except OSError as exc:
        print(f"error: cannot read {exc.filename}: {exc.strerror}", file=sys.stderr)
    except UnicodeDecodeError:
        print("error: --own and --was read plain text in UTF-8; save the script and each "
              "source as .txt, .md or .tex", file=sys.stderr)
    return 2


def main() -> int:
    if any(arg.partition("=")[0] in ("--own", "--was") for arg in sys.argv[1:]) \
            and not {"-h", "--help"} & set(sys.argv):
        return own_main()
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script", type=Path)
    ap.add_argument("--deck", type=Path, required=True)
    clock = ap.add_mutually_exclusive_group(required=True)
    clock.add_argument(
        "--slot-minutes", type=float,
        help="total session length, including the question period")
    clock.add_argument(
        "--speaking-minutes", type=float,
        help="explicit prepared-speaking allocation; Q&A is outside this clock")
    ap.add_argument(
        "--genre", choices=sorted(SPEECH_SHARE), default="conference",
        help=("talk genre for a --slot-minutes clock: conference 75-80%% "
              "speech, seminar/job-talk 60-70%%, discussant at most 80%% "
              "(default conference)"))
    ap.add_argument(
        "--wpm", type=float, default=None,
        help="speaking pace in words per minute (default 135); use the "
             "speaker's timed rehearsal rate")
    ap.add_argument(
        "--deck-pdf", type=Path,
        help="compiled deck, for the prompt on spoken numbers no slide shows "
             "(default: build/<deck>.pdf, else <deck>.pdf beside the source, "
             "when newer than the source)")
    ap.add_argument(
        "--frames", metavar="FIRST..LAST",
        help="the script covers only these main slides; each end is a slide "
             "number or a frame title, and may be left out")
    ap.add_argument(
        "--ignore-macro", action="append", default=[], metavar="NAME",
        help="a script macro that holds notes, not speech (repeatable); "
             + ", ".join(NOTE_MACROS) + " are always left out")
    ap.add_argument(
        "--qa-sheet", action="append", default=[], type=Path, metavar="FILE",
        help="another file (.tex, .md, .txt) whose quoted slide numbers are "
             "checked against the deck (repeatable)")
    ap.add_argument(
        "--waive", action="append", default=[], metavar="NAME[,NAME...]",
        help="report this finding without failing (repeatable): "
             + ", ".join(WAIVABLE) + ". The same as a '%% econ-slides: waive "
             "NAME -- reason' comment in the script")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    args.waive = [name for value in args.waive for name in waiver_names(value)]
    unknown = sorted(set(args.waive) - set(WAIVABLE))
    if unknown:
        ap.error(f"--waive {', '.join(unknown)}: the names are "
                 + ", ".join(WAIVABLE))
    if args.slot_minutes is not None and args.slot_minutes <= 0:
        ap.error("--slot-minutes must be positive")
    if args.speaking_minutes is not None and args.speaking_minutes <= 0:
        ap.error("--speaking-minutes must be positive")
    measured_pace = args.wpm is not None
    if not measured_pace:
        args.wpm = 135.0
    if args.wpm <= 0:
        ap.error("--wpm must be positive")

    for path in (args.script, args.deck, *args.qa_sheet,
                 *([args.deck_pdf] if args.deck_pdf else [])):
        if not path.is_file():
            print(f"error: {path} not found", file=sys.stderr)
            return 2

    deck = read_source(args.deck)
    deck_src = deck.text
    macros = zero_arg_macros(local_packages(deck_src, args.deck.resolve().parent)
                             + "\n" + deck_src)
    frames = deck_frames(deck_src, macros)
    script_src, waivers = take_waivers(read_source(
        args.script, lambda src: typeset_source(mark_waivers(src))).text)
    opening, blocks = script_blocks(script_src, [f["title"] for f in frames],
                                    args.ignore_macro, macros)
    if opening is None and not blocks:
        words = word_count(spoken_text(
            script_src.partition(r"\begin{document}")[2] or script_src, macros,
            note_macros(script_src, args.ignore_macro)))
        message = (
            "script format not recognised, so nothing was checked. Blocks can be "
            "\\scriptframe{Title}{1.5 min}{...} or headings such as "
            "\\subsection*{Slide 3: Title}; a heading with the frame title "
            f"alone also works. The file has about {words} words = "
            f"{words / args.wpm:.1f} min at {args.wpm:g} wpm")
        if args.json:
            print(json.dumps({"skill_version": skill_version(),
                              "error": "script-format", "detail": message},
                             indent=2))
        else:
            print(f"error: {message}", file=sys.stderr)
        return 2

    counted = counted_macros(script_src, note_macros(script_src, args.ignore_macro))
    main_frames = [f for f in frames if not f["appendix"]]
    if args.frames:
        try:
            main_frames = frame_range(main_frames, args.frames)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
    backup_frames = [f for f in frames if f not in main_frames]
    main_blocks = [b for b in blocks if b["kind"] == "main"]
    qa_blocks = [b for b in blocks if b["kind"] in ("qa", "question")]
    findings: list[str] = []
    warnings: list[str] = []

    def named(frame: dict[str, Any]) -> str:
        number = f"slide {frame['number']} " if frame["number"] else ""
        return f"{number}{frame['title']!r}"

    pairs, near = match_blocks(main_blocks, main_frames)
    matched = [(main_blocks[b], main_frames[f]) for b, f in sorted(pairs.items())]
    qa_synced = [b for b in qa_blocks if b["kind"] == "qa" and b.get("synced", True)]
    qa_pairs, qa_near = match_blocks(qa_synced, backup_frames)
    matched += [(qa_synced[b], backup_frames[f])
                for b, f in sorted(qa_pairs.items())]

    scripted = {title_key(b["title"]) for b in main_blocks}
    unscripted = [f for i, f in enumerate(main_frames) if i not in pairs.values()]
    main_keys = {title_key(f["title"]) for f in main_frames}
    for problems, text in (
            ([repr(b["title"]) for i, b in enumerate(main_blocks) if i not in pairs],
             "script blocks with no main-deck frame"),
            ([named(f) for f in unscripted if title_key(f["title"]) not in scripted],
             "main-deck frames with no script block"),
            ([repr(b["title"]) for i, b in enumerate(qa_synced)
              if i not in qa_pairs and title_key(b["title"]) not in main_keys],
             "Q&A blocks with no backup frame")):
        if problems:
            findings.append(f"[title-sync] {text}: " + "; ".join(problems))
    order = [frame for _, frame in sorted(pairs.items())]
    if order != sorted(order):
        findings.append("[title-sync] main script blocks are not in deck order")
    repeated = [named(f) for f in unscripted if title_key(f["title"]) in scripted]
    if repeated:
        warnings.append("[title-sync] repeated titles, one script block: "
                        + "; ".join(repeated))
    retitled = [
        f"{pool[b]['title']!r} -> {named(targets[f])}"
        for pool, targets, found in ((main_blocks, main_frames, near),
                                     (qa_synced, backup_frames, qa_near))
        for b, f in found
        # A title built from a macro with arguments cannot be compared.
        if not re.search(r"\\[A-Za-z]", pool[b]["title"] + targets[f]["title"])]
    if retitled:
        warnings.append("[title-sync] read as the slide with the nearest title; "
                        "update the script: " + "; ".join(retitled))

    moved = [f"{block['number']} {block['title']!r} is now {frame['number']}"
             for block, frame in matched if block["number"] and frame["number"]
             and block["number"] != frame["number"]]
    for path, text in [(args.script, script_src)] + [
            (path, path.read_text(encoding="utf-8", errors="replace"))
            for path in args.qa_sheet]:
        problems = stale_slide_numbers(text, frames)
        if path == args.script:
            problems = list(dict.fromkeys(moved + problems))
        if problems:
            warnings.append(f"[slide-number] {path.name}: " + "; ".join(problems))

    review_lo, review_hi = OPENING_REVIEW.get(args.genre, OPENING_REVIEW_DEFAULT)
    whole_talk = main_frames[:1] == frames[:1]
    if opening is None and whole_talk:
        warnings.append("[opening] no opening for the title slide found; use "
                        "\\scriptopening or a heading that starts with Opening")
    elif opening and not review_lo <= opening["words"] <= review_hi:
        warnings.append(f"[word-budget] opening: {opening['words']} words "
                        f"(usual range {review_lo}--{review_hi}); the title slide "
                        "is up for well under a minute")

    base = click_base(matched)
    marked = any(block["clicks"] for block in blocks)
    unmarked = [f["number"] or f["title"] for b, f in matched
                if f["semantic_build"] and f["overlays"] > 1]
    if unmarked and not marked:
        warnings.append("[click-sync] the script has no click marks; slides that "
                        "build: " + ", ".join(unmarked))
    for block, frame in matched if marked else []:
        presses = frame["overlays"] - 1
        expected = list(range(base, base + presses))
        clicks, title = block["clicks"], block["title"]
        if clicks == expected or not (clicks or frame["semantic_build"]):
            continue
        if frame["semantic_build"] and presses:
            findings.append(
                f"[click-sync] {title!r}: semantic builds require clicks "
                f"{expected}, found {clicks}")
        elif not set(clicks) <= set(expected) or clicks != sorted(set(clicks)):
            findings.append(
                f"[click-sync] {title!r}: clicks {clicks}, but key presses "
                f"needed: {presses}")

    flagged: dict[str, list[str]] = {}
    planned_items = ([opening] if opening else []) + main_blocks
    for item in planned_items:
        title, words = item["title"], item["words"]
        if words > ROADMAP_REVIEW_MAX and re.match(
                r"roadmap|outline|agenda|plan of the talk", title, re.I):
            warnings.append(f"[word-budget] {title!r}: {words} words; a list of "
                            "what comes next teaches nothing yet, so 10 to 20 "
                            "seconds are enough")
        elif item["kind"] == "main" and item["minutes_hint"] is None and not (
                MAIN_UNTIMED_REVIEW_MIN <= words <= MAIN_UNTIMED_REVIEW_MAX):
            warnings.append(
                f"[word-budget] {title!r}: {words} words without a minute "
                "budget; review the delivery load rather than padding or "
                "trimming to a fixed target")
        if item["kind"] == "main" and item["minutes_hint"] is not None:
            spoken_minutes = words / args.wpm
            tolerance = max(TIMED_BLOCK_TOLERANCE_MINUTES,
                            item["minutes_hint"] * TIMED_BLOCK_TOLERANCE_SHARE)
            if abs(item["minutes_hint"] - spoken_minutes) > tolerance:
                warnings.append(
                    f"[time-label] {title!r}: {item['time']} versus "
                    f"{spoken_minutes:.1f} min at {args.wpm:g} wpm; "
                    "rehearse, relabel, or redistribute substantive content")
        for phrase in banned_phrases(item["body"]):
            flagged.setdefault(phrase, []).append(title)
        for sentence in re.split(r"[.!?](?=\s|$)", item["body"]):
            count = word_count(sentence)
            if count > LONG_SENTENCE_WORDS:
                start = " ".join(sentence.split()[:6])
                warnings.append(f"[oral-tells] {title!r}: {count}-word sentence "
                                f"({start!r} ...); split it for the ear")
                break
    if flagged:
        warnings.append(
            "[oral-tells] stock phrases sound read, not spoken; replace them "
            "where an assistant wrote them, keep the speaker's own: " + "; ".join(
                f"{phrase!r} in {', '.join(map(repr, titles))}"
                for phrase, titles in flagged.items()))
    crowded = [f"{b['title']!r} {n}" for b in main_blocks
               if (n := sum(1 for _, value, decimals in spoken_numbers(b["body"])
                            if decimals or value < 1000)) > SPOKEN_NUMBERS_MAX]
    if crowded:
        warnings.append("[oral-tells] many spoken numbers: " + ", ".join(crowded)
                        + "; say the headline number and one comparison, and "
                        "leave the rest on the slide")
    deck_pdf = args.deck_pdf
    if deck_pdf is None:
        folder, changed = args.deck.resolve().parent, max(
            path.stat().st_mtime for path in deck.files)
        deck_pdf = next((pdf for pdf in (folder / "build" / f"{args.deck.stem}.pdf",
                                         folder / f"{args.deck.stem}.pdf")
                         if pdf.is_file() and pdf.stat().st_mtime >= changed), None)
    try:
        shown = pdf_numbers(deck_pdf) if deck_pdf else None
    except (RuntimeError, ValueError) as exc:
        if args.deck_pdf:
            print(f"error: cannot read {deck_pdf}: {exc}", file=sys.stderr)
            return 2
        shown = None  # a broken file in the build folder is not the script's
    if shown is None and args.deck_pdf:
        warnings.append("[unseen-number] not checked: this Python has no PyMuPDF")
    if shown is not None:
        from check_numbers import decimal_style, with_points
        comma = bool(decimal_style("\n".join(b["body"] for b in planned_items))[0])
        as_said = str.maketrans(".,", ",.") if comma else {}
        unseen = [f"{', '.join(n.translate(as_said) for n in dict.fromkeys(said))} "
                  f"in {b['title']!r}" for b in planned_items
                  if (said := unseen_numbers(with_points(b["body"], comma), shown))]
        if unseen:
            warnings.append(f"[unseen-number] not in the text of {deck_pdf.name}: "
                            + "; ".join(unseen) + "; look at the page image first (a "
                            "font may hide a digit or the decimal point), then update "
                            "a stale number, show it, or say where it comes from")
    uncounted = sum(len(re.findall(f"[{CJK}]", b["body"])) for b in planned_items)
    if uncounted:
        warnings.append(
            f"[word-budget] {uncounted} Chinese or Japanese characters are not "
            "counted, so the minutes below leave them out; time a rehearsal")
    timed = [b for b in main_blocks if b["minutes_hint"] is not None]
    if timed and len(timed) < len(main_blocks):
        warnings.append("[time-label] no numeric minute budget for " + ", ".join(
            repr(b["title"]) for b in main_blocks if b["minutes_hint"] is None))

    planned_words = sum(item["words"] for item in planned_items)
    optional_words = sum(item["optional_words"] for item in planned_items)
    qa_words = sum(item["words"] for item in qa_blocks)
    talking_minutes = planned_words / args.wpm
    required_minutes = (planned_words - optional_words) / args.wpm
    if args.slot_minutes is not None:
        timing_mode = "total-session"
        share_lo, share_hi = SPEECH_SHARE[args.genre]
        lower, upper = args.slot_minutes * share_lo, args.slot_minutes * share_hi
        qa_lower = args.slot_minutes - upper
        qa_upper = args.slot_minutes - lower
        window = (f"{lower:.1f}--{upper:.1f}" if share_lo
                  else f"at most {upper:.1f}")
        if required_minutes > upper:
            findings.append(
                f"[total-time] {required_minutes:.1f} min of planned speech at "
                f"{args.wpm:g} wpm overruns the {args.genre} window for a "
                f"{args.slot_minutes:g}-min total session ({window} min, "
                f"leaving at least {qa_lower:.1f} min for questions); cut "
                "scope, never speed up, or pass --speaking-minutes if the "
                "program states the speaking time")
        elif talking_minutes < lower * SPEAKING_PLAN_SHARE:
            shortfall = lower - talking_minutes
            if shortfall > max(EARLY_END_MINUTES, args.slot_minutes * EARLY_END_SHARE):
                advice = ("well short of the slot: time a rehearsal first, then "
                          "decide whether the paper has more that this room needs")
            else:
                advice = ("ending a little early is fine, so decide on scope "
                          "rather than add filler")
            warnings.append(
                f"[total-time] {talking_minutes:.1f} min of planned speech at "
                f"{args.wpm:g} wpm ends {shortfall:.1f} min before the "
                f"{args.genre} window ({window} min of "
                f"{args.slot_minutes:g}); {advice}")
    else:
        timing_mode = "speaking-time"
        lower, upper = 0.0, args.speaking_minutes
        qa_lower = qa_upper = None
        if required_minutes > upper:
            findings.append(
                f"[total-time] {required_minutes:.1f} min of planned speech "
                f"exceeds the explicit {upper:g}-min speaking allocation; Q&A "
                "is outside this clock")
        elif not measured_pace and required_minutes > upper * SPEAKING_PLAN_SHARE:
            warnings.append(
                f"[total-time] {required_minutes:.1f} min fills "
                f"{required_minutes / upper:.0%} of the {upper:g}-min "
                "allocation at the default pace; time one run and pass "
                "--wpm before you trust this")
    if talking_minutes > upper >= required_minutes:
        warnings.append(
            f"[total-time] {talking_minutes:.1f} min with the optional passages "
            f"and {required_minutes:.1f} without; the talk fits {upper:.1f} min "
            "only if they are skipped")

    hinted = [item["minutes_hint"] for item in planned_items]
    hinted_total = sum(value for value in hinted if value is not None)
    if hinted and all(value is not None for value in hinted):
        if args.slot_minutes is not None:
            # Only an overrun matters; a short plan is a scope decision.
            if hinted_total > upper:
                warnings.append(
                    f"[time-label] declared main budgets sum to {hinted_total:.1f} min, "
                    f"above the {args.genre} window ceiling of {upper:.1f} min")
        elif hinted_total > upper:
            warnings.append(
                f"[time-label] declared main budgets sum to {hinted_total:.1f} min; "
                f"explicit speaking allocation is {upper:.1f} min")
        if abs(hinted_total - talking_minutes) > max(1.0, talking_minutes * 0.30):
            warnings.append(
                f"[time-label] declared {hinted_total:.1f} min versus "
                f"{talking_minutes:.1f} min at {args.wpm:g} wpm")

    slide_numbers = {id(block): frame["number"] for block, frame in matched}
    cumulative_words = 0
    block_report: list[dict[str, Any]] = []
    for item in planned_items:
        cumulative_words += item["words"]
        block_report.append({
            "title": item["title"], "kind": item["kind"],
            "slide": slide_numbers.get(id(item)),
            "words": item["words"], "time_hint": item["time"],
            "cumulative_minutes": round(cumulative_words / args.wpm, 1),
        })

    names = set(args.waive) | {name for item in waivers for name in item["names"]}
    useless = sorted(names - set(WAIVABLE))
    if useless:
        warnings.append("[waive] nothing to waive under " + ", ".join(useless)
                        + "; the names are " + ", ".join(WAIVABLE))
    waived = [item for item in findings + warnings
              if item[1:].split("]")[0] in names & set(WAIVABLE)]
    findings = [item for item in findings if item not in waived]
    warnings = [item for item in warnings if item not in waived]

    result = {
        "skill_version": skill_version(),
        "main_blocks": len(main_blocks),
        "qa_blocks": len(qa_blocks),
        "planned_words": planned_words,
        "optional_words": optional_words,
        "qa_words": qa_words,
        "talking_minutes": round(talking_minutes, 1),
        "declared_minutes": round(hinted_total, 1),
        "timing_mode": timing_mode,
        "genre": args.genre if args.slot_minutes is not None else None,
        "wpm": args.wpm,
        "speech_window_minutes": ([round(lower, 1), round(upper, 1)]
                                  if args.slot_minutes is not None else None),
        "slot_minutes": args.slot_minutes,
        "speaking_minutes": args.speaking_minutes,
        "qa_minutes": ([round(qa_lower, 1),
                        round(qa_upper, 1) if lower else None]
                       if qa_lower is not None else None),
        "unused_speaking_minutes": (
            round(max(0.0, args.speaking_minutes - talking_minutes), 1)
            if args.speaking_minutes is not None else None),
        "blocks": block_report,
        "findings": findings,
        "warnings": warnings,
        "waived": waived,
        "counted_macros": counted,
        "deck_pdf": str(deck_pdf) if shown is not None else None,
        "slides": [{"number": f["number"], "title": f["title"],
                    "builds": f["overlays"]} for f in frames],
    }
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        if args.slot_minutes is not None:
            reserve = (f"{qa_lower:.1f}--{qa_upper:.1f}" if lower
                       else f"at least {qa_lower:.1f}")
            clock_summary = (
                f"{args.genre} window {window} min, Q&A reserve "
                f"{reserve} min of the {args.slot_minutes:g}-min session")
        else:
            clock_summary = (
                f"explicit speaking allocation {args.speaking_minutes:g} min; "
                "Q&A outside this clock")
        print(
            f"econ-slides {skill_version()}\n"
            f"{args.script.name}: opening + {len(main_blocks)} main blocks, "
            f"{planned_words} words = {talking_minutes:.1f} min at "
            f"{args.wpm:g} wpm; "
            f"{clock_summary}; {len(qa_blocks)} conditional blocks / "
            f"{qa_words} words")
        for item in block_report:
            print(
                f"  {item['slide'] or '':>3}  {item['words']:>3} words  "
                f"{item['cumulative_minutes']:>4.1f} min  {item['title']}")
        print(f"  spoken numbers looked up in {deck_pdf}" if shown is not None else
              "  spoken numbers not looked up: found no readable PDF of the deck that "
              "is newer than its source; pass --deck-pdf")
        if counted:
            print("  note text counted as speech: " + ", ".join(counted)
                  + "; pass --ignore-macro NAME for notes to the speaker")
        for item in waived:
            print(f"  waived {item}")
        for warning in warnings:
            print(f"  warning {warning}")
        for finding in findings:
            print(f"  {finding}")
        if not findings:
            if args.slot_minutes is not None:
                print("  in sync and within the total-session timing ceiling")
            else:
                print("  in sync and within the explicit speaking allocation")
    return 0 if not findings else 1


if __name__ == "__main__":
    sys.exit(run_script(main, "check_script.py", "the script"))
