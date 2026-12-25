#!/usr/bin/env python3
"""Rendered layout of the bundled themes: the faults a compile test cannot see.

    python3 tests/theme_geometry.py            # house, clean, boxed (XeLaTeX), house (pdfLaTeX)

Builds tests/geometry-test.tex with each theme and measures the PDF. Prints
one PASS or FAIL line per build and exits 1 on any failure. The limits are
invariants (things line up, stay in place, stay on the page), not a style: a
theme may move its buttons or change its colors and still pass.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "econ-slides"
BUILD = ROOT / "tests" / "build-suite" / "geometry"
BUILDS = [("econ-slides-house", "xelatex"), ("econ-slides-clean", "xelatex"),
          ("econ-slides-boxed", "xelatex"), ("econ-slides-house", "pdflatex")]
ALIGN_PT = 0.6          # bullets and text starts of one level
SIZE_PT = 0.4           # bullet size within a level
TITLE_PT = 0.5          # title baseline, bar and rule between one-line titles
NUMBER_INSET_PT = 3.0   # page number to the paper edge
DEAD_EDGE_PT = 5.0      # part of a drawn button, left or right, that does not react
LABEL_PT = 0.6          # capitals of a button label: space above against space below
MIN_CONTRAST = 4.5      # text against its background (WCAG AA); page number 3.0
TEXT_HEIGHT = "TEXTHEIGHT=239.27"  # as in 0.3.1: finished decks must not reflow
BEAMER_BLUE = 0x3333B3  # Beamer's default structure color
NUMBER_RE = re.compile(r"^(?:A\s*)?\d+(?:\s*/\s*\d+)?$")


def luminance(rgb: tuple[int, int, int]) -> float:
    parts = [c / 255 for c in rgb]
    parts = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def contrast(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def background(pix: pymupdf.Pixmap, box: pymupdf.Rect, zoom: float) -> tuple[int, int, int]:
    """The most frequent color in and just around a text box."""
    area = (box + (-1, -1, 1, 1)) & pymupdf.Rect(0, 0, pix.width / zoom, pix.height / zoom)
    counts: Counter = Counter()
    for x in range(int(area.x0 * zoom), int(area.x1 * zoom)):
        for y in range(int(area.y0 * zoom), int(area.y1 * zoom), 2):
            counts[pix.pixel(x, y)] += 1
    return counts.most_common(1)[0][0] if counts else (255, 255, 255)


def label_position(pix: pymupdf.Pixmap, zoom: float, pill: pymupdf.Rect,
                   label: dict) -> tuple[float, float, bool]:
    """Space above and below the first letter, a capital, and whether the label cuts an edge."""
    def white(x: int, y: int) -> bool:
        return min(pix.pixel(x, y)) > 200

    left, right = int(label["bbox"][0] * zoom), int(label["bbox"][2] * zoom)
    top, bottom = int(pill.y0 * zoom) + 2, int(pill.y1 * zoom) - 2
    rows = [y for y in range(top, bottom) if any(white(x, y) for x in range(left, left + int(3.5 * zoom)))]
    cut = any(white(x, y) for x in range(left, right) for y in (top, bottom))
    return rows[0] / zoom - pill.y0, pill.y1 - (rows[-1] + 1) / zoom, cut


def runs(page: pymupdf.Page) -> list[dict]:
    """The spans of a page. PyMuPDF 1.27 and later start one at every word gap."""
    out: list[dict] = []
    for line in (l for b in page.get_text("dict")["blocks"] for l in b.get("lines", [])):
        last = None
        for s in line["spans"]:
            if last and all(last[k] == s[k] for k in ("font", "size", "color")) \
                    and abs(last["origin"][1] - s["origin"][1]) < 0.1:
                last["text"] += s["text"]
                last["bbox"] = tuple(pymupdf.Rect(last["bbox"]) | pymupdf.Rect(s["bbox"]))
            else:
                last = s
                out.append(s)
    return out


def measure(pdf: Path, theme: str) -> list[str]:
    problems: list[str] = []
    items: dict[str, list[tuple]] = {"One": [], "Two": []}
    titles, bars = {}, {}
    doc = pymupdf.open(pdf)
    for number, page in enumerate(doc, 1):
        width, height = page.rect.width, page.rect.height
        spans = [s for s in runs(page) if s["text"].strip()]
        # Bullets: same place and size for every item of a level, takeaway included.
        for span in spans:
            level = span["text"].strip().split(" ")[0]
            if level not in items:
                continue
            marks = [s for s in spans if len(s["text"].strip()) == 1
                     and not s["text"].strip().isalnum()
                     and 0 < span["bbox"][0] - s["bbox"][0] < 30
                     and s["bbox"][1] < span["origin"][1] and s["bbox"][3] > span["origin"][1] - 6]
            if not marks:
                problems.append(f"p{number}: no bullet beside {span['text'][:30]!r}")
                continue
            mark = max(marks, key=lambda s: s["bbox"][0])
            items[level].append((number, span["bbox"][0], mark["bbox"][0], mark["size"], span["text"]))
        # Titles: one baseline, one bar or rule height.
        top = [s for s in spans if s["origin"][1] < height * 0.18 and s["size"] > 12]
        subtitle = "Town-years" in page.get_text()
        if top and not subtitle:
            titles[number] = top[0]["origin"][1]
        wide = [d["rect"] for d in page.get_drawings()
                if d["rect"].width > width * 0.5 and 0 < d["rect"].y1 < height * 0.2]
        if wide and not subtitle:
            bars[number] = max(r.y1 for r in wide)
        # Page number: on the page, and clear of the buttons.
        numbers = [pymupdf.Rect(s["bbox"]) for s in spans if NUMBER_RE.match(s["text"].strip())
                   and s["bbox"][1] > height * 0.9 and s["bbox"][0] > width * 0.75]
        content = any(s["text"].strip().split(" ")[0] in items for s in spans)
        if content and not numbers:      # the appendix divider has no number
            problems.append(f"p{number}: no page number found")
        for box in numbers:
            if min(width - box.x1, height - box.y1) < NUMBER_INSET_PT:
                problems.append(f"p{number}: page number {min(width - box.x1, height - box.y1):.1f}pt from the edge")
        fills = [d["rect"] for d in page.get_drawings() if d.get("fill") and d["rect"].width < width * 0.4]
        close = page.get_pixmap(matrix=pymupdf.Matrix(8, 8), alpha=False)
        for link in page.get_links():
            hot = pymupdf.Rect(link["from"])
            if any((hot & box).get_area() > 0 for box in numbers if not (hot & box).is_empty):
                problems.append(f"p{number}: a button covers the page number")
            pill = pymupdf.Rect()
            for rect in fills:
                if not (rect & hot).is_empty and rect.height < 20:
                    pill |= rect
            if not pill.is_empty:
                dead = max(hot.x0 - pill.x0, pill.x1 - hot.x1)
                if dead > DEAD_EDGE_PT:
                    problems.append(f"p{number}: {dead:.0f}pt at one end of a button do not react to a click")
                for label in spans:
                    if pill.contains(pymupdf.Point(label["origin"]) + (1, -2)):
                        above, below, cut = label_position(close, 8.0, pill, label)
                        if abs(above - below) > LABEL_PT or cut:
                            problems.append(f"p{number}: button label {label['text']!r} has {above:.1f}pt above "
                                            f"and {below:.1f}pt below" + (", and it cuts the edge" if cut else ""))
        # Colors: readable text, and no default blue in themes with their own color.
        zoom = 2.0
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        for span in spans:
            color = span["color"]
            box = pymupdf.Rect(span["bbox"])
            ratio = contrast(((color >> 16) & 255, (color >> 8) & 255, color & 255),
                             background(pix, box, zoom))
            least = 3.0 if any(box.intersects(n) for n in numbers) else MIN_CONTRAST
            if ratio < least:
                problems.append(f"p{number}: contrast {ratio:.1f} for {span['text'].strip()[:25]!r}")
            if color == BEAMER_BLUE and theme != "econ-slides-house":
                problems.append(f"p{number}: Beamer's default blue in {span['text'].strip()[:25]!r}")
    for level, rows in items.items():
        for index, name, limit in ((1, "text start", ALIGN_PT), (2, "bullet", ALIGN_PT), (3, "bullet size", SIZE_PT)):
            values = [row[index] for row in rows]
            if values and max(values) - min(values) > limit:
                usual = Counter(round(v, 1) for v in values).most_common(1)[0][0]
                odd = [f"p{r[0]} {r[4].strip()[:28]!r} {r[index]:.1f}" for r in rows if abs(r[index] - usual) > limit]
                problems.append(f"{name} of level {level!r} differs from {usual}: {'; '.join(odd)}")
    for name, values in (("title baseline", titles), ("title bar or rule", bars)):
        if values and max(values.values()) - min(values.values()) > TITLE_PT:
            problems.append(f"{name} moves between slides: "
                            + ", ".join(f"p{n} {v:.1f}" for n, v in values.items()))
    return list(dict.fromkeys(problems))


def main() -> int:
    failed = 0
    BUILD.mkdir(parents=True, exist_ok=True)
    source = (ROOT / "tests" / "geometry-test.tex").read_text(encoding="utf-8")
    for theme, engine in BUILDS:
        tex = ROOT / "tests" / f"_geometry-{theme}-{engine}.tex"
        tex.write_text(f"\\def\\ecoslidestheme{{{theme}}}\n" + source, encoding="utf-8")
        proc = subprocess.run([sys.executable, str(SKILL / "scripts" / "compile_deck.py"), str(tex),
                               "--engine", engine, "--build-dir", str(BUILD), "--json"],
                              capture_output=True, text=True, encoding="utf-8")
        tex.unlink()
        try:
            built = json.loads(proc.stdout)
        except json.JSONDecodeError:
            built = {}
        problems = (measure(BUILD / f"{tex.stem}.pdf", theme) if built.get("ok")
                    else [f"does not compile: {built.get('error') or proc.stderr[-300:]}"])
        log = BUILD / f"{tex.stem}.log"
        if built.get("ok") and TEXT_HEIGHT not in log.read_text(encoding="utf-8", errors="replace"):
            problems.append("the text area changed: finished decks would reflow")
        failed += bool(problems)
        print(f"  {'FAIL' if problems else 'PASS'}  layout of {theme} [{engine}]")
        for problem in problems:
            print(f"          {problem}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
