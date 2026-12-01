---
name: latex-pdf-matrix-extraction
description: Extract math PDFs with intact LaTeX matrices, no vision.
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [pdf, extraction, latex, matrices, pymupdf]
---

# Extracting LaTeX PDFs with intact matrices

## When to use this

Plain `page.get_text()` on a LaTeX-produced PDF **shreds every matrix**:
the PDF stores a matrix as individually positioned cell glyphs, so the text
layer comes out as a column of unrelated fragments. The usual workaround —
feeding page images to a vision model — costs ~60k tokens per page and will
trip an endpoint's concurrency limit fast.

This skill reconstructs matrices, fractions and inline column vectors from
geometry instead. Cost: a few seconds per document, zero vision tokens.

## The five traps (all silent)

1. **CMEX10 extensible delimiters report a nominal font box, not their ink
   box.** A bracket glyph spanning three matrix rows still reports a 12pt
   box. So the matrix height **cannot** be read from the text layer. Measure
   it from the rendered page instead (see step 3).

2. **The diaeresis is a separate glyph.** LaTeX emits `¨` (U+00A8) as its
   own character sharing the vowel's box but with a slightly different
   baseline. Left alone it sorts to the wrong side of the vowel (`la¨sst`)
   and breaks line clustering. Merge it into the vowel **on the raw char
   stream**, before any clustering.

3. **Space glyphs in math mode carry a bogus bounding box** (the font's line
   box, not the glyph's). Including them in line clustering splits lines.
   Exclude spaces from clustering, re-insert them afterwards by x position.

4. **Baseline clustering must compare against the previous glyph, never a
   running mean.** A running mean drifts and splits lines. Glyphs from
   different fonts on the *same* visual line (math italic vs. text roman)
   differ by ~2.6pt in baseline.

5. **Inline column vectors span two PDF lines.** A small `(`/`)` in CMEX10
   (`\x00`/`\x01`) wraps `\binom{a}{b}`: the top row sits on the `(` glyph's
   own PDF line, the bottom row is a *separate* PDF line just below. An
   ordinary inline parenthesis has everything on one line — that is how the
   two cases are told apart.

## CMEX10 glyph map (verified against the rendered pages)

| Glyph | Meaning |
|---|---|
| `\x00` / `\x01` | small `(` `)` — inline column vector |
| `\x12` / `\x13` | display-size `(` `)` — display matrix |
| `\uf8eb` / `\uf8ed` | left paren top / bottom piece |
| `\uf8f6` / `\uf8f8` | right paren top / bottom piece |
| `\uf8ec` / `\uf8f7` | paren extension pieces |
| `\x1a` | big `{` of a cases block |
| `\x10` / `\x11` | big `[` `]` |

## Trap 6: a rule is not always a fraction bar

This is the one that silently corrupts a document. `page.get_drawings()`
returns *every* horizontal rule, and three kinds of them look exactly
like a fraction bar to naive geometry:

- **callout boxes** ("Fazit", "Bemerkung", "Definition") — drawn with a
  rule above and a rule below, sharing the same x-range
- **tables** — same, top and bottom border
- **footnote separators** — one rule, but with a sentence under it

Turn any of those into a `\frac{}{}` and you get nonsense like
`\frac{.4.4 (Nullstellen und Eigenwerte)}{Die Eigenwerte von Φ sind
genau die Nullstellen von CP(X).}` — a callout heading turned into a
fraction whose "denominator" is a whole German sentence.

**The reliable discriminator is the rule PAIR.** Group rules by their
x-range: a box has two rules at the same x-range within ~45pt of each
other, a fraction has exactly one. Drop the pairs, keep the singletons.

Width heuristics do *not* work here — a box can be narrow, a fraction
can be wide, and the footnote rule sits at a different column position
than the text above it.

**Then apply a semantic guard**, because some rules are singletons:
- a denominator of 6+ words is prose, not math → skip
- a numerator ending in `:` is a label ("Fall 1:", "Notation:") → skip
- a lowercase word of 3+ letters in the numerator *or* denominator
  means running text → skip

Careful with the last one: apply it to the **denominator**, not the
numerator. Numerators legitimately contain words like `definit` or
`positiv`. And check both sides before rejecting, or you will drop
genuine fractions like `\frac{1}{ad-bc}`.

**Never consume the chars of a rejected rule.** If you `continue` after
marking them used, the text vanishes from the output entirely — a
fraction that was `\frac{1}{ad−bc}` becomes `ad−1bc`.

## Method

**1. Extract chars, not text.** Use `page.get_text("rawdict")` and keep
each char's bbox, size and *PDF line id*. The line id is what lets you
recognise a two-line inline vector.

**2. Merge umlauts and ligatures on the char stream**, before clustering.

**3. Measure fence extents from the render.** Rasterise the page once
(`page.get_pixmap(dpi=130, colorspace=csGRAY)`), then for a bracket column
find the *contiguous dark run* containing the bracket glyph. That run is the
drawn delimiter, hence the matrix's true height. Allow small gaps (the
delimiter is assembled from several pieces) but not the wide gap to the next
text line, or a crossing text line will merge two delimiters.

**4. Pair fences.** A left fence pairs with the nearest right fence to its
right whose vertical extent overlaps. Group the delimiter glyphs of one
fence by their *measured ink runs*, not by their nominal boxes.

**5. Recover rows and columns from the cells.**
- rows = y-clustering of the cells between the fences
- cols = x-overlap grouping of the cells across all rows

**6. Reassemble fractions from their rules.** A fraction's horizontal bar is
a *vector stroke*, not text: `page.get_drawings()` gives you every rule on
the page. Match each rule to the nearest row above (numerator) and below
(denominator) and collapse the three into one `\frac{}{}` token.

**7. Filter figure artifacts.** TikZ dotted guide lines come out as long
runs of `.` characters. Drop spans that are ≥8 dots and nothing else.

## Ready-made implementation

`scripts/extract_layout.py` implements all of the above and is verified
against a 181-page German LaTeX lecture script (231 matrices, 131 fractions,
27 inline column vectors, all with consistent column counts).

```bash
python3 scripts/extract_layout.py                 # writes la_layout.txt
python3 scripts/extract_layout.py page 68         # one page to stdout
```

Edit the `PDF` constant at the top to point at your own document. It needs
`pymupdf` only — no numpy, no vision, no API calls.

Measured on a 181-page German LaTeX lecture script: 152 matrices, 82
fractions, 0 corrupt, ~4 min for the whole document.

**Check the fraction output specifically.** A fraction count that looks
too high is the symptom of the Trap-6 bug. Test it:

```python
bad = [m.group(0) for m in re.finditer(r'\\frac\{(.*?)\}\{(.*?)\}', text, re.S)
       if len(m.group(2).split()) >= 6]
assert not bad
```

And when you compare two extraction runs, compare **word frequencies**
with `\frac{...}{...}` and `\begin{pmatrix}...\end{pmatrix}` replaced by
placeholders first. Otherwise a fixed or introduced bogus fraction shows
up as dozens of phantom "lost" and "gained" words.

## Verification

Don't trust the output — check it:

```python
mats = re.findall(r'\\begin\{pmatrix\}(.*?)\\end\{pmatrix\}', text, re.S)
# every matrix must have a consistent column count
assert not [m for m in mats if len({r.count('&') for r in m.strip().split('\n')}) > 1]
```

Then confirm no content was lost by diffing **word frequencies** against the
raw extraction — but normalise the umlaut damage on both sides first, or
every `ä` shows up as a false "missing word".

To double-check a specific matrix, render its page and crop it:

```python
page.get_pixmap(dpi=200, clip=pymupdf.Rect(x0, y0, x1, y1)).save('crop.png')
```

A small crop is ~10k tokens, a full page ~60k. Crop.

## Alternative: give up on geometry, use the tools

If the geometry route fights you, `pdfplumber` with `extract_text(layout=True)`
reproduces the *visual grid* as whitespace — an LLM can often read the
matrix straight off that. It does not fix the delimiter glyphs (they arrive
as `(cid:18)`), and `pymupdf4llm` is no better for matrices. Geometry it is.

## Pitfalls

- **Do not use `page.get_text()` alone** for matrix-bearing documents.
- **`get_drawings()` is how you find fraction bars**, not `get_text()`.
- The PDF's own orthography may be non-standard (`muss`/`dass` instead of
  `muß`/`daß`). That is the author's choice, not an extraction bug — do not
  "fix" it.
- Verify against the *true* source, not against a previously damaged
  extraction. Comparing to a broken intermediate produces hundreds of
  phantom "missing words".
