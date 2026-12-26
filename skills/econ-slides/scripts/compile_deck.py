#!/usr/bin/env python3
"""Compile a Beamer deck or article script and triage what went wrong.

Usage:
    python3 <skill-dir>/scripts/compile_deck.py talk.tex
        [--engine xelatex|pdflatex|lualatex] [--build-dir build] [--handout]
        [--themes-dir PATH] [--passes N] [--timeout 600] [--json]

The engine is --engine; else the deck's ``% !TEX program = ...`` line (first
20 lines); else the one that made <name>.pdf or <name>.log beside the source,
or that latexmkrc sets ($pdf_mode, or the program in $pdflatex); else xelatex.
The choice and its reason are printed:
another engine moves text by a few points and changes glyphs. Other documents
in the folder do not count, so give a copy of an older deck its --engine.

Runs the engine non-interactively until slide numbers, references and links
settle (at most 5 passes; one is enough after a wording edit), parses the log,
and prints a compact verdict: OK with page count, or the first real error with
its line number, if TeX gives one, and a triage hint; the file is named when it
is not the main one. ``--handout`` builds <name>-handout.pdf
with Beamer's handout option and leaves the source alone. Exit code 0 on
success, 1 on failure (also when TeX wrote no page), 3 if the script crashes.

When the source (including local \\input files) uses \\bibliography{...} or
\\addbibresource{...}, BibTeX or Biber runs after the first pass. It runs from
the source directory, as an in-place build would, so relative paths such as
\\bibliography{../refs} resolve; its .bbl goes to the build directory. If the
tool cannot find a database or style file, a prebuilt <stem>.bbl beside the
source (an arXiv or Overleaf export, or an earlier in-place build) is used
instead of the empty one the tool wrote. Undefined citations and
cross-references left in the final log are counted as ``undefined_refs``;
check_deck.py treats them as a hard blocker. ``dead_links`` lists link targets
that pdfTeX or LuaTeX reports as missing.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

# Sibling helpers are imported by path so the script runs from any directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from tex_source import (  # noqa: E402  (standard library only)
    load_pymupdf, lost_frames, plain_errors, read_source, run_script, skill_version)

# scripts/ and themes/ ship side by side in the skill folder
# (skills/econ-slides/ in the repository). resolve() follows a symlinked or
# junctioned install back to the real folder.
SKILL_DIR = Path(__file__).resolve().parent.parent
BUNDLED_THEMES = SKILL_DIR / "themes"

PACKAGE_FILE_SUFFIXES = {".sty", ".cls", ".clo", ".def", ".fd", ".cfg",
                         ".ldf", ".bst", ".tfm"}


def missing_file_hint(name: str) -> str:
    """Tell a missing TeX package apart from a missing figure or input file."""
    if Path(name).suffix.lower() in PACKAGE_FILE_SUFFIXES:
        return (f"Missing TeX package file {name}. Find the package that ships "
                f"it with `tlmgr search --global --file /{name}`, then run "
                "`tlmgr install <package>` (with sudo when the TeX tree is "
                "system-owned, as in MacTeX). MiKTeX can install it on demand.")
    return (f"Missing file {name}: check the path and extension relative to "
            "the .tex file (figures and \\input files are not TeX packages).")


def unicode_hint(char: str, code: str | None) -> str:
    """pdfLaTeX stops at a character that no loaded package defines."""
    name = " ".join(filter(None, (char.strip(), code)))
    return (f"pdfLaTeX does not know the character {name}. Type its TeX "
            "command instead ($\\beta$, $\\in$), or compile with --engine "
            "xelatex and check there that the font has it.")


TRIAGE = [
    (r"! LaTeX Error: File `([^']+)' not found", missing_file_hint),
    # A figure named with its extension: XeTeX, then the pdfTeX/LuaTeX drivers.
    (r"! Unable to load picture or PDF file '([^']+)'", missing_file_hint),
    (r"! Package (?:pdftex|luatex|xetex|dvipdfmx)\.def Error: File `([^']+)' "
     r"not found", missing_file_hint),
    (r"! (?:LaTeX|Package inputenc) Error: Unicode char(?:acter)? "
     r"(?:\\u8:)?(.*?)(?: \((U\+[0-9A-Fa-f]+)\))?\s+(?:\(inputenc\)\s+)?"
     r"not set up", unicode_hint),
    (r"! Undefined control sequence",
     "Undefined command — usually a macro used without its package, or a typo."),
    (r"! Missing \$ inserted",
     "Math outside math mode — check underscores/carets in text, e.g. in titles."),
    (r"! LaTeX Error: Environment ([\w*-]+) undefined",
     "Environment {0} undefined — a package is missing or the theme is not loaded."),
    (r"! Package tikz Error",
     "TikZ error — check node syntax and library loading."),
    (r"! Extra \}, or forgotten \$",
     "Unbalanced braces — often an unescaped % or & inside a table cell."),
    (r"! LaTeX Error: Command \\(\w+) already defined",
     "Macro clash: \\{0} defined twice — likely a package conflict."),
    (r"! Illegal parameter number in definition of",
     "A definition that uses #1 sits inside a frame — move the macro or the "
     "TikZ style to the preamble, or make the frame [fragile]."),
    (r"! Dimension too large",
     "A length overflowed — usually a resizebox/includegraphics with a bad value."),
]


ENGINES = ("xelatex", "lualatex", "pdflatex")
# TeXShop/TeXstudio/VS Code style magic comment: % !TEX program = pdflatex
# (also % !TEX TS-program = ...). Read only near the top of the file.
TEX_PROGRAM_RE = re.compile(
    r"^\s*%\s*!\s*TEX\s+(?:TS-)?program\s*=\s*(\S+)", re.I)
DIRECTIVE_LINES = 20


def engine_from_directive(text: str) -> tuple[str | None, str | None]:
    """Read a ``% !TEX program = ...`` line from the first 20 lines.

    Returns ``(engine, None)`` for pdflatex, xelatex or lualatex,
    ``(None, value)`` for any other program (latexmk, pdflatexmk ...), and
    ``(None, None)`` when there is no such line.
    """
    for line in text.splitlines()[:DIRECTIVE_LINES]:
        match = TEX_PROGRAM_RE.match(line)
        if match:
            value = match.group(1)
            engine = value.lower()
            return (engine, None) if engine in ENGINES else (None, value)
    return None, None


# latexmk: $pdf_mode 1 = pdflatex, 4 = lualatex, 5 = xelatex.
PDF_MODES = {"1": "pdflatex", "4": "lualatex", "5": "xelatex"}
RC_VALUE = r"^[^#\n]*\$%s\s*=\s*(.*)"
# First line of a log, or the Producer/Creator of a PDF. xdvipdfmx is the
# driver XeTeX uses; "LuaHBTeX" and "LuaTeX" both mean lualatex.
ENGINE_NAMES = ((r"pdfe?TeX", "pdflatex"), (r"XeTeX|xdvipdfmx", "xelatex"),
                (r"Lua(?:HB)?TeX", "lualatex"))


def engine_named_in(text: str) -> str | None:
    for pattern, engine in ENGINE_NAMES:
        if re.search(pattern, text):
            return engine
    return None


def pdf_engine(pdf: Path) -> str | None:
    """Engine named in a PDF's Producer field, if PyMuPDF can read it."""
    if not pdf.is_file():
        return None
    try:
        pymupdf = load_pymupdf(needed=False)
        pymupdf.TOOLS.mupdf_display_errors(False)     # they go to stdout, into the --json
        with pymupdf.open(pdf) as doc:
            return engine_named_in(doc.metadata["producer"] or "")
    except Exception:  # noqa: BLE001  (no PyMuPDF, or an unreadable PDF)
        return None


def engine_from_evidence(tex: Path) -> tuple[str, str, str] | None:
    """Find the engine an existing deck was built with.

    Another engine changes glyphs and moves text by a few points. Looks only
    beside the source: its own PDF, its own log, then latexmkrc. Returns
    ``(engine, source, reason)``.
    """
    pdf, log = tex.with_suffix(".pdf"), tex.with_suffix(".log")
    engine = pdf_engine(pdf)
    if engine:
        return engine, "pdf", f"{pdf.name} beside the source"
    if log.is_file():
        with log.open(encoding="utf-8", errors="replace") as handle:
            engine = engine_named_in(handle.readline())
        if engine:
            return engine, "log", f"{log.name} beside the source"
    for name in (".latexmkrc", "latexmkrc"):
        rc = tex.parent / name
        if rc.is_file():
            text = rc.read_text(encoding="utf-8", errors="replace")
            mode, command = ((re.findall(RC_VALUE % key, text, re.M) or [""])[-1]
                             for key in ("pdf_mode", "pdflatex"))
            # Many files keep mode 1 and put another engine into $pdflatex.
            program = re.search("|".join(ENGINES), command)
            if program and mode[:1] in ("", "1"):
                return program[0], "latexmkrc", f"$pdflatex in {name}"
            if mode[:1] in PDF_MODES:
                return PDF_MODES[mode[:1]], "latexmkrc", f"$pdf_mode in {name}"
    return None


# The context line TeX prints under an error (``l.12 \pdfgentounicode``)
# ends with the offending control sequence.
CONTEXT_LINE_RE = re.compile(r"^l\.\d+ (.*)$", re.M)


def pdftex_only_primitive(log_text: str) -> str | None:
    """Name the ``\\pdf...`` command behind an undefined-control-sequence error.

    XeTeX and LuaTeX lack most pdfTeX primitives (\\pdfgentounicode,
    \\pdfglyphtounicode, \\pdfminorversion ...), so such a deck needs pdfLaTeX.
    """
    log_text = plain_errors(unwrap_log(log_text))
    error = re.search(r"^! Undefined control sequence\.", log_text, re.M)
    if not error:
        return None
    context = CONTEXT_LINE_RE.search(log_text, error.end())
    command = re.search(r"(\\[A-Za-z@]+)\s*$", context.group(1)) if context else None
    if command and command.group(1).startswith("\\pdf"):
        return command.group(1)
    return None


def installed_engine(engine: str) -> Path | None:
    """Find a TeX engine in the usual install folders when PATH misses it."""
    home = Path.home()
    newest_first = lambda root, pattern: sorted(  # noqa: E731
        Path(root).glob(pattern), key=str, reverse=True)
    folders = [Path("/Library/TeX/texbin"),          # MacTeX
               *newest_first("/usr/local/texlive", "*/bin/*"),
               *newest_first("/opt/texlive", "*/bin/*"),
               *newest_first(home / "Library" / "TinyTeX" / "bin", "*"),
               *newest_first(home / ".TinyTeX" / "bin", "*"),
               *newest_first("C:/texlive", "*/bin/*"),
               home / "AppData" / "Local" / "Programs" / "MiKTeX" / "miktex"
               / "bin" / "x64"]
    for folder in folders:
        for name in (engine, engine + ".exe"):
            candidate = folder / name
            if candidate.is_file():
                return candidate
    return None


def find_error(log_text: str, files: tuple[Path, ...] = ()) -> tuple[str, str] | None:
    """Return (error_line, hint) for the first hard error in the log.

    The log is unwrapped first, so an error line is reported whole, and it may
    have been written with ``-file-line-error``. ``files``: the sources of the
    deck, the main file first.
    """
    raw = unwrap_log(log_text)
    log_text = plain_errors(raw)
    for pattern, hint in TRIAGE:
        m = re.search(pattern, log_text)
        if m:
            text = hint(*m.groups()) if callable(hint) else hint.format(*m.groups())
            break
    else:
        m = re.search(r"^! (.+)$", log_text, re.M)
        text = "Unrecognized error — read the log around this line."
    if not m:
        return None
    return " ".join(m.group(0).split()) + error_place(raw, log_text, m, files), text


def error_place(raw: str, log_text: str, error: re.Match, files: tuple[Path, ...]) -> str:
    """`` (source line 5)`` of the main file, or `` (sub/part.tex, line 5)``.

    TeX prints the line with the error up to where it stopped (``l.5 a \\foo``).
    The file is the one that -file-line-error names, or the source that has
    this text in this line; when several have it, all are named.
    """
    # Up to the next error: that line is not the line of this one.
    after = re.split(r"\n! (?!Emergency stop)", log_text[error.end():], maxsplit=1)[0]
    found = re.search(r"(?:\n|\.\.\.)l\.(\d+) ?([^\n]*)", after)
    if not found:
        return ""
    number = int(found[1])
    named = re.match(r"(?!!)(?:\./)?(.+?\.\w+):\d+: ",
                     raw.split("\n")[log_text.count("\n", 0, error.start())])
    if named:
        names = [named[1]]
    else:
        def letters(text: str) -> str:
            return re.sub(r"\^\^[0-9a-f]{2}|\^\^I|[^!-~]", "", text)
        names, shown = [], letters(found[2]).lstrip(".")
        for path in files:
            lines = path.read_text(encoding="utf-8", errors="replace").split("\n")
            if number <= len(lines) and shown in letters(lines[number - 1]):
                names.append(os.path.relpath(path, files[0].parent))
        if files and not names:
            return f" (line {number} of the file TeX was reading; the log names it)"
    if names in ([], [files[0].name] if files else []):
        return f" (source line {number})"
    return f" ({' or '.join(names)}, line {number})"


def page_count(log_text: str) -> int | None:
    """Read TeX's output page count even when the log wraps mid-number.

    TeX hard-wraps long ``Output written on ...`` lines at about 79 columns.
    With a long output path, even ``13 pages`` can become ``1\n3 pages``.
    """
    match = re.search(
        r"Output written on .*?\(([\d\s]+?)p\s*a\s*g\s*e\s*s?\b",
        log_text,
        re.S,
    )
    if not match:
        return None
    digits = re.sub(r"\s+", "", match.group(1))
    return int(digits) if digits else None


# TeX hard-wraps log lines at max_print_line (79 columns by default).
MAX_PRINT_LINE = 79


def read_log_text(path: Path) -> str:
    """Read a TeX log.

    pdfTeX counts bytes, not characters, when it wraps a line, and may break
    in the middle of an accented letter. Such lines are joined here, before
    they are decoded; ``unwrap_log`` joins the others.
    """
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    lines = raw.split(b"\n")
    if re.search(rb"pdfe?TeX", lines[0]):
        raw = b"".join(
            line if len(line) == MAX_PRINT_LINE and not line.isascii()
            else line + b"\n" for line in lines)[:-1]
    return raw.decode("utf-8", errors="replace")


def unwrap_log(log_text: str) -> str:
    """Rejoin log lines that TeX hard-wrapped at 79 columns.

    A line of exactly that length continues on the next one, so a warning
    such as ``Citation `key' on p`` / ``age 1 undefined`` is read whole
    wherever the break fell.
    """
    lines: list[str] = []
    pending = ""
    source = log_text.split("\n")
    for line, after in zip(source, [*source[1:], ""]):
        pending += line
        # TeX starts "l.9 ...", which names the line of an error, on a new line.
        if len(line) != MAX_PRINT_LINE or re.match(r"l\.\d+ ", after):
            lines.append(pending)
            pending = ""
    if pending:
        lines.append(pending)
    return "\n".join(lines)


# ``Citation `key' on page 3 undefined`` from LaTeX and natbib; biblatex uses
# straight quotes. The log is unwrapped first; the optional newline inside the
# key still covers a log written with a different line width.
UNDEFINED_RE = re.compile(
    r"(?:LaTeX|Package natbib) Warning: (Citation|Reference) [`']"
    r"([^'\s]+(?:\n[^'\s]+)?)'\s+on\s+page\s+(\d+)\s+undefined")
# hyperref's \\hyperref[key]{text} with no such label: the text still
# prints, but the link goes nowhere (a dead link, not a [?] or ??).
HYPER_UNDEFINED_RE = re.compile(
    r"LaTeX Warning: Hyper reference [`']([^'\s]+(?:\n[^'\s]+)?)'\s+on\s+"
    r"page\s+(\d+)\s+undefined")
UNDEFINED_SUMMARY_RE = re.compile(
    r"LaTeX Warning: There were undefined references"
    r"|Package natbib Warning: There were undefined citations")
BIBER_RERUN_RE = re.compile(r"Package biblatex Warning: Please \(re\)run Biber")
BIBTEX_RE = re.compile(r"\\bibliography\s*\{")
BIBLATEX_RE = re.compile(r"\\addbibresource\s*(?:\[[^]]*\])?\s*\{")


def undefined_references(log_text: str) -> dict:
    """Summarize unresolved citations and cross-references in a final log.

    Returns ``{"items": [{"kind", "key", "page"}...], "hyper": [...],
    "summary": bool, "biber_rerun": bool}``. Items are unique by kind and key
    (first page kept). ``hyper`` lists ``\\hyperref[key]`` targets that do
    not exist (dead links; nothing renders as ??). ``summary`` records
    LaTeX's or natbib's end-of-run notice, which can appear without per-key
    lines; ``biber_rerun`` records biblatex's request for a Biber run, whose
    citations are then unresolved.
    """
    log_text = unwrap_log(log_text)
    items: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for match in UNDEFINED_RE.finditer(log_text):
        kind = match.group(1).lower()
        key = match.group(2).replace("\n", "").strip()
        if (kind, key) in seen:
            continue
        seen.add((kind, key))
        items.append({"kind": kind, "key": key, "page": int(match.group(3))})
    hyper: list[dict] = []
    for match in HYPER_UNDEFINED_RE.finditer(log_text):
        key = match.group(1).replace("\n", "").strip()
        if key not in {item["key"] for item in hyper}:
            hyper.append({"kind": "hyper reference", "key": key,
                          "page": int(match.group(2))})
    return {"items": items, "hyper": hyper,
            "summary": bool(UNDEFINED_SUMMARY_RE.search(log_text)),
            "biber_rerun": bool(BIBER_RERUN_RE.search(log_text))}


# A link to a frame label or \\hypertarget that does not exist: pdfTeX says
# "name{x} has been referenced but does not exist", LuaTeX (despite the
# wording) "unreferenced destination with name 'x'". XeTeX logs nothing.
DEAD_DEST_RE = re.compile(
    r"\(dest\):\s*name\{([^{}]+)\}\s+has been referenced but does not exist"
    r"|\(pdf backend\):\s*unreferenced destination with name '([^']+)'")


def dead_destinations(log_text: str) -> list[str]:
    """Link targets that pdfTeX or LuaTeX reports as missing."""
    return list(dict.fromkeys(
        (a or b).replace("\n", "")
        for a, b in DEAD_DEST_RE.findall(unwrap_log(log_text))))


# Files that carry numbers and links from one pass to the next.
STATE_SUFFIXES = (".aux", ".nav", ".toc", ".snm", ".out", ".bbl", ".lof", ".lot")
MAX_PASSES = 5


def state_files(build: Path, job: str, included: list[Path]) -> list[Path]:
    return ([build / (job + suffix) for suffix in STATE_SUFFIXES]
            + [build / name.with_suffix(".aux") for name in included])


def build_state(paths: list[Path]) -> str:
    """Hash of the auxiliary files; equal before and after a pass = settled."""
    digest = hashlib.sha256()
    for path in paths:
        digest.update(path.name.encode() + b"\0")
        if path.is_file():
            digest.update(path.read_bytes())
    return digest.hexdigest()


def undefined_count(info: dict) -> int:
    """Count unresolved items; a bare summary or Biber request counts once.

    LaTeX's summary also follows a dead \\hyperref target alone; that is
    reported separately and does not count here.
    """
    unexplained = info["summary"] and not info.get("hyper")
    return len(info["items"]) or int(unexplained or info["biber_rerun"])


# "Missing character: There is no β (U+03B2) in font [lmsans10-regular]:..!"
# (XeTeX, LuaTeX), '... no ; ("3B) in font nullfont!' (XeTeX with no font
# selected), and "... no ^^b2 in font cmr10!" (pdfTeX). LaTeX logs these by default
# (\tracinglostchars=2); the character simply does not render.
MISSING_CHAR_RE = re.compile(
    r'^Missing character: There is no (.+?) '
    r'(?:\((U\+[0-9A-Fa-f]+|"[0-9A-Fa-f]+)\) )?in font (.+?)!', re.M)


def _font_name(raw: str) -> str:
    """``[lmsans10-regular]:mapping=tex-text;`` -> ``lmsans10-regular``."""
    raw = raw.strip()
    bracketed = re.match(r"\[([^\]]+)\]", raw)
    if bracketed:
        return bracketed.group(1)
    raw = re.sub(r"^(?:name|file):", "", raw.strip('"'))
    return raw.split(":", 1)[0].strip('"')


def missing_characters(log_text: str) -> list[dict]:
    """List the characters TeX dropped because the font lacks them.

    Each item is ``{"char", "code", "font", "kind"}``, unique by character
    and font. ``code`` is ``U+XXXX`` or None (pdfTeX's ``^^b2`` form).
    ``kind`` is ``"nullfont"`` for a character typed where no font is
    selected (a stray character inside a TikZ picture, outside a node),
    ``"invisible"`` for a format or space character (U+200B, U+00A0 ...),
    and ``"glyph"`` for a visible character the audience will not see.
    """
    items: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for match in MISSING_CHAR_RE.finditer(unwrap_log(log_text)):
        char, code, font = match.group(1), match.group(2), _font_name(match.group(3))
        if code and code.startswith('"'):
            code = f"U+{int(code[1:], 16):04X}"
        elif code:
            code = "U+" + code[2:].upper()
        if (char, font) in seen:
            continue
        seen.add((char, font))
        point = int(code[2:], 16) if code else None
        if font == "nullfont":
            kind = "nullfont"
        elif (point is not None and point <= sys.maxunicode
              and unicodedata.category(chr(point)) in ("Cf", "Zs")):
            kind = "invisible"
        else:
            kind = "glyph"
        items.append({"char": char, "code": code, "font": font, "kind": kind})
    return items


# A missing input leaves the tool's .bbl empty or useless: BibTeX's
# "I couldn't open database/style file", "I found no database files" (or
# \\bibdata/\\bibstyle), and Biber's "ERROR - Cannot find 'refs.bib'!".
MISSING_BIB_INPUT_RE = re.compile(
    r"I couldn't open (?:database|style) file"
    r"|I found no (?:database files|style file|\\bibdata command|\\bibstyle command)"
    r"|ERROR - Cannot find")


def run_bibliography(tool: str, tex: Path, build: Path, env: dict,
                     timeout: float, job: str) -> dict:
    """Run BibTeX or Biber for ``tex`` after the first engine pass.

    Both run from the source directory, the directory an in-place build uses,
    so a relative ``\\bibliography{../refs}`` or ``\\addbibresource{../refs.bib}``
    resolves; the .bbl and .blg go to ``build``. When the tool reports a
    missing database or style file and a prebuilt ``<stem>.bbl`` sits beside
    the source, the .bbl the tool wrote is discarded (or, for a build in the
    source directory, the previous one restored), so the prebuilt one still
    reaches the final passes.
    """
    bib: dict = {"tool": tool, "ran": False, "returncode": None}
    if shutil.which(tool) is None:
        bib["warning"] = f"{tool} not on PATH; citations stay undefined"
        return bib
    bbl = build / (job + ".bbl")
    in_place = build == tex.parent
    prior = bbl.read_bytes() if in_place and bbl.exists() else None
    run_env = dict(env)
    if tool == "biber":
        cmd = [tool, "--output-directory", str(build), job]
    else:
        # BibTeX writes <aux>.bbl and <aux>.blg beside the .aux it is given.
        # TeX Live's default openout_any=p refuses that for most absolute
        # paths and for any hidden folder. BibTeX opens no other output
        # file, so lifting the check for this one call is safe.
        cmd = [tool, str(build / job)]
        run_env["openout_any"] = "a"
        # biblatex's backend=bibtex writes <stem>-blx.bib next to the .aux,
        # so a separate build folder must be on BibTeX's search path too.
        if not in_place:
            run_env["BIBINPUTS"] = f"{build}{os.pathsep}" + run_env.get("BIBINPUTS", "")
    try:
        proc = subprocess.run(cmd, cwd=tex.parent, env=run_env,
                              capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        bib["warning"] = f"{tool} timed out after {timeout:g}s"
        return bib
    bib["ran"] = True
    bib["returncode"] = proc.returncode
    output = (proc.stdout or "") + (proc.stderr or "")
    if proc.returncode != 0:
        # BibTeX exits 1 on warnings (for example a missing entry) and 2 on
        # errors; either way the final log reports what is left.
        tail = output.strip().splitlines()[-3:]
        bib["warning"] = f"{tool} exited {proc.returncode}: " + " | ".join(tail)
    source_bbl = tex.with_suffix(".bbl")
    fallback = prior is not None or (bbl != source_bbl and source_bbl.exists())
    if fallback and MISSING_BIB_INPUT_RE.search(output):
        if prior is not None:
            bbl.write_bytes(prior)  # in-place build: put the user's .bbl back
        elif job == tex.stem:
            bbl.unlink(missing_ok=True)  # TeX then reads the source .bbl
        else:
            shutil.copyfile(source_bbl, bbl)  # a handout has another job name
        bib["kept_bbl"] = str(source_bbl)
        bib["warning"] = (bib.get("warning", f"{tool} reported a missing input")
                          + f"; kept the existing {source_bbl.name} beside the source")
    return bib


def bibliography_tool(src: str) -> str | None:
    """Return ``bibtex``, ``biber``, or None for the deck's bibliography."""
    if BIBLATEX_RE.search(src):
        backend = re.search(r"backend\s*=\s*(\w+)", src)
        return "bibtex" if backend and backend.group(1).startswith("bibtex") \
            else "biber"
    if BIBTEX_RE.search(src):
        return "bibtex"
    return None


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("texfile", type=Path)
    ap.add_argument("--engine", default=None, choices=list(ENGINES),
                    help="default: the engine the deck was built with, as "
                         "explained above; else xelatex")
    ap.add_argument("--build-dir", type=Path, default=None,
                    help="output directory (default: <texdir>/build)")
    ap.add_argument("--themes-dir", type=Path, default=None,
                    help="added to TEXINPUTS so \\usepackage{econ-slides-*} resolves")
    ap.add_argument("--passes", type=int, default=None,
                    help="run exactly this many passes, but at least 3 when the "
                         "deck has a bibliography; by default passes repeat "
                         "until numbers and links settle (at most "
                         f"{MAX_PASSES})")
    ap.add_argument("--handout", action="store_true",
                    help="build <name>-handout.pdf with Beamer's handout "
                         "option; the source is not changed")
    ap.add_argument("--timeout", type=float, default=600,
                    help="seconds allowed per engine or bibliography run (default 600)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args()
    if args.passes is not None and args.passes <= 0:
        ap.error("--passes must be positive")
    if args.timeout <= 0:
        ap.error("--timeout must be positive")

    def fail_early(error: str, hint: str) -> int:
        """Report a failure before any engine run, as JSON with --json."""
        if args.json:
            print(json.dumps({"ok": False, "error": error, "hint": hint},
                             indent=2))
        else:
            print(f"error: {error} — {hint}", file=sys.stderr)
        return 1

    tex = args.texfile.resolve()
    if not tex.is_file():
        return fail_early(f"{tex} not found",
                          "pass the path of the deck's .tex file")
    # A new TeX installation is often not on PATH yet: use it where it stands.
    if not any(map(shutil.which, ENGINES)):
        found = next(filter(None, map(installed_engine, ENGINES)), None)
        if found:
            os.environ["PATH"] = os.pathsep.join(
                filter(None, (os.environ.get("PATH"), str(found.parent))))
    # An explicit --engine wins; then the deck's own % !TEX program line.
    engine_note = None
    deck = read_source(tex)
    source = deck.text
    if args.engine:
        engine_source, engine_reason = "flag", "from --engine"
    else:
        directive, unsupported = engine_from_directive(
            tex.read_text(encoding="utf-8", errors="replace"))
        evidence = None if directive else engine_from_evidence(tex)
        if directive:
            args.engine, engine_source = directive, "directive"
            engine_reason = "from % !TEX program"
        elif evidence and shutil.which(evidence[0]):
            args.engine, engine_source, engine_reason = evidence
        else:
            args.engine, engine_source = "xelatex", "default"
            engine_reason = "default; pass --engine if the deck needs another"
            if unsupported:
                engine_note = (f"% !TEX program = {unsupported} is not "
                               "supported; using xelatex (pass --engine to "
                               "choose)")
    if not args.json:
        print(f"econ-slides {skill_version()}; engine: {args.engine} "
              f"({engine_reason})")
        if engine_note:
            print(f"note: {engine_note}")
    if shutil.which(args.engine) is None:
        found = installed_engine(args.engine)
        if found:
            return fail_early(
                f"{args.engine} is installed at {found.parent} but that "
                "folder is not on PATH",
                "add it to PATH, or open a new terminal or agent session "
                "after installing TeX")
        return fail_early(f"{args.engine} not found on PATH or in the usual "
                          "TeX folders",
                          "install TeX Live, MacTeX, TinyTeX or MiKTeX")

    build = (args.build_dir or tex.parent / "build").resolve()
    try:
        build.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return fail_early(f"cannot use {build} as the build folder: {exc}",
                          "pass another --build-dir")
    # \\include{sections/a} writes sections/a.aux below the build folder, and
    # TeX does not create that folder itself.
    included = [path.relative_to(tex.parent) for path in deck.files
                if path != tex and path.is_relative_to(tex.parent)]
    for name in included:
        (build / name.parent).mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    # Resolve before changing cwd to the deck directory. A caller may pass a
    # relative --themes-dir from the repository root.
    themes = (args.themes_dir or BUNDLED_THEMES).resolve()
    if not themes.is_dir():
        reason = ("--themes-dir does not exist" if args.themes_dir else
                  "the skill's scripts/ and themes/ must stay together in one "
                  "skill folder, or pass --themes-dir")
        return fail_early(f"themes directory {themes} not found", reason)
    # os.pathsep: ':' on Unix, ';' on Windows (TeX Live/MiKTeX expect it)
    sep = os.pathsep
    env["TEXINPUTS"] = f".{sep}{themes}{sep}" + env.get("TEXINPUTS", "")

    # BibTeX/Biber run from the source directory, which also stays on the
    # search path when the caller's BIBINPUTS/BSTINPUTS omit ".".
    for var in ("BIBINPUTS", "BSTINPUTS"):
        env[var] = f"{tex.parent}{sep}" + env.get(var, "")

    job = tex.stem + ("-handout" if args.handout else "")
    cmd = [args.engine, "-interaction=nonstopmode", "-halt-on-error",
           f"-output-directory={build}"]
    if args.handout:
        cmd += [f"-jobname={job}", "\\PassOptionsToClass{handout}{beamer}"
                f"\\input{{{tex.name}}}"]
    else:
        cmd.append(tex.name)
    bib_tool = bibliography_tool(source)
    if args.passes and bib_tool:       # citations settle in the third pass
        args.passes = max(args.passes, 3)
    ok = True
    stdout = ""
    timed_out: str | None = None
    bib: dict | None = None
    settled = False
    state_paths = state_files(build, job, included)
    state = build_state(state_paths)
    passes = 0
    # An interrupted run leaves a cut-off .aux, and then every later build
    # stops with an error that is not in the deck. Try once without leftovers.
    leftovers = [] if build == tex.parent else [
        path for path in state_paths if path.suffix != ".bbl" and path.is_file()]
    restarted = False
    while passes < (args.passes or MAX_PASSES):
        passes += 1
        try:
            proc = subprocess.run(cmd, cwd=tex.parent, env=env, capture_output=True,
                                  text=True, encoding="utf-8", errors="replace",
                                  timeout=args.timeout)
        except subprocess.TimeoutExpired:
            ok = False
            timed_out = f"{args.engine} timed out after {args.timeout:g}s"
            break
        stdout = proc.stdout
        if proc.returncode != 0:
            if passes == 1 and leftovers:
                for path in leftovers:
                    path.unlink(missing_ok=True)
                leftovers, passes, restarted = [], 0, True
                continue
            ok = False
            break
        if passes == 1 and bib_tool:
            bib = run_bibliography(bib_tool, tex, build, env, args.timeout, job)
        before, state = state, build_state(state_paths)
        settled = before == state
        if settled and args.passes is None:
            break

    log_path = build / (job + ".log")
    log_text = read_log_text(log_path) if log_path.exists() else stdout
    pdf_path = build / (job + ".pdf")
    # TeX then exits 0 and leaves an earlier PDF where it was.
    no_pages = ok and bool(re.search(r"no pages of output", unwrap_log(log_text),
                                     re.I))

    result: dict = {"ok": ok and not no_pages and pdf_path.exists(),
                    "pdf": str(pdf_path),
                    "log": str(log_path), "engine": args.engine,
                    "engine_source": engine_source,
                    "engine_reason": engine_reason, "passes": passes,
                    "settled": settled, "restarted": ok and restarted,
                    "skill_version": skill_version()}
    if engine_note:
        result["engine_note"] = engine_note
    if bib is not None:
        result["bibliography"] = bib
    if result["ok"]:
        result["overfull"] = len(re.findall(r"^Overfull \\[hv]box", log_text, re.M))
        result["pages"] = page_count(log_text)
        undefined = undefined_references(log_text)
        result["undefined_refs"] = undefined_count(undefined)
        result["undefined"] = undefined["items"]
        result["dead_hyperrefs"] = [item["key"] for item in undefined["hyper"]]
        # None: XeTeX does not report them; check_deck.py tests the PDF.
        result["dead_links"] = (None if args.engine == "xelatex"
                                else dead_destinations(log_text))
        result["lost_frames"] = lost_frames(tex)
        result["missing_glyphs"] = sum(item["kind"] == "glyph"
                                       for item in missing_characters(log_text))
    elif timed_out:
        result["error"] = timed_out
        result["hint"] = ("The engine did not finish. Look for an infinite loop "
                          "(a runaway \\loop, TikZ/pgfplots recursion, or a "
                          "prompt despite nonstopmode), or raise --timeout.")
    elif no_pages:
        result["error"] = "TeX wrote no pages"
        result["hint"] = ("No slide comes between \\begin{document} and "
                          "\\end{document}, or \\includeonly leaves them all "
                          "out. Any PDF in the build folder is older.")
    else:
        err = find_error(log_text, tuple(deck.files))
        result["error"], result["hint"] = err if err else ("unknown", "inspect the log")
        primitive = (pdftex_only_primitive(log_text)
                     if args.engine in ("xelatex", "lualatex") and err
                     and err[0].startswith("! Undefined control sequence")
                     else None)
        if primitive:
            result["hint"] += (f" This looks like a pdfTeX-only primitive "
                               f"({primitive}): try --engine pdflatex, or "
                               "remove it for XeLaTeX/LuaLaTeX.")

    if args.json:
        print(json.dumps(result, indent=2))
    elif result["ok"]:
        print(f"OK: {result['pages']} pages, {result['overfull']} overfull box warnings, "
              f"{result['undefined_refs']} undefined citations/references "
              f"({passes} {'pass' if passes == 1 else 'passes'})")
        print(f"pdf: {pdf_path}")
        if result["undefined_refs"]:
            keys = ", ".join(f"{u['kind']} {u['key']}" for u in undefined["items"][:8])
            print("warning: unresolved citations or references render as [?] or ??"
                  + (f": {keys}" if keys else "")
                  + " — check_deck.py blocks delivery until they are fixed")
        if result["dead_hyperrefs"]:
            print("warning: \\hyperref targets with no \\label (dead links): "
                  + ", ".join(result["dead_hyperrefs"][:8])
                  + " — check_deck.py blocks delivery until they are fixed")
        if result["restarted"]:
            print("note: broken auxiliary files from an interrupted run were "
                  "deleted and rebuilt")
        for frame in result["lost_frames"]:
            print(f"warning: Beamer drops this slide: {frame}; put braces around "
                  "a label that holds a colon")
        if result["dead_links"]:
            print("warning: links to targets that do not exist, which open the "
                  "first page: " + ", ".join(result["dead_links"][:8]))
        if not settled:
            print(f"warning: numbers and links still changed in pass {passes}; "
                  "run again" + (" without --passes" if args.passes else ""))
        if result["missing_glyphs"]:
            print(f"warning: {result['missing_glyphs']} characters are missing "
                  "from the font and do not render; check_deck lists them")
        if bib is not None and bib.get("warning"):
            print(f"warning: {bib['warning']}")
    else:
        print(f"FAILED: {result['error']}")
        print(f"hint: {result['hint']}")
        print(f"log: {log_path}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(run_script(main, "compile_deck.py", "the deck"))
