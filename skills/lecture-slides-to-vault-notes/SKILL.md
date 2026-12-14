---
name: lecture-slides-to-vault-notes
description: "Turn lecture slide decks into atomic Obsidian study notes."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [lecture-slides, obsidian, study-notes, pdf, german, mathematics]
    related_skills: [obsidian, kit-modulhandbuch-vault-pack, math-concept-explanation, ocr-and-documents]
---

# Lecture slides → atomic vault notes

Turning a professor's slide deck into a set of **atomic, self-contained topic
notes** with real explanations, in the Obsidian vault.

This is a different artifact type from a module overview. A module overview
answers "what modules exist". This answers "I do not understand this
definition" — one concept per note, in enough depth that the reader can use
it without the deck open.

## When to use

- User attaches lecture slides (PDF) and asks for notes, explanations, a
  study pack, or "Aufschriebe mit Erklärungen".
- User asks to extend or improve existing notes for a lecture course and
  says they are "unverständlich", "nicht gut dargestellt", or "zu abstrakt".
- User asks to continue an existing course pack with the next lecture
  (Vorlesung 05, 06, ...).

Not for: module catalogs and handbooks (see `kit-modulhandbuch-vault-pack`),
or a one-off chat explanation of a single concept (see
`math-concept-explanation`).

## The quality bar (this is the part users complain about)

Formally correct but pedagogically dead notes are the standard failure and
the reason a user says "das ist unverständlich". A definition note is **not
done** without all four of these:

1. **An intuition anchor.** What the object *is* in plain language before the
   formal definition. "A regular expression is a way of writing down a
   language" — not "a regular expression is defined inductively as follows".
2. **A worked read/compute procedure.** How do you *use* the definition on a
   concrete input, step by step, with the intermediate values written out.
   A definition you cannot run is not understood.
3. **A bridge to what the user already knows.** For a formal-language course:
   how this differs from the regex syntax in `grep`/Python, and which of the
   familiar operators exist here and which do not. For anything else: the
   concrete everyday artifact it models.
4. **Failure modes.** Where learners typically get it wrong, with the
   mechanism, not just "be careful".

Also: **the user explicitly invites outside sources** for explanation quality
("du kannst gerne wissen aus dem internet nutzen"). When the deck is
formally terse, consult reference material and use it to build the intuition
layer, while keeping every claim about *the course* grounded in the slides.

## Procedure

**1. Extract the slide text.** Use `pymupdf`, not `pdftotext`.

```bash
python3 -c "
import pymupdf
d = pymupdf.open('slides.pdf')
for i, p in enumerate(d):
    print(f'--- PDFSEITE {i+1}'); print(p.get_text())
"
```

`pdftotext` returns **empty output** on these slide decks while `pymupdf`
returns the full text layer. Both tools are installed; only one of them
handles the deck's font encoding. If a deck yields nothing, switch the
extractor before concluding the slides are image-only.

**2. Decide the pack layout before writing anything.** Read the existing pack
first — its naming style and section layout are the spec. Default for a
course pack:

```
<Course>/
├── README.md                  ← index, links every note
├── 00 Übersichten/            ← chapter overviews, glossary, formula sheet, exam topics
├── 01 Themen/                 ← the atomic notes, NN-prefixed
└── Vorlesung NN.pdf           ← the original decks, unmodified
```

Every note in `01 Themen/` gets the **same seven sections**, in this order:
Definition → Erklärung → Beispiele aus der Vorlesung → Zusätzliche Beispiele
(eigene) → Typische Fehler → Merksätze → Siehe auch.

(The examples section is named after its source: a slides-based module says
"Beispiele aus der Vorlesung", a script-based one says "Beispiele aus dem
Skript". Both are accepted by the pack checker.)

Plus, always: YAML frontmatter with `tags` and `aliases`, a `> **Kurzfassung.**`
line, a `**Quelle:**` line naming lecture and slide range, and a closing
`→ zurück zu [[<Course>/README]] · [[Kapitel N …]]` backlink.

**The backlink path is mandatory.** Write `→ zurück zu
[[KIT Informatik BSc WS2026-27/Lineare Algebra 1/README]]`, never a bare
`[[README]]`. The vault holds one `README.md` per course pack, so Obsidian
resolves a bare `[[README]]` to whichever file it happens to pick — in this
vault that was the README from an unrelated folder. The same applies to every
other wikilink that names a file which exists in more than one place
(`[[Uebungsblaetter]]`, `[[Kapitel 1 …]]`): qualify it with its path
relative to the vault root.

**3. Number the notes up front, then never renumber casually.** See the
numbering pitfall below.

**4. Write the notes.** Parallelize with `delegate_task` — one subagent per
chapter/slide range — giving each an explicit per-file list with exact
filenames, the exact section template, the allowed wikilink targets, and the
source page range. Fan-out is much faster than serial writing for a
30-note pack.

**5. Verify every mathematical claim mechanically.** Not by reading. See
`references/math-claim-verification.md` — this is the step that catches the
errors that survive a careful read.

**6. Verify the pack structurally.** `scripts/check_pack.py` audits LaTeX
balance, wikilink resolution, and section counts. Run it before declaring
done, and again after any edit pass.

**6b. Render every formula with KaTeX.** A brace-count regex is not a LaTeX
parser. `scripts/katex_check.js` extracts every `$…$` and `$$…$$` span from
the pack and renders it with `katex.renderToString(..., {throwOnError:true})`,
reporting file, line and the offending TeX. This catches the errors a regex
misses: `\text{…}` with an unbalanced brace, a stray `}` at the end of a
display formula, a `$` nested inside `\text{}`. Set it up with
`npm install katex` in a scratch dir. Run it on the WHOLE pack, not only the
new notes — pre-existing notes carry old render bugs. Expect a real number of
hits on an established pack; fix them, they are cheap.

**The KaTeX audit has a blind spot: a formula inside backticks.** The
extractor finds the `$…$` span wherever it sits, so `` `$x \in M$` `` renders
as valid TeX and the audit passes — but Obsidian renders inline code before
math, so the reader sees literal code and no formula at all. The audit
reports no error, the note looks fine in the source, and the symptom only
appears in the app. After the KaTeX run, check for the wrapper separately:
`python3 <obsidian-skill>/scripts/check_math.py <pack-dir>` flags a formula
inside backticks, an unbalanced `$`, a raw `|` inside `$…$` in a table row
(that ends the cell and silently adds a column), and a formula that starts
with a bare `{` (a LaTeX group that renders as nothing). Delegated writers
produce the backtick wrapper often, because a slide's formula arrives as
text and quoting it looks like the safe way to keep it literal.

**6c. Check the exercise-sheet solutions numerically, not by eye.** An
Übungsblatt answer embedded in a note can carry a correct final value with a
wrong intermediate, or be wrong outright because a base subscript was
misread. Recompute each one with exact arithmetic (`fractions.Fraction` for
fractional parts, `struct.pack`/`unpack` for IEEE 754) and compare against
the note's stated numbers. For base-conversion tasks, verify the digit string
is valid in the claimed base — a digit ≥ base proves the reading is wrong.
For Boolean formulas, evaluate them: `scripts/bool_eval.py` parses the
formula out of the note and checks it against the truth table at every
assignment.

**7. Sync and confirm the remote.** One-way `rclone sync`; the local vault is
source of truth. Confirm the remote file count matches and spot-check bytes,
not just names.

## Rewriting an existing pack that failed the quality bar

When the user says the notes themselves are the problem ("die sind alle eher
schlecht, zu kompliziert und ohne direkte einfache Beispiele"), a full rewrite
is the task, not a patch of individual notes. The source material exists; the
defect is the register.

Full procedure: **`references/pack-rewrite.md`**. Read it before starting. The
rules that must never be skipped:

- **Back up first.** The KIT vault is not under version control, so an overwrite
  has no undo: `cp -a <pack> ~/backups/<pack>-<date>`, then confirm the count.
- **The script PDF is the truth, the old note is material.** Rewriting from the
  old note reproduces its register, which is the defect being fixed.
- **The style contract goes in a file, not in each prompt**, and it is enforced
  by `scripts/note_contract_check.py`, not by reading. A writer subagent cannot
  see its own register. **Use that script for `01 Themen/`; do not hand-roll a
  second checker for topic notes** — it is already parameterised for section
  lists, forbidden old headings, the formula-free plain-language section, example
  and bullet counts, sentence length and dead wikilinks.
- **`00 Übersichten/` is a second document class with its own contract and its
  own checker.** The topic checker will fail every overview file for the wrong
  reason, and a single line window cannot cover a formula sheet and an index.
  See `references/overview-documents.md` for the per-type defects, the checks and
  the dispatch order.
- **Pilot on notes from different chapters, then read the output** before
  fanning out. A contract flaw found after the pack is rewritten costs the pack.
- **A wave that reports `failed` may still have written its files.** Inventory
  the target notes before re-dispatching anything; see
  `references/pack-rewrite.md` step 7.
- **Inventory the old pack's metadata fields before fixing the preserve-list.**
  A contract written from sample notes misses a field that exists in only a few
  notes, every writer then deletes it silently, and the checker passes because it
  only knows the fields the contract names. Count the field labels across the
  whole pack and add each one as "copy when present, never invent"; see
  `references/pack-rewrite.md` step 3.
- **Diff preserved lines against the backup after any restore-patch.** A fuzzy
  patch that cannot match its anchor exactly overwrites the neighbouring preserved
  line. Read the exact line first, then compare the lines themselves, not just
  the field count.
- **Audit the finished pack for content loss against the backup, not only for
  contract violations.** Both checkers pass on a note that dropped a paragraph,
  because they only know the rules the contract names. Compare the numbered
  script statements the old notes cited against the new ones, spot-check whether
  the statement or only the citation is gone, and report the real losses by name;
  see `references/pack-rewrite.md` step 10.

## Pitfalls

- **Reading a *number* off a slide as a plain digit string when it is a subscripted base.** A slide title `Horner: 11110 nach Basis 7` is really `111₁₀ nach Basis 7` — the PDF text layer flattens the subscript into the digit run, and `11110` is a 5-digit number that does not exist in the slide. Always re-read the *slide's own arithmetic* to decide: `111 % 7 = 6` with `111 / 7 = 15` proves the operand is the 3-digit number `111`, so the title must mean `111₁₀`.
- **Trusting the official Musterlösung over your own recomputation — and vice versa.** The KIT Übungsblatt 01 solution sheet prints `376₉ − A8₁₆ = 143₁₀ = 217₈`, but the sheet itself says `376₉ − A8₁₆`, and `376₉ = 312`, `A8₁₆ = 168`, so `312 − 168 = 144 = 220₈`. The solution sheet evidently computed with `375₉ = 311`. When the official and the exercise disagree, recompute from the **printed exercise** and add a short remark to the note stating the discrepancy rather than silently picking one side.
- **A "correct-looking" claim about Hamming error correction that is false.** "(7,4) is perfect" means every one of the 128 words lies within distance 1 of exactly one codeword — it does **not** mean that a 2-bit error has no nearby codeword. Brute force over all 16 codewords and all 336 two-bit-error patterns: the true codeword sits at distance 2 and there is exactly **one** codeword at distance 1 — but it is the **wrong** one, so the decoder miscorrects. Never write "bei einem 2-Bit-Fehler existiert keines".
- **Reading a negated variable off the PDF text layer of a Boolean-algebra sheet.** The text layer renders an overbar as a *combining* character that attaches to the **wrong** variable: KIT Übungsblatt 03 prints `f5(c,b,a) = (((a ↔ b) → c) ∨ ((b ↔ c) ∧ ā))`, but the extracted text reads `((a̸ ↔b) →c) ∨ ( (b ↔c) ∧a )` — the bar appears on the *first* `a` and is missing on the *last* one. The two readings are different functions, and the error is silent. **Render the formula to an image and read it** (`get_pixmap(dpi=400)` on a tight crop around the formula, higher dpi for the small bars) whenever a negation bar is load-bearing. Note that the strikethrough-style glyph over a *group* (e.g. `f4 = ((\overline{a ∧ b} ∨ c) ∧ …)`) is even easier to misread — the bar spans the whole parenthesized term.
- **Reading a tutor slide's geometric diagram from the text layer.** Slide content that lives in a picture (a ring of binary numbers, a 7-segment display, a truth table with arrows) comes out of `get_text()` as a flat soup of digits with **no relation between them** — the arrow directions and the segment layout are simply not in the text. Render the slide (`get_pixmap(dpi=200+)`, then crop) and read the picture. For a 7-segment display the label order also has to be taken from the figure itself (e.g. `F`=top, `A`=upper-right, `B`=lower-right, `C`=bottom, `D`=lower-left, `E`=upper-left, `G`=middle), not from the usual `a`..`g` convention.
- **Trusting `pdftotext`.** It silently returns nothing on these decks.
  `pymupdf` reads the same file fine. Never conclude "image-only PDF" from an
  empty `pdftotext` — re-extract with `pymupdf` first.
- **The text layer mangles exponents.** A slide reading `32𝑛−1` in extracted
  text is ambiguous between `3^{2^n}` and `3^{2n-1}`; the superscript
  structure is lost. When an exponent is load-bearing, **render the slide to
  an image and read it** (`page.get_pixmap(dpi=...)` + `vision_analyze`), and
  crop tight around the formula. Guessing the exponent produces a note that is
  confidently wrong.
- **Writing `NNa` to avoid renumbering.** A `24a` suffix breaks the numeric
  scheme, and repairing it later means renumbering every following note and
  rewriting every wikilink that points at them. **Decide the final number
  before the first write.** If a new note goes in the middle, renumber the
  tail first (descending, so no collisions), then rewrite the links in one
  scripted pass, then verify zero broken links.
- **Renaming a file without rewriting the links that point at it.** Obsidian
  wikilinks are exact-match on the basename and **dead links render
  silently**. After any rename, rewrite the `[[…]]` targets and re-audit.
- **A bare `[[README]]` resolves to the wrong file.** With one README per
  course pack, the link is ambiguous and Obsidian picks one. Same for
  `[[Uebungsblaetter]]` and other names that repeat across packs. Write the
  path. The link audit resolves by basename and will not catch this, so
  check the target *at its path* yourself.
- **The writer mixes `$$` and `$` delimiters.** It emits
  `$$formula$ text $more$$`, which KaTeX rejects ("Can't use function '$' in
  math mode") and Obsidian renders as nothing. Same for `\operatorname|X}`
  (pipe instead of brace) and a curly brace where a round one belongs. These
  are invisible in the note text and only surface in the KaTeX audit — run
  it over the whole pack, not only the new notes.
- **The writer wraps every formula in backticks.** `` `$x \in M$` `` parses as
  valid TeX, so the KaTeX audit passes clean, but Obsidian renders inline
  code before math and the reader sees no formula anywhere in the note. The
  audit cannot see this class, so check the wrapper separately with
  `check_math.py` from the `obsidian` skill.
- **A section name that varies by source breaks the pack checker.** A
  script-based module says "Beispiele aus dem Skript" where a slides
  module says "Beispiele aus der Vorlesung". Accept either, otherwise
  the checker reports every seeded note as broken.
- **Letting a note link to itself.** `[[09 Horner-Schema]]` inside
  `09 Horner-Schema.md` is a self-reference; Obsidian resolves it, but the
  pack checker does not flag it and it reads as sloppy. When you mention the
  note's own code block, say "der Python-Code ganz oben in dieser Notiz"
  instead.
- **Duplicating a slide example that the note already carries.** Before adding
  a worked example from the slides, grep the target note for its numbers — an
  earlier run may already have integrated the same slides. Extend the existing
  block (with the proper source attribution) instead of adding a second copy.
- **Presenting a formal definition with no way to run it.** See the quality
  bar above. This is the complaint that triggers the rework request.
- **A contract that says "preserve this part word-for-word" while banning a
  pattern that part contains.** The preserve-list (frontmatter, `Siehe auch`,
  backlink) and the global banned-pattern list collide whenever the old note
  used a banned character as a separator. Writer subagents then either break the
  preservation rule or the ban, and different children resolve it differently.
  **State the precedence in the contract up front**: the ban wins, and the
  affected preserve-part gets a replacement separator. Do not wait for a
  subagent to report the contradiction.
- **Treating the old note as the template in a rewrite.** The old note is
  material; the source PDF is the truth. Rewriting from the old note reproduces
  its register, which is the defect being fixed. Read the cited PDF pages and
  write the definition in own words.
- **Asserting a claim you have not checked.** In a language-theory pack the
  claims are of the form "$L(R_1) = L(R_2)$" and they are *checkable by
  brute force*. A wrong one reads perfectly and teaches a wrong thing.
- **Delegating the mathematical writing without giving the subagent a
  verification step.** A subagent that writes the note is also the subagent
  most likely to get the example wrong. Verify independently.
- **Verifying a Boolean formula by reading it instead of evaluating it.**
  For a formula like `C = (¬X ∨ Y ∨ Z) ∧ (¬X ∨ ¬Y ∨ ¬Z) ∧ (W ∨ X ∨ Y ∨ ¬Z)`
  a careful read does not prove the function matches the truth table — it only
  proves the symbols are plausible. Write a **recursive-descent parser** for the
  small operator set (∧ ∨ ¬ ⊕ ↔ →, juxtaposition = ∧) and evaluate the formula
  at every assignment against the expected table. A regex-to-Python transpiler is
  a trap: `\wedge` becomes `and`, whose precedence is *below* `or` but whose
  value is truthy-not-0/1, and `\neg X` must become `1 - X`. The parser catches
  the class of error that survives every read — including the one where the
  printed SOP had the *wrong polarity* and evaluated to the complement on all
  16 inputs.
- **Assuming a minimized form is unique.** A minimizer may return any of several
  equally short forms. When a note states one, verify *that specific string*
  evaluates correctly on the full truth table — do not assume it is the one the
  solver computed.
- **Trusting a subagent's arithmetic anyway, just because it reported
  "verified".** Write your own independent checker script and run it over
  the claims. In the GTI pack the subagents got two real claims wrong:
  a composition was asserted to be the identity (it is not — `Num_16 ∘
  Repr_2` maps 163 to 269484049), and a readability comparison had the
  direction reversed (hex→binary *lengthens* the word, binary→hex shortens
  it). Both read perfectly and were only caught by recomputation.
- **Reading the extracted slide text for the direction of a comparison.**
  "A3 vs 10100011" does not say which way the translation goes. Check the
  surrounding slide before writing a table row.
- **Letting a note drift into neighbouring slides.** A note's `Quelle:` line
  must name the PDFSEITE range it actually covers, and the examples section
  must separate "aus der Vorlesung" from "eigene". Subagents will happily
  attribute an own example to the deck.
- **Skipping the cross-check that the pack's own numbers are self-consistent.**
  Beyond spot checks, assert the general statement over a range: for every
  `k` and every `n` in a window, `Num_k(Repr_k(n)) == n`. A general
  invariant catches what a list of examples cannot.
- **Renaming a note's H1 but not its filename.** The filename must avoid
  umlauts (`ae/oe/ue`) because the vault syncs to a Windows Nextcloud
  client; the H1 may keep them. They are two separate strings and both
  exist.
- **Verifying a quote against PDF-extracted text with a naive
  `in` check.** Two false alarms cost real time: the PDF text layer
  stores umlauts in **decomposed Unicode** (NFD, `u` + U+0308) while
  any text you type or paste is **composed** (NFC, `ü`), so a
  perfectly verbatim quote never matches. Normalize both sides with
  `unicodedata.normalize("NFC", s)` before comparing. Second trap: the
  same quote appears with **different nested-quote marks** in the
  source (`„Güter"`) and in a note (`‚Güter'`), which is correct
  German typography for a quote inside a quote — strip
  `„ “ ” " ‚ ‘ ’` from both sides before comparing, or you will
  "correct" a correct note.
- **Comparing a quoted fragment against the wrong page.** A quote
  split across two PDF lines is not found by `in`; compare the
  *normalized* (whitespace-collapsed) strings instead, and locate the
  quote by searching the whole deck first if the page guess is
  uncertain.
- **Trusting a subagent's rendered code output.** A delegated writer can
  emit a plausible-looking terminal transcript with the wrong numbers, or
  with a **corrupted digit run** (`268****5456` instead of `268435456`) that
  reads as a redaction rather than damage. Run every `python`/`>>>` block in
  the finished pack through `doctest` with a tolerant output checker
  (strip trailing `#` comments, compare tokens numerically). That single
  pass catches fabricated outputs, `hex()`-on-a-float `TypeError`s, undefined
  helper functions in a follow-up block, and numpy `repr` drift
  (`np.float16(6.104e-05)` vs `6.103515625e-05`) in one go.
- **Assuming the vault is a git repo.** The KIT vault at
  `~/vault/KIT Informatik BSc WS2026-27/` is **not** under version control —
  do not look for a commit to make. The remote is the Nextcloud WebDAV
  endpoint (`nextcloud-vault:`), synced one-way by a systemd watcher;
  verify with `rclone lsf -R --files-only` against the **full** remote path
  (`nextcloud-vault:KIT Informatik BSc WS2026-27/<Course>/`) and spot-check
  bytes with `rclone cat | sha256sum`, not just filenames.
- **Running `check_pack.py` with the course folder as the vault root.** The
  vault root is `~/vault`, so a link like `[[KIT Informatik BSc WS2026-27/README]]`
  is reported dead when you point the checker at the course folder. Pass
  `~/vault` as the second argument, otherwise you chase phantom broken links.
- **Reusing a slide's round number for a derived value.** A slide may print
  `2^6.7 ≈ 100` while `2^6.67 ≈ 102`; carrying the slide's own rounding into
  a formula you then re-derive mechanically produces a wrong constant. State
  both and say which is the slide's shorthand.
- **Reading a subscript base off extracted PDF text.** The text layer renders
  `376_9` as the digit string `3769` — indistinguishable from decimal 3769.
  A solution built on that reading is silently wrong by a factor of the base.
  When a base subscript is load-bearing, render the PDF region to an image
  and read it (`get_pixmap(dpi=...)` + `vision_analyze`), or verify the
  subscript by recomputing the task both ways and checking which gives a
  well-formed answer.
- **Trusting a solution sketch's intermediate constants.** The final result
  can be right while a stated intermediate value is wrong (e.g. a mantissa
  field value off by a factor of two, with a correct fraction quoted next
  to it). Recompute *every* named intermediate — bit positions, mantissa
  fields, raw integer values — not just the headline result.
- **`$` inside inline code still trips the audit.** `check_pack.py` counts
  every unescaped `$` in the file body, including inside backticks, so a
  single inline `$s0` (an assembly register) makes the dollar count odd and
  the pack fails. Write such code in a fenced block or drop the `$`.
- **Trusting a subagent's Java code, even when it says "kompiliert und läuft".** A delegated writer can emit a plausible-looking program that does not compile, or that prints something other than the output the note claims. Extract every ```java block from the finished pack, write each to `<tmp>/Beispiel.java`, run `javac -d . Beispiel.java` then `java -cp . Beispiel`, and assert (a) exit code 0 and (b) every non-empty stdout line appears somewhere in the note. That single pass catches fabricated outputs, undefined helper classes in a follow-up block, and Java-version drift. Blocks that read from the console need `input=` piped in or they hang the audit — feed them sample input and treat a timeout as a failure, not a skip.
- **Java-version drift between the slides and the local JDK.** The KIT slides teach Java SE 25 (`IO.readln()`), but the local JDK may be 21 — `java.lang.IO` does not exist there. Require the note's runnable block to use the older equivalent (`Scanner.nextLine()`) and to *name the version difference* explicitly in the prose, so the note is honest about what the slide said versus what runs locally.
- **A `java` block that intentionally shows a compiler error.** Keep it in a ```text fence, not a ```java fence — otherwise the compile audit fails on it. The error text itself should be reproduced from a real `javac` run, not paraphrased.
- **The vault-sync watcher misses your last edits.** `vault-sync.service` (inotify + debounce) does not reliably pick up edits made in the same run that wrote the notes; the remote then silently keeps an older version of the files you touched last. After the final edit pass, run `~/.hermes/scripts/sync_vault_to_nextcloud.sh --quiet` yourself, then compare the *file sets* (`rclone lsf -R --files-only` vs. a local walk) and byte-check the files you edited last. A matching file count alone does not prove the content is current.
- **Letting two overview files cover the same source range.** A chapter
  overview that summarizes the lecture's whole chapter will overlap the
  next chapter's file and contradict the README's note→chapter mapping.
  Scope each chapter file to exactly the note numbers the README assigns
  to it, and verify that mapping mechanically afterwards.

## Files in this skill

- **`references/math-claim-verification.md`** — how to brute-force-check
  language/algebra claims in an explanatory note, with a reusable evaluator.
- **`references/overview-documents.md`** — the `00 Übersichten/` document class
  (chapter overviews, formula sheet, glossary, exam topics): the defect per type,
  the rules that differ from the topic contract, what an overview checker has to
  verify, and why the overviews are rewritten after the topic notes.
- **`scripts/check_pack.py`** — structural audit: LaTeX balance, wikilink
  resolution, per-note section counts.
- **`scripts/katex_check.js`** — renders every `$…$` and `$$…$$` span with
  KaTeX (`throwOnError`), reporting file, line and the offending TeX.
- **`scripts/bool_eval.py`** — recursive-descent parser + evaluator for
  Boolean formulas (`\wedge`, `\lor`, `\neg`, `\oplus`, `\leftrightarrow`,
  `\to`, juxtaposition = AND). Use `check(expr, vars, table)` and
  `check_equal(a, b, vars, assignments)` to prove a formula against its
  truth table instead of reading it.
- **`scripts/regex_lang.py`** — evaluator for the regular-expression algebra
  (union, concat, star, epsilon, empty set), used to check claimed equalities.
- **`scripts/note_contract_check.py`** — audits rewritten notes against a style
  contract: section presence and order, formulas in the plain-language section,
  example and bullet counts, sentence length, em dashes, banned phrases, dead
  wikilinks, line-count window. Pass the required section headings and the vault
  root; see the header of the script for the call.
