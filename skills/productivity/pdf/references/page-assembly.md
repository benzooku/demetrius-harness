# Assembling a PDF from page photos and scans

Covers two jobs that look similar but are separate decisions:

1. **Putting page images into a PDF** (phone photos of paper, scans, screenshots).
2. **Deciding what order they go in** and proving the result is right.

For text extraction from such a PDF see `references/ocr-extraction.md`.

## Script

```bash
"$PY" scripts/pdf_assemble_pages.py page1.jpg page2.jpg -o out.pdf
"$PY" scripts/pdf_assemble_pages.py --base existing.pdf shot_a.jpg shot_b.jpg -o out.pdf \
    --contact-sheet sheet.png
```

The argument order IS the page order. `--base` pages come first. The script trims the
background, deskews, fits each sheet onto an A4 page (200 DPI, 16 pt margin) and
merges. `--contact-sheet` writes a grid of the finished pages so the whole result can
be reviewed in one look.

## Step 1: Establish the order from content, not from the paste order

Users paste or attach page images in whatever order they grabbed them, which is
frequently not the document order. **Derive the order from what is written on the
pages.**

Read every candidate page and the pages already in the PDF before ordering anything.
The signals, strongest first:

- **Printed page numbers** on the sheet - the ground truth when present.
- **Heading continuity**: a page starting "Aufgabe 3" follows a page ending "Aufgabe 2".
- **Part labels**: `a)`, `b)`, `c)`, `d)`, `e)` on each page. The set of labels tells
  you the sequence even when the handwriting is unreadable.
- **Prose that runs across a page break**: a page beginning "Also gibt es ein j in [+] ..."
  continues the proof on the page before it. Mid-sentence starts are the giveaway that a
  page is a continuation, not a new document section.

When the paste order and the content order disagree, use the content order and say so
in the report - name the two orders that were swapped. When the content is genuinely
ambiguous (two pages both labelled `a)` with no running header), ask; do not guess.

**Also decide where the new pages sit relative to the existing PDF.** New pages usually
belong at the end, but they can belong in the middle (a scan that fills a gap between
two solution pages). Compare the last thing on the previous page with the first thing
on the new page.

## Step 2: Clean the photo

Phone photos of paper carry a desk or table background, a slight rotation, and
sometimes a shadow. All three are fixable with numpy + PIL alone - no OpenCV needed:

- **Trim the background**: convert to greyscale, a pixel is "background" when it is
  much darker than the paper; find the longest run of rows/columns that are mostly
  paper and crop to it.
- **Deskew**: maximise the contrast of the row-brightness profile over a small angle
  range (-2.5 to +2.5 degrees is plenty for a phone held over a desk). Rotate, then
  trim again, because the rotation adds wedge-shaped corners.
- **Scale**: target the DPI you want the page to be at (200 DPI reads well and keeps
  the file small). A 2560x3584 phone photo is far more than 200 DPI A4 needs.

Fill rotation wedges with the median colour of the paper, not black - black wedges read
as damage.

## Step 3: Label the pages (names, IDs, headers)

A label must not land on top of content, and the position comes from the page itself, not from memory of what the page looked like.

**Crop the region before you place anything.** Render the target page and cut out the exact region you intend to write into, then look at that crop. A full-page thumbnail read misplaces small features - a corner tab on the left reads as a tab on the right - and you end up writing over handwriting or into the wrong corner. One crop of the corner answers the question; a full-page read does not.

**Measure the ink to find the free space.** Convert the render to greyscale and find the rows and columns that carry real content. On squared paper the faint grid lines sit well above the dark threshold, so the measurement sees the handwriting and not the ruling.

```python
import numpy as np
from PIL import Image
g = np.asarray(Image.open("page.png").convert("L"))
dark = g < 130                       # handwriting is dark; grid lines are not
rows = np.nonzero(dark.mean(axis=1) > 0.003)[0]
cols = np.nonzero(dark.mean(axis=0) > 0.003)[0]
# pixel coordinates; multiply by 72/dpi for PDF points
```

**Write the label as real text, not a picture.** `pymupdf`'s `insert_text` keeps the label selectable and searchable, which a pasted image is not. Measure the string instead of guessing the x when right-aligning:

```python
import pymupdf
doc = pymupdf.open("out.pdf")
page = doc[0]
right = page.rect.width - 17         # margin from the page edge, in points
text = "2792996 the user the user"
w = pymupdf.get_text_length(text, fontname="helv", fontsize=11)
page.insert_text((right - w, 34), text, fontname="helv", fontsize=11, color=(0, 0, 0))
doc.save("named.pdf")
```

`fontname="helv"` is the built-in Helvetica and needs no font file on disk. Coordinates are PDF points with the origin at the TOP-left, so a top-right label is `x = page_width - margin - text_width` and `y` is the baseline.

**Verify the label landed.** Read the text layer back out of the saved file and confirm the page count is unchanged, then render the corner again and look at it. A label on an image-only PDF has exactly two checks: the text layer, and the rendered pixels.

## Step 4: Verify the result

**An empty text layer proves nothing.** For an image-only PDF, `extract_text()` returns
the empty string on the original and on the output alike, so comparing extracted text
before and after a change is a check that always passes. It is the same as comparing
`"" == ""`. Compare *rendered pixels* instead.

Render and read with vision:

```bash
"$PY" scripts/pdf_page_image.py out.pdf --pages 1-N --dpi 150 --out-dir imgs/
```

Then read the images with `vision_analyze` and check the actual question: which page
carries which part, is any page blank or double, is the order the intended one. For
many pages, tile them into one grid image (the `--contact-sheet` flag does this) and
review that single image instead of one call per page.

Also confirm the mechanical facts: page count of the output, and that the original
file is still on disk untouched unless the user asked for it to be replaced.

## Pitfalls

- **A downscaled render misleads about position.** A vision read of a full page, or of a crop rendered at low DPI, puts features in the wrong place - a corner tab on the left came back as "top right". Before committing to a coordinate, measure the pixels: threshold the render and take the dark-pixel bounding box of the region you plan to write into. When a pixel measurement and a vision read disagree, crop that exact region and look at it; the crop resolves what neither number nor thumbnail can.
- **Do not trust the paste order.** It is the single most common failure in this task:
  the pages get in with the sequence reversed or interleaved, and the document reads
  as nonsense.
- **Text comparison on image-only PDFs is a false check.** Both sides are empty, so it
  reports success while proving nothing. Verify on rendered pixels.
- **`extract_text()` returning empty on a scanned PDF is expected**, not a bug and not
  a reason to claim the page has no content.
- **Keep the source PDF.** Write a new file. The user may want the original back, and a
  page-removal step is destructive.
- **Report what a removal took with it.** When removing a page, say what was on it. A
  printed question sheet removed from a solution PDF means the questions are gone from
  the document even though the answers remain, and the user may not have intended that.
- **Installing packages is a last resort.** Deskewing and trimming are a few lines of
  numpy; pulling in OpenCV for it is not worth the install. If `pip` refuses because
  the environment is externally managed, use a venv in the scratch dir rather than
  `--break-system-packages`.
- **Do not silently reorder.** If the content order and the attachment order disagree,
  pick the content order and state the mapping in the report so the user can correct
  it in one line.
- **Name pages by content, not by filename.** Photos that arrive with opaque hash names
  (`dashboard_20261210_193118_479d8eb7.jpg`) carry no ordering information, and sorting
  them by filename or timestamp is as arbitrary as the paste order. Read them, then key
  the ordering on what is written on the page.
- **Pick one PDF library per operation.** `pypdf` and `pymupdf` each want to own the
  write path; writing with one and merging with the other silently drops page content
  and re-encodes everything. Do the text placement and the save in the same library
  that opened the file.
- **Stamp text as vector text, not a rasterized overlay,** when the target page is a
  scan. `insert_text` leaves the text selectable and searchable and keeps the file
  small; drawing it onto a rendered bitmap loses both and inflates the PDF.
