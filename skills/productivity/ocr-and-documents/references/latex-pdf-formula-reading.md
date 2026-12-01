# Reading formulas and headings in LaTeX-authored PDFs

Applies to textbooks, lecture notes, and papers produced by LaTeX (pdfLaTeX,
XeLaTeX, typst, pandoc). The text layer exists and looks fine, but it is
lossy in exactly the places that matter for math.

## What the text layer does to a document

| On the page | In `get_text()` |
|---|---|
| `Definition` | `Deﬁnition` (ligature) |
| `hoffe` | `h¨oeffe` (accent split) |
| `ﬁeld` | `ﬁeld` |
| `\bigcap_{i\in I}` | `i∈I Mi` — the big operator and its limits are re-ordered |
| `\subseteq` | `⊆` (survives) or `⊂` (loses the bar) |
| `\mathbb{N}` | `N` (blackboard bold lost) |
| Superscript/subscript on a symbol | flattened inline |

So: **prose is readable, math is not, and heading levels are unreliable.**
A definition number can also sit at a different indent than expected, which
breaks naive "line starts with Definition" matching.

## The two-step workflow

**Step 1 — locate with the text layer.** The labels, numbering, and prose
survive well enough to find the passage and its page number:

```bash
cd ~/.hermes/cache/scratch
python3 -m venv v && ./v/bin/pip install pymupdf
./v/bin/python -c "
import pymupdf
d = pymupdf.open('/abs/path/book.pdf')
for i, p in enumerate(d):
    t = p.get_text()
    if '1.2.6' in t:
        print('=== PAGE', i+1, '===')
        print(t)
"
```

Note `i+1`: `get_text()` indices are 0-based, printed page numbers are 1-based.
Getting this off by one sends you to the neighbouring page and you will
re-read the passage as if the book were sloppy.

**Step 2 — read the math off the rendered page.** Render at 150-180 dpi and
look at it:

```bash
./v/bin/python -c "
import pymupdf
d = pymupdf.open('/abs/path/book.pdf')
for i in (14, 15):
    d[i].get_pixmap(dpi=160).save(f'pg{i+1}.png')
"
```

Then `vision_analyze` each PNG with a specific question: *"Read the two
display formulas exactly. What are the quantifiers used?"* — a targeted
question gets a targeted answer; a generic "what's on this page" gets prose
back and you lose the formula again.

Render the page **before and after** the located one. A definition's body
often starts at the bottom of one page and continues onto the next, and the
continuation carries the quantifier or the special case.

## Garbled heading: artifact or typo?

A heading that reads as nonsense in `get_text()` has two possible causes:

- **Ligature/extraction artifact** — the book is fine, the extractor is not.
- **A real typo in the source** — the rendered page shows the same garble.

Distinguish them by rendering. If the rendered page shows the garble, the
book has the typo and the honest move is to report it: *"the heading in the
book is printed as '(Durchschnitt relaoded)' — that looks like a typo in the
source, not an extraction artifact."* Do not silently correct it, and do not
paraphrase it as if it were a normal word. The user quoted the garbled
heading, so they have already seen it and wants to know what it says.

## Why vision rather than a math-aware extractor

marker-pdf does LaTeX/equation recognition, but it costs gigabytes of models
and rewrites the whole document, so page identity and section numbering get
shuffled. When the task is *"explain this one definition, keep the book's
numbering and wording"*, the render-and-look path is faster, cheaper, and
preserves exactly what the user will check against their own copy.
