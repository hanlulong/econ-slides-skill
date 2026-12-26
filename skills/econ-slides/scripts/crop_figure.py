#!/usr/bin/env python3
"""Crop a source figure from a paper PDF for faithful slide reuse.

Usage:
    # 1. Find candidate figure regions on a page:
    python3 <skill-dir>/scripts/crop_figure.py paper.pdf --page 6 --list

    # 2. Crop one; coordinates are PDF points with the origin at the top-left
    #    of the page and y increasing downward; take them from --list
    #    (viewers differ in which origin they display):
    python3 <skill-dir>/scripts/crop_figure.py paper.pdf --page 6 \\
        --bbox 72,150,540,420 --out figures-slides/fig2_event_study.png

Renders at 300 DPI so the crop stays legible when scaled to slide width.
--out must end in .png, .jpg or .jpeg: a raster crop for \\includegraphics. A
cropped PDF would only hide the rest of the page, whose text stays in the file.
A page that the PDF shows turned (a landscape table or figure) is cropped as
it is shown.
Exit status: 0 done; 2 could not run (bad arguments, a missing or unreadable
PDF, a page out of range, or no PyMuPDF); 3 the script itself crashed.
Requires PyMuPDF (requirements.txt). If this Python lacks it, use a venv
or ``uv run --with pymupdf python ...`` rather than ``pip install --user``.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

# Sibling helpers are imported by path so the script runs from any directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_deck import clipped_drawings, fitz, open_pdf  # noqa: E402
from tex_source import run_script  # noqa: E402

RASTER_SUFFIXES = {".png", ".jpg", ".jpeg"}


def visible_rects(page: fitz.Page) -> list[fitz.Rect]:
    """Drawing and image boxes as they show on the page.

    A plot's hatching and long lines run past its frame and are clipped, so
    each box is cut to the active clip path and to the page. Page backgrounds
    are left out; they would swallow every figure.
    """
    page_area = abs(page.rect)
    rects = [box for _, box in clipped_drawings(page)]
    rects += [fitz.Rect(info["bbox"]) for info in page.get_image_info()]
    # Both ignore the page's /Rotate entry; get_pixmap and page.rect do not.
    rects = [(r * page.rotation_matrix) & page.rect for r in rects]
    return [r for r in rects if not r.is_empty and abs(r) < 0.85 * page_area]


def candidate_regions(page: fitz.Page) -> list[fitz.Rect]:
    """Merge nearby image and drawing boxes into figure candidates."""
    clusters: list[fitz.Rect] = []
    for box in visible_rects(page):
        box = fitz.Rect(box)
        merged = True
        while merged:
            merged = False
            for other in clusters:
                if (other + (-12, -12, 12, 12)).intersects(box):
                    box |= other
                    clusters.remove(other)
                    merged = True
                    break
        clusters.append(box)
    W, H = page.rect.width, page.rect.height
    return [r for r in clusters if r.width > 0.25 * W and r.height > 0.08 * H]


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf", type=Path)
    ap.add_argument("--page", type=int, required=True, help="1-indexed page")
    ap.add_argument("--list", action="store_true",
                    help="print candidate figure bboxes and exit")
    ap.add_argument("--bbox", type=str, default=None,
                    help="x0,y0,x1,y1 in PDF points, origin top-left, y down")
    ap.add_argument("--out", type=Path, default=None,
                    help="output image: .png, .jpg or .jpeg")
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--pad", type=float, default=4.0,
                    help="padding in points around the bbox")
    args = ap.parse_args()

    if not args.pdf.exists():
        print(f"error: {args.pdf} not found", file=sys.stderr)
        return 2
    try:
        doc = open_pdf(args.pdf)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not 1 <= args.page <= doc.page_count:
        print(f"error: page {args.page} out of range 1..{doc.page_count}",
              file=sys.stderr)
        return 2
    page = doc.load_page(args.page - 1)

    if args.list:
        regions = candidate_regions(page)
        if not regions:
            print("no figure-sized regions detected; pass --bbox x0,y0,x1,y1 "
                  "in PDF points (origin top-left, y down) and check the "
                  "crop, since viewers differ in which origin they display")
        for i, r in enumerate(regions, 1):
            print(f"  candidate {i}: --bbox "
                  f"{r.x0:.0f},{r.y0:.0f},{r.x1:.0f},{r.y1:.0f}"
                  f"   ({r.width:.0f}x{r.height:.0f} pt)")
        if regions:
            print("  boxes follow the drawing, not its text: widen one whose "
                  "axis labels lie outside, then look at the crop")
        return 0

    if not args.bbox or not args.out:
        print("error: --bbox and --out required (or use --list first)",
              file=sys.stderr)
        return 2
    if args.out.suffix.lower() not in RASTER_SUFFIXES:
        print("error: --out must end in .png, .jpg or .jpeg (a raster crop "
              "for \\includegraphics; a cropped PDF would keep the text of the "
              f"whole page); got '{args.out.suffix}'",
              file=sys.stderr)
        return 2
    try:
        values = [float(v.strip()) for v in args.bbox.split(",")]
    except ValueError:
        print("error: --bbox must contain four numeric values: x0,y0,x1,y1",
              file=sys.stderr)
        return 2
    if len(values) != 4 or not all(math.isfinite(value) for value in values):
        print("error: --bbox must contain four finite values: x0,y0,x1,y1",
              file=sys.stderr)
        return 2
    x0, y0, x1, y1 = values
    if x1 <= x0 or y1 <= y0:
        print("error: --bbox requires x1 > x0 and y1 > y0", file=sys.stderr)
        return 2
    if args.dpi <= 0 or args.pad < 0:
        print("error: --dpi must be positive and --pad cannot be negative",
              file=sys.stderr)
        return 2
    clip = fitz.Rect(x0 - args.pad, y0 - args.pad,
                     x1 + args.pad, y1 + args.pad) & page.rect
    if clip.is_empty or clip.width <= 0 or clip.height <= 0:
        print("error: --bbox does not overlap the requested page", file=sys.stderr)
        return 2
    mat = fitz.Matrix(args.dpi / 72, args.dpi / 72)
    crop = page.get_pixmap(matrix=mat, clip=clip)
    try:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        crop.save(args.out)
    except Exception as exc:
        print(f"error: cannot write {args.out}: {exc}", file=sys.stderr)
        return 2
    print(f"wrote {args.out} ({clip.width:.0f}x{clip.height:.0f} pt "
          f"@ {args.dpi} DPI)")
    return 0


if __name__ == "__main__":
    sys.exit(run_script(main, "crop_figure.py", "the crop request"))
