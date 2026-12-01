#!/usr/bin/env python3
"""Prueft einen erzeugten Vault-Pack gegen die extrahierten Quelldaten.

Usage:
    python3 verify_pack.py <pack-dir> <modules.json> <teilleistungen.json> [--alt-ids M-...,...]

Prueft:
  1. Jede im Pack genannte M-/T-Kennung existiert in den Quelldaten.
  2. Wikilinks im Pack zeigen auf existierende Dateien.
  3. Keine Parser-Artefakte (None/nan/<<<PAGE) in den Notizen.
  4. Jede Markdown-Datei hat YAML-Frontmatter mit tags.
  5. Keine leeren Zellen in Tabellen mit 6+ Spalten.

Exit-Code 1 bei Verstoessen, 0 wenn alles sauber ist.
"""
import json
import os
import re
import sys


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    pack, mods_f, tls_f = sys.argv[1], sys.argv[2], sys.argv[3]
    alt_ids = set()
    if "--alt-ids" in sys.argv:
        alt_ids = set(sys.argv[sys.argv.index("--alt-ids") + 1].split(","))

    mods = json.load(open(mods_f, encoding="utf-8"))
    tls = json.load(open(tls_f, encoding="utf-8"))
    valid_m = {m["id"] for m in mods} | alt_ids
    valid_t = set(tls)

    files = [f for f in sorted(os.listdir(pack)) if f.endswith(".md")]
    names = set(os.listdir(pack))
    problems = []

    for f in files:
        txt = open(os.path.join(pack, f), encoding="utf-8").read()
        lines = txt.split("\n")

        for m in re.finditer(r"`(M-[A-Z]+-\d+)`", txt):
            if m.group(1) not in valid_m:
                ln = txt[:m.start()].count("\n") + 1
                problems.append(f"{f}:{ln} unbekannte Modul-Kennung {m.group(1)}")
        for m in re.finditer(r"`(T-[A-Z]+-\d+)`", txt):
            if m.group(1) not in valid_t:
                ln = txt[:m.start()].count("\n") + 1
                problems.append(f"{f}:{ln} unbekannte Teilleistungs-Kennung {m.group(1)}")

        for m in re.finditer(r"\[\[([^\]]+)\]\]", txt):
            wl = m.group(1)
            if wl not in names and wl + ".md" not in names and wl + ".pdf" not in names:
                ln = txt[:m.start()].count("\n") + 1
                problems.append(f"{f}:{ln} toter Wikilink [[{wl}]]")

        for pat in (r"\bNone\b", r"\bnan\b", r"<<<PAGE", r"<<PAGE"):
            for m in re.finditer(pat, txt):
                ln = txt[:m.start()].count("\n") + 1
                problems.append(f"{f}:{ln} Parser-Artefakt {pat}")

        if not txt.startswith("---\n") or "tags:" not in txt.split("\n---\n")[0]:
            problems.append(f"{f} fehlendes YAML-Frontmatter mit tags")

        for i, line in enumerate(lines, 1):
            if line.startswith("|") and line.count("|") >= 6 and "---" not in line:
                cells = [c.strip() for c in line.strip("|").split("|")]
                if any(c == "" for c in cells):
                    problems.append(f"{f}:{i} leere Tabellenzelle")

    if problems:
        print(f"{len(problems)} PROBLEM(E):")
        for p in problems:
            print("  -", p)
        return 1
    print(f"OK - {len(files)} Dateien geprueft, keine Befunde.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
