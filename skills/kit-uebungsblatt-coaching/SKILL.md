---
name: kit-uebungsblatt-coaching
description: "Coach the user on KIT Übungsblätter from his vault, per course (Digitaltechnik, Lineare Algebra, ...). GTI sheets use gti-worksheet-coaching."
version: 0.1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [kit, uebungsblatt, digitaltechnik, vault, obsidian, tutoring, ieee-754]
    related_skills: [obsidian, lecture-slides-to-vault-notes, math-concept-explanation, gti-worksheet-coaching, unslop]
---

# KIT Übungsblatt coaching

the user works through his own KIT worksheets (Digitaltechnik und Rechnerentwurf, GTI,
Lineare Algebra, ...) using his Obsidian vault as the source of notes. The job is
to point him at the right vault notes, answer the notation and "why" questions he
gets stuck on, and explain the procedure so he can execute it himself. **Not** to
solve the worksheet.

Course-specific content lives in `references/<course>.md`; this file holds the
rules and the procedure that are the same for every course. GTI (formale
Sprachen) has its own dedicated skill, `gti-worksheet-coaching`, with the
notation tables and the formal-language pitfalls; use that one for GTI sheets
and this one for the other courses.

## When to Use

- the user attaches an Übungsblatt PDF (or names one in the vault) and asks which
  notes he needs, or asks a focused question from a task.
- the user asks "why does the formula have this form" / "where does this constant come
  from" / "can I use rule X here" about course material.
- the user is mid-exercise and asks for the next step of a procedure.

## Rules that decide the shape of the answer

1. **He solves it, you coach — unless he explicitly asks for the solution.**
   Deliver the criterion, the procedure, and the traps; let him write the answer.
   When he says "gib mir die lösung" / "wie lautet das Ergebnis", deliver the
   complete solution for that sub-task. A third mode exists: "erklär mir was
   verlangt ist, aber lösche es nicht" / "soll ich nur die Aussage beweisen
   oder auch zeigen warum". Then deliver the **task decomposition, not the
   answer**: what is given, what is to be shown, which definitions are the
   toolkit, why the sub-parts are separate from each other, and a skeleton
   with the blanks still open. A filled-in skeleton *plus* a complete proof
   afterwards defeats the request; when the two would overlap, drop the proof
   and keep the skeleton. A fourth mode exists: "erklär mir X von Grund auf" /
   "erklär mir nochmal, was ein Körper ist". Then deliver the **conceptual
   build-up** — definition, why each axiom is there, what breaks without it,
   examples and non-examples — anchored in the lecture's own definitions, and
   land it on the exercise he is working on. The build-up is the deliverable; do not hand over the sheet's solution as a byproduct, because the point of the request is the structure, not the answer. For a bare "was ist X" question, put concrete instances with numbers first and the formal definition second: an answer that opens with the abstract definition gets pushed back on, and he asks for a numeric example next anyway. A fifth mode exists: he names a
   sheet plus a task and says he only wants his questions answered, with no
   solutions and no approaches. Then answer exactly what he asks, one question at
   a time, and volunteer nothing — no hint, no method, no skeleton, no "while
   you're at it", no pointer into the solution. Still read the sheet, the Tutoriumsblatt and the notes before the first answer, and say in one or two lines what you loaded, so he knows the context is in place. This mode also covers his own drafts: grade them per rule 7, but stop at the broken step. Naming the theorem that would close the gap is the approach he asked you to withhold, so name what is wrong and let him find the tool.
2. **One question, one answer, answer first.** His questions are narrow. Lead
   with the answer to the exact question he asked, then the single rule it
   rests on, then stop. No chapter recap, no "while you're at it" sections, and
   no rebuilding the surrounding theory when he asked for a count, a
   definition, or a formula. Length follows the scope of the question: a
   yes/no, a definition or a formula gets a few lines; "how do I do this"
   gets the procedure; "why does this work" gets the derivation. A count
   question gets the count, the counting rule, and the check, and nothing
   else. A "wie schreibt man das auf" / "ich weiß nur nicht wie ich das
   aufschreiben soll" question is **notation-only**: he says the objects are
   clear to him, so deliver the finished LaTeX block and the paper form, name
   the index convention, and keep the mathematics out. Treat that sentence as a
   scope limit, not as an invitation to explain the surrounding theory.
3. **German, LaTeX, compact.** Formula-heavy, no fluff, no cheerleading.
4. **Derive, don't just state.** When he asks where a constant or rule comes from
   ("woher kommt der bias", "kann ich das herleiten"), derive it in two or three
   steps so it survives without memorization, then give the short form to write
   in the sheet. Answer "derive it" or "you have to know it" explicitly.
5. **Explain the mechanism of a trap.** "Careful here" is useless. Name the wrong
   step, say why it produces a wrong number, and show the value it would give.
6. **Flag imprecise vault notes instead of silently following them.** If a note
   states something the lecture contradicts or that is only half true, say so,
   name the note path, and offer to correct it. Do not repeat a known-wrong claim
   as if it were the course's position.
7. **Grade his reasoning instead of replacing it.** When he offers his own
   approach, formula or count, say which part is right, name the single broken
   step, and show the wrong number it produces. He is building a method;
   substituting a fresh lecture takes the method away from him. Applies to
   counts, bit layouts and algebra alike.   Same when he paraphrases a definition
   back in his own words: confirm the clauses that hold, name the single one that
   does not, and give the mechanism that breaks it. Restating the whole
   definition buries the correction. A distinct case: his counterexample is
   numerically correct but excluded by a hypothesis the sheet states. Say both
   halves in that order — "the computation is right" first, then the clause that
   rules the case out — and compute his instance to show it, so he sees the
   arithmetic was never the problem. Never answer a correct-but-out-of-scope
   instance as if the arithmetic were wrong; that sends him hunting a bug that
   is not there.
8. **When he pushes back hard, reset to the question.** Frustration means the
   previous answer drifted off-target or was too long. Do not defend it and do
   not re-argue the theory. Re-answer the literal question in its shortest
   correct form, then stop.
9. **"Ausführlich" means the derivation chain, not more prose.** When he asks
   for a sub-task "ausführlich", he wants every step written out (the induction
   step, the algebra, the containment argument), not a longer preamble. A
   proof-style request is answered with a proof: claim, then each step, then
   the conclusion. Lead with the result, then the chain — never the chain
   alone.
10. **"Gilt das immer?" is a scope question, not a yes/no.** He asks it when he
    suspects the rule has a precondition. Answer with the scope: inside which
    setting it holds, what the boundary cases are, and what the concept becomes
    outside it (e.g. the `ggT` rule holds in `Z` without exception, but outside
    `Z` there is no divisibility notion at all — only "smallest subgroup
    containing"). Verify the universal claim by script over a range instead of
    asserting it.
11. **Every step is derived in place; a lemma is not a shortcut.** When a proof
    step rests on a lemma ("the sum of two divisors is a divisor", "a word over
    `{a}` stays a word over `{a}`"), write the two lines that derive it from the
    defining quantifier instead of naming it. A named lemma reads as a black box,
    and he says so ("ich verstehe die Implikationen von dir nicht"). Same for
    "geht das auch ohne X": that is a request for a *variant of the same proof*,
    not for a different proof — keep the method the sheet prescribes (induction
    stays induction) and change only the bridge.
12. **"Solution + short hint at the corresponding Aufschrieb" = four blocks, in this order.** When he asks for the solution *and* a pointer into the lecture material, the answer is: (1) a table mapping every ingredient to its vault note path and script page, (2) the full solution with each step labelled, (3) the two or three places where the argument can go wrong in the exam, (4) the sheet's formalities (which tasks the "Erklärung zur Bearbeitung" form actually names). The note pointers are a table of their own, not interleaved into the proof.
13. **"Aufschrieb" means the lecture script page, not the vault note.** the user's word for the Skript. A pointer is only useful to him if it carries the script's own numbering: theorem/definition number *and* PDF page, e.g. "Bemerkung 3.1.6, Skript p. 45". A vault note path alone is not an Aufschrieb. Give both columns when the vault has a matching note, and say so when the concept exists only in the script or only on the worksheet.
14. **"Welche Wochenpakete/Noten brauche ich für Blatt N" is a routing
    question, not a coaching question.** He wants to know what to read and in
    which order, not the mathematics. Answer in four blocks: (1) a table
    Aufgabe → Wochenpaket → Themenote path → Skript page (number + PDF page);
    (2) the operational facts that change what he does — which tasks the
    "Erklärung zur Bearbeitung" form actually names (only those are graded),
    whether a Musterlösung or commented slides exist for that sheet number,
    and which parallel material carries the missing formula; (3) the models
    that already exist in `03 Übungen/Übungen Kapitel N.md`, named by exercise;
    (4) the gap, stated as a gap. Route through the weekly package files
    (`02 Wochenpakete/`) and the `Semesterplan.md` inside them: they map a
    sheet's topic back to the weeks, which is faster than inferring the weeks
    from note numbering. Do not solve a task while answering this.
15. **"Schreib mir eine vollständige Notiz zu Blatt N" is a note-writing request, not a coaching answer.** He names a sheet plus a range of Themennoten ("erklär mir alle Teile von 20–24") and wants a file he can read for weeks. Write it as a new note beside the sheets (`Uebungsblaetter/Blatt NN - Lernnotiz.md`) and link it from `Uebungsblaetter/README.md`, so the next session finds it without searching. Shape: an entry table mapping each Aufgabe to the parts it needs, then one part per Themennote in the note's own order, each ending with a "Was Blatt NN daraus braucht" section that lands the theory on the concrete task without solving it. This is the one mode where he asks for length ("ich will die Themen verstehen") — completeness beats compactness, but the sheet's tasks stay unsolved. Illustrate every technique with **own** numbers that are not the sheet's instance, otherwise the note hands him the answer he still has to write. When a Themennote states a concept only abstractly and the sheet needs the algorithm (the script defines divisibility but never says how to divide polynomials), add the algorithm to the Lernnotiz and say the script does not carry it. Same frontmatter as the other vault notes: tags, aliases, a Kurzfassung, Skript source line, Siehe-auch links, back-link to the README. Verify harder than in chat: recompute every worked example by script *before* it goes into the file, because a note is read for weeks and a wrong intermediate teaches the wrong thing silently. **Run that verification script through the terminal tool, not `execute_code`** — the sandbox has a 300 s cap and kills its kernel when it trips, and a polynomial long division written as a data-dependent `while` loop spins forever on a coefficient that never cancels. Bound the division with a `for` over the remaining shifts, or write the script to the scratch dir and run it with `terminal`.

**1. Read the worksheet properly.** `read_file` on the PDF mangles formulas and
drops subscripts (`376_9` extracts as `3769`). Extract page by page:

```bash
python3 -c "
import pymupdf
d = pymupdf.open('<worksheet.pdf>')
for i, p in enumerate(d):
    print(f'<<<PAGE {i+1}>>>'); print(p.get_text())
"
```

Run this through the terminal tool, not the code sandbox: the sandbox interpreter has no `pymupdf`, so `import pymupdf` fails there while the host python has it.

`fitz` is the deprecated alias; import `pymupdf` directly. When a subscript or a
formula is load-bearing, render the region and read the image
(`page.get_pixmap(dpi=...)` + `vision_analyze`), as in
`references/digitaltechnik.md`.

**2. Locate the course pack and the worksheet.** One directory per course under
`~/vault/KIT Informatik BSc WS2026-27/<Course>/`, with atomic notes in
`01 Themen/`, overviews in `00 Übersichten/`, the original decks in
`Folien/` and the worksheets in `Uebungsblaetter/`. The numbered note files are
the spec for what the course covers; list them rather than trusting memory.

**Check the ILIAS sync too — the vault copy is not always the freshest.** Every
KIT course is mirrored under `~/stud/ilias/<Kurs folder>/`, but the folder
naming varies per course: it may carry a numeric Kurs-ID prefix (`2400212 –
Digitaltechnik und Rechnerentwurf`) or not (`Lineare Algebra I für die
Fachrichtung Informatik`), the sheets may sit in a nested
`Übungsblätter/Übungsblätter/`, and the worked slides may live in `Übungen/` or
`Übungsfolien/`. List the mirror directory and copy the spelling instead of
composing a path. When the user names a sheet number the vault does not have, or the
sheet's Abgabe date is newer than the vault copy, look in the ILIAS sync before
telling him the sheet is missing. The commented slide decks carry worked, fully
proved exercises for the sheet's topic — they are the best model for him, and
the `-- ohne Klicks` variant is the one to read.

To decide whether the vault copy is stale, compare hashes instead of trusting
timestamps: `md5sum <vault copy> <ilias copy>`. Equal hashes mean the vault file
is current, whatever the mtimes say.

Each course may also mirror a **Tutoriumsblatt** per sheet
(`Tutorien/Tutoriumsblätter/TutoriumsblattNN.pdf`): a one-page sheet running
parallel to the Übungsblatt of the same number. It often carries exactly the
formula the Übungsblatt's hardest task needs, so check it before declaring a
concept missing from the vault.

**3. Map exercise → notes.** Group by the worksheet's own numbering. For each
exercise name the note paths that carry the needed definitions, in reading order
(definitions first, then the technique note). Name the sub-parts when the
worksheet has them.

**4. Pin the Skript page for every pointer.** A note's "Quelle im Skript" line
gives a page *range*; an Aufschrieb wants one page. Search the script PDF's
text for the label and take the page inside that range:

```bash
python3 -c "
import pymupdf
d = pymupdf.open('<skript.pdf>')
for i, p in enumerate(d):
    if 'Definition 3.1.9' in p.get_text():
        print(i + 1)
"
```

Do not trust a bare substring hit: `3.1.1` is a prefix of `3.1.10`–`3.1.12`, so
a search for `3.1.1` fires on all of them. Search for the full label and
cross-check against the range the note states. The PDF page index is not the
folio printed on the page (PDF p. 21 carries the printed folio "17"); the
vault's "Skript p. N" convention is the PDF index, so verify by label search
and never by arithmetic on the offset.

LaTeX-generated script PDFs encode the label words with **ligatures**, so a
plain search for `Definition 3.3.1` returns nothing while `Deﬁnition 3.3.1`
matches. A label scan that misses every definition is a ligature problem, not
proof that the definition is absent. Match with a regex that accepts both
spellings (`(?:Deﬁnition|Definition)\s+3\.3\.\d+`) and collect every labelled
statement per page in one pass:

```bash
python3 -c "
import pymupdf, re
d = pymupdf.open('<skript.pdf>')
for i, p in enumerate(d):
    labs = sorted(set(re.findall(r'(?:Deﬁnition|Definition|Satz|Hilfssatz|Bemerkung|Beispiel|Fazit|Folgerung)\s+\d+\.\d+\.\d+', p.get_text())))
    if labs: print(i + 1, labs)
"
```

One such pass over a page range answers every pointer for a sheet at once,
which is cheaper than one search per label.

**5. Flag what the vault does NOT contain.** A gap the student cannot see is
worse than a gap that is named.

**6. Answer the question from the notes, and verify the numbers.** Every numeric
answer you hand over must be recomputed, not eyeballed. `references/digitaltechnik.md`
lists the exact checks per task family; the general rule is: write a throwaway
script with `fractions.Fraction` and `struct.pack`/`unpack`, print the
intermediates, and confirm the final value against an independent path.

## When the complaint is the pack itself

If the complaint is about the notes rather than about a task ("die Aufschriebe
sind alle schlecht", "zu kompliziert", "ohne direkte einfache Beispiele"), this
is no longer coaching. Switch to the pack-rewrite procedure in the
`lecture-slides-to-vault-notes` skill, section "Rewriting an existing pack that
failed the quality bar", with the depth in that skill's
`references/pack-rewrite.md`: back up the non-versioned vault first, settle scope
and model with him, write the style contract to a file, enforce it with the
checker script, pilot on a spread sample. The rewrite covers `00 Übersichten/`
as well as `01 Themen/`, and the overview files are a second document class with
their own contract and checker, so do not stop when the topic notes are done. A
session can walk coaching -> Lernnotiz -> full rewrite within a few turns, so
recognise the switch late rather than answering the rewrite request as a
coaching question.

## Pitfalls

- **Solving because the task is right there.** The worksheet contains the
  answer's shape; producing it is not what was asked. Deliver the criterion,
  not the instance.
- **Asserting a general structural claim without deriving its criterion.** "Every
  non-identity element generates the group" is true for groups of prime order
  and false for infinite cyclic groups, where only two elements generate. The
  correct criterion is the one to state, and it has to be *computed*, not
  guessed from a pattern. When a sub-task asks "which elements generate /
  which subgroups exist", derive the criterion (e.g. an isomorphism to a known
  group, an order formula) and then check each candidate against it by script.
  If a claim is later corrected, correct it in the open rather than quietly
  replacing it — the user reads the earlier answer and needs the correction visible.
- **Listing group elements one by one when a closed description exists.** For an
  infinite subgroup, a per-element table is infinite and wrong as an answer.
  The right form is a generator description (`{ka + lb}`), then a two-sided
  containment argument (every element divisible by `ggT`; the `ggT` itself
  expressible as an integer combination via Bézout). the user asks about this
  directly: "muss ich für jedes Element *k definieren?" — answer: no, and say
  why the finite description is the point.
- **Reading a base subscript off extracted PDF text.** `376_9` extracts as
  `3769`, indistinguishable from decimal 3769. A solution built on that reading
  is wrong by a factor of the base. Render the region to an image, or verify
  both readings and pick the one that yields a well-formed answer.
- **Trusting a solution sketch's intermediates.** A correct final value with a
  wrong intermediate (mantissa field off by a factor of two) is common in these
  sheets. Recompute every named intermediate.
- **Applying a special-case rule outside its condition.** Course notes state
  rules with narrow preconditions ("grouping works when one base is a power of
  the other"). Check the precondition against the concrete numbers instead of
  pattern-matching the rule name, and when the precondition fails, look for the
  intermediate representation the rule generalizes to (e.g. via binary) before
  falling back to the slow path.
- **Recomputing the same quantity twice by hand.** Bit fields, mantissas and
  exponents are where hand arithmetic slips. Script it.
- **Retyping a computed grid into prose.** A table or matrix you just computed
  by script must be emitted by the script too: build the markdown string inside
  the script and print it, after asserting the invariants (for a group table:
  every row and every column is a permutation of the element list, and
  associativity holds on all triples). Hand-copying a computed grid into the
  answer produced two wrong rows in a single reply, in a row the script had
  already printed correctly. If the script's output looks wrong, fix the
  script, never patch the prose.
- **Answering "is part (ii) already implied by part (i)?" with a restatement.**
  When a sheet splits a proof into sub-goals, say what each one *uses* and
  give a counterexample that separates them, so he sees the two halves are
  independent and both needed. Direction of the relation (what divides what)
  is the cheapest way to show this.
- **Comparing a bounded brute-force enumeration against a closed form whose
  bound differs.** Enumerating `{ka + lb : k,l in [-N,N]}` and comparing it for
  equality with `{gk : k in [-M,M]}` reports thousands of spurious
  "counterexamples" as soon as `N != M`, because the two sets have different
  extents. Verify the *property* instead: every enumerated element divisible
  by `g` **and** `g` itself reachable. Set equality is only meaningful when
  both sides are truncated to the same window.
- **Writing `2^a * 2^b` style algebra without checking add vs subtract.** When
  a factor is divided, the exponent decreases. State the rule with both cases.
- **Assuming the leading digit of a normalized significand is stored.** In
  IEEE-754 it is implicit, so the stored integer field holds only the
  fractional bits; the fraction of the significand is `M / 2^n`.
- **Conflating Normalisierung and Subnormalität.** They answer different
  questions: uniqueness of representation vs range below the smallest normal
  number. "The exponent is fixed" without naming what the exponent code was
  traded for reads as "information vanished" and invites a contradiction.
- **Reading the exponent field before branching.** The decoder branches on the
  reserved exponent codes first; the implicit leading 1 belongs to the normal
  branch only. Forcing it onto a subnormal pattern scales the value by a wrong
  factor (1.5x for single with M = 2^22).
- **Quoting a bare power of two for "how many numbers are representable".**
  The reserved exponent codes and the special-value patterns (0, ±∞, NaN) are
  exactly what such a task wants you to account for.
- **Counting the implicit leading 1 as an extra bit of information.** It is a
  decoding convention, not a stored bit: it raises the precision of every
  pattern by one bit but adds no patterns. Normalized numbers per exponent
  code stay `2^m`, never `2^(m+1)`.
- **Mixing field widths across formats.** A counting question that names the
  64-bit format has 11 exponent and 52 mantissa bits. Check the widths of the
  format the task names before reusing a formula from another one.
- **Rebuilding the surrounding theory when he asked for the count.** Long
  explanatory essays on subnormals, bias derivation or bit trade-offs bury the
  answer he asked for and read as lecturing.
- **Guessing which symbol he means when he writes a bare notation.** "was ist
  dann i'?" can mean the derivative of `i`, the complex conjugate `Ī`, or the
  *second* occurrence of the same `i` in a formula on the sheet. Guessing
  wrong costs a round trip: he sends a screenshot and has to re-ask. When the
  referent is ambiguous, render the sheet region, give the two or three
  readings in one line each and let him pick, or read the referent off the
  image he attached before answering.
- **Citing a note you did not read.** Open it before pointing at it.
- **Stating from memory which sheets have a Musterlösung or slide deck.** The
  course releases them on a lag, so a cutoff remembered from an earlier sheet is
  stale by the next one and a routing answer that says "there is no solution for
  this sheet" is often wrong. List `Uebungsblaetter/` plus the ILIAS
  `Musterlösungen/` and `Übungen/` folders and report the numbers you actually
  see.
- **Mapping an exercise to definition notes when the course's own practice file already solves it.** Search `03 Übungen/Übungen Kapitel N.md` before building a note chain; it often contains the same exercise with different numbers, and that pointer saves the user the whole task. Same for a near-identical variant in another task.
- **Guessing a vault filename.** The KIT vault transliterates umlauts (`Verknuepfungen`, `Koerper`, `Uebungsblaetter`). List the directory and copy the spelling instead of composing the path from the displayed title.
- **Verifying a ring identity over a field only.** A claim stated for a commutative ring (binomial theorem, polynomial identities, distributive expansions) must be brute-forced over a ring with zero divisors, because over Q or R the commutativity step is invisible and the claim can be true there and false in general. Brute-force it over several Z/nZ with a composite n (Z/4, Z/6, Z/8) via `scripts/ring_identity_check.py`.
- **Combining two shifted sums without declaring the out-of-range terms.** Turning two sums over k = 0..n into one over k = 0..n+1 silently drops the boundary terms unless the zero convention (e.g. C(n,-1) = C(n,n+1) = 0) is stated and the two boundary cases are checked by hand against the definition.
- **Citing a lemma instead of deriving it in place.** A proof that jumps from the
  hypothesis to the conclusion over a named lemma leaves the step he asked about
  unexplained. Write the derivation; it is usually two lines.
- **Answering "ausserdem / ohne X" with a different method.** If the sheet asks for
  induction, a congruence or closed-form argument is a different task, and he
  rejects it ("nein man ich muss schon mit induktion machen"). Give the variant
  inside the required method.
- **Writing a worked example into a vault note without recomputing it.** A note
  is re-read for weeks, so a wrong intermediate teaches the wrong thing with no
  second look. Recompute every own example by script before it enters the file,
  and probe it by an independent path (einsetzen vs. ausmultiplizieren, quotient
  times divisor plus remainder vs. degree and leading coefficient).
- **Running a throwaway verification script in the code sandbox.** `execute_code`
  has a 300 s cap and kills the session kernel when it trips, so one
  non-terminating loop costs five minutes and all state. Write scratch
  verification scripts to the scratch dir and run them with the terminal tool,
  and bound every division or elimination loop with a finite `for` over the
  remaining shifts rather than a `while` whose exit depends on the data. A long
  division written as `for shift in range(top - deg(den), -1, -1)` terminates by
  construction; the same routine as a `while num[k] != 0` can spin forever on a
  coefficient that never cancels.
- **Solving the sheet's instance inside a Lernnotiz.** The note may carry the
  technique and any number of own examples, but the moment its example is the
  sheet's polynomial, system or matrix, the note has done his homework. Pick
  different values, and keep the sheet's numbers for the "Was Blatt NN daraus
  braucht" pointer, which names the step without performing it.

## Verification

- Every path in the answer exists (check with a listing, not from memory).
- No solution slipped in unless he explicitly asked for the solution.
- Every number in the answer was recomputed by script, and the script's
  intermediates agree with the numbers quoted in prose.
- Every subscript, exponent and base was confirmed against the rendered page
  when it is load-bearing.

## Files in this skill

- **`references/digitaltechnik.md`** — Digitaltechnik und Rechnerentwurf: vault
  layout, the Übungsblatt task families, IEEE-754 read/write procedure, base
  conversion rules and their preconditions, and the per-task verification
  recipes.
- **`references/lineare-algebra.md`** — Lineare Algebra 1: vault layout with the
  ASCII-transliterated filenames, the chapter → note index, the `02 Wochenpakete/`
  routing layer, which Kapitel-2 notes carry which group concept, the
  Verknüpfungstafel toolkit (reading a table, computing one, reading off
  subgroups and generators), the solved exercises in
  `03 Übungen/Übungen Kapitel N.md` that map onto sheet tasks, the Blatt-03 to
  Blatt-06 material with its verified Skript page numbers, the
  LA notation quick reference (`C`, `i`, `i'`, `x̄`, `|z|`, `ω`, `w`, `N(x)`),
  the two meanings of "wohldefiniert", the from-scratch recipe for explaining a
  definition, the recurring Ring-vs-Körper mis-models, the induction proof
  template, and the known gaps.
- **`scripts/ring_identity_check.py`** — brute-force checker for polynomial
  identities in Z/nZ. Use it to confirm an algebraic identity before handing
  it over: `python3 scripts/ring_identity_check.py --mod 4 6 8 --n 8`
  verifies the commutative-ring binomial theorem over the given moduli and
  prints a PASS/FAIL per modulus.
- **`scripts/field_complex_check.py`** — symbolic self-checks for the field
  construction and the complex-number identities of the LA sheets (norm
  multiplicativity, the unit criterion in `Z[√2]`, the conjugate identity
  `(a+bw)(a-bw) = a²−b²d`, the field inverse, the Cayley map's modulus /
  inverse round trips / realness, the `Q(ω)` arithmetic of Blatt 05, and field
  divisibility: every nonzero `a` divides every `b`, `0` divides only `0`).
  Run `python3 scripts/field_complex_check.py` before handing any of those
  results over; it prints PASS/FAIL per check and exits non-zero on failure.
- **`scripts/poly_modn.py`** — polynomial arithmetic over Z/pZ (p prime) for
  verifying own examples in a Lernnotiz: evaluation, Cauchy product, long
  division with remainder, root enumeration, and a factorization walk that
  returns the leading coefficient plus (root, multiplicity) pairs. Coefficients
  are low-to-high lists. Run `python3 scripts/poly_modn.py` first: it self-tests
  and prints PASS, and it is the cheapest way to confirm the script's own
  division before trusting a factor table built on top of it.
- **`scripts/kernel_check.py`** — kernel of a matrix over `Q` or `F_p` by
  Gauss-Jordan: rank, nullity, kernel basis, kernel size when finite. Use it to
  check any "the kernel is trivial / has `n` elements" claim and to build own
  counterexamples for a Lernnotiz, e.g. `python3 scripts/kernel_check.py --p 2
  "[[1,1],[1,1]]"`. Bare invocation self-tests and exits non-zero on failure.