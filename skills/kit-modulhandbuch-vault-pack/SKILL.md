---
name: kit-modulhandbuch-vault-pack
description: Use for KIT Modulhandbuch PDF to Obsidian study-packs.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [kit, modulhandbuch, obsidian, studium, pdf-extraction]
---

# KIT Modulhandbuch → Obsidian Vault-Pack

## When to Use

Wenn the user (oder ein anderer KIT-Studierender) fragt, ob das Modulhandbuch für ein
Semester aus dem Web erreichbar ist und eine Übersicht/Lernpack im Obsidian-Vault
soll. Auch für einzelne Fakultäten (Wirtschaftsinformatik, Maschinenbau) — die
Dateinamen im Archiv folgen dem Muster `<SPO-Kennung>_v1_<Datum>_de.pdf`.

Trigger: „Modulhandbuch", „Modulübersicht", „Studienplan", „was kann ich im Wahlbereich
belegen", „welche Module im WS/SS".

## Quellen finden

KIT führt **drei** Modulhandbücher für den B.Sc. Informatik parallel:
**SPO 2015** (`82-079-H-2015`), **SPO 2022** (`82-079-H-2022`) und **SPO 2026** (`82-079-H-2026`).
Alle drei liegen unter `https://www.informatik.kit.edu/downloads/stud/<Kennung>_v1_<JJJJ-MM-TT>_de.pdf`.

- **Kurzlinks, jeweils auf die aktuelle Fassung der jeweiligen SPO:**
  `https://s.kit.edu/infobsc2015` · `https://s.kit.edu/infobsc2022` · `https://s.kit.edu/infobsc2026`
  (liefern die PDF direkt — gut zum Verifizieren, welche Version „aktuell" ist)
- **SPO-Wechsel-Übersicht mit allen Übergangsregeln:**
  `https://www.informatik.kit.edu/15034.php` — dort steht, welche SPO für wen gilt
- Archiv aller Fassungen: `https://www.informatik.kit.edu/1957.php`
- Detailseiten unter `www.informatik.kit.edu/<id>.php` sind flaky (viele 404er) — die
  offiziellen PDF-Links unter `/downloads/` funktionieren immer.

### WELCHE SPO gilt?

Nicht raten — die Architektur ist: **Neueinschreiber zum WS 26/27** sind in der **SPO 2026**,
Bestandsstudierende bleiben in ihrer SPO (Wechsel nur auf Antrag). Die FAQ-Seite
`15034.php` sagt es wörtlich: *„Es werden keine Studierende automatisch in die neue SPO
übernommen, außer den NEU-Einschreiber zum WS26/27."*

**Wenn der Nutzer eine konkrete Dokument-URL mitbringt, ist das die Quelle der Wahl.**
Nicht die eigene Auswahl treffen, nicht „die aktuelle Version" nach eigenem Ermessen
bestimmen. Eine gelieferte URL ist eine Vorgabe, kein Vorschlag — die SPO-Kennung
(`82-079-H-2015` / `-2022` / `-2026`) im Dateinamen ist eindeutig und direkt ablesbar.
Wenn etwas an der gelieferten URL unklar ist, fragen, statt eine andere zu nehmen.

Typischer Fehler: die SPO-2022-Fassung nehmen, weil sie im Archiv-Listing prominent steht.
Im Archiv-Listing (`1957.php`) ist die jeweils aktuelle Fassung NICHT immer verlinkt.
Prüfe die **SPO-Kennung im Dateinamen**, bevor du extrahierst — sie entscheidet über die
komplette Struktur.

Der Fehler kostet: die erste Runde wurde mit der falschen SPO komplett gebaut (Struktur,
Fächer, LP, Semesterplan, Dateien im Vault), und the user musste die Quelle zweimal korrigieren.

## Extraktions-Pipeline

Das Handbuch ist ein **PDF mit Textlayer**, aber Tabellen (Abschnitt 3 „Aufbau des
Studiengangs") und **Tabelle 1 (Semesterplan)** sind teils als Bild eingebettet.

**Fertiges Skript:** `scripts/extract_modulhandbuch.py` macht den kompletten Extract
(Text → Module/Teilleistungen/Struktur → JSON + Verifikationszahlen). Damit spart man
sich das Debugging der Parser-Fallen von Hand.

```bash
python3 -m venv .venv-pdf && .venv-pdf/bin/pip install pymupdf
.venv-pdf/bin/python scripts/extract_modulhandbuch.py <handbuch.pdf> <outdir>
```

Für ein anderes PDF ggf. `--struct-pages` anpassen (Seiten 15–23 sind der Default für
den B.Sc. Informatik).

Die Fallstricke, wenn man es selbst schreibt:

1. **Text extrahieren** mit `pymupdf` (in venv, da System-Python PEP-668-geschützt ist):
   `python3 -m venv .venv-pdf && .venv-pdf/bin/pip install pymupdf`
   Pro Seite `p.get_text()`, mit `<<<PAGE n>>>`-Markern trennen (später nützlich für
   Seiten-Marker wie `<<<P17>>>` aus Nachbarabschnitten zu strippen).
2. **Abschnitt 4 (Module)**: Regex `^(\d+\.\d+) Modul: (.+?) \[(M-[A-Z]+-\d+)\]` mit
   `re.S` — **Modulnamen und Kennungen können über Zeilenumbrüche laufen**.
   Feld-Belegung ist zweispaltig: Label in einer Zeile, Wert in der nächsten.
   `Bestandteil von` / `Verantwortung` stehen **vor** `Leistungspunkte`.
3. **Abschnitt 5 (Teilleistungen)** — die schwierigste Stelle, mit drei Fallen:
   - **Jede Teilleistung erscheint ZWEIMAL im Text**: als echte Überschrift
     (`5.26 Teilleistung: Name [T-ID]`) UND als Seitenkopf nach dem Seitenumbruch
     (`<<<PAGE 193>>>\n5 TEILLEISTUNGEN\nTeilleistung: Name [T-ID]`).
     **Nur die nummerierte Variante ist die echte Überschrift** — sonst zerschneiden
     die Dubletten die Bodies und man zählt jedes 2x bzw. verliert welche.
     Also: `re.finditer(r"\d+\.\d+\s+Teilleistung: ", sec)` als Marker-Liste.
   - **Titel und Kennung dürfen über Zeilenumbrüche laufen** (`[T-\nINFO-115100]`).
     Regex daher mit `\s?` in der Kennung und Title über `re.sub(r"\s+", " ", ...)`.
   - **LV-Blöcke und Prüfungsblöcke liegen im selben Segment** und unterscheiden sich nur
     durch die SWS-Zeile: LV = `Sem\nNr\nName\nN SWS\nTyp\nDoz`, Prüfung = `Sem\nNr\nName\nDoz`.
     Die SWS-Zeile ist der Diskriminator; ohne sie werden Prüfungsblöcke als LVs gezählt.
   - Der Typ-String läuft teils über zwei Zeilen (`Hauptseminar \n(HS) / 🗣`) und die
     Dozierenden-Liste über mehrere Zeilen → **blockweise parsen, nicht per Regex**.
   - **Die LV-Sektion enthält mehrere Semesterblöcke** (WS 26/27, SS 2026, WS 25/26) —
     sie endet NICHT am anderen Abschnitt-Marker. Eine Sektion an der falschen Markierung
     abzuschneiden (z. B. LV-Sektion am `Prüfungsveranstaltungen`-Marker) verwirft die
     restlichen Semesterblöcke und du zählst zu wenig. **Grenze ist das nächste FELD-Label**
     (`Legende:`, `Erfolgskontrolle(n)`, `Voraussetzungen`, …), nicht das andere Abschnitts-Label.
   - **Seitenkopf-Zeilen bluten ins Dozierenden-Feld** (`5 TEILLEISTUNGEN`, `Teilleistung: …`,
     `Informatik Bachelor 2026`, `Modulhandbuch mit Stand …`). Nach dem Parsen filtern,
     sonst landen PDF-Artefakte in der Notiz.
   - Felder: `Teilleistungsart`, `Leistungspunkte`, `Turnus`, `Erfolgskontrolle(n)`,
     dann `Lehrveranstaltungen` und `Prüfungsveranstaltungen` mit
     `WS 26/27` / `SS 2026` / `WS 25/26`-Blöcken im Format
4. **Strukturtabellen (Abschnitt 3, Seiten 15–23)**: Reihenfolge im Text ist
   `Kennung → Name → Sprache → Turnus → LP`. **Sprache steht VOR Turnus.**
   Parser-Falle: bei `M-…`-Zeilen läuft der Name über (z. B. „Lineare Algebra I für
   Informatik 9 LP / Lineare Algebra I 9 LP" in einer Zelle) → Name über
   Sprach-/Turnus-Token hinweg abschneiden, nicht über Zeilen.

## Verifikation (nicht überspringen)

- **LP-Crosscheck:** Die Modulseiten (Abschnitt 4) und die Strukturtabellen
  (Abschnitt 3) müssen dieselben LP nennen. Diff über alle Module → 0 Mismatches
  erwartet. Fängt Parser-Fehler zuverlässig.
- **LV-/Prüfungs-Crosscheck:** Gegen den Rohtext zählen. Referenz ist die Zahl der
  Blöcke mit SWS-Zeile (LVs) bzw. ohne (Prüfungen) — beide sollten 1:1 matchen.
  Ein eigenes Verify-Skript schreiben; sich nicht auf Augenzahl verlassen.
- **Tabelle 1 ist ein Bild** (2 Images auf der Seite mit „Tabelle 1"). Mit
  `get_pixmap(dpi=...)` rendern und mit `vision_analyze` auslesen. Bei 600 dpi sind
  römische vs. arabische Ziffern sicher unterscheidbar — das Handbuch nutzt
  **römische** Ziffern für Lehrveranstaltungen (Analysis I/II) und arabische für Module
  (Analysis 1 und 2).
- Beim Vision-Read: crop **eng** um die Zielzelle, nicht um die ganze Seite —
  sonst verschwimmen Ziffern.
- **Jede im erzeugten Artefakt genannte Kennung gegen die extrahierte Menge prüfen.**
  Beim Bau von Checklisten-Tabellen per Hand passiert es, ein Kennungs-Präfix zu vertippen
  (`T-INFO-…` statt `T-MATH-…`) — die ID sieht plausibel aus, existiert aber nicht.
  Maschinell prüfen: alle `` `M-…` ``/`` `T-…` `` aus der fertigen Notiz gegen die
  extrahierten Mengen testen, Differenz muss leer sein. Siehe `scripts/verify_pack.py`.
- **Kennungen aus einem Alt-SPO-Handbuch dürfen als Vergleich auftauchen, aber nicht als
  gültige Module.** Wenn eine Notiz alte Kennungen nennt (Übergangsregeln, SPO-Vergleich),
  sind das keine Fehler — der Check muss sie als bekannt zulassen.
- **Fertiges Prüfskript:** `scripts/verify_pack.py <pack-dir> <modules.json> <teilleistungen.json>`
  prüft Kennungen, Wikilinks, Parser-Artefakte, Frontmatter und leere Tabellenzellen.
  Alte Kennungen aus dem SPO-Vergleich über `--alt-ids M-INFO-…,…` zulassen.

## Bekannte Eigenheiten

- WS-26/27-Kurse können `(alt)` im Titel tragen (z. B. „Grundbegriffe der Informatik
  (alt)") — das ist echter Handbuch-Inhalt, kein Parse-Artefakt.
- `Bestandteil von` kann **mehrfach** vorkommen (z. B. BWL-Module in Pflicht- UND
  Wahlblock) → zusammenfassen statt abschneiden.
- `Voraussetzungen` kann der Literal-String `None` sein → als leer behandeln.
- Sprachfeld fehlt bei einzelnen Mathe-/Physik-Modulen → „—" ist korrekt.
- **SPO 2026 hat eine komplett andere Fächerstruktur** als SPO 2022: statt
  „Praktische Informatik" (48 LP) gibt es „Software Entwicklung" (24 LP) UND
  „Weitere Kernfächer" (20 LP); eigene Bachelorarbeit-Kennung; Pflichtmodul Ethik;
  Praktische Mathematik 10 LP; Höhere Mathematik jetzt im **SS** statt WS;
  Wahlbereich 15–36 LP statt 15–31. Also nie Strukturwerte aus einer anderen
  SPO-Version übernehmen.

## Vault-Pack-Layout

Ordner `KIT Informatik BSc WS2026-27/` mit README (Index) + 9 Markdown-Dateien +
Original-PDF:

| Datei | Inhalt |
|---|---|
| `README.md` | Index, Eckdaten, Quellen |
| `Studienstruktur.md` | LP-Verteilung, Fächer, Pflichtmodule, Regeln (Orientierungsprüfung, Wiederholung, Anmeldung) |
| `Semesterplan.md` | Semesterplan FS 1–6 nach Tabelle 1, inkl. Fußnoten |
| `Pflichtmodule.md` | Pflichtmodule im Detail: LP, Turnus, Prüfung, Voraussetzungen, Teilleistungen |
| `Wahlbereich.md` | Stammmodule, Seminare/Basispraktika, Wahlmodule, Proseminar |
| `Ergaenzungsfaecher.md` | Ergänzungsfächer mit Ansprechpartnern und Modulen |
| `Modulkatalog.md` | Alle Module alphabetisch mit Kennung, LP, Turnus, Sprache, Bereich |
| `WS-2026-27-Termine.md` | Was laut Handbuch im WS 26/27 angeboten wird |
| `SPO-Wechsel.md` | Änderungen gegenüber den älteren SPO, Übergangsregeln |
| `Studienablaufplan.md` | Konkrete Modul-/Teilleistungs-Auswahl für die Campus-Anmeldung |

Konventionen: YAML-Frontmatter mit `tags:`, Wikilinks `[[Dateiname]]` ohne `.md`,
Backlink-Zeile `→ zurück zu [[README]] · [[…]]` am Ende jeder Datei.

Beim Bauen immer mit `scripts/verify_pack.py` prüfen (siehe „Verifikation").

## Studienablaufplan (zweiter Artefakt-Typ)

Wenn the user nicht nur eine Übersicht, sondern einen **konkreten Anmeldeplan** für das
Campus-Portal will: Muster, Regeln und Fallstricke in
`references/studienablaufplan-campus.md`. Kurzfassung der wichtigsten Regeln:
Modul-LP ≠ Arbeitslast pro Semester, Voraussetzungen verschieben Module nach hinten,
und was nicht im Handbuch steht, wird als nicht beantwortbar markiert.
