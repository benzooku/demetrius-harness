# Repairing LaTeX in vault notes

A note whose formulas show up as literal code, or as raw `$…$` text, or as a
table with too many columns. The repair is mechanical, but it rewrites the
whole file, so it needs a procedure and a proof.

## When to use this

- the user says the LaTeX or the formulas in a note do not render, show up as
  code, or are missing entirely.
- A vault note's tables render with the wrong number of columns and you
  suspect a formula inside a table cell.
- You are about to bulk-edit formulas in a note and need the validator stack
  that proves the edit lost no text.

Do not use it for the reverse case: a note where the formulas are correct
and the user wants them explained. That is `math-concept-explanation`.

## Diagnose before touching anything

| What the user sees | Cause | Check |
|---|---|---|
| Formula shown as literal code, `$` visible | formula wrapped in backticks | search for a backtick followed by `$` |
| Formula shows raw `$…$` text | unbalanced `$`, odd count on the line | count `$` per line, outside code spans |
| Table row has more cells than its header | raw `|` inside `$…$` | inspect math spans in pipe rows |
| Formula renders but means the wrong thing | a LaTeX group where a literal was meant | look for a math span starting with `{` |

One search gives the class, and the class gives the fix. Use `search_files`
with `target: "content"`, `file_glob: "*.md"` and the pattern `` `\$ `` to
count the affected notes. A count in the dozens means the whole file is
affected, not one typo, and that rules out a per-line hand edit.

`scripts/check_math.py` gives the same diagnosis per file with a parser
instead of a regex, and reports the other three classes from the table above.

## The workflow

1. **Snapshot.** Copy the original to scratch, outside the vault. The repair
   rewrites the whole file, so you need the pre-repair bytes to diff against.
2. **Write a deterministic transform, not a hand edit.** A file with hundreds
   of formulas cannot be repaired by hand without introducing typos, and the
   typo will be a formula that silently renders as something else. The script
   rewrites the general pattern by token and line (formula wrappers, unicode
   math characters, command normalisation), and holds an explicit per-line
   override map for the lines where the general rule cannot reconstruct the
   original. Once a backtick is deleted, delimiters shift across the line and
   the formula that belonged to it can be gone, so those lines need hand
   reconstruction. Write to a scratch file, never in place.
3. **Validate the scratch file** with the four checks below.
4. **Prove no text was lost** with the prose diff. Strip math and code spans
   from both the original and the repaired file, compare the remaining word
   counts, and require that every difference is an *addition* (prose that was
   swallowed by a code span in the original and is now visible) and never a
   removal.
   ```bash
   python3 scripts/check_math.py --prose-diff original.md repaired.md
   ```
5. **Write back, then re-validate the file on disk.** Run the validators
   against the path you wrote, not against the scratch copy. A write that
   partially landed is invisible otherwise.

## Validator stack

Four checks, each catching a different class. Run all four.

1. **Delimiter parity.** Every line has an even number of `$` outside code
   spans, and every code span is closed. `check_math.py` reports both, plus
   code spans that cross a line boundary, which is the symptom of shifted
   delimiters.
2. **Real LaTeX parse.** A brace-count regex is not a parser. Render every
   `$…$` span: `latex2mathml` in Python, or KaTeX via `scripts/katex_check.js`
   in the `lecture-slides-to-vault-notes` skill. This catches what parity
   misses: `\text{…}` with an unbalanced brace, a stray `}` at the end of a
   display formula, a `$` nested inside `\text{}`.
3. **Strict structural check.** Brace balance per span, no undefined
   commands, no raw `|` in a table-cell math span, table column counts
   consistent with the header. `check_math.py` covers the last two, the
   KaTeX parse covers the first.
4. **Prose diff.** See step 4 above.

Expect a real number of findings on an established note. Fix them, they are
cheap, but fix them in the scratch file and re-run all four checks after
every round of edits.

## House style in the KIT vault

Read the sibling notes before you start, they are the spec. The conventions
that recur:

| Instead of | Write | Why |
|---|---|---|
| `` `$A \subseteq B$` `` | `$A \subseteq B$` | backticks make it code |
| `\|A\|` in a table cell | `\lvert A\rvert` | a raw pipe ends the cell |
| `Num_k` | `\mathrm{Num}_k` | identifiers are upright, not italic |
| `ε` | `\varepsilon` | the unicode letter is not the LaTeX glyph |
| `·` | `\cdot` | same for the concatenation dot |
| `∪` | `\cup` | same |
| `≺` | `\prec` | same |
| `{\emptyset}` | `\{\emptyset\}` | a bare brace is a group and renders as nothing |

Note numbers (`01`, `30`), file paths and shell snippets stay in backticks.
They are code, not formulas.

## Pitfalls

- **A command glued to the next letter is a different command.** `\cdoty`
  parses as an undefined command `\cdoty`, not as `\cdot` followed by `y`.
  When converting unicode math to LaTeX, put a space or braces after the
  command.
- **`{` at the start of a formula is almost always a lost escape.**
  `{\emptyset}` renders as the same empty set the formula two words earlier
  already named, and the question it belongs to then has no answer. That
  missing answer is the only symptom.
- **The general rule cannot reconstruct every line.** Once a backtick is
  deleted, delimiters shift and the formula that belonged to a line can be
  gone. Those lines need hand reconstruction, and the prose diff is what
  tells you the hand reconstruction did not eat the prose around it.
- **A duplicate copy of the note can vanish mid-task.** Another session may be
  reorganising the tree. Re-check that a path still exists before writing to
  it, and write to the canonical path.
- **Scope the repair to the file the user named.** Do not sweep the whole vault for
  the same pattern unless he asks. Another note may use the backtick form
  deliberately, for a literal dollar sign in a code sample.
