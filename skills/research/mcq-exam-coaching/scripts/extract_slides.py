#!/usr/bin/env python3
"""Extract slide text from a lecture PDF into a page-marked text file.

Usage:
    python3 extract_slides.py "<path to Vorlesung NN - Topic.pdf>" [out.txt]

Writes the whole deck as text with a "--- PAGE n ---" marker per slide, so a
question can be cited back to its slide number. Run it with the SYSTEM python3
(not the execute_code sandbox interpreter): the sandbox python does not have
pymupdf, the system one does.

pdftotext/poppler is often absent; pymupdf is the dependable path here.
"""

import os
import sys


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2

    pdf_path = sys.argv[1]
    out_path = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(pdf_path)[0] + ".txt"

    try:
        import pymupdf
    except ImportError:  # older installs only ship the deprecated alias
        import fitz as pymupdf

    doc = pymupdf.open(pdf_path)
    chunks = []
    for index, page in enumerate(doc):
        chunks.append("\n--- PAGE %d ---\n" % (index + 1) + page.get_text())

    with open(out_path, "w") as handle:
        handle.write("".join(chunks))

    print("%s -> %s (%d pages, %d chars)" % (pdf_path, out_path, doc.page_count, sum(map(len, chunks))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
