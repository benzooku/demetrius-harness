# GTI vault map

Base path:
`~/vault/KIT Informatik BSc WS2026-27/Grundlagen der Theoretischen Informatik/`

Two subfolders:

- `01 Themen/` — atomic notes, one concept each, numbered `NN Titel.md`. Filenames use
  ASCII transliteration (Ue, Ae, Oe, ss), so search by number prefix, not by umlaut.
- `00 Übersichten/` — chapter overviews (`Kapitel 1 Grundbegriffe.md`,
  `Kapitel 2 Formale Sprachen.md`), `Prüfungsthemen.md`, `Glossar.md`,
  `Formelsammlung.md`.

Note: the numbering runs across topics, so `05 Mengenoperationen.md` and
`05 Mengenoperationen` in another listing are different things. Always resolve the
concrete path before citing it.

Every atomic note follows the same shape: frontmatter with `tags`, a `> **Kurzfassung.**`
block, a `## Definition` section, a `## Erklärung` section, then examples and
cross-links. Definitions in the notes match the lecture slides (Vorlesung 01-06, WS
2026/27); each note names its source slides in a `**Quelle:**` line, which is also
the fastest way to find the slide that defines something the notes lack.

Worksheets live in `Uebungsblaetter/Blatt NN.pdf` (the vault copy) — note the file is
`Blatt 03.pdf`, not `Übungsblatt 03.pdf`. Blatt 00 and 01 additionally ship a
`Blatt NN Loesung.pdf`; later sheets do not. `Uebungsblaetter/Folien/` holds the
worked slides for the first worksheets only. Per-Blatt topic/lecture/gap map:
`references/worksheets.md`.

**The vault copy is not always the only copy.** The ILIAS sync at
`~/stud/ilias/2400035 – Grundlagen der Theoretischen Informatik/` carries the same
material under different names: `Übungsblätter/blatt_NN.pdf` (lowercase, underscore)
plus `blatt_NN_loesung.pdf` for 00/01/02, and `Übungsfolien/Übung NN.pdf` (with a
`-- ohne Klicks` twin) for the tutorial slides. When the user names a sheet number that is
newer than what the vault holds, look in the ILIAS sync first — see
`references/worksheets.md` for the exact paths.

## Topic → notes

Mengen (Kapitel 1):
- `01 Mengen - Grundbegriffe.md`
- `02 Mengen - Gleichheit und Zugehoerigkeit.md` — element-wise reasoning, equality
- `03 Teilmengen und echte Teilmengen.md` — ⊆, ⊊, equality via two inclusions
- `04 Mengen - Notation und Set Comprehension.md` — enumeration, `{x ∈ M | P(x)}`
- `05 Mengenoperationen.md` — ∪, ∩, \ ; union is inclusive or
- `06 Kardinalitaet und Potenzmenge.md` — |A|, 2^M, |2^M| = 2^|M|, union is not additive

Abbildungen:
- `07 Abbildungen - Definition und Abbildungsvorschrift.md`
- `08 Abbildungen - Definitionsbereich und Wertebereich.md`

Alphabete, Wörter, Konkatenation (Kapitel 2):
- `09 Alphabet.md`, `10 ASCII und Unicode.md`
- `11 Woerter - Definition und Laenge.md` — word as map w: [n] → A
- `12 Das leere Wort.md`
- `13 Potenzen des Alphabets.md` — A^n, A^*
- `14 Konkatenation von Woertern.md`, `15 Konkatenation - Eigenschaften.md`
- `16 Iterierte Konkatenation.md` — w^n, w^0 = ε
- `17 Teilwoerter Praefixe und Suffixe.md` — prefixes, w[i]

Sprachen:
- `18 Formale Sprachen.md` — L ⊆ A^*
- `19 Produkt formaler Sprachen.md` — L1·L2, ε neutral
- `20 Potenzen formaler Sprachen.md` — L^0 = {ε}, L^n = L·L^(n-1)
- `21 Konkatenationsabschluss und Kleenesche Huelle.md` — L*, L+, ∅* = {ε}

Reguläre Ausdrücke:
- `22 Regulaere Ausdruecke - Definition.md` — the five construction rules
- `23 Regulaere Ausdruecke - Syntax und Beispiele.md` — bracket-saving rules
- `24 Sprache eines regulaeren Ausdrucks.md` — L(R)
- `25 Regulaere Ausdruecke - Lesen und Entwerfen.md` — reading, computing L(R), designing
- `29 Uebersicht Formale Sprachen.md` — chapter map, pitfalls

Induktion:
- `26 Induktive Definitionen.md`

Homomorphismen (Vorlesung 07, ab PDFSEITE 3):
- `53 Homomorphismen - Definition und Eigenschaften.md` — h(w1w2)=h(w1)h(w2),
  h(eps)=eps, Lemma "Bilder der Symbole legen alles fest"
- `54 Homomorphismen - Epsilon-frei und Praefixfrei.md` — eps-frei, praefixfrei,
  praefixfrei => injektiv, Dekodierer mit $\perp$
- `55 Induzierter Homomorphismus f-star.md` — f**: A* -> B* aus f: A -> B*
- `56 Trans k,l - Umrechnung zwischen Zahlensystemen.md` — Trans_{k,l} = Repr_l o Num_k
- `57 UTF-8 - Kodierung von Unicode.md` — praefixfreier Homomorphismus, Oktettmuster
- `58 Huffman-Kodierung - der Algorithmus.md` — Baummethode, Invariante, Haeufigkeiten

Wichtig fuer Blatt 03: Die Notizen 53-58 decken die Homomorphismen-Luecke, die
vor der Ergaenzung bestand. Die Vorlesung-07-Folien liegen als
`Vorlesung 07 -- ohne Klicks.pdf` im Kursordner; Achtung, dort ist die
Foliennummer != PDFSEITE (Folie 20 = PDFSEITE 1).
- `30 Induktion - Grundidee und Prinzip.md`, `31 Induktion - Varianten.md`,
  `32 Induktion - Beispiele.md`, `33 Induktion - Fehler und Grenzen.md`

Zahlendarstellungen und Kodierungen (Kapitel 4, Vorlesung 06):
- `34 Zahlendarstellungen - Dezimaldarstellung.md`, `35 … Binaerdarstellung.md`,
  `36 … Hexadezimaldarstellung.md`
- `37 Darstellungen - Mehrdeutigkeit und Praefixe.md` — `Z_k = {0,…,k-1}`, führende Nullen
- `38 Von Woertern zu Zahlen und zurueck.md` — `Num_k : Z_k* → N_0`, `Repr_k : N_0 → Z_k*`,
  Horner-Schema `Num_k(wx) = k·Num_k(w) + Num_k(x)`
- `39 k-aere Darstellung - Definition von Repr_k.md`
- `40 Division mit Rest - div und mod.md` — Repr läuft über div/mod
- `41 Repr_k - Wohldefiniertheit.md`, `42 Num_k und Repr_k - Linksinversitaet.md`
- `43 Uebersetzungen zwischen Alphabeten.md`, `44 Trans16,2 - Komposition.md`
  (`Trans_{k,l} = Repr_l ∘ Num_k`), `45 Wozu Uebersetzungen.md`,
  `46 Kodierungen - injektive Uebersetzungen.md`

Overview notes:
- `00 Übersichten/Kapitel 2 Formale Sprachen.md`,
  `Kapitel 4 Zahlendarstellungen und Kodierungen.md`, `Formelsammlung.md`,
  `Glossar.md`, `Prüfungsthemen.md`
- `00 Übersichten/GTI Tutoriumsklausur 1 - Lernübersicht.md` — written 2026-11-29 for the
  first Tutoriumsklausur (Tuesday 2026-12-01). Maps Blatt 01–03 to notes, carries a
  one-line glossary, re-explains the three sticking points (Induktion, Homomorphismen,
  Präfix-Erhaltung/Komposition), lists the vault gaps, and ends with a 20-question
  self-test. Use it as the entry point when the user asks "was muss ich für die Klausur
  können" rather than re-deriving a topic map from scratch.

**Coverage boundary.** The vault covers Vorlesung 01–07 (notes 53–58 add the
Vorlesung-07 material). Concepts with no note: Paritätscodes, and definitions a
worksheet needs that the notes only carry implicitly (e.g. `f(L)` as the image of a
language — the vault has it as `Code` in note 46). See
`references/lecture-slides.md` for slide pages and `references/worksheets.md` for the
per-Blatt note map.

## Listing the notes

```python
import os
base = "~/vault/KIT Informatik BSc WS2026-27/Grundlagen der Theoretischen Informatik"
for root, dirs, files in os.walk(base):
    for f in sorted(files):
        if f.endswith(".md"):
            print(os.path.join(root, f))
```

Printing each note's first ~600 characters is enough to see the Kurzfassung and judge
relevance without flooding context.
