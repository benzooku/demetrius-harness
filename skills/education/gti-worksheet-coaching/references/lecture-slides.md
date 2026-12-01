# GTI lecture slides

Two locations hold the GTI slide PDFs. The vault copy lags behind the ILIAS copy.

- Vault: `~/vault/KIT Informatik BSc WS2026-27/Grundlagen der Theoretischen Informatik/`
  holds `Vorlesung 01 -- ohne Klicks.pdf` … `Vorlesung 06 -- ohne Klicks.pdf` and the
  worksheets in `Uebungsblaetter/` (`Blatt 03.pdf`, `Uebungsblaetter/Blatt NN.pdf`) plus
  `Uebungsblaetter/Folien/` (only the first two worksheets have slides so far).
- ILIAS mirror (always the newest): `~/stud/ilias/2400035 – Grundlagen der Theoretischen Informatik/Vorlesungfolien/`
  with `Vorlesung NN -- ohne Klicks.pdf` and `Vorlesung NN.pdf`.

Note the en-dash in the ILIAS directory name; quote the path.

Extract text page by page with pymupdf (never `read_file` on the PDF — it mangles
superscripts and Kleene stars):

```bash
python3 -c "
import pymupdf
d = pymupdf.open('Vorlesung 07 -- ohne Klicks.pdf')
for i, p in enumerate(d):
    t = p.get_text().strip()
    if t: print(f'--- p{i+1} ---'); print(t[:1200])
"
```

PDF page index ≠ printed slide number: the PDF starts with cover + agenda, so PDF page 3
is usually printed slide 22. The printed number sits bottom-left on the slide; read it
off the extracted text before citing a slide to the user.

## Which lecture covers what

Read a note's `**Quelle:** … Vorlesung NN, Folie p. X` line to see where its material
was taught. Worksheet material maps to the lecture that taught it:

- Blatt 01–02 → Vorlesung 01–04 (Mengen, Wörter, Sprachen, reguläre Ausdrücke, Induktion)
- Blatt 03 → Vorlesung 06–07 (Zahlendarstellungen `Num_k`/`Repr_k`, Übersetzungen,
  Homomorphismen, ε-frei/präfixfrei, induzierter Homomorphismus)

## Vorlesung 07 content map (printed slide numbers)

This lecture is the source for everything the vault does not yet have notes on.

- 20 Kodierung = injektive Übersetzung; "kein Ausweg: Homomorphismen"
- 21 Wo sind wir? (Agenda)
- 22 **Homomorphismus-Definition**: `h(w1 w2) = h(w1) h(w2)`; ε-frei: `h(x) ≠ ε` ∀x∈A
- 23 `h(ε) = h(εε) = h(ε)h(ε)` ⇒ `|h(ε)| = 0` ⇒ `h(ε) = ε`
- 24 Lemma: Bilder einzelner Symbole legen alles fest (Induktion über `|w|`);
  Korollar `f|_A : A → B*` legt `f : A* → B*` eindeutig fest
- 25 **induzierter Homomorphismus** `f**` mit `f**(ε) = ε`, `f**(w'x) = f**(w')f(x)`
- 26 Anforderungen an Übersetzungen (endlich beschreibbar / dekodierbar)
- 27 **präfixfrei**: für verschiedene `x1, x2 ∈ A` ist `h(x1)` kein Präfix von `h(x2)`;
  Beobachtung: präfixfreie Codes sind ε-frei (falls `|A| ≥ 2`)
- 28 präfixfreie Codes sind injektiv (Induktion über `|h(w1)| = |h(w2)|`)
- 29–30 Dekodierung mit `⊥` als Dekodier-Fehler
- 31 Wo sind wir?
- 32–34 UTF-8 (präfixfrei; `Trans16,2` im Beispiel)
- 35 **Das ist wichtig**: `Num_k`, `Repr_k`, Übersetzungen `t`, Kodierung = injektive
  Übersetzung, Homomorphismen, ε-frei/präfixfrei/injektiv, induzierter Homomorphismus
- 36–37 Huffman-Kodierung (ε-freier, injektiver Homomorphismus)

## Vault coverage boundary

The vault's notes cover Vorlesung 01–07: notes `53`–`58` fill the Vorlesung-07 gap
(Homomorphismus, ε-frei, präfixfrei, induzierter Homomorphismus `f**`, `Trans_{k,l}`,
UTF-8, Huffman). Concepts still without a note: Paritätscodes, and any definition a
worksheet needs that only exists on a slide (e.g. `f(L)` as the image of a language
under a function — the vault only has it as `Code` in note 46).

When a worksheet needs one of these, cite the slide above AND offer to write the
missing note.
