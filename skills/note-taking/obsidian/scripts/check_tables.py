#!/usr/bin/env python3
"""Audit markdown tables in a pack for inconsistent column counts.

A table row that loses or gains a cell renders as a broken table in Obsidian:
the columns below it shift, and the row reads as belonging to a different
table. Nothing flags it, and a wikilink audit passes, because the table is
still structurally valid markdown.

This finds rows whose cell count disagrees with the header of the table they
belong to. Lines inside fenced code blocks are skipped, because shell
examples legitimately contain pipes.

Usage:
    python3 check_tables.py /path/to/pack [more paths...]
    python3 check_tables.py --quiet /path/to/pack   # exit code only

Exit code 0 = every table consistent, 1 = at least one malformed row.
"""

import sys
from pathlib import Path

FENCES = ("```", "~~~")


def split_cells(row: str):
    """Split a table row into cells, ignoring non-separator pipes.

    A pipe only separates cells when it is outside inline code, outside a
    [[wikilink]], and not backslash-escaped. All three appear in real
    Obsidian tables, and a naive pipe count misreads every one of them.
    """
    s = row.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]

    cells = []
    buf = []
    link_depth = 0
    in_code = False
    escaped = False
    i = 0
    while i < len(s):
        ch = s[i]

        if escaped:
            buf.append(ch)
            escaped = False
            i += 1
            continue
        if ch == "\\":
            buf.append(ch)
            escaped = True
            i += 1
            continue

        if ch == "`":
            in_code = not in_code
            buf.append(ch)
            i += 1
            continue

        if s.startswith("[[", i):
            link_depth += 1
            buf.append("[[")
            i += 2
            continue
        if s.startswith("]]", i) and link_depth:
            link_depth -= 1
            buf.append("]]")
            i += 2
            continue

        if ch == "|" and not in_code and link_depth == 0:
            cells.append("".join(buf))
            buf = []
            i += 1
            continue

        buf.append(ch)
        i += 1
    cells.append("".join(buf))
    return cells


def scan(path: Path):
    """Return (lineno, got, want, text) for every malformed table row."""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").split("\n")
    except OSError:
        return []

    problems = []
    in_fence = False
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if stripped.startswith(FENCES):
            in_fence = not in_fence
            i += 1
            continue
        if in_fence or not stripped.startswith("|"):
            i += 1
            continue

        # Collect the contiguous run of pipe rows: that is one table.
        table = []
        while i < len(lines) and lines[i].strip().startswith("|"):
            table.append((i + 1, lines[i]))
            i += 1

        if len(table) < 2:
            continue
        want = len(split_cells(table[0][1]))
        if want < 2:
            continue
        for lineno, row in table[1:]:
            got = len(split_cells(row))
            if got != want:
                problems.append((lineno, got, want, row.strip()[:70]))
    return problems


def main(argv):
    quiet = "--quiet" in argv
    roots = [Path(a) for a in argv if not a.startswith("--")]
    if not roots:
        print(__doc__)
        return 2

    bad = 0
    for root in roots:
        if not root.is_dir():
            print(f"not a directory: {root}")
            bad += 1
            continue
        for path in sorted(root.rglob("*.md")):
            for lineno, got, want, text in scan(path):
                if not quiet:
                    rel = path.relative_to(root)
                    print(
                        f"{rel}:{lineno}: {got} cells, header has {want}: {text}"
                    )
                bad += 1

    if not quiet:
        print(f"\n{bad} malformed table row(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
