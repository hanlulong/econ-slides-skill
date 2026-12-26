"""Read a Beamer source the way TeX typesets it.

Shared by the scripts beside it, so that they agree on what is live text, what
a frame is, what its title says, and how a waiver is written. The last section
holds what every script needs to run. Standard library only: compile_deck.py
must run without PyMuPDF.

Line breaks are never removed, so an offset in the returned text can be
turned back into a file and a line (``Source.where``).
"""

from __future__ import annotations

from bisect import bisect_right
import os
import re
import subprocess
import sys
import traceback
from pathlib import Path

INPUT_RE = re.compile(r"\\(?:input|include)\s*\{([^{}]+)\}"
                      r"|\\input\s+([^\s{}\\]+)")
# \usepackage{a,b}, \documentclass{c}, and \usecolortheme{d} (group 1: "color").
STYLE_RE = re.compile(r"\\(?:usepackage|RequirePackage|documentclass|LoadClass"
                      r"|use([a-z]*)theme)\s*(?:\[[^\[\]]*\])?\s*\{([^{}]+)\}")
VERBATIM_ENVS = ("verbatim", "Verbatim", "lstlisting", "minted", "comment")
# \ifthenelse and \iff take no \fi.
IF_TOKEN_RE = re.compile(
    r"\\(if(?!f(?![A-Za-z@])|thenelse)[A-Za-z@]*|else|fi)(?![A-Za-z@])")
# "\let\ifshort\iftrue" and "\let\ifshort=\iffalse" open no block.
LET_IF_RE = re.compile(r"\\let\s*\\if([A-Za-z@]+)\s*=?\s*\\if(true|false)(?![A-Za-z@])")
# One part of "1-2| handout:0", an overlay specification with modes.
OVERLAY_PART_RE = re.compile(
    r"\s*(?:(?:beamer|second|handout|trans|article|presentation|all)\s*:)?"
    r"\s*(?:[a-z]+\s*@)?[\d\s+\-.,*()]*")
COMMENT_RE = re.compile(r"(?<!\\)((?:\\\\)*)%[^\n]*")
WAIVE_RE = re.compile(r"%+\s*econ-slides:\s*waive\b[ \t:]*([^\n]*)")
# What ends the names in a waiver: "-- why", "(why)", or a typed dash.
REASON_RE = re.compile(r"--|[(\u2013\u2014]|(?<=\s)-(?=\s)")


def _blank(text: str) -> str:
    """Replace text by its line breaks only, so line numbers survive."""
    return "\n" * text.count("\n")


def strip_comments(src: str) -> str:
    """Remove TeX comments, also after ``\\\\``, and keep every line break.

    An escaped ``\\%`` is text. A comment-only line becomes an empty line
    here, although TeX does not end the paragraph there; a check that depends
    on paragraphs must mark such lines first.
    """
    return COMMENT_RE.sub(r"\1", src)


def drop_iffalse(src: str, switch: str = "iffalse", blank=_blank) -> str:
    """Blank ``\\iffalse ... \\fi``; text after a matching ``\\else`` is live."""
    pos = 0
    while True:
        start = re.compile(rf"(?<!\\newif)\\{switch}(?![A-Za-z@])").search(src, pos)
        if not start:
            return src
        depth, stop = 1, len(src)
        for token in IF_TOKEN_RE.finditer(src, start.end()):
            name = token.group(1)
            if name == "fi":
                depth -= 1
            elif name == "else":
                if depth == 1:
                    stop = token.end()
                    break
                continue
            else:
                depth += 1
            if depth == 0:
                stop = token.end()
                break
        gap = blank(src[start.start():stop])
        src = src[:start.start()] + gap + src[stop:]
        pos = start.start() + len(gap)


def drop_else(src: str, switch: str) -> str:
    """Blank ``\\else ... \\fi`` of a switch that is only ever set to true."""
    for start in re.finditer(rf"(?<!\\newif)\\{switch}(?![A-Za-z@])", src):
        depth, other = 1, None
        for token in IF_TOKEN_RE.finditer(src, start.end()):
            depth += {"fi": -1, "else": 0}.get(token[1], 1)
            if token[1] == "else" and depth == 1:
                other = token.end()
            if depth == 0:
                if other:
                    src = src[:other] + re.sub(r"[^\n]", " ", src[other:token.start()]) \
                        + src[token.start():]
                break
    return src


def surely_true(src: str, name: str) -> bool:
    """Does the preamble set the switch to true, outside every condition, macro
    and package option? Only then is the ``\\else`` part never typeset."""
    before, found, _ = src.partition(r"\begin{document}")[0].partition(f"\\{name}true")
    before = re.sub(r"\\newif\s*\\if[A-Za-z@]+|\\[{}]", "", before)
    open_ifs = sum({"fi": -1, "else": 0}.get(token[1], 1)
                   for token in IF_TOKEN_RE.finditer(before))
    return bool(found) and not open_ifs and before.count("{") == before.count("}")


def drop_unset_switches(src: str, styles: str = "") -> str:
    """Blank ``\\ifX ... \\fi`` when ``\\newif\\ifX`` stands in the source or in
    ``styles`` and nothing there sets it: TeX starts a new switch as false.
    Of a switch that is always true, blank the ``\\else`` part. No offset moves."""
    for name in set(re.findall(r"\\newif\s*\\if([A-Za-z@]+)", src + styles)):
        if not re.search(rf"\\{name}true(?![A-Za-z@])|\{{{name}\}}"
                         rf"|\\let\s*\\if{name}(?![A-Za-z@])", src + styles):
            src = drop_iffalse(src, "if" + name,
                               lambda text: re.sub(r"[^\n]", " ", text))
        elif surely_true(src, name) and not re.search(
                rf"\\{name}false(?![A-Za-z@])|\{{{name}\}}"
                rf"|\\let\s*\\if{name}(?![A-Za-z@])", src + styles):
            src = drop_else(src, "if" + name)
    return src


def typeset_source(src: str) -> str:
    """Keep only what TeX typesets, without moving any line.

    Drops comments, verbatim and comment environments, ``\\iffalse`` blocks,
    and everything after ``\\end{document}``.
    """
    src = strip_comments(src)
    for env in VERBATIM_ENVS:
        src = re.sub(rf"(\\begin\s*\{{{env}\*?\}})(.*?)(\\end\s*\{{{env}\*?\}})",
                     lambda m: m.group(1) + _blank(m.group(2)) + m.group(3)
                     if env != "comment" else _blank(m.group(0)),
                     src, flags=re.S)
    # The same setting in the words of \newif, which drop_unset_switches reads.
    src = LET_IF_RE.sub(lambda m: rf"\newif\if{m[1]}\{m[1]}{m[2]}" + _blank(m[0]), src)
    src = drop_iffalse(src)
    end = src.find(r"\end{document}")
    return src if end < 0 else src[:end + len(r"\end{document}")]


class Source:
    """Expanded source text plus the file and line each offset came from."""

    def __init__(self, chunks: list[tuple[str, Path, int]]):
        self.text = "".join(chunk[0] for chunk in chunks)
        self._starts, self._origins, offset = [], [], 0
        for text, path, line in chunks:
            self._starts.append(offset)
            self._origins.append((path, line))
            offset += len(text)

    @property
    def files(self) -> list[Path]:
        """Every source file that was read, the main file first."""
        return list(dict.fromkeys(path for path, _ in self._origins))

    def where(self, offset: int) -> tuple[Path | None, int | None]:
        """Return (file, 1-based line) for an offset in ``text``."""
        index = bisect_right(self._starts, offset) - 1
        if index < 0:
            return None, None
        path, line = self._origins[index]
        return path, line + self.text.count("\n", self._starts[index], offset)


def read_source(path: Path, clean=typeset_source) -> Source:
    """Read a deck or script with its local ``\\input``/``\\include`` files.

    TeX resolves a nested ``\\input`` from the main file's folder (where the
    build runs), so that folder is tried first and the including file's
    folder second. A file that is read twice appears twice. ``clean`` is
    applied to each file before expansion; pass ``None`` to keep comments and
    text that is switched off.
    """
    source = Source(_chunks(path, clean, (), path.resolve().parent))
    if clean:
        source.text = drop_unset_switches(
            source.text, _local_styles(source.text, path.resolve().parent))
    return source


def _local_styles(src: str, folder: Path) -> str:
    """The text of the packages, classes and themes beside the main file that
    the deck loads, also through one another."""
    found: dict[Path, str] = {}
    waiting = [src]
    while waiting:
        for match in STYLE_RE.finditer(waiting.pop()):
            start = "" if match[1] is None else f"beamer{match[1]}theme"
            for name in match[2].split(","):
                for end in (".sty", ".cls"):
                    path = folder / (start + name.strip() + end)
                    if path not in found and path.is_file():
                        found[path] = typeset_source(
                            path.read_text(encoding="utf-8", errors="replace"))
                        waiting.append(found[path])
    return "\n".join(found.values())


def _input_file(name: str, folders: tuple[Path, ...]) -> Path | None:
    """The file ``\\input{name}`` reads: ``name.tex`` first, as TeX does."""
    name = name.strip().strip('"')
    names = [name] if name.endswith(".tex") else [name + ".tex", name]
    return next((folder / each for each in names for folder in folders
                 if (folder / each).is_file()), None)


def _chunks(path: Path, clean, parents: tuple[Path, ...],
            root: Path) -> list[tuple[str, Path, int]]:
    path = path.resolve()
    if path in parents or not path.is_file():
        return []
    try:
        src = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    if clean:
        src = clean(src)
    chunks, last = [], 0
    for match in INPUT_RE.finditer(src):
        child = _input_file(match.group(1) or match.group(2),
                            (root, path.parent))
        inner = _chunks(child, clean, (*parents, path), root) if child else []
        if not inner:
            continue
        chunks.append((src[last:match.start()], path,
                       1 + src.count("\n", 0, last)))
        chunks += inner
        last = match.end()
    chunks.append((src[last:], path, 1 + src.count("\n", 0, last)))
    return chunks


def tex_tree(path: Path, strip_comments: bool = True) -> str:
    """Expanded source text only (the name the 0.3 scripts used)."""
    return read_source(path, typeset_source if strip_comments else None).text


# --- balanced arguments ----------------------------------------------------

def braced(src: str, pos: int) -> tuple[str, int] | None:
    """Read one balanced ``{...}`` at or after ``pos``: (content, end)."""
    while pos < len(src) and src[pos].isspace():
        pos += 1
    if pos >= len(src) or src[pos] != "{":
        return None
    depth, start = 0, pos + 1
    while pos < len(src):
        char = src[pos]
        if char == "\\":
            pos += 2
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return src[start:pos], pos + 1
        pos += 1
    return None


def optional(src: str, pos: int, pair: str = "[]") -> tuple[str, int] | None:
    """Read ``[...]`` (or ``<...>``) at or after ``pos``; braces protect."""
    while pos < len(src) and src[pos].isspace():
        pos += 1
    if pos >= len(src) or src[pos] != pair[0]:
        return None
    depth, start = 0, pos + 1
    for index in range(start, len(src)):
        char = src[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        elif char == pair[1] and depth == 0:
            return src[start:index], index + 1
    return None


def braced_argument(src: str, pos: int) -> str:
    """The balanced group at ``src[pos]``; the rest of the text if open."""
    found = braced(src, pos)
    return found[0] if found else src[pos + 1:]


def command_calls(src: str, name: str, nargs: int = 1) -> list[dict]:
    """Every call ``\\name<..>[..]{a}{b}`` with balanced arguments."""
    calls = []
    for match in re.finditer(rf"\\{re.escape(name)}(?![A-Za-z@])\*?", src):
        pos, args = match.end(), []
        for pair in ("<>", "[]"):
            skipped = optional(src, pos, pair)
            pos = skipped[1] if skipped else pos
        for _ in range(nargs):
            found = braced(src, pos)
            if not found:
                break
            args.append(found[0])
            pos = found[1]
        if len(args) == nargs:
            calls.append({"start": match.start(), "end": pos, "args": args})
    return calls


def command_argument(src: str, command: str) -> str | None:
    """First mandatory argument of the first call to ``command``, or None."""
    calls = command_calls(src, command, 1)
    return calls[0]["args"][0] if calls else None


def zero_arg_macros(src: str) -> dict[str, str]:
    """``\\newcommand{\\X}{value}`` and ``\\def\\X{value}``, no arguments."""
    macros = {}
    for match in re.finditer(r"\\(?:new|renew|provide)command\*?\s*"
                             r"(?:\{\s*\\([A-Za-z@]+)\s*\}|\\([A-Za-z@]+))"
                             r"|\\def\s*\\([A-Za-z@]+)(?=\s*\{)", src):
        count = optional(src, match.end())
        if count and count[0].strip() not in {"", "0"}:
            continue
        value = braced(src, count[1] if count else match.end())
        if value:
            macros[match.group(1) or match.group(2) or match.group(3)] = value[0]
    return macros


def expand_macros(text: str, macros: dict[str, str]) -> str:
    """Expand value macros such as ``\\ResMain``, also nested ones."""
    for _ in range(8):
        new = re.sub(r"\\([A-Za-z@]+)(?![A-Za-z@])(?:\{\})?",
                     lambda m: macros.get(m.group(1), m.group(0)), text)
        if new == text:
            break
        text = new
    return text


# --- frames ----------------------------------------------------------------

def plain_title(title: str, macros: dict[str, str] | None = None) -> str:
    """The words of a title as they show: no commands, colours or breaks."""
    text = expand_macros(title, macros or {})
    for call in reversed(command_calls(text, "texorpdfstring", 2)):
        text = text[:call["start"]] + call["args"][0] + text[call["end"]:]
    text = re.sub(r"\\\\(?:\[[^]]*\])?|~|\\,|\\ ", " ", text)
    text = re.sub(r"\\(?:textcolor|colorbox)\s*(?:\[[^]]*\])?\{[^{}]*\}", "", text)
    text = re.sub(r"\\(?:color|hypertarget|label|vspace|hspace)\*?\s*\{[^{}]*\}",
                  "", text)
    text = text.replace(r"\&", "&").replace(r"\%", "%").replace(r"\$", "$")
    text = re.sub(r"\\[A-Za-z@]+\*?(?:\[[^]]*\])?", " ", text)
    text = re.sub(r"[{}$]", "", text)
    text = text.replace("---", "\u2014").replace("--", "\u2013")
    return re.sub(r"\s+", " ", text).strip()


def appendix_start(src: str) -> int:
    """Offset of the appendix call in the document body, or -1."""
    body = max(src.find(r"\begin{document}"), 0)
    for match in re.finditer(r"\\(?:AppendixStart|appendix)(?![A-Za-z@])",
                             src[body:]):
        before = src[max(0, body + match.start() - 60):body + match.start()]
        if not re.search(r"\\(?:new|renew|provide)command\*?\s*\{?\s*$", before):
            return body + match.start()
    return -1


FRAME_RE = re.compile(r"\\begin\s*\{frame\}|\\(againframe|frame)(?![A-Za-z@])")


def frames(src: str) -> list[dict]:
    """Every frame of the document body, in source order.

    Reads ``\\begin{frame}``, ``\\frame{...}`` and ``\\againframe{label}``.
    Each item has ``start``, ``end`` (offsets), ``title`` (source), ``plain``
    (words only), ``body`` (without the title argument), ``options``,
    ``label``, ``targets`` (names other slides can link to), ``appendix``,
    ``again`` and ``lost``.

    ``lost``: Beamer reads the first ``[...]`` after ``\\begin{frame}`` as an
    old-style overlay specification when it holds an unbraced colon and no
    ``<...>`` comes first, so ``[label=app:x]`` drops the slide silently. A true
    specification such as ``[handout:1]`` does what its author wants.
    """
    macros = zero_arg_macros(src)
    appendix_at = appendix_start(src)
    begin = max(src.find(r"\begin{document}"), 0)
    found, by_label, pos = [], {}, begin
    while True:
        match = FRAME_RE.search(src, pos)
        if not match:
            return found
        kind, at = match.group(1), match.end()
        overlay = optional(src, at, "<>")
        at = overlay[1] if overlay else at
        options, lost = [], False
        while len(options) < 2:
            option = optional(src, at)
            if not option:
                break
            if not options and not overlay and kind != "againframe" \
                    and not option[0].lstrip().startswith("<"):
                lost = ":" in re.sub(r"\{[^{}]*\}", "", option[0]) and not all(
                    map(OVERLAY_PART_RE.fullmatch, option[0].split("|")))
            options.append(option[0])
            at = option[1]
        frame = {"start": match.start(), "options": ",".join(options),
                 "overlay": overlay[0] if overlay else "", "lost": lost,
                 "appendix": 0 <= appendix_at < match.start(),
                 "again": kind == "againframe", "title": "", "body": ""}
        if kind == "againframe":
            name = braced(src, at)
            pos = frame["end"] = name[1] if name else at
            origin = by_label.get((name or ("",))[0].strip())
            if origin:
                frame.update(title=origin["title"], body=origin["body"])
        elif kind == "frame":
            group = braced(src, at)
            pos = frame["end"] = group[1] if group else at
            if not group:
                continue
            frame["body"] = group[0]
        else:
            close = re.compile(r"\\end\s*\{frame\}").search(src, at)
            pos = frame["end"] = close.end() if close else len(src)
            stop = close.start() if close else len(src)
            title = braced(src[:stop], at)
            if title:
                frame["title"], at = title
            frame["body"] = src[at:stop]
        if not frame["title"]:
            frame["title"] = command_argument(frame["body"], "frametitle") or ""
        frame["title"] = frame["title"].strip()
        frame["plain"] = plain_title(frame["title"], macros)
        label = re.search(r"(?:^|,)\s*label\s*=\s*(?:\{([^{}]*)\}|([^,]*))",
                          frame["options"])
        frame["label"] = ((label.group(1) or label.group(2) or "").strip()
                          if label else "")
        frame["targets"] = {name.strip() for name in re.findall(
            r"\\hypertarget\s*(?:<[^>]*>)?\s*\{([^{}#]+)\}", frame["body"])}
        if frame["label"]:
            frame["targets"].add(frame["label"])
            by_label[frame["label"]] = frame
        found.append(frame)


def lost_frames(path: Path) -> list[str]:
    """``file:line: [options]`` of every frame that Beamer will drop."""
    source = read_source(path)
    found = []
    for frame in frames(source.text):
        if frame["lost"]:
            file, line = source.where(frame["start"])
            found.append(f"{file.name}:{line}: [{frame['options']}]")
    return found


# --- waivers ---------------------------------------------------------------

def mark_waivers(src: str) -> str:
    """Turn ``% econ-slides: waive NAME`` comments into a marker command.

    Run it before ``typeset_source``: a waiver inside a parked frame or a
    commented-out line then disappears together with that text.
    """
    return WAIVE_RE.sub(lambda m: r"\econslideswaive{%s}"
                        % re.sub(r"[{}\\%]", "", m.group(1)), src)


def waiver_names(text: str) -> list[str]:
    """The names in a waiver comment or after ``--waive``.

    Commas, semicolons and spaces separate names. Words after ``--``, a dash
    or ``(`` are the reason: ``arrow-bullet -- the author's own line``.
    """
    names = REASON_RE.split(text, maxsplit=1)[0]
    return [name for name in re.split(r"[\s,;]+", names) if name]


def take_waivers(text: str) -> tuple[str, list[dict]]:
    """Return the text without the markers, plus ``{"names", "at"}`` items.

    Offsets do not move.
    """
    items = []
    for match in re.finditer(r"\\econslideswaive\{([^{}]*)\}", text):
        items.append({"names": waiver_names(match.group(1)),
                      "at": match.start()})
        text = (text[:match.start()] + " " * len(match.group(0))
                + text[match.end():])
    return text, items


# --- reading a log ---------------------------------------------------------

def plain_errors(log_text: str) -> str:
    """Write the errors of ``-file-line-error`` as TeX's own ``! ...`` lines.

    ``./talk.tex:7: Undefined control sequence.`` counts as an error only when
    the ``l.7 ...`` line that TeX prints with every error follows it.
    """
    lines = log_text.split("\n")
    for k, line in enumerate(lines):
        match = re.match(r"[^!\s].*?\.\w+:(\d+): (.*)", line)
        if match and re.search(rf"(?:^|\.\.\.)l\.{match[1]} ",
                               "\n".join(lines[k + 1:k + 40]), re.M):
            lines[k] = "! " + match[2]
    return "\n".join(lines)


# --- running a script ------------------------------------------------------

def skill_version() -> str:
    """Version in SKILL.md, so an old linked copy of the skill is noticed."""
    try:
        text = (Path(__file__).resolve().parent.parent / "SKILL.md").read_text(
            encoding="utf-8", errors="replace")
    except OSError:
        return "unknown"
    match = re.search(r'^\s+version:\s*"?([\w.+-]+)', text, re.M)
    return match[1] if match else "unknown"


def load_pymupdf(needed: bool = True):
    """Import PyMuPDF, or run the script again with the Python that has it.

    Without either, stop with exit 2 and say how to get it, or return None for a
    script that can do without (``needed=False``).
    """
    try:
        import pymupdf  # PyMuPDF >= 1.24 (``fitz`` is deprecated in 2.x)
        # Remarks on a faulty figure go to stdout by default, into the --json.
        if hasattr(pymupdf, "set_messages"):
            pymupdf.set_messages(stream=sys.stderr)
        else:
            pymupdf.TOOLS.mupdf_display_errors(False)
        return pymupdf
    except ImportError:  # pragma: no cover
        try:
            import fitz  # older PyMuPDF releases
            return fitz
        except ImportError:
            # The README's install step puts PyMuPDF there: run the same command with it, once.
            own = (Path.home() / ".venvs" / "econ-slides"
                   / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))
            script = Path(sys.argv[0]).resolve()
            if (own.is_file() and "ECON_SLIDES_VENV" not in os.environ
                    and script.is_file() and script.parent == Path(__file__).resolve().parent):
                try:
                    sys.exit(subprocess.call([str(own), *sys.argv],
                                             env={**os.environ, "ECON_SLIDES_VENV": "1"}))
                except OSError as exc:
                    print(f"note: {own} does not start ({exc})", file=sys.stderr)
            if not needed:
                return None
            print("error: PyMuPDF is not importable by this Python "
                  f"({sys.executable}).\n"
                  "  Install it once, where these scripts look for it:\n"
                  "    python3 -m venv ~/.venvs/econ-slides\n"
                  "    ~/.venvs/econ-slides/bin/python -m pip install pymupdf\n"
                  "  and run the same command again.",
                  file=sys.stderr)
            sys.exit(2)


def run_script(main, name: str, subject: str) -> int:
    """Run ``main()`` and return its exit status, or 3 when it crashes.

    A crash must never pass as a verdict on the ``subject`` (exit 1). Output
    never stops on a console code page that lacks a character: Python before
    3.15 writes redirected output on Windows in the ANSI code page.
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="backslashreplace")
        except (AttributeError, ValueError):
            pass
    try:
        status = main()
        sys.stdout.flush()
        return status
    except BrokenPipeError:  # the reader, such as ``| head``, has seen enough
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 3
    except Exception as exc:  # noqa: BLE001  (report, never pass as a verdict)
        traceback.print_exc()
        print(f"error: {name} crashed ({type(exc).__name__}: {exc}). There is "
              f"no result; exit 3 means the script failed, not {subject}.",
              file=sys.stderr)
        return 3
