# Overview documents: the second document class

When a pack rewrite is ordered, `00 Übersichten/` is a different class from
`01 Themen/` and needs its own contract and its own checker. Do not run the
topic-note contract over it, and do not force the overview files into the
topic-note section list.

Why: the topic contract checks a fixed section list (`Worum es geht`,
`Definition`, `Warum das so ist`, ...) that no overview file has. Every overview
file then fails for the wrong reason, and "fixing" them to pass would destroy
what an overview is for. The same holds for a single global line window: a
formula sheet and an index do not live in the same range.

## The four types and their defect

| Type | Files | Typical defect | What the rewrite adds |
|---|---|---|---|
| Chapter overview | `Kapitel N <Name>.md` | Table-heavy, no prose, no Kurzfassung | A "Der rote Faden" section in real prose: why this chapter follows the previous one, what builds on what |
| Formula sheet | `Formelsammlung.md` | Formulas with no explanation, almost no examples | One sentence per formula, plus a mini-example with small numbers where the formula allows it |
| Glossary | `Glossar.md` | A pure link list: term, definition number, link | One plain-language sentence per term saying what it means, then the number and the link |
| Exam topics | `Prüfungsthemen.md` | Bullet list of topics with no reason | Each point says what you must be able to do and how you notice that you can |

A glossary that only links is the commonest complaint trigger in this class: the
reader lands on it looking for "what does this word mean" and gets a pointer.

## Rules that differ from the topic contract

- **Keep the sections the old file has, do not invent the ones it lacks.** A
  chapter overview without a "Prüfungskernstücke" or "Typische Fehler auf einen
  Blick" section does not get one. Same for any course-specific section: preserve
  the old file's own structure, rewrite its register.
- **A ban-driven H1 edit is safe.** Wikilinks resolve by filename, not by H1, so
  rewriting `# Skalarprodukt — Definition` to `# Skalarprodukt: Definition` to
  satisfy the em-dash ban breaks no inbound link. Check that the inbound links
  key on the filename before treating an H1 change as a break.
- **Line windows are per type**, not global: chapter overview roughly 60-160,
  formula sheet 300-500, glossary 120-200, index 20-60. A single
  min/max pair cannot express that, which is one concrete reason the topic
  checker does not fit this class.
- **Links that leave the pack folder** (a note in another course folder, a study
  plan at the vault root) must be written as vault-root-relative paths, because a
  basename-resolving checker reports them dead and a writer will otherwise
  "fix" them by deleting the link.

## What the overview checker must verify

Shared with the topic checker: em dashes, banned phrases, sentence length, dead
wikilinks, frontmatter.

Type-specific:

- chapter overviews: required sections present, "Der rote Faden" has at least
  three real paragraphs and is not a table, a Kurzfassung exists
- formula sheet: no formula without an explanation following it, at least a
  handful of mini-examples
- glossary: every entry carries real prose before the definition number, entry
  count not below the old file
- per-type line windows

Sanity-check it the same way as the topic checker: run it against the old files
and expect a plausible failure list. A checker that passes the old pack measures
nothing.

## Dispatch order

Topic notes first, overviews after. The overviews link and summarise the topic
notes, so they read better once the notes exist, and a wave lost to a budget
error is cheaper when it only holds notes. The largest overview documents (a
formula sheet covering nine chapters, a glossary with over a hundred entries)
get one subagent each; the chapter overviews go in small groups.
