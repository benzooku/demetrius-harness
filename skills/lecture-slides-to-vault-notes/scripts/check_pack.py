#!/usr/bin/env python3
"""Struktureller Audit eines GTI-Notizpacks.

Prueft:
  1. LaTeX-Balance: jedes $...$ / $$...$$ Paar ist geschlossen.
  2. Wikilink-Aufloesung: jedes [[Ziel]] existiert als Datei (oder ist ein PDF).
  3. Abschnittsstruktur: jede Notiz in 01 Themen/ hat die 7 Pflichtabschnitte.
  4. Dateinamen: keine fuer Windows illegalen Zeichen, keine case-insensitive Kollision.
  5. Backlink-Fusszeile: jede Notiz endet mit dem 'zurueck zu'-Block.

Aufruf:  python3 check_pack.py <pfad-zum-notizordner>
"""
import re
import sys
from pathlib import Path

REQUIRED = [
    "## Definition",
    "## Erklärung",
    "## Zusätzliche Beispiele",
    "## Typische Fehler",
    "## Merksätze",
    "## Siehe auch",
]

# Die Beispiel-Ueberschrift variiert je nach Quelle: Vorlesungsfolien liefern
# "Beispiele aus der Vorlesung", ein Skript liefert "Beispiele aus dem Skript".
# Eine davon muss vorhanden sein.
EXAMPLES_ANY = ["## Beispiele aus der Vorlesung", "## Beispiele aus dem Skript"]

ILLEGAL = set(':*?"<>|\\')


def strip_code(text: str) -> str:
    """Entfernt fenced code blocks, damit $$ darin nicht gezaehlt wird."""
    return re.sub(r"```.*?```", "", text, flags=re.S)


def latex_balance(text: str, path: Path):
    errs = []
    body = strip_code(text)
    # display blocks first
    disp = body.count("$$")
    if disp % 2 != 0:
        errs.append(f"{path.name}: ungerade Anzahl '$$' ({disp})")
    body = body.replace("$$", "")
    # inline: dollars that are not escaped
    inline = len(re.findall(r"(?<!\\)\$", body))
    if inline % 2 != 0:
        errs.append(f"{path.name}: ungerade Anzahl '$' ({inline})")
    # braces inside math
    for m in re.finditer(r"(?<!\\)\$([^$]*)\$", body):
        seg = m.group(1)
        # escaped braces \{ \} sind Literale, keine Gruppen
        bare = seg.replace("\\{", "").replace("\\}", "")
        if bare.count("{") != bare.count("}"):
            errs.append(f"{path.name}: unbalancierte {{}} in Formel: ${seg[:60]}$")
    return errs


def collect_targets(root: Path, vault_root: Path = None):
    """Linkziele: Dateien im Pack plus (optional) der ganze Vault.

    Obsidian loest [[ordner/datei]] auch ueber den Vault-Root auf, darum
    zaehlen bei vault_root auch die Pfade relativ zum Vault-Root.
    """
    targets = set()
    for p in root.rglob("*.md"):
        targets.add(p.stem)
    for p in root.rglob("*.pdf"):
        targets.add(p.name)
        targets.add(p.stem)
    if vault_root and vault_root.exists():
        for p in vault_root.rglob("*.md"):
            targets.add(p.stem)
            try:
                targets.add(str(p.relative_to(vault_root).with_suffix("")))
            except ValueError:
                pass
    return targets


def check_links(text: str, targets: set, path: Path):
    errs = []
    for m in re.finditer(r"\[\[([^\]|#]+)", text):
        t = m.group(1).strip()
        if t not in targets:
            errs.append(f"{path.name}: toter Link [[{t}]]")
    return errs


def check_sections(text: str, path: Path):
    errs = []
    for sec in REQUIRED:
        if sec not in text:
            errs.append(f"{path.name}: Abschnitt fehlt: {sec}")
    if not any(sec in text for sec in EXAMPLES_ANY):
        errs.append(
            f"{path.name}: Abschnitt fehlt: "
            + " oder ".join(EXAMPLES_ANY)
        )
    return errs


def check_footer(text: str, path: Path):
    errs = []
    # Die Fusszeile muss auf die README des jeweiligen Kurspacks zeigen.
    # Der Link muss pfadqualifiziert sein ([[<Kurs>/README]]), sonst laesst
    # Obsidian ihn auf eine beliebige README im Vault zeigen (z.B. Kochen).
    if not re.search(r"→ zurück zu \[\[[^\]]+/README\]\]", text):
        errs.append(
            f"{path.name}: Fusszeile '→ zurück zu [[<Kurs>/README]]' fehlt"
        )
    return errs


def check_filename(p: Path):
    errs = []
    for ch in p.name:
        if ch in ILLEGAL:
            errs.append(f"{p.name}: fuer Windows illegaler Zeichensatz '{ch}'")
    if p.name.endswith(" ") or p.name.endswith("."):
        errs.append(f"{p.name}: Name endet auf Leerzeichen oder Punkt")
    base = p.stem.upper()
    if base in ("CON", "PRN", "AUX", "NUL") or re.match(r"^(COM|LPT)[1-9]$", base):
        errs.append(f"{p.name}: reservierter Windows-Name")
    return errs


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    vault_root = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else root.parent
    targets = collect_targets(root, vault_root)
    errors = []
    counts = {}

    md_files = sorted(root.rglob("*.md"))
    for p in md_files:
        text = p.read_text(encoding="utf-8")
        rel = p.relative_to(root)
        errors += latex_balance(text, rel)
        errors += check_links(text, targets, rel)
        errors += check_filename(p)
        if p.parent.name == "01 Themen":
            errors += check_sections(text, rel)
            errors += check_footer(text, rel)
            counts["themen"] = counts.get("themen", 0) + 1
        else:
            counts["uebersichten"] = counts.get("uebersichten", 0) + 1

    # case-insensitive collision
    seen = {}
    for p in root.rglob("*"):
        if p.is_file():
            k = (p.parent, p.name.upper())
            if k in seen and seen[k] != p.name:
                errors.append(f"case-insensitive Kollision: {seen[k]} vs {p.name}")
            seen[k] = p.name

    print(f"Pack: {root}")
    print(f"  Markdown-Dateien: {len(md_files)}  (Themen: {counts.get('themen', 0)}, "
          f"Übersichten: {counts.get('uebersichten', 0)})")
    if errors:
        print(f"\n{len(errors)} PROBLEM(E):")
        for e in errors:
            print("  -", e)
        return 1
    print("\nOK: keine Probleme gefunden.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
