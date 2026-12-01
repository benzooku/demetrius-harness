#!/usr/bin/env python3
"""Find references to an old path and split them into live pointers and
historical records.

The split is the whole point. A path in a document can mean two opposite
things: a live pointer names where the thing IS now (rewrite it), a
historical record names where the thing WAS (leave it, it is a record of
something that already happened).

Usage:
    python3 find_path_references.py OLD_PATH_FRAGMENT ROOT [ROOT ...] \\
        [--historical-glob '*/plans/*'] [--historical-glob '*CHANGELOG*'] \\
        [--historical-heading Deviations] [--historical-heading History]

Exit codes: 0 = hits found, 1 = no hits, 2 = bad usage.
"""

from __future__ import annotations

import argparse
import fnmatch
import os
import re
import subprocess
import sys
from pathlib import Path

#: A path-shaped token inside backticks or a markdown link target.
PATHISH = re.compile(
    r"(?P<full>`[^`\n]*" + r"(?P<frag>[^`\n]*)" + r"[^`\n]*`"
    r"|\]\((?P<target>[^)\n]+)\))"
)

#: Filenames that hold generated content or literal history.
HISTORICAL_FILE_HINTS = (
    "_generated.md",
    "CHANGELOG",
    "changelog",
    ".log",
)

#: Directory names that hold dated records.
HISTORICAL_DIR_HINTS = (
    "plans/",
    "history/",
    "logs/",
    "archive/",
)

#: Markdown headings whose whole section is a historical record.
HISTORICAL_HEADINGS = (
    "deviations",
    "changelog",
    "history",
    "historical",
    "past",
    "close-out",
    "closed",
)


def _section_heading(lines: list[str], idx: int) -> str:
    """The nearest preceding markdown heading, i.e. the section a line is in."""
    for i in range(idx, -1, -1):
        line = lines[i].lstrip()
        if line.startswith("#"):
            return line.lstrip("#").strip().lower()
    return ""


def is_historical(
    rel_path: str,
    line: str,
    globs: list[str],
    headings: list[str],
    section: str = "",
) -> tuple[bool, str]:
    """Decide whether a hit is a historical record. Returns (bool, reason).

    The section matters more than the line: an append-only Deviations list
    is historical in every entry, and a line-local keyword check cannot see
    that. So the enclosing heading is part of the decision.
    """
    for pattern in globs:
        if fnmatch.fnmatch(rel_path, pattern) or fnmatch.fnmatch(rel_path, f"*/{pattern}"):
            return True, f"matches --historical-glob {pattern!r}"
    base = os.path.basename(rel_path)
    for hint in HISTORICAL_FILE_HINTS:
        if hint in base:
            return True, f"filename contains {hint!r}"
    for hint in HISTORICAL_DIR_HINTS:
        if hint in rel_path.replace(os.sep, "/"):
            return True, f"path contains {hint!r}"
    for heading in list(headings) + list(HISTORICAL_HEADINGS):
        if section and heading.lower() in section:
            return True, f"inside the {section!r} section"
        if heading.lower() in line.lower():
            return True, f"line mentions {heading!r}"
    return False, ""


def git_tracked_files(root: Path) -> list[Path] | None:
    """Tracked files under root, or None if root is not a git repo."""
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "ls-files"],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    return [root / line for line in out.stdout.splitlines() if line]


def walk_files(root: Path) -> list[Path]:
    tracked = git_tracked_files(root)
    if tracked is not None:
        return tracked
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            d for d in dirnames if d not in {".git", "node_modules", "_build", "deps", "target"}
        ]
        for name in filenames:
            found.append(Path(dirpath) / name)
    return found


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("fragment", help="old path fragment to look for")
    ap.add_argument("roots", nargs="+", help="directories or files to search")
    ap.add_argument("--historical-glob", action="append", default=[],
                    help="glob for files that are historical records (repeatable)")
    ap.add_argument("--historical-heading", action="append", default=[],
                    help="word marking a historical section on the line (repeatable)")
    ap.add_argument("--max-line", type=int, default=160,
                    help="truncate printed lines to this width")
    args = ap.parse_args()

    roots = [Path(r).expanduser().resolve() for r in args.roots]
    for r in roots:
        if not r.exists():
            print(f"error: no such path: {r}", file=sys.stderr)
            return 2

    live: list[tuple[str, int, str, str]] = []
    historical: list[tuple[str, int, str, str]] = []

    for root in roots:
        files = [root] if root.is_file() else walk_files(root)
        for path in files:
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            lines = text.splitlines()
            for lineno, line in enumerate(lines, 1):
                if args.fragment not in line:
                    continue
                rel = str(path)
                section = _section_heading(lines, lineno - 1)
                hist, reason = is_historical(rel, line, args.historical_glob,
                                             args.historical_heading, section)
                shown = line.strip()[: args.max_line]
                row = (rel, lineno, shown, reason)
                (historical if hist else live).append(row)

    def dump(title: str, rows, show_reason: bool) -> None:
        print(f"\n## {title} ({len(rows)})")
        if not rows:
            print("  (none)")
            return
        for rel, lineno, shown, reason in rows:
            print(f"  {rel}:{lineno}: {shown}")
            if show_reason and reason:
                print(f"      why: {reason}")

    print(f"fragment: {args.fragment!r}")
    print(f"roots: {', '.join(str(r) for r in roots)}")
    dump("LIVE POINTERS - rewrite these", live, False)
    dump("HISTORICAL RECORDS - leave these", historical, True)

    print(
        f"\n{len(live)} live pointer(s), {len(historical)} historical record(s). "
        "Rewriting a historical record falsifies it - append a new entry instead."
    )
    return 0 if (live or historical) else 1


if __name__ == "__main__":
    sys.exit(main())
