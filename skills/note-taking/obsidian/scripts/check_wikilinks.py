#!/usr/bin/env python3
"""Audit Obsidian wikilinks in a vault for targets that resolve to nothing.

Dead links are silent: Obsidian renders `[[Kung Pao Chicken]]` as a link even
when no `Kung Pao Chicken.md` exists, so the graph quietly rots. This script
lists every wikilink whose target basename matches no note.

Usage:
    python3 check_wikilinks.py /path/to/vault [more paths...]
    python3 check_wikilinks.py --quiet /path/to/vault   # exit code only

Exit code 0 = no dead links, 1 = at least one dead link found.
"""

import re
import sys
from pathlib import Path

# [[Target]] or [[Target|alias]] or [[Target#anchor]]
WIKILINK = re.compile(r"\[\[([^\[\]|]+?)(?:\|[^\[\]]*?)?\]\]")

#: A fenced code block or an inline code span. Obsidian renders `` `[[x]]` ``
#: and ```\n[[x]]\n``` literally - they are not links. Without this, every
#: note that documents the wiki-link syntax reports its own examples as dead
#: links, and the report stops being worth reading.
FENCED_CODE = re.compile(r"^\s*```", re.MULTILINE)
INLINE_CODE = re.compile(r"`[^`\n]+`")


def strip_code(text: str) -> str:
    """Blank out code spans and fenced blocks, preserving line numbers."""
    out = list(text)
    # Fenced blocks: from the opening fence to the closing fence.
    fences = [m.start() for m in FENCED_CODE.finditer(text)]
    for i in range(0, len(fences) - 1, 2):
        start, end = fences[i], fences[i + 1]
        end = text.find("\n", end)
        end = len(text) if end == -1 else end
        for j in range(start, min(end, len(out))):
            if out[j] != "\n":
                out[j] = " "
    # Inline code spans.
    for m in INLINE_CODE.finditer(text):
        for j in range(m.start(), m.end()):
            if out[j] != "\n":
                out[j] = " "
    return "".join(out)


def note_stems(root: Path) -> set:
    return {p.stem for p in root.rglob("*.md")}


def links_in(path: Path):
    text = path.read_text(encoding="utf-8", errors="replace")
    text = strip_code(text)
    for lineno, line in enumerate(text.splitlines(), 1):
        for match in WIKILINK.finditer(line):
            target = match.group(1).split("#", 1)[0].strip()
            if target:
                yield lineno, target


def target_names(target: str) -> set:
    """Candidate note names for a wikilink target.

    Obsidian resolves a link by the LAST PATH COMPONENT of the target, so
    `[[Folder/Note]]` matches a note called `Note.md` wherever it sits. Strip
    the path, then strip a trailing `.md`. Do NOT use Path(target).stem here:
    stem drops everything after the FIRST dot, so a note called
    `K2. Kingston Stay` would be looked up as `K2` and reported as a dead link
    that does not exist.
    """
    name = target.replace("\\", "/").rsplit("/", 1)[-1].strip()
    candidates = {name}
    if name.lower().endswith(".md"):
        candidates.add(name[:-3])
    return {c for c in candidates if c}


def main(argv):
    quiet = "--quiet" in argv
    roots = [Path(a) for a in argv if not a.startswith("--")]
    if not roots:
        print(__doc__)
        return 2

    dead = 0
    for root in roots:
        if not root.is_dir():
            print("not a directory: %s" % root)
            dead += 1
            continue
        stems = note_stems(root)
        for path in sorted(root.rglob("*.md")):
            for lineno, target in links_in(path):
                if not (target_names(target) & stems):
                    if not quiet:
                        rel = path.relative_to(root)
                        print("%s:%d: [[%s]] -> no note with that name" % (rel, lineno, target))
                    dead += 1

    if not quiet:
        print("\n%d dead link(s)" % dead)
    return 1 if dead else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
