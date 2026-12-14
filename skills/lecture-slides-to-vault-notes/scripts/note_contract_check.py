#!/usr/bin/env python3
"""Audit rewritten study notes against a style contract.

A writer subagent cannot see its own register, so the contract has to be
checked by a script. Give every writer subagent this call and require a clean
run before it reports; run it yourself over the finished pack.

Usage:
    python3 note_contract_check.py --vault ~/vault \
        --sections "## Worum es geht" "## Definition" "## Warum das so ist" \
                   "## Einfache Beispiele" "## Typische Fehler" "## Merksätze" \
                   "## Siehe auch" \
        --forbidden "## Erklärung" "## Beispiele aus dem Skript" \
        --plain "## Worum es geht" \
        --min-examples 2 --min-bullets 4 --max-bullets 8 \
        --min-lines 80 --max-lines 180 --max-words 32 \
        note1.md note2.md ...

Exit 0 when every file is clean, 1 otherwise. Findings print as
"<file>: <n> errors" followed by one line each.
"""
import argparse
import re
import sys
from pathlib import Path

BANNED_PHRASES = [
    "evident", "offensichtlich", "leicht zu sehen", "tauchen wir ein",
    "im Wesentlichen", "sei daran erinnert", "beleuchten", "im Fokus",
    "festhalten", "an dieser Stelle",
]


def section_body(text, heading, nxt):
    """Return the body between `heading` and the next heading of the same level."""
    m = re.search(re.escape(heading) + r"\n(.*?)\n" + nxt, text, re.S)
    return m.group(1) if m else None


def check(path, args, known):
    errs = []
    text = path.read_text(encoding="utf-8")
    lines = text.split("\n")

    parts = text.split("---")
    if not lines or lines[0].strip() != "---" or len(parts) < 3:
        errs.append("kein YAML-Frontmatter am Anfang")
    else:
        for key in ("tags:", "aliases:"):
            if key not in parts[1]:
                errs.append(f"{key} fehlt im Frontmatter")

    for h in args.sections:
        if h not in text:
            errs.append(f"Pflichtabschnitt fehlt: {h}")
    for h in args.forbidden:
        if h in text:
            errs.append(f"alter Abschnitt noch vorhanden: {h}")

    pos = [text.find(h) for h in args.sections if h in text]
    if pos != sorted(pos):
        errs.append("Reihenfolge der Abschnitte stimmt nicht")

    nxt = r"## "
    if args.plain:
        body = section_body(text, args.plain, nxt)
        if body and ("$$" in body or re.search(r"\$[^$]+\$", body)):
            errs.append(f"'{args.plain}' enthaelt Formeln")

    for heading, lo, hi, kind in (
        (args.example_section, args.min_examples, None, "Beispiele"),
        (args.bullet_section, args.min_bullets, args.max_bullets, "Bullets"),
    ):
        if not heading:
            continue
        body = section_body(text, heading, nxt) or section_body(
            text, heading, r"$"
        )
        if body is None:
            continue
        if kind == "Beispiele":
            n = body.count(args.example_marker)
            if n < lo:
                errs.append(f"nur {n} Beispiele mit '{args.example_marker}' (mind. {lo})")
        else:
            n = len([l for l in body.split("\n") if l.strip().startswith("- ")])
            if n < lo or (hi is not None and n > hi):
                errs.append(f"{heading}: {n} Bullets (erlaubt {lo}-{hi})")

    if args.numbered_section:
        body = section_body(text, args.numbered_section, nxt)
        if body:
            n = len(re.findall(r"^\s*\d+\.", body, re.M))
            if not args.min_numbered <= n <= args.max_numbered:
                errs.append(
                    f"{args.numbered_section}: {n} Punkte "
                    f"(erlaubt {args.min_numbered}-{args.max_numbered})"
                )

    if args.backlink and args.backlink not in text:
        errs.append(f"Zurueck-Link fehlt: {args.backlink}")

    if "—" in text:
        errs.append(f"em dashes gefunden: {text.count('—')}x")

    low = text.lower()
    for phrase in BANNED_PHRASES:
        if phrase in low:
            errs.append(f"verbotene Floskel: '{phrase}'")

    prose = re.sub(r"```.*?```", "", text, flags=re.S)
    prose = re.sub(r"\$\$.*?\$\$", "", prose, flags=re.S)
    for i, line in enumerate(prose.split("\n"), 1):
        s = line.strip()
        if not s or s.startswith(("#", "-", "|", ">", "*", "→", "$$")):
            continue
        for sent in re.split(r"(?<=[.!?])\s+", s):
            w = len(sent.split())
            if w > args.max_words:
                errs.append(f"Zeile {i}: Satz mit {w} Woertern (>{args.max_words})")

    for link in re.findall(r"\[\[([^\]|#]+)", text):
        target = link.strip()
        if "/" in target:
            continue  # path-qualified link, resolved by the vault, not by basename
        if target not in known:
            errs.append(f"toter Wikilink: [[{target}]]")

    n = len(lines)
    if not args.min_lines <= n <= args.max_lines:
        errs.append(f"{n} Zeilen (erlaubt {args.min_lines}-{args.max_lines})")

    return errs


def main():
    p = argparse.ArgumentParser()
    p.add_argument("files", nargs="+")
    p.add_argument("--vault", default="~/vault")
    p.add_argument("--sections", nargs="*", default=[])
    p.add_argument("--forbidden", nargs="*", default=[])
    p.add_argument("--plain", default="", help="Abschnitt, der keine Formeln enthalten darf")
    p.add_argument("--example-section", default="")
    p.add_argument("--example-marker", default="Was du daran siehst")
    p.add_argument("--min-examples", type=int, default=2)
    p.add_argument("--bullet-section", default="")
    p.add_argument("--min-bullets", type=int, default=4)
    p.add_argument("--max-bullets", type=int, default=8)
    p.add_argument("--numbered-section", default="")
    p.add_argument("--min-numbered", type=int, default=3)
    p.add_argument("--max-numbered", type=int, default=5)
    p.add_argument("--backlink", default="")
    p.add_argument("--min-lines", type=int, default=80)
    p.add_argument("--max-lines", type=int, default=180)
    p.add_argument("--max-words", type=int, default=32)
    args = p.parse_args()

    vault = Path(args.vault).expanduser()
    known = {q.stem for q in vault.rglob("*.md")} if vault.exists() else set()

    bad = 0
    for arg in args.files:
        path = Path(arg)
        if not path.exists():
            print(f"FEHLT: {path}")
            bad += 1
            continue
        errs = check(path, args, known)
        if errs:
            bad += 1
            print(f"\n{path.name}: {len(errs)} Fehler")
            for e in errs:
                print(f"  - {e}")
        else:
            print(f"OK    {path.name}")

    print(f"\n{len(args.files) - bad} sauber, {bad} mit Fehlern")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
