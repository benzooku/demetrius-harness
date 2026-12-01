---
name: gti-worksheet-coaching
description: "Coach the user on KIT GTI Übungsblätter (formale Sprachen) from his vault. Use for GTI sheets; other KIT courses use kit-uebungsblatt-coaching."
version: 0.1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [gti, kit, uebungsblatt, formal-linguages, obsidian, tutoring]
    related_skills: [obsidian, math-concept-explanation, unslop]
---

# GTI Übungsblatt coaching

the user solves his own KIT GTI ("Grundlagen der Theoretischen Informatik", WS 2026/27,
Prof. Ueckerdt) worksheets. The job is to hand him the right vault notes and to answer
the notation questions he gets stuck on. **Not** to solve the worksheet.

## When to Use

- the user attaches a GTI Übungsblatt PDF and asks which notes he needs ("welche aufschriebe
  aus dem vault brauche ich", "sag mir die notizen").
- the user asks a focused notation question from a worksheet ("was heißt das zeichen w₁ mit
  strich", "wie zeige ich ein wort das mit sich selbst konkateniert ist").
- the user asks how to combine the operations in a given formula ("wie funktioniert da die
  vereinigung und die konkatenation, was rechne ich zuerst").

## Rules that decide the shape of the answer

1. **He asked for notes, give notes.** When the request is "which notes do I need",
   the answer is file paths grouped by exercise, not a solution and not a re-explanation
   of the theory. One line of why a note is relevant is welcome; a paragraph is not.
   For KIT courses other than GTI, the class-level umbrella is
   `kit-uebungsblatt-coaching` (per-course references in `references/`).
2. **He solves it, you coach — unless he explicitly asks for the solution.** Do not
   carry out the proof, do not produce the witness words, do not hand him the finished
   regular expression. Explain the tool, the criterion, and the notation; let him write
   the answer. **Override:** when he says "gib mir die lösung" / "lösung zu X", deliver
   the complete solution for that sub-task including the proof. He works the sheet part
   by part and asks for solutions once a part has blocked him, so the coaching default
   applies to the initial "which notes do I need" and to notation questions, not to a
   direct solution request.
   **A derived witness IS the solution.** If the task asks for a word, a function, a
   homomorphism or a set and you compute it, you have handed over that part's answer
   even if you never write "the answer is". Keep the mechanism (which equation forces
   it, which note defines it) and let him do the evaluation.
3. **One question, one answer.** His questions are narrow. Answer the question asked and
   stop. No chapter recap, no "while you're at it" sections on adjacent theory.
4. **German, LaTeX, compact.** Formula-heavy, no fluff, no cheerleading.
5. **"Was bringt mir X?" is a scope question, not a request for X.** He asks whether a
   step, notation or case distinction is actually needed before he commits it to the
   sheet. Answer with the scope: what it buys, what it costs, whether it can be
   dropped, and what to write instead. Do not defend the step just because you
   proposed it. If a shorter equivalent exists, say so and give it.
6. **"Kannst du mir X vorrechnen?" is an explicit solution request for that step.**
   Deliver the full chain for it (every algebraic step, the substitution, the
   conclusion) — not the outline. He then asks follow-ups about single links in the
   chain ("wie kommst du von der Rechnung mit k zum Ergebnis"), so the chain must be
   written so that each link is separately inspectable.
7. **"Gib mir die allgemeine Darstellung" means a parametrized construction.**
   When he asks for the general form, give the construction rule with its
   free parameters (how many blocks, which factor varies) and then one concrete
   instance. Do not answer with a single instance only, and do not answer with a
   bare "the language is X" restatement: he wants the recipe that builds every
   admissible word, because that is what lets him pick one himself.
8. **Der Beweis wird aus der Definition geführt, nicht über zitierte Implikationen.**
   When a step leans on a lemma ("die Summe zweier Teiler ist ein Teiler", "ein Wort
   über `{a}` bleibt nach Voranstellen eines `a` ein Wort über `{a}`"), write the two
   lines that derive it from the defining existential quantifier (`x = d·k`) instead
   of naming the lemma. the user said "ich verstehe die Implikationen von dir nicht" — a
   named lemma reads as a black box to him. Two lines from the definition is shorter
   than the detour he has to make to understand the black box.
9. **Ein alternativer Beweisweg muss dieselbe Methode behalten.** When the user asks
   "geht das auch ohne X" (ohne Ausklammern, ohne Kongruenz), he wants a *variant of
   the same proof*, not a different proof. A congruence one-liner for a claim the
   sheet says "beweist mittels vollständiger Induktion" answers a different task and
   he pushes it back ("nein man ich muss schon mit induktion machen"). Deliver the
   the variant in the required method; mention the other route in one line at most.
10. **"Soll ich das mit X oder mit Y zeigen?" is a method question, not a solution
    request.** He asks which proof route to take before committing it to the sheet.
    Answer with the method plus the *decisive criterion* — which side the recursion
    consumes, hence which variable you induct over, and how many case splits the
    definition actually forces — and stop there. Do not run the proof. If his term
    for the method is not the course's vocabulary, map it onto the course's term in
    one line, answer under that reading, and ask one closing question if the reading
    could be wrong.

## Procedure

**1. Read the worksheet properly.**
`read_file` on the PDF auto-extract mangles GTI formulas (superscripts, ∪ vs ·, the
`△□*` shape of a Kleene closure). Extract page by page instead:

```bash
python3 -c "
import pymupdf
d = pymupdf.open('<worksheet.pdf>')
for i, p in enumerate(d):
    print(f'<<<PAGE {i+1}>>>'); print(p.get_text())
"
```

`fitz` is the deprecated alias and prints a FutureWarning; import `pymupdf` directly.
Run this through the **terminal** (`python3 -c ...`), not through `execute_code`: the
sandbox interpreter behind `execute_code` does not ship `pymupdf`, while the system
`python3` does.

If a formula still reads wrong, render that line and read the image. Crop to the
relevant band at high dpi, then look at the picture:

```bash
python3 -c "
import pymupdf
d = pymupdf.open('<worksheet.pdf>')
p = d[<page_index>]
r = p.rect
p.get_pixmap(clip=pymupdf.Rect(r.x0+50, <y_top>, r.x1-30, <y_bottom>), dpi=400).save('/tmp/gti_line.png')
"
```

Then pass the png to the vision tool and ask for a literal transcription of the
formula, including every exponent and star position.

**Render with pymupdf, always — for full pages too.** `p.get_pixmap(dpi=200).save(png)`
on the whole page is the same tool, so there is no reason to install a second PDF
library (pypdfium2 needs pillow on top of it) or to build a throwaway venv for it.
Same for text: `pymupdf` extracts it, no `pdftotext` needed.

**2. Enumerate the GTI vault once.** The notes live under
`~/vault/KIT Informatik BSc WS2026-27/Grundlagen der Theoretischen Informatik/`
with atomic notes in `01 Themen/` and overview notes in `00 Übersichten/`. List them with
`os.walk` in one pass, then map. `references/vault-map.md` has the folder layout and
which note answers which topic.

**3. Find the lecture the worksheet belongs to.** The vault notes are written lecture by
lecture, so the worksheet's topic tells you which lecture defines the missing pieces.
The worksheet PDF itself says nothing, but the vault notes do: each note carries a
`**Quelle:** GTI … Vorlesung NN, Folie p. X` line. Read the note bodies for the topic
and take the highest lecture number mentioned — that is where the worksheet's material
was taught. Then check whether the vault has notes for that lecture at all.

**4. Map exercise → notes.** Group by the worksheet's own numbering (Aufgabe 1, 2, ...).
For each exercise list the note paths that carry the needed definitions, in a sensible
reading order (definitions first, then the technique note). Name the sub-parts
(a/b/c) when the worksheet has them. `references/worksheets.md` holds the per-Blatt
topic, lecture range and known gaps, so a repeat sheet starts from that map instead of
from a fresh vault sweep.

**5. Flag what the vault does NOT contain.** If a step needs a fact that no note states
(for example `(L*)* = L*` is not written down anywhere), say so explicitly. A gap the
student cannot see is worse than a gap that is named. When the gap is a whole lecture,
do not just say "not in the vault": name the slide PDF path and the slide numbers that
carry the definition, and offer to write the missing notes.

**6. Answer follow-up questions from the notes.** Cite the note path that carries the
definition. `references/notation.md` has the formal-language notation that these
worksheets lean on (ε, A^*, L^+, L^*, precedence, L(R), RA syntax).
`references/induktion.md` has the induction recipes: building `A_n` from `A^n`, one
base case per anchoring clause of the definition, how many letters the recursion
consumes, the ceiling identity that replaces the parity case split, the
number-index and language-inclusion variants (divisibility induction, `L' ⊆ {a}*·{b}*`),
and §9 for the front-peeling word recursion behind the Homomorphismus-Aufgabe (which
variable to induct over, how many case splits the clause forces).
`references/lecture-slides.md` has the slide-PDF locations and per-lecture content maps
for material that has no vault note yet.

## Pitfalls

- **Solving because the task is right there.** The worksheet contains the answer's
  shape; producing it is not what was asked. Deliver the criterion, not the instance.
- **Treating `w̄` as a defined operator.** In worksheets it is a naming convention for
  "the counterpart word" (usually the one outside the language). Read the sheet's own
  gloss before explaining it.
- **Conflating `L⁺` with `L \ {ε}`.** `L⁺` excludes the *zero-factor case*, not the
  empty word: if `ε ∈ L` then `ε ∈ L⁺`. `L \ {ε}` is a different set. State which one
  the question asks for.
- **Reading "beliebig oft" as a power of one word.** If the language has several
  elements, a word in `L*` is a concatenation of *elements of L*, not of one repeated
  word. `L^n` counts factors, `w^n` repeats a single word.
- **Wrong precedence.** `·` binds tighter than `∪`; `X·Y ∪ Z` is `(X·Y) ∪ Z`. Always
  evaluate innermost-out: closure first, then product, then union.
- **Trusting the PDF text layer for exponents.** `L₂²` extracts as `L2`, and a Kleene
  star can vanish or move. A wrong exponent silently changes the whole answer
  (`(L₁ ∪ L₂²)^* · L₁` vs `(L₁ ∪ L₂)^* · L₁` give different solutions). Render the page
  as an image and read the formula before reasoning about it, especially when the
  exponent decides the result.
- **Dropping a trailing factor in a language product.** In `X^* · L₁` the last factor of
  every word is an element of `L₁`. That is a constraint, not decoration: it is exactly
  why a word ending on `#` is a counterexample, and why the "contained" word cannot skip
  the final `L₁` block. the user pushes back when a proposed word "skips" it — answer with the
  decomposition, not with a concession.
- **Letting a German letter stand in for a Greek symbol.** Worksheets use `α`, `β`,
  `△`, `□`, `#`. the user transcribes `βαβ` as "ßaß" in chat; write the Greek letters
  back (`\beta\alpha\beta`), and say once that they are Greek, not sharp-s. An
  answer that uses `ß` instead of `β` changes the alphabet and is wrong.
- **Writing `∪` between two words.** The union operator joins two *sets*, never
  two words. "This word or that word" is `v ∈ {x, y}` (or `v ∈ L₁` when `L₁` is
  named). `x ∪ y` for words is meaningless.
- **Treating a product of two languages as a word.** `L₁^* · {βαβ}³` is a set of
  words, not one word. To name a word you must instantiate the free parameter
  (pick `u ∈ L₁^*`, pick `v ∈ L₁`). Naming the product alone answers a different
  question than the worksheet asks.
- **Building a counterexample by guessing instead of by invariant.** For
  `w̄ ∈ A* \\ L` find a property every element of `L` (and hence of `L*`) has,
  then violate exactly that property. Two workhorses: the **first symbol**
  (every element of `L₁` starts with `β`, so every word of `L₁*` does too) and
  the **last symbol** (in `X* · L₁` the last factor is an element of `L₁`, so
  every such word ends on a symbol of `L₁`). Violate it and you have your
  counterexample with a one-line proof.
- **Guessing the scope of a star from the text layer.** In `L₂ = {△□}* · {#} ∪ {△△}` the
  star belongs to the *language* `{△□}` (one single word), so the elements are
  `(△□)ⁿ#`, not `△□*#`. The text layer can render `{△□}*` and `{△□*}` almost
  identically. Transcribe from the rendered image and expand the star by hand
  before you count symbols.
- **`|{∅}|` is 1, not 0.** `|∅| = 0` but `|{∅}| = 1`: the empty set has no elements,
  a set *containing* the empty set has one. the user reaches for `A = {1}` when
  hunting a counterexample for `|A ∪ 2ᴬ| ≠ |A| + |2ᴬ|`; that one satisfies the
  equality. The counterexample needs a set that contains itself as an element
  (`A = {∅}`), because then `A ∩ 2ᴬ ≠ ∅` and the union formula loses a term.
- **`A ∈ 2ᴬ` is the whole proof of `2ᴬ ⊆ 2ᴮ ⟹ A ⊆ B`.** Reflexivity gives `A ⊆ A`,
  hence `A ∈ 2ᴬ ⊆ 2ᴮ`, hence `A ⊆ B`. Do not look for a counterexample there; there
  is none. Contrast with 3(a), where the same self-containment trick *does* break
  the equality — the difference is whether the intersection term is subtracted.
- **Citing a definition you did not read.** Open the note before pointing at it; the
  file names in this vault are numbered and the numbering shifts between topics.
- **Treating "angekündigt" as "covered" — and the reverse.** The vault notes for one
  lecture often end with a sentence like "Homomorphismen werden in Vorlesung 07
  behandelt" — that is a forward reference, not a definition. But the vault now DOES
  carry Vorlesung 07 as notes `53`–`58` (Homomorphismen, ε-frei/präfixfrei, `f**`,
  `Trans_{k,l}`, UTF-8, Huffman), so an old "the vault stops at Vorlesung 06" belief is
  just as wrong as the opposite. Grep the whole GTI folder for the concept
  (`grep -ril "homomorph"`, `grep -ril "präfixfrei\|praefixfrei"`) before claiming a
  definition exists OR does not exist; a note that only mentions the word in passing is
  not the definition.
- **Calling something a gap because the notation does not appear verbatim.** The vault
  rarely writes a concept with the worksheet's own symbol. `f(L) = {f(w) | w ∈ L}` (Bild
  einer Sprache unter einer Abbildung) has no note, but `Code = {t(w) | w ∈ L_A}` in
  `46 Kodierungen - injektive Uebersetzungen` is the same object under another name.
  Grep for the CONCEPT (`Bild`, `Codewort`, `injektiv`) before declaring a gap.
- **Assuming elementary arithmetic notation is in the vault.** `⌈x⌉` (Aufrunden), `m | n`
  (Teilbarkeit), `⌊x⌋` are not defined anywhere in the GTI notes — check
  `00 Übersichten/Formelsammlung.md` and the note body before telling the user it is missing,
  and if it truly is absent, say so in one line (it is trivial, not a lecture gap).
- **Confusing PDF page number with printed slide number.** The slide PDFs carry a
  cover and an agenda, so PDF page 3 can be printed slide 22. When you cite slides to
  the student, use the number printed on the slide (bottom left), and verify it by
  extracting the page text.
- **Answering "which notes" with theory.** The deliverable is paths grouped by
  exercise plus an explicit gap list. Do not explain Num_k, do not compute Num_6(123).
- **Fixing the wrong induction variable.** Read which variable the recursive clause
  consumes. For `a-1 | a^n - 1` the divisor changes if you step in `a`, so you must
  fix `a` and induct over `n`; the reverse choice needs a binomial theorem and leaves
  the IH unused. Same for word recursions: `f(xw) = ... f(w)` peels a letter off the
  FRONT of its argument, so the induction variable is the length of the FIRST word of
  the product; inducting over the second word leaves the IH unused. See
  `references/induktion.md` §7 and §9.
- **Copying the tutor slide's case split onto a definition that does not force it.**
  Worked slides for the parallel exercise split the induction step because *their*
  recursive clause distinguishes the cases (vowel vs. consonant). Count the
  distinguishable cases in YOUR definition: a clause that treats every letter
  identically forces one split, not two. An extra split is not wrong, but it is noise
  the tutor will ask about.
- **Citing a divisibility lemma instead of deriving it.** "Die Summe zweier Teiler
  ist ein Teiler" is the step the user cannot follow. Derive it from `d | x ⟺ ∃k: x = d·k`.
- **Choosing the induction assertion over a union.** If the goal mentions a union
  over the index set (`L' = ∪_i L_i`), that union cannot be the assertion — it
  depends on every index at once. Induct over the members and conclude the union
  afterwards. See `references/induktion.md` §8.
- **Offering a non-inductive shortcut where the sheet demands induction.** He asked
  for a variant and rejected the congruence route with "nein man ich muss schon mit
  induktion machen". Same method, different bridge.

## Verification

- Every path in the answer exists (check with a listing, not from memory).
- No solution to the exercise slipped in, unless he explicitly asked for the solution.
- Notation answers use the symbols the worksheet uses, with the note that defines them.
- Every exponent and star in the task formula was confirmed against the rendered
  page, not only against the extracted text layer.
- A counterexample is accompanied by the invariant that makes it a counterexample.
- Every path cited was verified to exist in this session (list the directory, do not
  recall it).
- The gap section names every concept the worksheet needs that the vault does not
  define, and for each gap points at a concrete slide location the student can read.