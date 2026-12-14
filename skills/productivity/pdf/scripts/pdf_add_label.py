#!/usr/bin/env python3
"""Place one or more text labels in a page corner as real vector text.

Corner placement is measured, not guessed: the target page is rasterised and the
ink bounding box of the corner region is computed, so the label lands in free space
instead of on top of handwriting. Text is written with pymupdf's insert_text, so it
stays selectable and searchable.

Needs pymupdf and numpy (see references/ocr-extraction.md for the pymupdf
environment block).

Examples:
  pdf_add_label.py in.pdf -o out.pdf --page 1 --corner top-right \\
      --text "2813688 Yilin Zhao" --text "2792996 the user the user"
  pdf_add_label.py in.pdf -o out.pdf --page 1 --corner top-right \\
      --lines names.txt --font-size 11 --margin 17 --probe probe.png
"""
from __future__ import annotations

import argparse
import json
import sys

CORNERS = ("top-right", "top-left", "bottom-right", "bottom-left")


def _corner_box(page_w: float, page_h: float, corner: str, margin: float):
    """(x0, y0, x1, y1) in PDF points of the region a corner label may occupy."""
    if corner == "top-right":
        return page_w * 0.5, 0.0, page_w, page_h * 0.25
    if corner == "top-left":
        return 0.0, 0.0, page_w * 0.5, page_h * 0.25
    if corner == "bottom-right":
        return page_w * 0.5, page_h * 0.75, page_w, page_h
    return 0.0, page_h * 0.75, page_w * 0.5, page_h


def _ink_bbox(page, box, dpi: int):
    """Dark-pixel bounding box of `box` in PDF points, or None when the region is blank."""
    import numpy as np

    x0, y0, x1, y1 = box
    clip = pymupdf.Rect(x0, y0, x1, y1)
    pix = page.get_pixmap(dpi=dpi, clip=clip)
    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    gray = arr[:, :, :3].mean(axis=2)
    dark = gray < 130
    ys, xs = np.nonzero(dark)
    if len(xs) == 0:
        return None
    sx = (x1 - x0) / pix.width
    sy = (y1 - y0) / pix.height
    return (
        x0 + xs.min() * sx, y0 + ys.min() * sy,
        x0 + xs.max() * sx, y0 + ys.max() * sy,
    )


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    parser = argparse.ArgumentParser(description="Add a corner text label to a PDF page.")
    parser.add_argument("pdf", help="Input PDF path")
    parser.add_argument("-o", "--output", required=True, help="Output PDF path")
    parser.add_argument("--page", type=int, default=1, help="1-based page number (default: 1)")
    parser.add_argument("--text", action="append", default=[], help="One label line; repeat for more")
    parser.add_argument("--lines", help="File with one label line per row")
    parser.add_argument("--corner", default="top-right", choices=CORNERS)
    parser.add_argument("--font", default="helv", help="pymupdf base-14 font name (default: helv)")
    parser.add_argument("--font-size", type=float, default=11.0)
    parser.add_argument("--leading", type=float, default=13.5, help="Baseline spacing in points")
    parser.add_argument("--margin", type=float, default=17.0, help="Distance from the page edge")
    parser.add_argument("--color", default="#000000", help="Text colour as #RRGGBB")
    parser.add_argument("--probe-dpi", type=int, default=200, help="Raster DPI used to measure ink")
    parser.add_argument("--probe", help="Write a PNG crop of the corner region here")
    args = parser.parse_args()

    lines = list(args.text)
    if args.lines:
        with open(args.lines, encoding="utf-8") as fh:
            lines += [ln.strip() for ln in fh if ln.strip()]
    if not lines:
        print("Error: pass --text (repeatable) or --lines", file=sys.stderr)
        return 2

    try:
        import pymupdf
    except ImportError:
        print("Missing dependency: 'pymupdf' is not importable here; see the pymupdf environment "
              "block in references/ocr-extraction.md", file=sys.stderr)
        return 2

    doc = pymupdf.open(args.pdf)
    if not 1 <= args.page <= doc.page_count:
        print(f"Error: page {args.page} out of range 1-{doc.page_count}", file=sys.stderr)
        return 3
    page = doc[args.page - 1]

    pw, ph = float(page.rect.width), float(page.rect.height)
    region = _corner_box(pw, ph, args.corner, args.margin)
    bbox = _ink_bbox(page, region, args.probe_dpi)

    if args.probe:
        pix = page.get_pixmap(dpi=args.probe_dpi, clip=pymupdf.Rect(*region))
        pix.save(args.probe)

    # Baselines measured from the top-left origin; the corner decides the anchor.
    widths = [pymupdf.get_text_length(ln, fontname=args.font, fontsize=args.font_size) for ln in lines]
    block_h = args.leading * (len(lines) - 1) + args.font_size
    color = tuple(int(args.color[i:i + 2], 16) / 255.0 for i in (1, 3, 5))

    placed = []
    for i, (line, w) in enumerate(zip(lines, widths)):
        if args.corner.endswith("right"):
            x = pw - args.margin - w
        else:
            x = args.margin
        if args.corner.startswith("top"):
            y = args.margin + args.font_size + i * args.leading
        else:
            y = ph - args.margin - block_h + args.font_size + i * args.leading
        page.insert_text((x, y), line, fontname=args.font, fontsize=args.font_size, color=color)
        placed.append({"text": line, "x": round(x, 2), "y": round(y, 2), "width": round(w, 2)})

    doc.save(args.output, garbage=3, deflate=True)

    report = {
        "output": args.output,
        "page": args.page,
        "corner": args.corner,
        "placed": placed,
        "corner_region": [round(v, 2) for v in region],
        "ink_bbox_in_corner": None if bbox is None else [round(v, 2) for v in bbox],
        "corner_is_clear": bbox is None,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
