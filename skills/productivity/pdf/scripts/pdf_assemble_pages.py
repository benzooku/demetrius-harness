#!/usr/bin/env python3
"""Assemble PDF pages from page photos/scans, in an explicit page order.

Pipeline per image: EXIF-normalise -> trim the background -> deskew -> fit the
sheet onto a page (A4 by default) -> embed as JPEG.

The order of the image arguments IS the order of the output pages. Derive that
order from the content of the pages (headings, part labels), not from the order
the user happened to paste them in.

Needs numpy, Pillow, reportlab and pypdf - all present in the documents
environment $PY from this skill's Prerequisites block.

Usage:
  "$PY" scripts/pdf_assemble_pages.py page1.jpg page2.jpg -o out.pdf
  "$PY" scripts/pdf_assemble_pages.py --base existing.pdf shots/*.jpg -o out.pdf \\
      --contact-sheet sheet.png
"""
from __future__ import annotations

import argparse
import io
import json
import math
import sys
import tempfile
from pathlib import Path

A4 = (595.28, 841.89)


def _longest_run(mask):
    """(start, end) of the longest contiguous True run in a 1-D bool sequence."""
    best_len = 0
    best = (0, -1)
    start = None
    for i, v in enumerate(mask):
        if v and start is None:
            start = i
        elif not v and start is not None:
            if i - start > best_len:
                best_len, best = i - start, (start, i - 1)
            start = None
    if start is not None and len(mask) - start > best_len:
        best_len, best = len(mask) - start, (start, len(mask) - 1)
    return best


def _paper_box(gray, dark_thresh=100, bright_frac=0.03):
    """Bounding box (left, top, right, bottom) of the paper inside a photo."""
    import numpy as np

    dark = gray < dark_thresh
    row_ok = dark.mean(axis=1) < bright_frac
    col_ok = dark.mean(axis=0) < bright_frac
    r0, r1 = _longest_run(row_ok)
    c0, c1 = _longest_run(col_ok)
    height, width = gray.shape
    if r1 < 0 or c1 < 0:
        return 0, 0, width, height
    return int(c0), int(r0), int(c1) + 1, int(r1) + 1


def _paper_color(im):
    """Median colour of the bright pixels - used to fill the rotate wedges."""
    import numpy as np

    arr = np.asarray(im)
    gray = np.asarray(im.convert("L"))
    mask = gray > 180
    if int(mask.sum()) > 100:
        return tuple(int(v) for v in np.median(arr[mask], axis=0))
    return (255, 255, 255)


def _estimate_skew(img, max_deg=2.5, step=0.05):
    """Rotation angle (degrees) that maximises row-profile contrast.

    The returned angle is measured with the same rotate() call that is later
    used to apply it, so the sign always matches.
    """
    import numpy as np
    from PIL import Image

    width = 900
    height = max(1, int(round(width * img.height / img.width)))
    gray = np.asarray(img.convert("L").resize((width, height)), dtype=np.uint8)
    ink = 255 - gray
    best_score, best_angle = -1.0, 0.0
    for angle in np.arange(-max_deg, max_deg + 1e-9, step):
        rot = Image.fromarray(ink).rotate(float(angle), resample=Image.BILINEAR, fillcolor=0)
        profile = np.asarray(rot, dtype=np.float32).sum(axis=1)
        score = float(np.sum(np.diff(profile) ** 2))
        if score > best_score:
            best_score, best_angle = score, float(angle)
    return best_angle


def _prepare(path, max_deg=2.5):
    """Photo -> clean, deskewed sheet. Returns (PIL image, skew angle)."""
    import numpy as np
    from PIL import Image, ImageOps

    im = Image.open(path)
    im = ImageOps.exif_transpose(im).convert("RGB")
    box = _paper_box(np.asarray(im.convert("L")))
    im = im.crop(box)
    angle = _estimate_skew(im, max_deg=max_deg)
    if abs(angle) >= 0.05:
        im = im.rotate(angle, resample=Image.BICUBIC, expand=True, fillcolor=_paper_color(im))
        box = _paper_box(np.asarray(im.convert("L")))
        im = im.crop(box)
    return im, angle


def _fit(im, page_w, page_h, margin, dpi):
    """Scale the sheet to fit the printable area; cap pixels at the target DPI."""
    from PIL import Image

    avail_w = page_w - 2 * margin
    avail_h = page_h - 2 * margin
    w_pt = im.width / dpi * 72.0
    h_pt = im.height / dpi * 72.0
    factor = min(avail_w / w_pt, avail_h / h_pt)
    w_pt *= factor
    h_pt *= factor
    target_px = max(1, int(round(w_pt / 72.0 * dpi)))
    if im.width > target_px:
        im = im.resize((target_px, max(1, int(round(im.height * target_px / im.width)))), Image.LANCZOS)
    return im, w_pt, h_pt


def _contact_sheet(pdf_path, out_path, cols=4, dpi=40):
    """Grid of every page of the output - one image to review the order."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import _raster
    from PIL import Image
    from pypdf import PdfReader

    page_count = len(PdfReader(pdf_path).pages)
    thumbs = []
    for pageno in range(1, page_count + 1):
        img = _raster.rasterize_page(pdf_path, pageno, dpi=dpi)
        if img is None:
            print(json.dumps({"contact_sheet": None, "reason": _raster.missing_hints()}))
            return None
        thumbs.append(img.convert("RGB"))
    if not thumbs:
        return None
    cols = max(1, min(cols, len(thumbs)))
    rows = math.ceil(len(thumbs) / cols)
    cell_w = max(t.width for t in thumbs)
    cell_h = max(t.height for t in thumbs)
    pad = 10
    sheet = Image.new("RGB", (cols * cell_w + (cols + 1) * pad, rows * cell_h + (rows + 1) * pad), "white")
    for i, thumb in enumerate(thumbs):
        x = pad + (i % cols) * (cell_w + pad)
        y = pad + (i // cols) * (cell_h + pad)
        sheet.paste(thumb, (x, y))
    sheet.save(out_path)
    return out_path


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    parser = argparse.ArgumentParser(description="Assemble PDF pages from page photos/scans.")
    parser.add_argument("images", nargs="+", help="Page images, in the order they should appear")
    parser.add_argument("--base", help="Existing PDF whose pages come first")
    parser.add_argument("-o", "--output", required=True, help="Output PDF path")
    parser.add_argument("--dpi", type=int, default=200, help="Target resolution (default 200)")
    parser.add_argument("--margin", type=float, default=16.0, help="Page margin in points (default 16)")
    parser.add_argument("--quality", type=int, default=88, help="JPEG quality (default 88)")
    parser.add_argument("--max-skew", type=float, default=2.5, help="Max deskew angle in degrees (default 2.5)")
    parser.add_argument("--contact-sheet", help="Also write a grid PNG of the result for review")
    parser.add_argument("--cols", type=int, default=4, help="Contact sheet columns (default 4)")
    args = parser.parse_args()

    for path in args.images:
        if not Path(path).is_file():
            print(f"Error: no such image: {path}", file=sys.stderr)
            return 2
    if args.base and not Path(args.base).is_file():
        print(f"Error: no such PDF: {args.base}", file=sys.stderr)
        return 2

    try:
        from pypdf import PdfReader, PdfWriter
        from reportlab.lib.utils import ImageReader
        from reportlab.pdfgen import canvas
    except ImportError:
        print(
            "Missing dependency: needs numpy, Pillow, reportlab and pypdf; rerun with the documents "
            "interpreter $PY from the pdf skill's Prerequisites setup block",
            file=sys.stderr,
        )
        return 2

    page_w, page_h = A4
    tmpdir = Path(tempfile.mkdtemp(prefix="pdf_assemble_"))
    sheet_pdf = tmpdir / "pages.pdf"
    book = canvas.Canvas(str(sheet_pdf), pagesize=(page_w, page_h))
    report = []
    for path in args.images:
        im, angle = _prepare(path, max_deg=args.max_skew)
        im, w_pt, h_pt = _fit(im, page_w, page_h, args.margin, args.dpi)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=args.quality, optimize=True)
        book.drawImage(
            ImageReader(buf.getvalue()),
            (page_w - w_pt) / 2.0,
            (page_h - h_pt) / 2.0,
            width=w_pt,
            height=h_pt,
        )
        book.showPage()
        report.append({"path": path, "skew_deg": round(angle, 2), "pixels": [im.width, im.height]})
    book.save()

    writer = PdfWriter()
    base_pages = 0
    if args.base:
        reader = PdfReader(args.base)
        if reader.is_encrypted:
            print(f"Error: {args.base} is encrypted; decrypt it first", file=sys.stderr)
            return 3
        for page in reader.pages:
            writer.add_page(page)
            base_pages += 1
    for page in PdfReader(str(sheet_pdf)).pages:
        writer.add_page(page)
    with open(args.output, "wb") as fh:
        writer.write(fh)

    result = {
        "output": args.output,
        "page_count": base_pages + len(args.images),
        "base_pages": base_pages,
        "images": report,
    }
    if args.contact_sheet:
        result["contact_sheet"] = _contact_sheet(args.output, args.contact_sheet, cols=args.cols)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
