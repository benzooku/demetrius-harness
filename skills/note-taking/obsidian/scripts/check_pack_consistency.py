#!/usr/bin/env python3
"""Audit a vault pack for stale references and stray-language leakage.

Two failures that a wikilink audit cannot see, because neither is a
wikilink:

  --forbid-term   A venue, price or plan element that was replaced in an
                   earlier revision of the pack. Plain-text mentions of the
                   old name survive in routing advice, weather swaps and
                   budget prose, where they quietly point the user at
                   something that is no longer the plan.

  --forbid-script Characters from a writing system the pack should not
                   contain. Long prose authored in a non-native language
                   leaks stray tokens from another language (a stray word,
                   a stray phrase) and nothing in the note looks wrong at
                   a glance.

Scope the script check to the pack being written. The vault legitimately
contains other scripts (Chinese recipe text), so a vault-wide run reports
findings that are not breakage.

Usage:
    python3 check_pack_consistency.py <pack-dir> [options]

    python3 check_pack_consistency.py ~/vault/"Persönliche Notizen"/Reisen \\
        --forbid-term "Sky Garden" --forbid-script cjk,cyrillic

Exit code 0 = clean, 1 = findings.
"""

import argparse
import re
import sys
from pathlib import Path

SCRIPT_RANGES = {
    "cjk": r"\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff",
    "cyrillic": r"\u0400-\u04ff",
    "greek": r"\u0370-\u03ff",
    "hebrew": r"\u0590-\u05ff",
    "arabic": r"\u0600-\u06ff",
    "devanagari": r"\u0900-\u097f",
    "thai": r"\u0e00-\u0e7f",
    "japanese": r"\u3040-\u30ff",
    "korean": r"\uac00-\ud7af",
}


def compile_scripts(names):
    names = [n.strip().lower() for n in names.split(",") if n.strip()]
    unknown = [n for n in names if n not in SCRIPT_RANGES]
    if unknown:
        raise SystemExit(
            "unknown script(s): %s\nknown: %s"
            % (", ".join(unknown), ", ".join(sorted(SCRIPT_RANGES)))
        )
    if not names:
        return None
    pattern = "[" + "".join(SCRIPT_RANGES[n] for n in names) + "]"
    return re.compile(pattern)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pack", help="pack directory to audit")
    ap.add_argument(
        "--forbid-term",
        action="append",
        default=[],
        metavar="TERM",
        help="stale term to hunt for; repeatable",
    )
    ap.add_argument(
        "--forbid-script",
        default="",
        metavar="NAMES",
        help="comma-separated writing systems to flag: " + ", ".join(sorted(SCRIPT_RANGES)),
    )
    ap.add_argument(
        "--allow-term",
        action="append",
        default=[],
        metavar="TERM",
        help="term that may legitimately appear (a backup line); repeatable",
    )
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.pack).expanduser()
    if not root.is_dir():
        print("not a directory: %s" % root)
        return 2

    script_re = compile_scripts(args.forbid_script)
    findings = 0

    for path in sorted(root.rglob("*.md")):
        rel = path.relative_to(root)
        text = path.read_text(encoding="utf-8", errors="replace")
        for lineno, line in enumerate(text.splitlines(), 1):
            hits = []
            for term in args.forbid_term:
                if term.lower() in line.lower():
                    if any(a.lower() in line.lower() for a in args.allow_term):
                        continue
                    hits.append("stale term %r" % term)
            if script_re:
                found = script_re.findall(line)
                if found:
                    hits.append(
                        "stray script %s" % "".join(sorted(set(found)))
                    )
            if hits:
                findings += 1
                if not args.quiet:
                    print("%s:%d: %s" % (rel, lineno, "; ".join(hits)))
                    print("    %s" % line.strip()[:160])

    if not args.quiet:
        if findings:
            print("\n%d finding(s)" % findings)
        else:
            print("clean")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
