#!/usr/bin/env python3
"""Audit LaTeX / math delimiters in Obsidian markdown notes.

Usage:
    python3 check_math.py <file-or-dir> [...]
    python3 check_math.py --quiet <file-or-dir>
    python3 check_math.py --prose-diff OLD.md NEW.md

Finds the failure modes that are invisible in Obsidian and that a wikilink
audit does not catch:

  math-in-code      a formula wrapped in backticks, so it renders as code and
                    never as math (the usual cause of "Latex wird nicht
                    gerendert")
  code-crosses-line a code span that spans two lines, so the delimiters
                    around it are shifted and the neighbouring lines are
                    damaged too
  odd-dollar        an odd number of $ outside code spans on one line
  pipe-in-math      a raw | inside $...$ in a table row, so the cell ends
                    early and the row silently gains a column
  literal-brace     a formula that starts with {, which is a LaTeX group and
                    renders as nothing. A literal brace needs \\{

--prose-diff proves a repair lost no text. It strips math and code spans from
both files and compares the remaining word counts, so a word that disappeared
from the prose is a hard failure, while a word that appeared is reported as
prose that was freed from a code span.

Exit code 0 = nothing found, 1 = at least one finding.
"""

import difflib
import re
import sys
from collections import Counter
from pathlib import Path

FENCES = ("```", "~~~")
MATH_PAIR = re.compile(r"\$([^$]*)\$")


def fenced_ranges(text):
    """Character ranges covered by fenced code blocks."""
    ranges = []
    in_fence = False
    start = 0
    offset = 0
    for line in text.split("\n"):
        stripped = line.strip()
        if not in_fence and stripped.startswith(FENCES):
            in_fence = True
            start = offset
        elif in_fence and stripped.startswith(FENCES):
            in_fence = False
            ranges.append((start, offset + len(line)))
        offset += len(line) + 1
    if in_fence:
        ranges.append((start, len(text)))
    return ranges


def in_ranges(pos, ranges):
    for start, end in ranges:
        if start <= pos < end:
            return True
    return False


def code_span_ranges(text, fenced=()):
    """Pair backtick runs into inline code spans. Multi-line aware."""
    runs = [
        (m.start(), m.end())
        for m in re.finditer(r"`+", text)
        if not in_ranges(m.start(), fenced)
    ]
    spans = []
    i = 0
    while i + 1 < len(runs):
        s, e = runs[i]
        s2, e2 = runs[i + 1]
        if (e - s) == (e2 - s2):
            spans.append((s, e2))
            i += 2
        else:
            i += 1
    return spans


def fence_free_lines(text):
    """[(lineno, line)] for every line outside a fenced code block."""
    out = []
    in_fence = False
    for lineno, line in enumerate(text.split("\n"), 1):
        if line.strip().startswith(FENCES):
            in_fence = not in_fence
            continue
        if not in_fence:
            out.append((lineno, line))
    return out


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def scan_text(text):
    findings = []
    fenced = fenced_ranges(text)
    spans = code_span_ranges(text, fenced)

    for start, end in spans:
        seg = text[start:end]
        if "$" in seg:
            findings.append(
                (
                    line_of(text, start),
                    "math-in-code",
                    "formula inside backticks: " + seg.strip()[:70],
                )
            )
        if "\n" in seg:
            findings.append(
                (
                    line_of(text, start),
                    "code-crosses-line",
                    "code span crosses a line boundary: " + seg.strip()[:70],
                )
            )

    offsets = []
    offset = 0
    for line in text.split("\n"):
        offsets.append(offset)
        offset += len(line) + 1

    def in_code(pos):
        for start, end in spans:
            if start <= pos < end:
                return True
        return False

    for lineno, line in fence_free_lines(text):
        base = offsets[lineno - 1]
        dollars = 0
        for m in re.finditer(r"\$", line):
            if not in_code(base + m.start()):
                dollars += 1
        if dollars % 2:
            findings.append(
                (lineno, "odd-dollar", "%d unpaired $ outside code spans" % dollars)
            )

        is_table_row = line.strip().startswith("|")
        for m in MATH_PAIR.finditer(line):
            body = m.group(1)
            if is_table_row and re.search(r"(?<!\\)\|", body):
                findings.append(
                    (
                        lineno,
                        "pipe-in-math",
                        "raw | inside $%s$ ends the table cell" % body[:50],
                    )
                )
            if body.lstrip().startswith("{"):
                findings.append(
                    (
                        lineno,
                        "literal-brace",
                        "formula starts with a group brace: $%s$ (write \\{ for a "
                        "literal brace)" % body[:50],
                    )
                )
    return findings


def prose_only(text):
    """The file with all math and code spans removed, prose left."""
    stripped = re.sub(r"`+[^`]*`+", " ", text, flags=re.DOTALL)
    stripped = re.sub(r"\$[^$]*\$", " ", stripped, flags=re.DOTALL)
    return stripped.replace("$", " ")


def prose_diff(old_path, new_path):
    old_words = re.findall(r"\w+", prose_only(Path(old_path).read_text(encoding="utf-8")))
    new_words = re.findall(r"\w+", prose_only(Path(new_path).read_text(encoding="utf-8")))
    old_count = Counter(old_words)
    new_count = Counter(new_words)
    lost = old_count - new_count
    gained = new_count - old_count

    print("words original: %d   repaired: %d" % (len(old_words), len(new_words)))
    print("lost words (must be empty): %s" % (dict(lost) if lost else "none"))
    print(
        "gained words (prose freed from code spans): %s"
        % (dict(gained) if gained else "none")
    )

    if lost:
        print("\nWhere the prose changed:")
        matcher = difflib.SequenceMatcher(None, old_words, new_words)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                continue
            print(
                "  line context: %s -> %s"
                % (
                    " ".join(old_words[max(0, i1 - 6) : i2 + 6])[:160],
                    " ".join(new_words[max(0, j1 - 6) : j2 + 6])[:160],
                )
            )
        print("\nFAIL: prose was lost.")
        return 1
    print("\nOK: no prose lost.")
    return 0


def iter_files(roots):
    """Yield (path, error) for each note under the given roots."""
    for root in roots:
        path = Path(root)
        if path.is_dir():
            for found in sorted(path.rglob("*.md")):
                yield found, None
        elif path.is_file():
            yield path, None
        else:
            yield None, "not found: %s" % root


def main(argv):
    if "--prose-diff" in argv:
        index = argv.index("--prose-diff")
        paths = [a for a in argv[index + 1 :] if not a.startswith("--")]
        if len(paths) < 2:
            print(__doc__)
            return 2
        return prose_diff(paths[0], paths[1])

    quiet = "--quiet" in argv
    roots = [a for a in argv if not a.startswith("--")]
    if not roots:
        print(__doc__)
        return 2

    total = 0
    for path, error in iter_files(roots):
        if error:
            print(error)
            total += 1
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            print("cannot read %s: %s" % (path, exc))
            total += 1
            continue
        for lineno, kind, detail in scan_text(text):
            if not quiet:
                print("%s:%d: [%s] %s" % (path, lineno, kind, detail))
            total += 1

    if not quiet:
        print("\n%d finding(s)" % total)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
