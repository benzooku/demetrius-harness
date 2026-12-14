# Lineare Algebra 1 (KIT, WS 2026/27)

Vault pack: `~/vault/KIT Informatik BSc WS2026-27/Lineare Algebra 1/`

## Layout

| Path | Content |
|---|---|
| `00 Übersichten/Kapitel N <Titel>.md` | per-chapter map: "In diesem Kapitel" table, roter Faden, Definitionen im Überblick |
| `00 Übersichten/Formelsammlung.md` | one block of formulas per chapter, ends with a `→ [[Kapitel N ...]]` link |
| `00 Übersichten/Glossar.md` | alphabetical term → note file |
| `01 Themen/NN <Titel>.md` | atomic notes, numbered, one topic each. Frontmatter carries `tags` and `aliases` |
| `02 Wochenpakete/Woche NN - <Titel>.md` | per-week teaching package |
| `03 Übungen/Übungen Kapitel N.md` | solved practice sets per chapter — **the most valuable file for coaching** |
| `Uebungsblaetter/Blatt NN.pdf` | the sheets themselves; `Blatt NN - Loesung.pdf` lags the sheets by about one number |
| `Uebungsblaetter/Folien/` | worked slides per sheet (`Uebung NN - Slides.pdf`, plus a `Uebung NN - kommentiert.pdf` variant for some numbers) |

The newest sheet usually has neither a solution nor slides. That is a fact about
the course's release rhythm, not a gap in the sync — list the vault's
`Uebungsblaetter/` and the ILIAS mirror's `Musterlösungen/` and `Übungen/`
folders and report exactly which numbers exist, instead of asserting a cutoff
from memory.

Filenames are ASCII-transliterated: `Verknuepfungen`, `Koerper`, `Vektorraeume`, `Maechtigkeit`, `Uebungsblaetter`, `Kapitel 3 Ringe und Koerper`. Build paths with those spellings or they will not resolve.

## The ILIAS mirror for this course

`~/stud/ilias/Lineare Algebra I für die Fachrichtung Informatik/` — note there is
no numeric Kurs-ID prefix here, unlike the other courses. Layout:

| Path | Content |
|---|---|
| `Übungsblätter/Übungsblätter/ÜbungsblattNN.pdf` | the sheets (naming `ÜbungsblattNN.pdf`, no space) |
| `Übungsblätter/Musterlösungen/ÜbungsblattNN_Lösung.pdf` | official solutions; released with a lag of about one sheet |
| `Übungen/ÜbungNN_Slides.pdf`, `ÜbungNN_Slides_kommentiert.pdf` | the slide decks; the `kommentiert` variant is the one to read |
| `Tutorien/Tutoriumsblätter/TutoriumsblattNN.pdf` | one-page tutorial sheet per sheet number, running parallel to the Übungsblatt |
| `Literatur - Vorlesungsmaterialien/LineareAlgebraInformatiker.pdf` | the script; the vault's `LineareAlgebraInformatiker-2.pdf` is the same PDF with the pages the vault cites |

Compare hashes to decide whether the vault copy is current:
`md5sum "<vault>/Uebungsblaetter/Blatt NN.pdf" "<ilias>/Übungsblätter/Übungsblätter/ÜbungsblattNN.pdf"`.

The **Tutoriumsblatt** is the most useful mirror artifact and the easiest to
overlook: it is one page, it covers the same number as the sheet, and it often
carries the exact formula the sheet's hardest task needs (Blatt 05 Aufgabe 2c
needs the complex inverse, and Tutoriumsblatt 05 Aufgabe 2b derives it). Read it
before hunting for the formula in the vault.

## Chapter → note index

| Kapitel | Notes (01 Themen/) |
|---|---|
| 1 Grundlagen | 01 Aussagenlogik, 02 Mengenoperationen, 03 Maechtigkeit und Induktion, 04 Abbildungen, 05 Injektiv/Surjektiv/Bijektiv, 06 Isomorphismen und Graphen |
| 2 Gruppen | 07 Verknuepfungen, 08 Gruppe-Definition, 09 Beispiele fuer Gruppen, 10 Untergruppen, 11 Untergruppenkriterium, 12 Zyklische Gruppen und Ordnung, 13 Gruppenhomomorphismen, 14 Kern und Isomorphismen |
| 3 Ringe und Koerper | 15 Ring, 16 Ringhomomorphismen, 17 Einheiten, 18 Fermat und RSA, 19 Koerper, 20 Polynome, 21 Grad und Teilbarkeit, 22 Nullstellen |
| 4–9 | Matrizen/Gauss (23–29), Vektorraeume (30–40), Dualraum (41), Abbildungsmatrix/Basiswechsel (42–47), Skalarprodukte (48–55), Aehnlichkeit/Diagonalisierung (56–63) |

Numbering restarts per chapter; always list the directory instead of trusting a remembered number.

## Routing a sheet to Wochenpakete

`02 Wochenpakete/` is the routing layer between a sheet and the notes, and
`02 Wochenpakete/Semesterplan.md` is its index: a table Woche → Themen →
Übungen, plus the Block I–V overview and the "wie eine Woche aussieht" recipe.
Read that file first when the user asks which weeks a sheet needs; inferring the
weeks from note numbering is slower and error-prone.

The Wochenpakete are a *study plan*, not a sheet-to-week mapping, so the
mapping always goes sheet → topic → Woche:

| Sheet topic | Wochenpaket |
|---|---|
| Logic, sets | 01 Logik und Mengen |
| Cardinality, induction, maps | 02 Maechtigkeit, Induktion, Abbildungen |
| injective/surjective/bijective, isomorphisms | 03 Injektivitaet und Isomorphismen |
| groups | 04–06 |
| rings, homomorphisms | 07 Ringe |
| units, Fermat, RSA | 08 Einheiten, Fermat, RSA |
| fields, complex numbers, polynomial rings | 09 Koerper und Polynomringe |
| degree, divisibility, roots | 10 Grad, Teilbarkeit, Nullstellen |
| `Ax = b`, `L(A,b)`, homogeneous system, solution structure | 11 Lineare Gleichungssysteme |
| matrices, matrix product, transposing | 12 Matrizen und Matrixprodukt |

A sheet that mixes chapters (e.g. Blatt 05: field construction + a bijection +
polynomial evaluation) therefore pulls in weeks from different blocks. Name the
weeks that are genuinely not needed, so the list doubles as a work plan.

## Mapping a Gruppen sheet to notes

A sheet whose content is groups (structure, subgroups, generators, permutation groups) draws on Kapitel 2 only:

- Verknüpfung / Assoziativität / Kommutativität → `07 Verknuepfungen`
- Gruppe, neutrales Element, Inverses, abelsch → `08 Gruppe - Definition`
- `Sym(D)`, `Z/nZ`, triviale Gruppe → `09 Beispiele fuer Gruppen`
- Untergruppe, alle Untergruppen von `Z` sind `nZ` → `10 Untergruppen`
- Untergruppenkriterium `x * y^-1 in H` → `11 Untergruppenkriterium`
- Gruppenerzeugnis, Ordnung, Lagrange-Spezialfall → `12 Zyklische Gruppen und Ordnung`
- Homomorphismus, `Aut(G)`, Isomorphismus → `13`, `14`

## Rule: check `03 Übungen/Übungen Kapitel N.md` first

That file contains solved exercises that are often the *same exercise* with different numbers. Search it before mapping — if it exists, hand the user that pointer instead of a definition chain. Known cases in the groups chapter:

- `Übungen Kapitel 2.md` Aufgabe 1 → Verknüpfung `x * y := x + y + 1` auf `R`, including neutral element and inverse; direct template for any `a * b := a + b + c` sheet task
- Aufgabe 4 → Untergruppen von `Z/12Z` with the divisor argument
- Aufgabe 5 → order of `[k]_n` via `gcd(k,n)` and Bézout; the vault's only worked use of Bézout
- Aufgabe 11 → the full composition table of `S_3` in the lecture's own notation (`zeta_1, zeta_2, tau_1..tau_3`, convention `f o g = f(g(x))`)
- Aufgabe 12 → classification of groups of order 4 (`Z/4Z` and `V_4` realized as a subgroup of `Sym({1,2,3,4})`)

So a sheet asking for the `S_3` table and the subgroups of `S_3` is largely already solved in `Übungen Kapitel 2.md`.

## Shifted-operation template (`a * b := a + b + c`)

Any sheet task of the form "on `Z`, define `a * b := a + b + c`" is one template. Derive once, reuse for every sub-part:

| Quantity | Value | Check |
|---|---|---|
| neutral element | `e = -c` | `a + e + c = a` |
| inverse of `a` | `a^-1 = -a - 2c` | `a + (-a-2c) + c = -c = e` |
| in `e`-notation | `a^-1 = -a + 2e` | the constant enters **twice**, once per side |
| isomorphism to `(Z,+)` | `phi(a) = a + c` | `phi(a*b) = a+b+2c = phi(a)+phi(b)` |
| powers | `a^{*n} = n(a+c) - c` | by induction on `n` |
| generators of `(Z,*)` | `a` with `|a + c| = 1` | `<a> = (a+c)Z - c` is all of `Z` iff `|a+c| = 1` |

Trap that recurs: the user's instinct is `a^-1 = -a - e`. It is wrong, because the constant is added on both sides of the product. Name the mechanism ("`c` enters twice"), not just the correction.

Trap that recurs harder: "every `a != e` generates the group". True for groups of prime order, false here — the infinite cyclic group has exactly two generators, the images of `±1` under `phi`. Derive the criterion via `phi` and check candidates by script.

## Subgroups of `Z` and the `ggT` argument

### Trap: reading Definition 2.2.6 as "exactly two factors"

the user's recurring misreading: `<18>` means the three sums `18+18`, `-18+18`, `-18-18`, i.e. he fixes `k = 2` in
`<M> = {m1 * ... * mk | k in N, mi in M or mi^-1 in M}`.
The `k` is a **free variable over all natural numbers**, not a fixed 2. So `<18> = {18k : k in Z} = 18Z` with no gaps: `k=3` gives 54, `k=4` gives 72.

Name the mechanism when correcting: the missing pieces are (a) the length `k` is unbounded, and (b) the definition allows the **inverses** `mi^-1`, so subtraction is available. Without both, you get the *semigroup* `N·18`, not the generated subgroup — which is exactly "typischer Fehler 2" in `12 Zyklische Gruppen und Ordnung`.

Concretely for two generators: `<18,30> = {18k + 30l : k,l in Z}` where `k` counts the 18-summands and `l` the 30-summands *independently*. That is why `6 = 2*18 - 30` is in there, and why `12 = 4*18 - 2*30` is too.

### Trap: the "6Z contains elements that 18 and 30 never produce" objection

the user's next objection after the `k = 2` misreading: *6Z contains elements that do not arise from 18
or 30, so 6Z cannot be the generated subgroup.* Answer with the Bézout line, not with a defence:
`6 = 2*18 - 30` is a valid product of factors from `{18, 30}` (two 18s and one inverse of 30), and
every `6m = 18*(2m) + 30*(-m)` likewise. So *every* element of `6Z` is reachable; the closed
description `{ka + lb}` is not a different, larger set than `<a,b>`, it is `<a,b>` itself.

Generalize the answer: in an abelian group written additively, the generated subgroup is the set of
**integer** linear combinations, and "integer" is the whole point — the negative coefficients are
what make subtraction available and what ties the subgroup to a *group* rather than a semigroup.

### The closed description and the two-sided proof

`<a,b> = {ka + lb : k,l in Z}` is the closed description; never enumerate elements. The proof is two-sided containment:

1. every element of `<a,b>` is a multiple of `ggT(a,b)`  →  `<a,b> ⊆ ggT·Z`
2. `ggT = ua + vb` (Bézout / Euclidean algorithm)  →  `ggT ∈ <a,b>`  →  `ggT·Z ⊆ <a,b>`

For `18, 30`: `ggT = 6`, and `6 = 2*18 - 30` (from `30 = 18+12`, `18 = 12+6`), so `H = 6Z`.
For `14, 25`: `ggT = 1`, and `1 = 9*14 - 5*25` (from `25=14+11`, `14=11+3`, `11=3*3+2`, `3=2+1`), so `K = Z`.

Sheet 2c asks for exactly this proof in general form: (i) `g` divides `a` and `b` because `a,b ∈ gZ`; (ii) any common divisor `d` of `a,b` divides `g` because `dZ` is a subgroup containing `a,b`, so `gZ = <a,b> ⊆ dZ`.

### Coaching 2c when he wants the demand, not the proof

He asks two variants of this question and they need different answers:

- *"soll ich nur die Aussage `g = ggT(a,b)` beweisen oder auch zeigen warum `g` der größte
  gemeinsame Teiler sein muss?"* — Answer: the sheet's target is the equality, and (i)/(ii) are
  the two halves of the definition of "größter gemeinsamer Teiler". (i) gives "g is a common
  divisor", (ii) gives "every common divisor divides g". Together they are the definition; each
  alone is not enough — the counterexample is `a=4, b=8, g=2`: (i) holds, (ii) fails, since `4`
  is a common divisor that does not divide `2`. That single example shows the two halves are
  independent and both needed, and it shows why the *direction* of the divisibility differs
  (i) says `g` divides `a,b`; (ii) says `d` divides `g`).
- *"was ist von mir verlangt?"* with the proof withheld — deliver the decomposition only: the
  hypothesis (`<a,b> = gZ` is given, do not re-prove it), the claim, the two sub-goals as the
  two halves of the definition, the toolkit facts he may use (the elements of `gZ` are exactly the
  multiples of `g`; `dZ` is a subgroup containing `a,b` when `d` divides both; `<a,b>` is the
  *smallest* subgroup containing `a,b`; the definition of `ggT`), and a skeleton with the blanks
  open. Then stop. Do not follow the skeleton with the filled-in proof.

### `ggT(a,b)` is one abbreviation, not a function `T`

the user reads `ggT(a,b)` as "T applied to something" and asks "was ist `T()`?". The whole token is one
abbreviation: **gg** = "größte", **T** = "Teiler". So `ggT(a,b)` = "größter gemeinsamer Teiler von
`a` und `b`", and the parentheses are ordinary argument notation. Answer the abbreviation in one
sentence, give one worked example, and move on.

The lecture introduces the term in prose, not as a numbered definition: the Skript PDF
(`LineareAlgebraInformatiker-2.pdf`, Kapitel 3, S. 48, Beispiel 3.1.10 b) writes "der größte
gemeinsame Teiler von `a` und `n`" and then uses the short form `ggT(a,n)`. Sheet 2c leans on that:
"Aus der Vorlesung ist bekannt, dass `<a,b> = gZ` ... Zeigen Sie, dass `g = ggT(a,b)`".

Two ingredients to state when the term comes up:
- **Definition.** `d` teilt `a`, wenn `a = dq` für ein `q in Z`. Der ggT ist die größte positive Zahl,
  die beide teilt: `ggT(18,30) = 6`, `ggT(14,25) = 1`, `ggT(a,a) = a`, `ggT(0,b) = |b|`.
- **How to compute.** Euklidischer Algorithmus: repeated division, the last non-zero remainder is the
  ggT. Back-substitution gives the Bézout combination `ggT = ua + vb`, which is exactly the
  `ka + lb` form that puts the ggT inside `<a,b>`. The two are one computation, not two.

### Does the ggT rule always hold?

Yes, inside `Z`, without exception — verified by brute force over all pairs in `-30..30`, zero counterexamples. Edge cases behave: `ggT(0,0) = 0` and `<0,0> = {0} = 0Z`; `ggT` is by convention positive (`ggT(-18,-30) = 6`); `ggT(0,b) = |b|`. More generators iterate (`ggT(6,10,15) = 1`), and even infinitely many generators work, since the ggT of an infinite set is attained by a finite subset.

Beyond `Z` the ggT concept does not exist, only the abstract "smallest subgroup containing M":
- in `Z/nZ`: `<[a],[b]>` is the subgroup of divisors of `n` fixed by `ggT(a,b,n)` (e.g. in `Z/6Z`, `<[2],[3]> = Z/6Z` but `<[2],[0]> = {[0],[2],[4]}`)
- in non-abelian groups like `S_3` there is no divisibility notion at all — one checks `<tau_1, zeta_1> = S_3` off the composition table.

## Verknüpfungstafel: what it is and how to read it

A group table lists every product of two group elements: row = first argument, column = second
argument, entry = the product. The sheet fixes the convention explicitly ("In der Zeile zu `f` und
der Spalte zu `g` soll `f o g` stehen"), and the lecture's convention for composition is
`(f o g)(x) = f(g(x))`, i.e. **apply the column element first, then the row element**.

the user asks what a Verknüpfungstafel is and what the sheet's table should look like. The answer has
three parts: the shape (an `n x n` table of the group's elements), how to compute one entry
(row function composed after column function, applied to each point), and what you can read off it:

| What you want | How to read it off the table |
|---|---|
| neutral element | the row and column that reproduce the element list |
| inverse of `f` | the entry in row `f` at the neutral element's column (equivalently row `e`, column `f`) |
| abelian? | table symmetric about the main diagonal; one asymmetric pair disproves it |
| subgroup | a subset whose rows and columns form a closed block (all products stay inside) |
| generators of `H` | the powers `f, f o f, f o f o f, ...` read off `f`'s row; `H` is cyclic iff one power sequence covers it |
| element order | least `k > 0` with `f o ... o f = e` |

Computing a `6 x 6` table by hand is 36 products and no one wants that. The shortcuts:

- **The `Id` row and column are free** (`f o Id = f = Id o f`), so 11 of the 36 cells are copies.
- **The diagonal of an involution is `Id`** (`tau_i o tau_i = Id`), 3 more cells.
- **The `zeta` block**: `z1 o z1 = z2`, `z1 o z2 = Id`, `z2 o z2 = z1` — 3 cells.
- **Everything else follows from the group structure**: once `z1 o tau1 = tau3` is known,
  `tau1 o z1 = tau2` (that asymmetry is the non-abelian witness), and the remaining `tau o tau`
  products are all `zeta`s.

Do the table by script and print the markdown from the script, not by hand-typing it into the
answer: assert that every row and every column is a permutation of the element list, and that
associativity holds on all triples, before printing.

### Self-inverse elements

`f = f^-1` holds exactly for the elements of order 2 (and `Id`). For `S_3` in the lecture's
notation that is `Id, tau_1, tau_2, tau_3` — the three transpositions are their own inverses,
because a transposition swaps two points and applying it twice cancels. The `zeta`s are **not**
self-inverse: `z1^-1 = z2`, `z2^-1 = z1`, since they have order 3.

the user's form of the question is "warte, das inverse element ist das element selbst?" — answer with
the table lookup (`f o f = e` iff `f` sits above `e` on the diagonal), then the mechanism (order 2
vs order 3), then the consequence for 3d: the order-3 subgroup `{Id, z1, z2}` has **two**
generators, `z1` and `z2`, because `<z1> = <z2>`.

### Cycle notation as a computation aid

The lecture and the sheets work with value tables only, so keep the answer in that notation. But
for *computing*, the cycle form is much faster: `z1 = (1 2 3)`, `z2 = (1 3 2)`, `tau_1 = (1 3)`,
`tau_2 = (1 2)`, `tau_3 = (2 3)`. Composition of cycles then gives the product directly. Mention
this only as a calculation shortcut while doing the work, not as an alternative answer format.

### The `S_3` answers (Blatt 03, Aufgabe 3)

- **Not abelian.** `z1 o tau1 = tau3` but `tau1 o z1 = tau2`. One asymmetric pair suffices.
- **All subgroups (six):** `{Id}`, `{Id,tau_1}`, `{Id,tau_2}`, `{Id,tau_3}`, `{Id,z1,z2}`, and
  `Sym(D)` itself. Verified as closed blocks in the table. Completeness via Lagrange: `|H| | 6`,
  so `|H| in {1,2,3,6}`; `|H| = 2` forces `x o x = Id` (only the `tau`s qualify), `|H| = 3`
  forces an element of order 3 (only `z1`, `z2`), `|H| = 6` is the whole group.
- **Cyclic:** every subgroup except `Sym(D)` itself. Generators: `tau_i` for the order-2 ones,
  `z1` and `z2` for `{Id,z1,z2}`, `Id` for the trivial group. `Sym(D)` is **not** cyclic — it
  would need an element of order 6, and the only orders present are 1, 2 and 3.

## Note overlap in Kapitel 2 (the user noticed it)

`10 Untergruppen` and `11 Untergruppenkriterium` cover the same script section (2.2) and overlap in three concrete places: the additive `nZ`-closure proof, the `S_3` subgroup `{Id, zeta_1, zeta_2}` (Beispiel B in 10, Beispiel D in 11), and the Merksätze/Typische-Fehler bullet lists (template-generated, so they repeat). What actually differs: 10 carries Definition 2.2.1 plus **Fazit 2.2.5** (the subgroups of `Z` are exactly the `nZ`), 11 carries **Hilfssatz 2.2.3** (the one-condition test `H != {}` and `h1 * h2^-1 in H`). For sheet purposes: task 2 needs only Fazit 2.2.5 from 10, tasks 3c/3d need 11.

## Gaps to flag

- No note on the Euclidean algorithm or on `ggT` as a tool; `ggT` only appears in passing in 17, 18 and in `Übungen Kapitel 2`. If a task needs `ggT` computed, the user must do it himself.
- "Verknüpfungstafel up to renaming" (all group tables of order `n`) is not a note. `Z/3Z` as a table exists only implicitly in `09 Beispiele fuer Gruppen`.
- No cycle notation anywhere: the lecture and the sheets work with value tables only. Do not present answers in `(1 2 3)` notation unless the sheet does — but do use the cycle form internally as a computation shortcut when building a composition table.
- No note on binomial coefficients / Pascal's triangle; the recursion `C(n+1,k) = C(n,k-1) + C(n,k)` is only on the worksheets (Blatt 04).
- No note on `End(Z^2)` as a module over itself; the sheet's `End(Z^2)` tasks lean on Beispiel 3.1.2 e) in note 15 plus Kapitel 5 material that the vault has not indexed for this sheet yet.
- No note on a multiplicative norm on a quadratic ring (`Z[√2]`, `Q(√d)`); Beispiel 3.2.4 in `19 Koerper` is the only place this structure appears, so it must be transferred onto sheet tasks by hand.
- No note states the complex product identity `z · z̄ = |z|²` or the inverse formula `z⁻¹ = z̄/|z|²`. `19 Koerper` has the conjugation as a Ringautomorphism and `|z| = √(a² + b²)`, but not the product. The formula lives on the Tutoriumsblatt, not in the vault.

## Sheet anatomy

Every Übungsblatt ends with a page "Erklärung zur Bearbeitung" asking which tasks were solved *selbständig* vs *mit wesentlicher Unterstützung* by generative KI, and states that without the form the task is not graded. Check which exercises the form names — it can be a subset of the sheet, and only the named ones count.

## LA notation quick reference

the user asks what individual symbols mean ("was bedeutet das C in der Aufgabe?",
"was ist dann i'?", "was heißt wohldefiniert?"). Answer from this table in one
line each, do not rebuild the surrounding theory.

| Symbol | Meaning | Where it is fixed |
|---|---|---|
| `Z`, `Q`, `R`, `C` | ganze / rationale / reelle / komplexe Zahlen | Skript p. 41–42, p. 52 |
| `C` | `{a + bi : a,b ∈ R}`, `i² = -1`; `i` is the *imaginary unit*, not a variable | Bemerkung 3.2.6, PDF p. 52 |
| `i` in a formula | the same `i` every time; `i² = -1`, `Ī = -i` | Bemerkung 3.2.6 |
| `x̄` (bar) | complex conjugation, `x + yi ↦ x - yi`; a Ringautomorphism of `C` | Skript PDF p. 52 |
| `i'` (apostrophe) | the **derivative** sign, not conjugation. `i` is a constant, so `i' = 0` | — |
| `|z|` | complex modulus, `|a + bi| = √(a² + b²)` | Bemerkung 3.2.6 |
| `ω` | the sheet's root, `ω² = -3`; `ω = ±i√3`, `ω̄ = -ω` | Blatt 05 Aufgabe 2 |
| `w` | Beispiel 3.2.4's root, `w² = d`; the general version of `ω` | `19 Koerper`, Skript p. 50 |
| `K[X]` | polynomial ring over the field `K` | Definition 3.3.1, Skript p. 54 |
| `N(x)` | the norm on a quadratic ring, `N(a + b√d) = a² - b²d` | Blatt 05 Aufgabe 1 |
| `d` | the non-square element of the base field in Beispiel 3.2.4 | Skript p. 50 |

**Ambiguity trap.** A bare "was ist `i'`?" has three readings: the derivative of
`i`, the conjugate `Ī`, or the *second* occurrence of the same `i` in a formula
on the sheet (e.g. the denominator of `(t-i)/(t+i)`). Guessing wrong costs a
round trip — the user sends a screenshot and re-asks. Render the sheet region, give
the two or three readings in one line each, and let him pick.

### Kapitel-4 notation he asks about from Blatt 06 onward

Same rule as the table above: one line each, no rebuilt theory. The Kapitel-3
table does not cover these, and Blatt 06 is the first sheet where they appear.

| Symbol / phrase | Meaning | Where it is fixed |
|---|---|---|
| Spaltenvektor | a `p×1` matrix, entries written under each other; `R^p := R^{p×1}` — not a school "arrow" | Definition 4.1.4, p. 63 |
| `x` in `Ax = b` | the **column vector of the unknowns**, `x ∈ R^{q×1}`; the `x_j` are what you solve for, not coefficients of the matrix | Definition 4.1.1, p. 61 |
| `a_ij` | entry of `A` in row `i`, column `j`; first index is always the row, second the column | Definition 4.1.4, p. 63 |
| `0` on the right of `Ax = 0` | the zero **column** in `R^p`, not the scalar `0`; the equation is `p` equations at once, one per row of `A` | Definition 4.1.1, p. 61 |
| `paarweise verschieden` | `∀ i ≠ j : a_i ≠ a_j`; the "Paar" is a pair of **indices**, so there are `C(p,2)` conditions and `i = j` is not covered | sheet wording, no Skript label |
| `L(A,b)` | the **set** of all solutions of `Ax = b`, not their number; `L(A,0) = Kern(Φ_A)` | Definition 4.1.5, p. 64 · Hilfssatz 4.1.2, p. 62 |
| `L(A,0) = {0}` | the solution set is the one-element set containing the zero **vector**; `{0}` is a set, `0` is a number, `#L(A,0) = 1` | Hilfssatz 4.1.2, p. 62 |
| Zeile vs. Spalte | row `i` of `A` belongs to equation `i`; column `j` of `A` belongs to the unknown `x_j` | Bemerkung 4.1.6, p. 64 |

Two questions that come with this notation and have one answer each:

- *"wo soll ich die Gleichung her holen?"* — the equations are not extra
  material, they are what `Ax = b` means. Point at Definition 4.1.1 (p. 61) for
  the system and Beispiel 4.1.7 a) (p. 65) for "the left side of (*) is exactly
  `A·x`", and say that one row of `A` gives one equation. Do not present it as
  something he has to construct.
- *"wie schreibt man eine Matrix auf?"* — round brackets, entries in a
  `p × q` grid, `&` between entries, `\\` at a row end, outer
  `\begin{pmatrix}…\end{pmatrix}`; on paper, drawn brackets with the entries
  aligned in columns. The first index is the row, the second the column.

### How to write a matrix whose entries are given by a formula

A sheet states a row pattern and asks for the concrete matrix (Blatt 06
Aufgabe 3a). Read the pattern into an index formula first, then instantiate:
row `i` is `(1, a_i, …, a_i^{p-1})`, so `a_ij = a_i^{j-1}` and the leading `1`
is `a_i^0`. The exponent in the last column is `p-1`, so for `p = 3` it is
`a_i^2`, not `a_i`. Getting that exponent wrong is the one concrete error to
catch before he writes the matrix down.

### Kapitel 4: the mis-models that recur

Same treatment as the Ring-vs-Körper list: confirm what holds, name the one
broken step, show the value it would produce.

- **"`L(A,0)` is always `{0}`, because every product in the system is zero."**
  An equation of `Ax = 0` is a **sum** of products, not a single product, and a
  sum can vanish without any term vanishing. Counterexample over `Q`:
  `A = [[1,1],[1,1]]` with `x = (-1,1)` gives `Ax = 0`. The zero vector is
  always a solution (`Φ(0) = 0`), the question is only whether there are more.
  Whether the kernel is trivial is a property of the matrix, not automatic —
  that is why a sheet adds a hypothesis (e.g. `a_i` pairwise distinct) before
  asking him to prove it. Give the three-way contrast by script: identity matrix
  → `{0}`, `[[1,1],[1,1]]` → nontrivial, zero matrix → all of `K^2`.
- **"Product zero implies one factor zero" applied over any ring.** Even for a
  single product this needs nullteilerfreiheit; in `Z/6Z`, `[2]·[3] = [0]`.
- **Row/column swapped in the reading of `Ax`.** He asks for "die Gleichung der
  ersten Spalte" and means the first row. Each equation comes from one **row** of
  `A` times the column `x`; column `j` of `A` only says which coefficient sits in
  front of `x_j`. Mnemonic to hand over: Zeile `i` ↔ Gleichung `i`, Spalte `j` ↔
  Unbekannte `x_j`.
- **"`x` has the same value in every row."** The same **vector** `x` is plugged
  into every row, but its entries `x_1, x_2, x_3` are independent unknowns. Only
  the coefficients change from row to row.
- **"Die `a_i` dürfen nicht null sein, sonst stimmt die Aussage nicht."** One
  `a_i` may be zero; what the hypothesis excludes is two of them being **equal**.
  With `a = (0,1,2)` the first row is `(1,0,0)` and nothing breaks. When he offers
  a degenerate instance (`a_1 = a_2 = a_3 = 0`) to argue the claim is false,
  compute it — the instance really does give a nontrivial kernel — and then name
  "paarweise verschieden" as the clause that rules it out.

## Explaining a definition from scratch

When he asks "erklär mir X nochmal von Grund auf", the deliverable is the
**conceptual build-up**, not the sheet's solution. The shape that worked for
"Körper":

1. **Why the concept exists** — the gap it closes. For a field: a ring lets you
   add, subtract and multiply, but you cannot divide (`6x = 4` has no solution
   in `Z`). A field is exactly a ring where that gap is closed.
2. **The definition, one axiom at a time, with the motivation of each.**
   For a field: commutative ring, `0 ≠ 1`, every nonzero element invertible. The
   `0 ≠ 1` clause exists to exclude the null ring `{0}` (in it every element is
   0, so "every nonzero element is invertible" holds vacuously).
3. **What follows, with the proof.** From invertibility: `0` is never invertible
   (Hilfssatz 3.1.5), so "nonzero elements" = `K\{0}`; a field is nullteilerfrei
   (`ab = 0`, `a ≠ 0` ⟹ `b = a⁻¹(ab) = 0`); `K\{0}` is an abelian group under `·`.
4. **Examples and non-examples, with the reason.** Fields: `Q`, `R`, `C`, `F_p`.
   Not fields: `Z` (2 has no inverse), `Z/nZ` for composite `n`, `K[X]` (degree
   argument: `X·g = 1` would need `deg g = -1`).
5. **The construction that produces new ones** — Beispiel 3.2.4: `K(w) = {a + bw}`
   with `w² = d`, multiplication `(a+bw)(ã + b̃w) = (aã + b b̃ d) + (a b̃ + ã b)w`,
   inverse `(a+bw)⁻¹ = (a-bw)/(a² - b²d)`. The `d` not a square in `K` is what
   makes `a² - b²d ≠ 0`, hence the inverse exists. The proof direction matters:
   first compute inside the hypothetical `L`, then construct `L = K × K`.
6. **Land it on the exercise** he is working on, in one table. For Blatt 05 that
   table is: `A = Z[√2]` is Beispiel 3.2.4 with `K = Z`, `d = 2` (a *ring*, not a
   field, because `Z` is not a field — that is exactly Aufgabe 1c); `Q(ω)` is
   Beispiel 3.2.4 with `K = Q`, `d = -3` (a *field* — Aufgabe 2b).

Do not hand over the sheet's solution as a byproduct of step 6. The request was
the structure.

### Ring vs Körper: the mis-models that recur

When he paraphrases a definition back in his own words, these three wrong shapes
come up. Confirm the clauses that hold, name the one that does not, and give the
mechanism — a full restatement buries the correction.

- **"A field is a ring where all elements are invertible."** Additive
  invertibility is not the field condition: Definition 3.1.1 a) already makes
  `(R,+)` a commutative group in *every* ring, so `-x` exists there anyway. The
  field adds multiplicative invertibility, and only off zero.
- **"A ring is a group with addition and multiplication."** Only `(R,+)` is a
  group. For `·` the definition asks for associativity, a neutral element `1_R`
  and the distributive laws — a monoid, not a group: no inverses required, and
  commutativity is a separate clause (3.1.1 b, "kommutativer Ring"). `Z` shows
  the gap: `(Z,+)` is a group, `(Z,·)` is not, because `2` has no inverse.
- **"A field is a ring without 0."** The zero stays in the body. `K^× = K \ {0}`
  is the *unit group*; the field itself is `K`. `0` has no multiplicative inverse
  because `0·a = (0+0)·a = 0·a + 0·a`, hence `0·a = 0` for every `a`, so an
  inverse would force `1 = 0`. That is exactly why Definition 3.2.1 carries
  `0_K ≠ 1_K` (it excludes the null ring, where "every nonzero element is
  invertible" holds vacuously).

Divisibility in a field, brute-forced over `F_5`, `F_7` and `F_11`: every `a ≠ 0`
divides every `b` (take `c = a⁻¹·b`), and `0` divides only `0`. "You can divide by
everything except zero" is the same statement as `K^× = K \ {0}` and is the reason
row operations solve a system over a field but not over `Z`. Verify such a claim
by script over several `F_p` instead of asserting it.

Sources: Definition 3.1.1 a)–b), Skript p. 41–42 · Definition 3.1.9 (Einheit,
Einheitengruppe), p. 47 · Definition 3.2.1 (Körper), p. 50.

### What a polynomial is: the mis-models that recur

He asks "was ist ein Polynom?" and the answers that do not land are the abstract
ones. Give instances with numbers first, the formal definition second.

- **"Ein Polynom ist ein Körper mit einem Limit an einer Zahl."** Neither half
  holds. A polynomial is a **sequence** `(a_i)_{i∈N_0}` over `K` with the
  Abbruchsbedingung `∃N ∀i≥N: a_i = 0` (Definition 3.3.1, p. 54). No limit, no
  convergence, and `K[X]` is a ring, not a field: `X` is not invertible because
  `Grad(f·g) = Grad(f) + Grad(g)` (Hilfssatz 3.3.5, p. 56), so `X·g = 1` would
  need `Grad g = -1`. `K` sits inside `K[X]` as the constant polynomials
  `(r,0,0,…)` (Hilfssatz 3.3.3 b, p. 55).
- **"Was man in der abc-Formel einsetzt, ist ein Polynom."** The inserted
  `a, b, c` are coefficients, i.e. elements of `K`. The polynomial is
  `aX² + bX + c`, and the formula returns its roots. Say this once and stop.
- **"Polynom über K" reads like a qualifier he can drop.** It is not optional:
  the coefficients have to come from somewhere, and the same expression behaves
  differently over `Q` and over `F_2`. `f ∈ K[X]` is the complete statement.

The definition he can carry: `X := (0,1,0,0,…)`, so `X^i` is the sequence with a
`1` at position `i`, and `(b_i) = Σ b_i X^i`, a sum that is finite because almost
all `b_i` are zero (p. 55–56). That is why `x_1 + x_2X + x_3X²` is legal notation
for the vector `(x_1,x_2,x_3)`, and why the `i`-th row of a Vandermonde-type
matrix times `x` is literally `f(a_i)` — check that identity symbolically before
handing it over.

Numeric instances that land, one per base field: `f = 3 + 2X + 5X²` over `Q`
(`f(1) = 10`, `f(-1) = 6`, `f(0) = 3`); `g = [3] + [2]X + [1]X²` over `F_5` with
all five values printed as a table; and the sheet's own `x = (2,0,3)ᵀ` read as
`f = 2 + 3X²`. Compute them by script rather than by hand.

## Induktionsbeweis: the standard form for LA sheets

Every induction task on a worksheet wants the same five labelled parts. Name them, so the grader sees the structure:

1. **Aussage**: `P(n)` written out concretely with all quantifiers and the sheet's own notation.
2. **Induktionsanfang**: `P(n_0)` for the smallest `n_0`. The start index depends on the course's convention for `N`; state which one you use. This is a computation, not an argument, and it is where most points live.
3. **Induktionsannahme**: `P(n)` for an **arbitrary** `n`. Never a concrete number.
4. **Induktionsschritt**: derive `P(n+1)` from `P(n)`. If `P(n)` never appears in the derivation, it is not an induction proof.
5. **Schluss**: the explicit closing sentence "Damit gilt `P(n)` fuer alle `n` in `N`" plus the box.

The five classic mistakes, each with its mechanism:

- **Concrete `n` in the assumption** ("nehmen wir `n = 5`"): the chain is cut, the proof says nothing about `n = 6`.
- **Argumenting backwards** (deriving `P(n)` from `P(n+1)`): the converse of induction; it happens to work for some claims and proves nothing in general.
- **Ignoring the assumption**: if `P(n)` does not occur in the step, the proof is a direct argument or nothing.
- **Index slip**: write `P(n+1)` but compute `P(n)`. Every index in the step must match the claim.
- **Wrong start index**: `N = {1,2,...}` means the base case is `n = 1`, not `n = 0`.

Strong induction ("assume `P(k)` for all `k <= n`") is the usual route when the claim is recursive, and is equivalent to the plain form. When a sheet says "vollstaendige Induktion", strong induction is still accepted, but the plain form is the safer default.

The pattern of a worked induction on the sheets is `Uebungen Kapitel 1.md` Aufgabe 6 (two-element subsets, from Beispiel 1.2.9 in the script) and Aufgabe 12 (prime factorization). Both are solved there in the same five-part layout.

## Blatt 05 (25.11.2026)

Four tasks. The "Erklärung zur Bearbeitung" form names **only Aufgaben 2 and 3** — those are the graded ones, so prioritize them. Whether a Musterlösung or commented slides exist for this number changes during the semester: list the folders and report what is there rather than trusting this line.

- **Aufgabe 1** — `A = Z[√2] = {a + b√2 : a, b ∈ Z}`, `N(x) = a² − 2b²`. (a) `N(xy) = N(x)N(y)`; (b) `x` is a unit iff `N(x) ∈ {−1, 1}`, give a formula for `x⁻¹`; (c) `A` has infinitely many units but is not a field. The ring structure is given; the norm is the object to study.
- **Aufgabe 2** — `ω ∈ C` with `ω² = −3`; `K = {a + bω : a, b ∈ Q} ⊆ C`. (a) show such an `ω` exists; (b) `K` is a field and a subring of `C`; (c) square and multiplicative inverse of `−½ + ½ω` in `K`.
- **Aufgabe 3** — `f : R → C`, `t ↦ (t−i)/(t+i)`, `S = {z ∈ C : |z| = 1, z ≠ 1}`. (a) well-defined, and `f(t) ∈ S`; (b) `f` bijective, determine the inverse, and justify that the inverse takes only real values.
- **Aufgabe 4** — Vorgriff: `E_t : R[X] → R`, `p ↦ p(t)`. (a) `E_t` is a ring homomorphism; (b) every ring homomorphism `φ` with `φ(c) = c` for constants equals `E_t` for exactly one `t`; (c) `E_t(p) = 0` iff `p = (X − t)q` (hint on the sheet: `X^m − t^m = (X − t)·Σ_j X^{m−1−j} t^j`).

### One computation covers Aufgaben 1 and 2

The conjugation identity `(a + bw)(a − bw) = a² − b²d` (Beispiel 3.2.4 in `19 Koerper`, Skript p. 50) is the engine of both tasks. Derive it by expanding, then read off the two consequences:

- **Aufgabe 1** (`d = 2`): `x · x̄ = N(x)` with `x̄ = a − b√2`. Unit ⇔ `N(x) = ±1`, and `x⁻¹ = N(x)⁻¹ · (a − b√2)`. Infinitely many units: the powers of `1 + √2` (norm `−1`). Not a field: `2` is not invertible in `A`.
- **Aufgabe 2** (`d = −3`): `(a + bω)(a − bω) = a² + 3b²`, which is `≠ 0` whenever `(a, b) ≠ (0, 0)` — that single positivity argument *is* the field proof. Inverse of `−½ + ½ω` is `(−½ − ½ω) / (¼ + ¾)`.

The identity is not to be quoted as a fact: the whole point of both tasks is that the user produces it. Show the product expansion once, then let him apply it twice.

### Blatt 05, Aufgabe 3 — the verified answer

Verified end to end by `scripts/field_complex_check.py` (every identity below
is checked symbolically or exhaustively). `f(t) = (t-i)/(t+i)`, `S = {|z|=1, z≠1}`.

**(a) Well-definedness.** For real `t`, `(t+i)(t-i) = t² + 1 > 0`, so `t+i ≠ 0`
and the quotient exists for every `t ∈ R`. That is the entire
well-definedness argument — one line, no Skript reference needed.

**(a) `f(t) ∈ S`.** `|f(t)|² = |t-i|²/|t+i|² = (t²+1)/(t²+1) = 1`. And `f(t) = 1`
would force `t - i = t + i`, i.e. `-i = i`, i.e. `2i = 0` — impossible.

**(b) Injectivity.** `f(t₁) = f(t₂)` ⟹ `(t₁-i)(t₂+i) = (t₂-i)(t₁+i)` ⟹
`2i(t₁ - t₂) = 0` ⟹ `t₁ = t₂`.

**(b) The inverse.** Solving `z = (t-i)/(t+i)` for `t` gives
`t = i(1+z)/(1-z)`, well defined because `z ≠ 1`. Check both round trips:
`f(g(z)) = z` and `g(f(t)) = t`.

**(b) Why `g` is real.** Two routes, pick one and state it:
- *Conjugation:* on `|z| = 1` we have `z̄ = 1/z`; then `ḡ(z) = -i(1+1/z)/(1-1/z) = i(1+z)/(1-z) = g(z)`,
  and a number equal to its conjugate is real.
- *Coordinates:* for `z = a+bi` with `a²+b² = 1`, `g(z) = -b/(1-a)`, visibly real.

**Geometric picture (worth one sentence):** `f(t)` is the second intersection of
the unit circle with the line through the point `1` of slope `t`; `f(0) = -1`,
`f(1) = -i`, `f(2) = (3-4i)/5`. And `t → ∞` sends `f(t) → 1`, which is why the
point `1` is the one point missing from `S`.

### "Wohldefiniert" has two different meanings, and the sheet decides which

The word is **Übungssprache** — it appears nowhere in the Skript (0 hits in all
181 pages). It always points back to Definition 1.3.1 (Abbildung, PDF p. 18):
a figure assigns *exactly one* value to every input. Two halves, and the two
halves need different arguments:

| Meaning | Where it bites | What you must show |
|---|---|---|
| **Existenz**: the formula does not break for any input | Blatt 05 Aufgabe 3a | `t + i ≠ 0` for every real `t`, via `(t+i)(t-i) = t²+1 > 0` |
| **Unabhängigkeit von der Darstellung**: the value does not depend on which representative you picked | `Z/nZ` (Beispiel 2.1.4 f), Tutoriumsblatt 04 Aufgabe 4 | `~k = k + an`, `~l = l + bn` ⟹ `[k+l] = [~k+~l]` |

The second flavour is the one the Skript actually proves, in Beispiel 2.1.4 f)
(quoted in `09 Beispiele fuer Gruppen`): the addition on `Z/nZ` is only well
defined if the result does not depend on the concrete choice of `k` and `l`.
Tutoriumsblatt 04 Aufgabe 4 says it in the sheet's own words: two integers
representing the same residue class differ by a multiple of 6, so they are
either both even or both odd.

**Coaching rule:** "die Formel ist wohldefiniert" is never enough. Name *which*
kind and *of what*: "wohldefiniert, weil der Nenner für kein `t ∈ R` verschwindet"
vs. "wohldefiniert, weil das Ergebnis nicht von der Wahl des Repräsentanten abhängt".

### Models in `03 Übungen/Übungen Kapitel 3.md`

- **Aufgabe 9** — the "Ringaxiome vs. Körper" counterexample file. Its `Z` case is exactly the shape of Blatt 05 Aufgabe 1c (nullteilerfrei but not a field) and of the field-vs-ring distinction in Aufgabe 2b.
- **Aufgabe 3** and **Aufgabe 4** — units in `Z/nZ` and "Einheiten vs. Nullteiler": the unit criterion and the reason a non-unit can exist in a ring that is not a field. Task 1b's criterion is the same argument with `N` instead of `ggT`.
- **Aufgabe 10** — degree and divisibility; the model for the division half of Aufgabe 4c.
- `19 Koerper` Beispiel 3.2.4 — the general `K(w)` construction, i.e. the template both field tasks instantiate.

### Skript page pointers

Verified by label search in `LineareAlgebraInformatiker-2.pdf` (PDF page index, not the printed folio):

| Ingredient | PDF page | Vault note |
|---|---|---|
| Definition 1.3.8 (injektiv/surjektiv/bijektiv) | p. 21 | `05 Injektiv Surjektiv Bijektiv` |
| Bemerkung 1.3.7 (Umkehrabbildung) | p. 21 | `04 Abbildungen - Grundbegriffe` |
| Definition 3.1.1 (Ring, Teilring) | p. 41 | `15 Ring - Definition und Beispiele` |
| Definition 3.1.7 (Ringhomomorphismus) | p. 46 | `16 Ringhomomorphismen` |
| Definition 3.1.9 (Einheit, Einheitengruppe) | p. 47 | `17 Einheiten und Einheitengruppen` |
| Definition 3.2.1 (Körper) | p. 50 | `19 Koerper` |
| Beispiel 3.2.4 (Konstruktion größerer Körper, `K(w)`) | p. 50 | `19 Koerper` |
| Satz 3.2.5 / Bemerkung 3.2.6 (`C`, Konjugation) | p. 52 | `19 Koerper` |
| Definition 3.3.1 (Polynom als Folge, Abbruchsbedingung) | p. 54 | `20 Polynome und Polynomringe` |
| Hilfssatz 3.3.3 (`K[X]` ist ein Ring, `K` als Teilring der Konstanten) | p. 55 | `20 Polynome und Polynomringe` |
| `X := (0,1,0,0,…)` und `K[X] = {Σ r_i X^i}` | p. 55–56 | `20 Polynome und Polynomringe` |
| Bemerkung 3.3.7 (Einsetzabbildung `E_a`) | p. 57–58, `E_a` selbst auf p. 58 | `20 Polynome und Polynomringe` |
| Definition 3.3.8 + Beispiel 3.3.9 (`X − r` teilt `f` ⇔ `f(r) = 0`) | p. 58 | `22 Nullstellen und Faktorisierung` |
| Bemerkung 3.3.10 / 3.3.11 (Polynom ≠ Funktion über endlichem Körper; Vielfachheiten) | p. 59 | `22 Nullstellen und Faktorisierung` |
| Definition 4.1.1 (lineares Gleichungssystem, homogenes System) | p. 61 | `23 Lineare Gleichungssysteme` |
| Hilfssatz 4.1.2 (Struktur von `L(Φ,b)`: partikuläre Lösung + Kern) | p. 62, wiederholt p. 64 | `23 Lineare Gleichungssysteme` |
| Definition 4.1.4 (Matrix als Abbildung, `R^{p×q}`) | p. 63 | `24 Matrizen und Matrixprodukt` |
| Definition 4.1.5 (`Φ_A`, Matrixprodukt, `L(A,b)`) | p. 64 | `24 Matrizen und Matrixprodukt` |
| Bemerkung 4.1.6 (Merkregel Zeile × Spalte) | p. 64 | `24 Matrizen und Matrixprodukt` |
| Beispiel 4.1.7 a) (LGS als `A·x = b`, `x` ist selbst eine `q×1`-Matrix) | p. 65 | `24 Matrizen und Matrixprodukt` |

A label search for `3.1.1` also fires on pages 47–50 and 57, because `3.1.10`–`3.1.12` contain it as a substring. Take the first hit and cross-check against the range the note states in its "Quelle im Skript" line.

The script PDF is LaTeX-generated, so label words carry **ligatures**: a plain search for `Definition 3.3.1` finds nothing, `Deﬁnition 3.3.1` matches. Always run the label scan with a regex that accepts both spellings (see SKILL.md step 4), never with a bare substring.

### Gaps

- No note on a multiplicative norm on a quadratic ring (`Z[√2]`, `Q(√d)`). Beispiel 3.2.4 in `19 Koerper` is the only place in the vault where this structure appears, so the user has to transfer it onto both tasks himself.
- The identity `z · z̄ = |z|²` and the inverse formula `z⁻¹ = z̄/|z|²` are **not** in the vault notes — they are on Tutoriumsblatt 05 Aufgabe 2b. `19 Koerper` has the conjugation as a Ringautomorphism and `|z| = √(a² + b²)`, but not the product identity. Point him at the Tutoriumsblatt instead of pretending the vault covers it.
- Same for Aufgabe 3b: the claim that the inverse map is real-valued needs `z̄ = 1/z` on the unit circle, which is stated nowhere in the vault. Same pointer.

### How to coach it

Both graded tasks are computations in a concrete structure, not proofs. Give the criterion and a check per sub-part, let him do the algebra, and make him re-derive the conjugation identity rather than quoting Beispiel 3.2.4. Aufgabe 4 is the only proof-flavoured one, and 4c is the standard "Nullstelle = linearer Teiler" argument with one direction reversed (Beispiel 3.3.9 needs a field as coefficient ring; `R` is one, so it applies unchanged).

## Blatt 06 (2.12.2026)

First sheet that crosses into Kapitel 4. Four tasks; the "Erklärung zur Bearbeitung" form names **only Aufgaben 2 and 3** — those are graded, 1 and 4 are not. No Musterlösung and no commented slide deck for this number; Tutoriumsblatt 06 exists and covers the same material. A Lernnotiz already sits beside the sheet at `Uebungsblaetter/Blatt 06 - Lernnotiz.md` (Teile 1–5 over notes 20–24, with a "Was Blatt 06 daraus braucht" section per part) — point at it instead of rewriting it. The vault `Blatt 06.pdf` is byte-identical to the ILIAS `Übungsblatt06.pdf` (md5 `71e381303baf3975f2967ee3ca643396`), so no fresher copy exists.

- **Aufgabe 1** — `K = Z/5Z`, find all `u,v` such that `f = X³ + uX + v ∈ K[X]` has both `1` and `2` as roots, factor completely into linear factors, count distinct roots. Pure Kapitel-3.3 mechanics over a finite field.
- **Aufgabe 2** — parity check code over `K = Z/2Z`, `b₁ = x₁+x₂+x₄`, `b₂ = x₂+x₃+x₄`, `b₃ = x₁+x₃`. a) write `Ax = b`, determine `L(A,0)`; b) given `b = (1,0,1)ᵀ` find one message and then **all** via Hilfssatz 4.1.2; c) characterize which triples `b` occur, both directions.
- **Aufgabe 3** — `A ∈ K^{p×p}` with `i`-th row `(1, aᵢ, …, aᵢ^{p−1})`, `a₁,…,a_p` pairwise distinct. a) write `A` and the system for `p = 3`; b) show `L(A,0) = {0}` (hint: read `x` as the coefficients of a polynomial, the `i`-th equation says it vanishes at `aᵢ`); c) deduce `Ax = b` has at most one solution per `b`.
- **Aufgabe 4** — tram network, `M(i,j) = 1` iff `i,j` adjacent on a line, computed over `Z`. a) set up `M`, count two-leg rides `1 → 4` and loops from `3`; b) explain why the `(i,j)` entry of `M²` counts two-leg rides from `i` to `j`.

### Routing (Aufgabe → Woche → note → Skript page)

| Aufgabe | Wochenpaket | Themennoten | Skript |
|---|---|---|---|
| 1 | 10 (Grad, Teilbarkeit, Nullstellen) | `22 Nullstellen und Faktorisierung`, `21 Grad und Teilbarkeit im Polynomring`, `20 Polynome und Polynomringe`, `19 Koerper` | Def. 3.3.1 + Bem. 3.3.2, p. 54 · Def. 3.3.4 / Hilfssatz 3.3.5, p. 56 · Def. 3.3.6 + Bem. 3.3.7, p. 57 · Def. 3.3.8 + Bsp. 3.3.9, p. 58 · Bem. 3.3.10/3.3.11, p. 59 |
| 2a | 11 (LGS) | `23 Lineare Gleichungssysteme`, `24 Matrizen und Matrixprodukt` | Def. 4.1.1, p. 61 · Def. 4.1.4, p. 63 · Def. 4.1.5 + Bem. 4.1.6, p. 64 |
| 2b, 2c | 11 | `23` | Hilfssatz 4.1.2, p. 62 · Bsp. 4.1.3, p. 63 · Bem. 4.1.6, p. 64 |
| 3a | 11 + 12 | `23`, `24` | Def. 4.1.4, p. 63 · Bem. 4.1.6, p. 64 |
| 3b | 10 + 11 | `20` (Einsetzabbildung), `22` | Bem. 3.3.7, p. 57–58 (`E_a` auf p. 58) · Def. 3.3.8 / Bsp. 3.3.9, p. 58 · Bem. 3.3.10 (höchstens `d` Nullstellen), p. 59 |
| 3c | 11 | `23` (Kern von `Φ_A`) | Hilfssatz 4.1.2, p. 62 |
| 4a, 4b | 12 (Matrizen) | `24 Matrizen und Matrixprodukt` | Def. 4.1.4, p. 63 · Def. 4.1.5, p. 64 · Bem. 4.1.6 (Merkregel), p. 64 |

### Models and parallel material

- `Übungen Kapitel 3.md` **Aufgabe 11** — roots of `X²+1` over `R`, `C`, `F_3`, `F_5` plus the "when is `X − r` a divisor" table. Same task family as Blatt 06 Aufgabe 1 with different numbers.
- `Übungen Kapitel 3.md` **Aufgabe 12** — complete factorization into linear factors with multiplicities and the "sum of multiplicities = degree" check. Second half of Aufgabe 1.
- `Übungen Kapitel 4.md` **Aufgabe 1** — sizes and dimensions, `R^{p×q}` as a map. The clean basis for 2a and 3a.
- `Übungen Kapitel 4.md` **Aufgabe 2** — matrix product by the Merkregel, by hand. Exactly 4a.
- `Übungen Kapitel 4.md` **Aufgabe 13** — "when is an LGS uniquely solvable". Its solution uses Rang and Fazit 4.4.4, which is material **after** Blatt 06; for 3c only the kernel argument from Hilfssatz 4.1.2 is needed.
- **Tutoriumsblatt 06** ("Lineare Gleichungssysteme"): Aufgabe 1 does 2a/2b over `Z/3Z` with the completeness argument, Aufgabe 2 is polynomial interpolation in matrix form (the other side of 3b), Aufgabe 3b states `MN = 0 ⇔ both columns of N lie in L(M,0)`, Aufgabe 4 is the `X³` vs `X` function/polynomial trap of Bemerkung 3.3.10.

### Gaps

- No note on Vandermonde-type matrices or polynomial interpolation. That is the trick behind 3b/3c and it exists only as the hint on the sheet; the user transfers it from Bemerkung 3.3.7 plus "a polynomial of degree `d` has at most `d` roots".
- No note on the combinatorial reading of `M²` (paths of length 2 in a graph). The count follows from Definition 4.1.5 alone; note 24 explains the product as composition of homomorphisms, not as path counting.
- No exercise over `Z/2Z` or `Z/3Z` in `Übungen Kapitel 4.md`, so the modular arithmetic in 2a/2b is practised only on the Tutoriumsblatt.

## Blatt 04 (18.11.2026)

Mixed sheet: groups (Aufgabe 1), `End(Z^2)` (Aufgabe 2), Pascal/binomial theorem (Aufgabe 3), kernel/image of an endomorphism (Aufgabe 4). No solution PDF in the vault, but the ILIAS mirror has `Musterlösungen/Übungsblatt04_Lösung.pdf`, and the vault's `Folien/` has a commented deck for sheet 04.

- **Aufgabe 1** — direct product of two groups is a group under componentwise operation. Straight group-axiom check, nothing exotic.
- **Aufgabe 2** — `Z^2` with componentwise addition, `End(Z^2)`. a) every endomorphism is determined by the two images `f(1,0)`, `f(0,1)`; b) existence and uniqueness for arbitrary prescribed images; c) two endomorphisms that do not commute. Maps onto `End(A)` as a ring → note `15 Ring - Definition und Beispiele` (Beispiel 3.1.2 e).
- **Aufgabe 3** — Pascal's triangle, then the binomial theorem over a **commutative ring**, proved by complete induction over `n ∈ N_0`. a) rows `n = 4` and `n = 5`; b) the induction proof.
- **Aufgabe 4** — kernel and image of a given `f ∈ End(Z^2)`, plus injectivity/surjectivity.

The "Erklärung zur Bearbeitung" form on Blatt 04 names **Aufgaben 2 and 3**. Note the consequence: a worked solution to Aufgabe 3b lands the task in "mit wesentlicher Unterstützung" (completeness only, no content correction). Say this before handing over a full proof, and offer the skeleton-with-blanks variant if he wants to submit it as self-solved.

### Blatt 04, Aufgabe 3b: the commutative-ring binomial theorem

Claim: for a commutative ring `R` and all `a, b ∈ R`, for all `n ∈ N_0`,
`(a+b)^n = sum_{k=0}^{n} C(n,k) a^(n-k) b^k`.

Two things make this sheet task and not the school one:

- **The coefficients live in `R`.** `C(n,k)` is read as the element `C(n,k) · 1_R`, i.e. `C(n,k)` copies of the identity added. State this in the proof.
- **Commutativity is used in exactly one step**: `a^(n-k) b^k a = a^(n+1-k) b^k` needs `b^k a = a b^k`. That single line is why the hypothesis says "kommutativer Ring", and it is the answer to "warum ist `R` hier kommutativ?". Over a non-commutative ring the formula is false.

Induction proof skeleton that works:

1. **Anfang `n = 0`**: `(a+b)^0 = 1_R` by definition of `x^0`; the sum has the single term `C(0,0) a^0 b^0 = 1_R`.
2. **Annahme**: `(a+b)^n = sum_{k=0}^{n} C(n,k) a^(n-k) b^k` for a fixed arbitrary `n`.
3. **Schritt**: `(a+b)^(n+1) = (a+b)^n (a+b)` by the power definition, then distribute over the sum, then split into the `·a` and the `·b` part.
4. **Re-index** the second part with `j = k+1` so both sums run over the same exponent of `b`, then merge. Declare the convention `C(n,-1) = C(n,n+1) = 0` for the boundary terms and check `j = 0` and `j = n+1` by hand against `C(n,0) = C(n,n) = 1`.
5. **Merge via the sheet's own recursion** `C(n+1,k) = C(n,k-1) + C(n,k)` for `1 ≤ k ≤ n`. That recursion is on the worksheet, so the proof closes without any external fact about binomial coefficients.

Trap: the induction statement must be quantified correctly. Either fix arbitrary `a, b ∈ R` before the induction (then the assumption applies to them) or quantify over all `a, b` in the statement. Writing `A(n)` without `a, b` and then using arbitrary `a, b` in the step is a quantifier bug.

Where the ingredients live in the Skript (`LineareAlgebraInformatiker-2.pdf`, PDF page numbers):

| Ingredient | PDF page | Vault note |
|---|---|---|
| Prinzip der vollständigen Induktion (Bemerkung 1.2.8) | p. 16 | `03 Maechtigkeit und Induktion` |
| Musterbeispiel einer Induktion (Beispiel 1.2.9, zweielementige Teilmengen) | p. 17 | `03 Maechtigkeit und Induktion`, `Übungen Kapitel 1.md` Aufgabe 6 |
| Ringdefinition, Distributivgesetze (Definition 3.1.1) | p. 41 | `15 Ring - Definition und Beispiele` |
| kommutativer Ring (Definition 3.1.1 b) | p. 42 | `15 Ring - Definition und Beispiele` |
| Binomische Formeln `(a+b)^2 = a^2 + 2ab + b^2` (Bemerkung 3.1.6) | p. 45 | `15 Ring - Definition und Beispiele` |
| Induktionsschema in Kurzform | `00 Übersichten/Formelsammlung.md` | — |

**Gap:** nothing in the vault covers binomial coefficients or Pascal's triangle. The recursion exists only on the worksheet itself.

## Blatt 03 (11.11.2026)

Groups sheet, four tasks. No solution PDF in the vault, but the ILIAS mirror has `Musterlösungen/Übungsblatt03_Lösung.pdf`; the vault's `Folien/` has slides for sheet 03 without a commented variant.

- **Aufgabe 1** — `a * b := a + b + 8` on `Z`: associative/commutative, neutral element, inverses, solve `3 * x = 12` and `3 * x * x = 12`, show cyclic and find all generators. Template table above applies with `c = 8`. The second equation has **no** solution (`2x = -7`); the parity argument is the clean proof.
- **Aufgabe 2** — `<18,30>` and `<14,25>` in `(Z,+)`, then the general `g = ggT(a,b)` proof. See the `ggT` section above.
- **Aufgabe 3** — `Sym(D)` is a group, composition table for `D = {1,2,3}` in the lecture's notation, all subgroups of `S_3`, which are cyclic. `Übungen Kapitel 2.md` Aufgabe 11 already computes the whole `S_3` composition table in exactly the sheet's notation — hand the user that pointer, do not recompute the table. The subgroup/cyclicity answers are in the `Verknüpfungstafel` section above.
- **Aufgabe 3a** — the four group axioms for `(Sym(D), o)`: closure (composition of bijections is bijective), associativity (both sides are `x -> f(g(h(x)))`, true for all maps), neutral element `Id_D`, inverse `f^-1` (exists exactly because `f` is bijective). The contrast to `Abb(D,D)` is the point the script makes: that set is associative but has no inverses for the non-bijective maps.
- **Aufgabe 4** — all group tables of order `n = 1,2,3` up to renaming, subgroups and generators each; `c)*` adds `n = 4`. `Übungen Kapitel 2.md` Aufgabe 12 covers the groups of order 4 (`Z/4Z` and `V_4`). The hint on the sheet (is there an `a` with `a*a != e`, or does `x*x = e` hold for all `x`) is the split between the two cases.

The "Erklärung zur Bearbeitung" form on Blatt 03 names **only Aufgaben 2 and 3** — those are the graded ones, and the form distinguishes "selbständig" from "mit wesentlicher Unterstützung" for them. Remind the user that using worked solutions shifts a task into the second category (full points for completeness, no content correction).
