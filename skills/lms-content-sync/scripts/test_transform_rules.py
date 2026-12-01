#!/usr/bin/env python3
"""Offline test harness for PFERD transform rules.

PFERD's transform rules are the only part of the config that silently
misbehaves: a rule whose regex fails to compile or whose source string is
mispquoted is dropped without a hard error, and the file you meant to
exclude lands on disk anyway. This harness loads the real PFERD
Transformer, applies it to synthetic paths, and asserts expected outcomes.

Usage:
    python3 test_transform_rules.py CONFIG [SECTION] [CASES_JSON]

CONFIG      path to pferd.cfg
SECTION     crawler section holding the "transform" key (default: crawl:ilias)
CASES_JSON  optional JSON file: [[path, "IGNORED"|"kept"], ...]

Exits non-zero if any case fails, so it can gate a config change.

A case list made up only of IGNORED expectations passes trivially: the
harness would happily confirm a rule set that drops everything, including
your own material. The harness refuses such a list, so every rule needs a
case that keeps a file it must not touch.

Note on PFERD semantics: `-name-re->` applies its regex to each path
element separately, `-re->` to the whole path. A rule whose decision
depends on the containing folder must be a `-re->` rule, otherwise it also
fires on same-named elements further down the path.
"""
import configparser
import json
import os
import sys
from pathlib import Path

DEFAULT_CASES = [
    ["Kurs/Vorlesung/Aufzeichnung 01.mp4", "IGNORED"],
    ["Kurs/Vorlesung/video.webm", "IGNORED"],
    ["Kurs/Vorlesung/Aufzeichnungen/Rec 02.mkv", "IGNORED"],
    ["Kurs/Vorlesung/Podcast/episode.mp3", "IGNORED"],
    ["Kurs/Online-Tests/Test 1.pdf", "IGNORED"],
    ["Kurs/Aufzeichnungen", "IGNORED"],
    ["Kurs/Vorlesung/Folien 03.pdf", "kept"],
    ["Kurs/Übung/Übungsblatt 1.pdf", "kept"],
    ["Kurs/Übung/Übungsblatt 1 Musterlösung.pdf", "kept"],
    ["Kurs/Terminplan.pdf", "kept"],
    ["Kurs/Vorlesung/notes.txt", "kept"],
    # Our own tutorial groups must survive the exclusion rules. They are
    # named like the other students' groups, so a name-only rule that
    # swallows the foreign groups swallows ours too.
    ["Tutorien/Tutorium 03 - Mehdi Zouita/Folien des Tutors/TUT 1.pdf", "kept"],
    ["Tutorien/Tutorium 24 - Christian Frey/Tutoriumsfolien/GTI_Tutorium_1_handout.pdf", "kept"],
    ["Tutorien/15 - Janis Weiß/Folien/02 - Klassen & Objekte.pdf", "kept"],
    ["Tutorien/Moritz the user/Description.html", "kept"],
    # The tutorial groups of the whole course are not ours.
    ["2424004 – Programmieren 1/Materialsammlung/Tutoriumsmaterial/01 - Artur Radestock/Folien/x.pdf", "IGNORED"],
    ["2424004 – Programmieren 1/Materialsammlung/Tutoriumsmaterial/15 - Janis Weiß/Folien/01 - Orga.pdf", "kept"],
    ["2400035 – Grundlagen der Theoretischen Informatik/Tutorien/Tutorium 01 - Rouven Mielke/x.pdf", "IGNORED"],
    ["Lineare Algebra I für die Fachrichtung Informatik/Tutorien/George Soliman/Description.html", "IGNORED"],
    ["Lineare Algebra I für die Fachrichtung Informatik/Tutorien/Tutoriumsblätter/Tutoriumsblatt01.pdf", "kept"],
    # Advertising that sits inside a lecture folder.
    ["2424004 – Programmieren 1/Materialsammlung/Vorlesungsmaterial/01 – Klassen und Objekte/Werbung KIT SC – GeoGuessr.pdf", "IGNORED"],
]


def find_pferd():
    """Locate the installed PFERD package."""
    try:
        import PFERD  # noqa: F401

        return None
    except ImportError:
        pass

    candidates = []
    env = os.environ.get("PFERD_VENV")
    if env:
        candidates.append(Path(env) / "lib")
    candidates += list(Path.home().glob(".local/share/pferd-venv/lib"))

    for base in candidates:
        for site in base.glob("python3*/site-packages"):
            if (site / "PFERD").is_dir():
                return str(site)
    raise SystemExit(
        "PFERD not importable. Set PFERD_VENV=/path/to/venv or pip install PFERD."
    )


def main() -> int:
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    config_path = Path(sys.argv[1])
    section = sys.argv[2] if len(sys.argv) > 2 else "crawl:ilias"

    site = find_pferd()
    if site:
        sys.path.insert(0, site)
    from PFERD.transformer import Transformer  # noqa: E402

    parser = configparser.ConfigParser()
    if not parser.read(config_path):
        raise SystemExit(f"cannot read config: {config_path}")
    if section not in parser:
        raise SystemExit(f"section not found in {config_path}: {section}")

    rules = parser[section].get("transform", "")
    transformer = Transformer(rules)

    if len(sys.argv) > 3:
        cases = json.loads(Path(sys.argv[3]).read_text())
    else:
        cases = DEFAULT_CASES

    failures = 0
    kept_cases = sum(1 for _, expected in cases if expected != "IGNORED")
    if kept_cases == 0:
        print(
            "FAIL  the case list contains no 'kept' expectation, so it cannot "
            "prove that anything survives the rule set"
        )
        return 1

    for path, expected in cases:
        result = transformer.transform(Path(path))
        actual = "IGNORED" if result is None else "kept"
        if actual != expected:
            failures += 1
            print(f"FAIL  got={actual:8} expected={expected:8} {path}")
        else:
            print(f"ok    {actual:8} {path}")

    print(f"\n{len(cases) - failures}/{len(cases)} cases pass")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
