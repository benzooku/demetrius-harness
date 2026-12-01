# Induktion in GTI-Übungsblättern

Recurring task family: prove a statement by complete induction, filling numbered
blanks or writing the proof freely. Three flavours show up: induction over word
length (§1–§6), induction over a number in a divisibility claim (§7), induction
over an index for a language inclusion (§8).

## 1. Die Induktionsaussage bauen (Induktion über Wortlänge)

The assertion must contain the induction variable, and it must range over *all* words
of that length. Replace every occurrence of `|w|` by `n`:

$$A_n: \quad \forall w \in A^n:\ |f(w)| = n + \left\lceil \tfrac{n}{2} \right\rceil$$

- `A^n = { w ∈ A* | |w| = n }` (note `13 Potenzen des Alphabets.md`).
- The quantifier "für jedes" is load-bearing: without it you proved the claim for one
  word only (too weak / not the assertion), see `33 Induktion - Fehler und Grenzen.md`.
- Because `w ∈ A^n` means `|w| = n`, the substitution `|w| -> n` is a renaming, not an
  assumption. Say that explicitly, the user asks.
- Writing `|w|` instead of `n` inside the formula is legal but makes the induction
  hypothesis unusable: the IH then talks about `n-2` and you must re-substitute by
  hand at every use.

## 2. Induktionsanfänge: one per anchoring clause of the definition

A recursive definition of `f` usually has several base clauses, one per word length
that the recursion does not cover:

| Definition clause | Covers | Base case |
| --- | --- | --- |
| `f(ε) = ε` | length 0 | `n = 0` |
| `f(x) = xx` for `x ∈ A` | length 1 | `n = 1` |
| `f(x·y·w) = yy·f(w)·x` | length ≥ 2 | (no base case) |

Two base cases means Variante (b) "mehrere Induktionsanfänge" in
`31 Induktion - Varianten.md`.

Check the base case arithmetic explicitly, and do not confuse the two uses of the
vertical bar: `|ε| = 0` is the *length* of the word, `|{ε}| = 1` is the cardinality
of the *set* `{ε}`. `A^0 = {ε}` contains one word, so `A_0` is a computing case, not
an empty case.

## 3. Der Schritt: wie viele Buchstaben frisst die Rekursion?

Read the recursive clause and count how many letters it removes from the front:

- `f(x·y·w) = yy·f(w)·x`: removes **two** (`x` and `y`), so `|w'| = n-2`.
- A clause like `f(x·w) = ...`: removes **one**, `|w'| = n-1`.

The step then goes `n-2 -> n` (or `n-1 -> n`). If it goes `n-2 -> n`, the plain
induction hypothesis `A_{n-1}` is not enough: you need `A_{n-2}`, so formulate the IH
as "A_{n-2} holds" or use the strong form ("alle früheren Aussagen"), i.e. Variante
(c) in `31 Induktion - Varianten.md`. Say which of the two you use.

Decomposition is unique, and that is worth one sentence: a word of length `n ≥ 2`
splits *uniquely* as `w = x·y·w'` with `x = w(1)`, `y = w(2)`, `w'` the rest. Without
that note `f` would not be well defined.

## 4. Ceiling arithmetic: identity instead of parity case split

The recurring endgame is a term like `1 + ⌈(n-2)/2⌉` that has to become `⌈n/2⌉`.

**Identity:** for every integer `m` and real `x`, `⌈x + m⌉ = ⌈x⌉ + m` (the smallest
integer ≥ `x` shifts with `x`). So

$$1 + \left\lceil \tfrac{n-2}{2} \right\rceil = 1 + \left\lceil \tfrac{n}{2} - 1 \right\rceil = 1 + \left(\left\lceil \tfrac{n}{2}\right\rceil - 1\right) = \left\lceil \tfrac{n}{2}\right\rceil$$

One line. Justification in a clause: `⌈x⌉ - 1` is the smallest integer ≥ `x - 1`,
because `⌈x⌉ - 1 ≥ x - 1` and `⌈x⌉ - 2 < x - 1`.

**Case split** (`n = 2k` even / `n = 2k+1` odd) is only needed when you write
`⌈n/2⌉` as an explicit piecewise formula (`n/2` vs `(n+1)/2`). the user asks "was bringt
mir die Fallunterscheidung" — the honest answer is: nothing for the proof, it is
optional decoration unless the piecewise form of `⌈n/2⌉` is used. Use the identity and
mention the case split as the alternative that justifies it.

## 5. Blank-filling checklist for a numbered induction template

The sheet gives numbered gaps; map them like this:

1. The assertion `A_n` (must contain the variable).
2. The induction parameter (`n`).
3. The base case(s) `n = ...`.
4. The lower bound of the step (`n > ...`).
5. The assertion again, as the step's goal.
6. The induction hypothesis, stated as a formula.
7. The step proof: decomposition -> definition clause -> length additivity -> IH
   substitution -> arithmetic -> conclusion.

Sanity check of the finished chain: recompute one small case end to end (e.g. `n = 2`
gives `3 + |f(ε)| = 3`, and `2 + ⌈1⌉ = 3`).

## 6. Iterating a function given as `w: [|w|] -> A`

Words are indexed **1-based** (`[n] = {1..n}`), so iteration starts at `i = 1`, never
at 0. Two traps:

- The last index is a special case when the definition has a branch for
  `i = |w|`: check whether it applies (odd/even length decides which branch).
- Odd positions look right, even positions look left. A symbol can therefore move
  from position 5 to position 6. Compute the position permutation
  (`(2,1,4,3,6,5,7)` for a shift-by-one on 7 positions) as a control: it is a
  permutation of adjacent pairs, and you can check the result letter by letter.

## 7. Induktion über eine Zahl: Teilbarkeitsaussage

Shape: "für jedes `a` und jedes `n` gilt `a-1 | a^n - 1`", sheet says "fixiert eine
der beiden Variablen und macht eine vollständige Induktion über die andere".

**Which variable to fix.** Fix `a`, induct over `n`. Stepping in `a` changes the
divisor (`a-1 → a`) and leaves the IH unused; it would need a binomial theorem.
Read the claim: the *divisor* is the fixed thing, the *exponent* is what grows.

**Assertion.** `A_n := a-1 | a^n - 1` (contains `n`).

**Base case.** `n = 1`: `a^1 - 1 = a-1`, and `a-1 | a-1`.

**The bridge (the whole proof is here).** With IH `a-1 | a^{n-1} - 1`, want
`a-1 | a^n - 1`:

$$a^n - 1 = a \cdot a^{n-1} - 1 = a \cdot (a^{n-1} - 1) + (a - 1)$$

The second summand is the point: without it you would have only a multiple, not
the number itself.

**Write the divisibility facts out, do not cite them.** `d | x` means `∃k: x = d·k`.
From that: `d | x ⟹ d | x·y` (since `x·y = d·(k·y)`), and `d | x ∧ d | y ⟹ d | (x+y)`
(since `x+y = d·(k_1+k_2)`). Then: `a·(a^{n-1}-1) = (a-1)·(a·k)` and `(a-1) = (a-1)·1`,
so `a^n - 1 = (a-1)·(ak+1)` and `a-1 | a^n - 1`.

**Index shift is free.** the user asked "geht das auch mit n-1 als Induktionsschritt".
Yes: `A_{n-1}` implies `A_n` is the same chain as `A_n` implies `A_{n+1}`, just
relabelled. Say which of the two you use; the sheet's `n-1` form is the natural
one because the bridge then reads `a^n - 1 = a·(a^{n-1}-1) + (a-1)` directly.

**Step offset has to match the claim.** If the bridge consumes `a^{n-1}`, the IH is
`A_{n-1}` and the base case is `n = 1`. A bridge consuming `a^n` needs `A_n` and
base `n = 0`.

## 8. Induktion über einen Index: Sprach-inklusion

Shape: `L_0 = {ε}`, `L_i = {a}·L_{i-1} ∪ L_{i-1}·{b}`, `L' = ∪_{i∈N0} L_i`, prove
`L' ⊆ {a}*·{b}*` by induction over `i`.

**The assertion cannot be about the union.** `L'` depends on every index at once,
so it gives nothing to induct over. Induct over the members and conclude the union
afterwards:

$$A_i: \quad L_i \subseteq \{a\}^* \cdot \{b\}^*$$

**Base case (`i = 0`).** `L_0 = {ε}`. `ε ∈ {a}*` and `ε ∈ {b}*` (both closures contain
`ε` via `A^0 = {ε}`), so `ε = ε·ε ∈ {a}*·{b}*`.

**Step (`i ≥ 1`), IH `L_{i-1} ⊆ {a}*·{b}*`.** Take `w ∈ L_i`. By definition
`L_i = {a}·L_{i-1} ∪ L_{i-1}·{b}`, so two cases, one per summand:

- `w = a·v` with `v ∈ L_{i-1}`. IH: `v = x·y` with `x ∈ {a}*`, `y ∈ {b}*`. Then
  `w = (a·x)·y`, and `a·x ∈ {a}*` because prepending an `a` to a word over `{a}`
  stays a word over `{a}` (`x ∈ {a}^k ⟹ a·x ∈ {a}^{k+1}`).
- `w = v·b` with `v ∈ L_{i-1}`. IH: `v = x·y`. Then `w = x·(y·b)`, and `y·b ∈ {b}*`
  by the same argument.

Those two one-clause justifications are load-bearing; without them the inclusion is
unproven. The only case split you need is the one the union forces.

**Conclusion on `L'`.** Every `w ∈ L' = ∪_i L_i` lies in some `L_i`, hence in
`{a}*·{b}*`. State this as its own step; do not fold it into the induction.

**Control computation.** `L_0 = {ε}`, `L_1 = {a,b}`, `L_2 = {aa,ab,bb}`,
`L_3 = {aaa,aab,abb,bbb}`. The pattern is `L_i = {a^k·b^(i-k)}`, so in fact
`L' = {a}*·{b}*` — equality, not just inclusion. Mention it only as a check, the
sheet asks for `⊆`.

## 9. Induktion über eine Wort-Rekursion, die von vorne frisst (Homomorphismus-Aufgabe)

Shape: `f: A* → A*` given by `f(ε) = ε` and a clause `f(xw) = … f(w)` for
`x ∈ A`, `w ∈ A*`; prove `f` is a homomorphism, i.e. `f(vw) = f(v) f(w)`.

- **Induktionsvariable: die Länge des ERSTEN Wortes.** Die Rekursion frisst einen
  Buchstaben vom Anfang ihres Arguments und lässt das zweite Wort unangetastet.
  Also `A_n: ∀v ∈ A^n ∀w ∈ A*: f(vw) = f(v) f(w)`, Induktionsanfang `n = 0`
  (`v = ε`), Schritt `v = x v'` mit `|v'| = n-1`; die IV greift dann auf `(v', w)`.
- **Nie über das zweite Wort induzieren.** Die Rekursion berührt es nicht, die IV
  bleibt ungenutzt.
- **Fallunterscheidungen: nur die, die die Rekursionsklausel erzwingt.** Eine
  Klausel, die alle `x` gleich behandelt (`f(xw) = xx f(w)`), erzwingt EINEN Split
  (`v = ε` vs. `v ≠ ε`). Eine Klausel mit Vokal-/Nicht-Vokal-Zweig erzwingt zwei.
  Die Tutorfolien zum parallelen Exercise haben den Vokal-Split — der überträgt
  sich nicht, wenn die eigene Klausel keinen hat.
- **Wenn das Blatt einen zweiten Teil hat, kann EINE Induktion beide Teile tragen.**
  Der „buchstabenweise“ Weg: per Induktion über `|w|` zeigen, dass `f(w)` das
  Produkt der `f(w_i)` über die Buchstaben von `w` ist (das ist das Korollar
  „Zerlegung in Symbole“, direkt aus der Rekursion bewiesen). Dann fallen
  (a) die Homomorphismus-Eigenschaft und (b) die gesuchte `g: A → A*` mit `g* = f`
  mechanisch ab. Für (b) ist `g` durch die Rekursion zwangsbestimmt: `g(x) = f(x)`
  und `f(x) = f(xε) = … f(ε)`.
- **Achtung Verrat:** `g(x)` auszurechnen ist schon die Lösung von (b). Wenn the user
  „keine Lösung“ sagt, die Zwangsbestimmung benennen, den Wert aber nicht
  ausschreiben.

## 10. Präfixfreie Homomorphismen: Präfix-Erhaltung und Komposition

Two proof patterns that carry Blatt 03 Aufgabe 4. Neither is in the vault notes as a
lemma, but both follow from the definition of prefix-freeness, and the user wants them
derived, not cited.

**Definition (Note 54, Folie 27).** `h: A* → B*` ist präfixfrei, wenn für keine zwei
verschiedenen Symbole `x₁ ≠ x₂` das Bild `h(x₁)` Präfix von `h(x₂)` ist. Note 54,
Folie 28: präfixfrei ⟹ injektiv (für `|A| ≥ 2`).

**Muster A (Präfix-Erhaltung).** Für präfixfreien Homomorphismus `g` gilt:
`g(u)` ist Präfix von `g(v)` ⟺ `u` ist Präfix von `v`.

- "⟸": `v = u·w` ⟹ `g(v) = g(u)·g(w)` ⟹ `g(u)` Präfix von `g(v)`.
- "⟹": seien `u = u₁…u_k`, `v = v₁…v_m`, `i` der erste Index mit `u_i ≠ v_i`. Dann
  sind die ersten `i-1` Blöcke von `g(u)` und `g(v)` gleich. Wäre `g(u)` Präfix von
  `g(v)`, müsste `g(u_i)` Präfix von `g(v_i)` sein — Widerspruch zur Präfixfreiheit,
  denn `u_i ≠ v_i`.
- Randfall `|u| > |v|`: dann `u = v·w`, `w ≠ ε`, also `g(u) = g(v)·g(w)` und
  `|g(u)| > |g(v)|`, also `g(u)` kein Präfix von `g(v)`.

**Muster B (Komposition).** Sind `h` und `g` präfixfrei, so ist `g∘h` präfixfrei.
Angenommen `g(h(a))` wäre Präfix von `g(h(b))`. Muster A, angewandt auf `g` mit
`u = h(a)`, `v = h(b)`, ergäbe `h(a)` Präfix von `h(b)` — Widerspruch zur
Präfixfreiheit von `h`.

**Der nicht-offensichtliche Schritt:** Muster A wird auf `g` angewandt, nicht auf `h`.
Das ist der ganze Trick, und deshalb ist der Beweis zwei Zeilen statt einer
Induktion.

**Anwendung (Blatt 03, Aufgabe 4c):** `L ≺ L'` via `h`, `L' ≺ L''` via `g`, dann
`(g∘h)(L) = g(h(L)) = g(L') = L''` und `g∘h` präfixfrei, also `L ≺ L''`. Die Relation
`≺` ist damit transitiv.

**Zwei Fallen, die der Tutor ansieht:**
- Muster A braucht die volle Präfixfreiheit, nicht nur "`g(a) ≠ g(b)`". Der Schritt am
  Index `i` ist genau der Punkt, an dem die Präfixfreiheit benutzt wird.
- Der Randfall `|u| > |v|` braucht "ein präfixfreier Homomorphismus bildet nichtleere
  Wörter auf nichtleere ab". Das folgt aus der Präfixfreiheit selbst: wäre
  `g(x) = ε`, so wäre `ε` Präfix von `g(y)` für jedes `y ≠ x`, unmöglich bei
  `|A| ≥ 2`.

**Vollständigkeitsargument (Blatt 03, Aufgabe 4b).** Um alle Sprachen `L̂` mit
`L̂ ≺ L_0` zu finden, nutzt man: enthält `L_0` ein Wort der Länge 1 (z. B. `a`),
dann muss ein Codewort genau dieses Wort sein (ein Bildwort ist eine Konkatenation von
Codewörtern, ein Wort der Länge 1 also ein einzelnes Codewort). Also
`{h(a), h(b)} = {a, b}`, und es bleiben nur Identität und Swap. Mit Injektivität
(Note 54, Folie 28) ist dann `L̂ = h^{-1}(L_0)` eindeutig bestimmt.
