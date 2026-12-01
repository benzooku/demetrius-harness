# GTI worksheets — topic, lecture range, gaps

Worksheet PDFs live in `Uebungsblaetter/Blatt NN.pdf` in the vault course folder.
The PDF never says which lecture it belongs to; the topic does.

**Second source — the ILIAS sync.** The current sheets are also (and for the newest
Blatt, only) in `~/stud/ilias/2400035 – Grundlagen der Theoretischen Informatik/`:

- `Übungsblätter/blatt_NN.pdf` — the sheets, naming `blatt_03.pdf` (underscore, lowercase,
  NOT `Blatt 03.pdf`). Musterlösungen are `blatt_NN_loesung.pdf`; as of 2026-11-29 they
  exist for 00, 01, 02 AND 03 (the skill text saying "only 00/01/02" is stale — check
  the directory listing instead of trusting this note).
- `Übungsfolien/Übung NN.pdf` — the **tutorial slides for that sheet**, plus a
  `Übung NN -- ohne Klicks.pdf` variant with the click animations removed (always
  prefer the `-- ohne Klicks` file when reading). These carry worked, fully proved
  exercises for the sheet's topic and are the best model for the user.

The vault copy and the ILIAS copy can disagree; the ILIAS sync is the fresher one, so
check it first when the sheet number is new.

| Blatt | Topic | Vorlesung | Notes that carry it |
| --- | --- | --- | --- |
| 00 | Mengen, Teilmengen, Potenzmenge, Abbildungen | 01–02 | 01–08 |
| 01 | Alphabete, Wörter, Konkatenation, formale Sprachen | 02–03 | 09–21 |
| 02 | Induktive Definitionen, Induktion | 04–05 | 11, 12, 14–17, 26, 30–33, 40 |
| 03 | Zahlendarstellungen `Num_k`/`Repr_k`, Übersetzungen, Homomorphismen | 06–07 | 34–46, 53–58 |

Blatt 03 liegt NICHT im Vault, sondern nur im ILIAS-Sync (siehe oben).

## Blatt 02 detail

Topic: induktive Definitionen (Verankerung/Schritt, Fallunterscheidung) plus
Induktion (Anfang/Schritt, Varianten). Five exercises: length bound on a recursive
word function, an inductive definition of a word operation, a divisibility induction,
an inclusion `L' ⊆ {a}* · {b}*`, and finding the error in a bogus proof.

Note map per exercise (paths relative to the GTI course folder):

- Allgemein: `01 Themen/26 Induktive Definitionen.md`, `30 Induktion - Grundidee und
  Prinzip.md`, `31 Induktion - Varianten.md`, `33 Induktion - Fehler und Grenzen.md`
- Aufgabe 1 (rekursive Wortfunktion, Längenabschätzung mit `⌈|w|/2⌉`): `11 Woerter -
  Definition und Laenge.md`, `15 Konkatenation - Eigenschaften.md`,
  `12 Das leere Wort.md`, `32 Induktion - Beispiele.md`
- Aufgabe 2 (induktive Definition von Wortoperationen, Präfix): `26`, `17 Teilwoerter
  Praefixe und Suffixe.md`, `11`, `14 Konkatenation von Woertern.md`,
  `16 Iterierte Konkatenation.md`, `29 Uebersicht Formale Sprachen.md`
- Aufgabe 3 (Teilbarkeit): `30`, `31`, `32`, `40 Division mit Rest - div und mod.md`
- Aufgabe 4 (Sprachprodukt, Kleene-Hülle, Inklusion): `19 Produkt formaler Sprachen.md`,
  `21 Konkatenationsabschluss und Kleenesche Huelle.md`, `18 Formale Sprachen.md`,
  `03 Teilmengen und echte Teilmengen.md`, `05 Mengenoperationen.md`
- Aufgabe 5 (Fehler im Beweis): `07 Abbildungen - Definition und
  Abbildungsvorschrift.md`, `46 Kodierungen - injektive Uebersetzungen.md`

### Known gaps in Blatt 02

- `f(L) = {f(w) | w ∈ L}` (Bild einer Sprache unter einer Abbildung) has no dedicated
  note. Nearest neighbour: `Code = {t(w) | w ∈ L_A}` in `46 Kodierungen`.
- `⌈x⌉` (Aufrunden) and `m | n` (Teilbarkeit) are not defined in the notes; `m | n`
  appears only inside example (a) of `32 Induktion - Beispiele.md`.
- Kongruenz `≡ (mod m)` is not defined anywhere; it appears only inside an example in
  `33 Induktion - Fehler und Grenzen.md`. If a divisibility sheet asks for a
  congruence proof, say in one line that the notation is not in the vault.
- No Musterlösung exists for Blatt 02 in the vault (only Blatt 00 and 01 have
  `Loesung` PDFs), and `Uebungsblaetter/Folien/` holds worked slides only for the
  first worksheets.

### Blatt 02 coaching notes (from working the sheet)

- Aufgabe 1 has numbered blanks; the gap map is in `references/induktion.md` §5.
  The step goes `n-2 → n` (the recursion `f(x·y·w)` eats two letters), so the plain
  IH `A_{n-1}` is not enough — use `A_{n-2}` or the strong form, and say which.
  Two base cases (`n = 0`, `n = 1`) because the definition has two anchoring clauses.
  The endgame is `1 + ⌈(n-2)/2⌉ = ⌈n/2⌉`; use the shift identity, not a parity split.
- Aufgabe 2(a): iteration is 1-based, and the branch for `i = |w|` wins over the
  odd-branch (last symbol stays put). `⊗` is a case distinction, not yet an inductive
  definition; parts (c)/(d)/(f) ask for the inductive version.
- Aufgabe 3: fix `a`, induct over `n` — see `references/induktion.md` §7. the user first
  asked about using `n-1` as the step; that is fine, it is the same chain relabelled.
- Aufgabe 4: the assertion must be about `L_i`, not about `L'` — see
  `references/induktion.md` §8. Two case splits come from the union in the
  definition of `L_i`; that is the only one needed.
- Aufgabe 5: Alice's error is not in the algebra but in "we can *choose*
  `f(L_1 ∪ L_2)`" — `f` is one fixed function, its value on a set is determined, not
  choosable. The sheet says it is neither necessary nor sufficient to refute the
  claim, only to find and name one concrete error in the proof.

### Blatt 03: die Relation `≺` ist eine Blatt-Eigenkonstruktion

`L ≺ L'` ist **nirgends in den Vorlesungsfolien und im Vault definiert**, sondern wird
mitten in Aufgabe 4 eingeführt:

> Für zwei Sprachen `L, L' ⊆ A*` schreiben wir `L ≺ L'` genau dann, wenn es einen
> präfixfreien Homomorphismus `h: A* → A*` gibt mit `h(L) = L'`.

Pfeilrichtung: Quelle links, Bild rechts. `L ≺ L'` heisst "es gibt einen präfixfreien
Homomorphismus, der L EXAKT auf L' abbildet" — keine Mengen-Inklusion. In 4(a) steht
`L_0` links (Quelle), in 4(b) steht `L_0` rechts (Bild). Die Aufgaben sind
gegenläufig gebaut; das ist die Hauptfalle.

### Blatt 03: L_0 und die Antworten zu 4(b)

`L_0 = ({a,b}*{a}) ∪ {b}*` = alle Wörter, die mit `a` enden, plus alle Wörter aus
lauter `b`. Enthält `ε` (aus `{b}*`).

4(b) hat **genau zwei** Lösungen, nicht eine:
- `L̂₁ = L_0` (Homomorphismus = Identität)
- `L̂₂ = ({a,b}*{b}) ∪ {a}*` (Homomorphismus = Swap `a↦b, b↦a`)

Beweis der Vollständigkeit: `L_0` enthält `a` und `b`. Ein Bildwort der Länge 1 ist ein
einzelnes Codewort, also muss `{h(a), h(b)} = {a, b}` gelten — nur Identität und Swap.
Präfixfreiheit von `h` plus Injektivität (Note 54, Folie 28) erzwingt dann
`L̂ = h^{-1}(L_0)` eindeutig.

Merke: in 4(a) wählst du die `h_i` FREI und definierst `L_i := h_i(L_0)` (unendlich
viele). In 4(b) ist `L_0` fest und du suchst die VORBILDER (genau zwei). Der
Unterschied ist die Quelle der Nichtlinearität.

### Blatt 03: `≺` ist transitiv (4(c))

Antwort: **ja, gezeigt.** Die Beweiskette:

- **Lemma 1 (Präfix-Erhaltung):** Für präfixfreien Homomorphismus `g` gilt
  `g(u)` Präfix von `g(v)` ⟺ `u` Präfix von `v`. Für "⟸" nutzt `g(v)=g(u)g(w)`;
  für "⟹" den ersten unterschiedlichen Index i: `g(u_i)` Präfix von `g(v_i)` mit
  `u_i ≠ v_i` widerspricht der Präfixfreiheit. Randfall `|u| > |v|`: `g(u)=g(v)g(w)`
  also `|g(u)| > |g(v)|`. Randfall dass `g` nichtleere Wörter auf nichtleere abbildet
  folgt aus der Präfixfreiheit selbst (sonst wäre `ε` Präfix von `g(y)`).
- **Lemma 2 (Komposition):** Sind `h, g` präfixfrei, so ist `g∘h` präfixfrei.
  Angenommen `g(h(a))` wäre Präfix von `g(h(b))`; Lemma 1 auf `g` (mit `u=h(a)`,
  `v=h(b)`) ergäbe `h(a)` Präfix von `h(b))` — Widerspruch zur Präfixfreiheit von `h`.
  Der nicht-offensichtliche Schritt: Lemma 1 auf `g` anwenden, nicht auf `h`.
- **Fazit:** `L ≺ L'` via `h`, `L' ≺ L''` via `g`, dann `(g∘h)(L) = g(h(L)) = g(L') = L''`
  und `g∘h` ist präfixfrei. Also `L ≺ L''`.

Brute-Force-Verifikation (alle präfixfreien Codewortpaare bis Länge 4, alle Wortpaare
bis Länge 7): Lemma 1 in 47.7 Mio. Paaren, Komposition in 538.756 Paaren, jeweils
0 Verletzungen. Die Transitivität ist in KEINER Note und KEINER Folie zu finden —
reine Übungsaufgabe.

### Blatt 03: bekannte Gaps

- Die Relation `≺` und die Bijektion `L̂ ↔ h` (4(b)) gibt es in keiner Note.
- `f(X') = {f(x) | x ∈ X'}` (Bild einer Menge/Sprache unter einer Abbildung) steht nur
  auf dem Blatt selbst oben in Aufgabe 4; keine Vault-Notiz. Nächster Nachbar:
  `Code = {t(w) | w ∈ L_A}` in `46 Kodierungen`.
- Für 4(a) brauchst du die Rechenformel `h(L_0) = h(A*)·h(a) ∪ {h(b)^n | n ≥ 0}`.
  Die steht in keiner Note — aus `h(uw)=h(u)h(w)` (Note 53) selbst herleiten.
- Das Lemma "präfixfrei ⟹ injektiv" steht in Note 54, Folie 28. Für 4(b) ohne dieses
  Lemma fehlt der Beweis, dass je `h` nur EINE Sprache `L̂` liefert.

## Blatt 03 detail

Topic: Zahlendarstellungen (`Num_k`, `Repr_k`), Übersetzungen (`Trans_{k,l}`),
Homomorphismen. Four exercises: compute values and a homomorphism between numeral
systems, prove a recursively defined word function is a homomorphism and find the
symbol map inducing it, ε-Freiheit and Präfixfreiheit, and a language order defined
via präfixfreie Homomorphismen.

Aufgaben-Übersicht: 1 = Zahlendarstellungen (`Num_6(123)`, `Repr_5(42)`,
`Trans_{8→2}(374)`, Homomorphismus `Z_9* → Z_3*`, Unmöglichkeit `Z_3* → Z_2*`);
2 = `f(xw) = xx·f(w)` ist ein Homomorphismus, dazu der induzierende `g`;
3 = ε-frei ⟺ `|f(w)| ≥ |w|`, Präfixfreiheit impliziert ε-Freiheit;
4 = die Relation `≺` auf Sprachen (a) unendlich viele `L_i` mit `L_0 ≺ L_i`,
(b) alle `L̂ ≺ L_0`, (c) Transitivität.

Note map per exercise (paths relative to the GTI course folder):

- Allgemein: `53 Homomorphismen - Definition und Eigenschaften.md`,
  `55 Induzierter Homomorphismus f-star.md`,
  `54 Homomorphismen - Epsilon-frei und Praefixfrei.md`
- Aufgabe 1 (`Num_6(123)`, `Repr_5(42)`, `Trans_{8,2}(374)`, Homomorphismus
  `Z_9* → Z_3*`, and why `Z_3* → Z_2*` is impossible): `34`–`42`, `44`, `56`.
  The base-conversion-as-homomorphism pattern is in `53` (Beispiel B: 4→2 by fixed
  blocks; Beispiel C: why 3→2 cannot be a homomorphism) — same argument, different
  base.
- Aufgabe 2 (rekursiv definierte Wortfunktion, Homomorphismus-Beweis + induzierender
  `g`): `53` (Homomorphismus-Definition + Korollar „Zerlegung in Symbole“), `55`
  (`g*` und das Lemma „`g*` ist ein Homomorphismus“), `26 Induktive Definitionen.md`,
  `30 Induktion - Grundidee und Prinzip.md`. Der Induktions-Weg: siehe
  `references/induktion.md` §9.
- Aufgabe 3 (ε-frei ⟺ `|f(w)| ≥ |w|`, ε-Freiheit ohne Homomorphismus-Annahme,
  Präfixfreiheit impliziert ε-Freiheit): `54`, `53` (Beispiel D: Länge als Invariante),
  `37 Darstellungen - Mehrdeutigkeit und Praefixe.md`.
- Aufgabe 4 (`L ≺ L'`, `L_0 = ({a,b}* {a}) ∪ {b}*`, präfixfreie Homomorphismen):
  `54` (präfixfrei, präfixfrei ⇒ injektiv), `53`, `19 Produkt formaler Sprachen.md`,
  `21 Konkatenationsabschluss und Kleenesche Huelle.md`, `17 Teilwoerter Praefixe und
  Suffixe.md`.

### Blatt 03 coaching notes (from working the sheet)

- Aufgabe 2(a) is a front-peeling word recursion: the clause `f(xw) = xx·f(w)` eats a
  letter off the FRONT, so the induction variable is the length of the **first** word
  of the product, and the step splits `v = x v'`. See `references/induktion.md` §9.
- The tutorial deck `Übungsfolien/Übung 03.pdf` contains a worked exercise with the
  SAME proof shape (“die lel-Sprache”) but a recursion with a Vokal/Nicht-Vokal-Zweig,
  so it splits the induction step in two. Read it as a model; the extra case split
  does NOT transfer to a recursion clause that treats all symbols identically.
- One induction can carry both sub-tasks: the letter-wise decomposition
  (`f(w) = f(w_1)···f(w_n)`) yields the homomorphism property AND the symbol map
  `g` that induces `f`. The map `g` is forced by the recursion (`g(x) = f(x)`), so
  never compute its values when the user asked for no solution — naming the forcedness is
  coaching, computing it is the answer.
- Known gap: the *vault* copy has `Blatt 03 - Loesung.pdf` now; the ILIAS sync ships
  `blatt_03_loesung.pdf` too. If the user wants a solution key, point at it (read it, do not
  paraphrase solutions verbatim into his sheet — the GTI rules forbid AI-generated
  solutions, see Note 48).
- Aufgabe 4 has an inverted direction between (a) and (b) that the user trips over. In (a)
  he CHOOSES the prefix-free `h_i` and then `L_i := h_i(L_0)` — unendlich viele, and
  the pairwise-distinctness condition is what forces the choice. In (b) `L_0` is
  FIXED and he looks for the pre-images — and there are exactly TWO. If he asks
  "ist die Antwort für (b) L_0?", the answer is "L_0 ist eine von zwei, aber nicht die
  einzige": the second is the swap `({a,b}*{b}) ∪ {a}*`. The completeness argument is
  short: `L_0` contains `a` and `b`, a length-1 image word is a single codeword, so
  `{h(a), h(b)} = {a, b}` and only Identität/Swap survive.
- The completeness proof in (b) needs "präfixfrei ⟹ injektiv" (Note 54, Folie 28).
  Without it he has only shown that two `h` are possible, not that each `h` yields
  exactly ONE language `L̂`. Point at the lemma explicitly, it is the graded part.
- For (c) the answer is YES, transitivity holds. Two lemmas carry it: Präfix-Erhaltung
  (a prefix-free `g` sends "u is a prefix of v" to "g(u) is a prefix of g(v)", proved
  at the first differing index) and Komposition (`g∘h` is prefix-free when `g` and `h`
  are). The non-obvious step is applying Präfix-Erhaltung to `g`, not to `h`. Both
  lemmas were verified by brute force over all prefix-free codeword pairs up to
  length 4 and all word pairs up to length 7, no counterexample.
- Two traps in (c): Lemma 1 must use the FULL prefix-freeness of `g` (the argument
  at the first differing index), not merely "`g(a) ≠ g(b)`"; and the edge case
  `|u| > |v|` needs "a prefix-free homomorphism maps non-empty words to non-empty
  words", which follows from prefix-freeness itself.
- Transitivity of `≺` appears in NO note and NO slide. It is pure exercise
  construction, so do not send the user looking for it.

