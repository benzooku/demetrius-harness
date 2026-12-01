#!/usr/bin/env python3
"""Verify a triage STALE flag before acting on it.

The triage script's STALE flag fires when a commit on disk touches a file
the FW entry mentions. That is a file-path-overlap heuristic, NOT proof
the entry's feature shipped -- several unrelated features share one
LiveView directory (a claim button, a link-to-document control, a
report-issue button and an assignee picker can all live in the same
file). Retiring an entry on a false positive closes open work
permanently, so every flagged ID needs a keyword grep first.

Usage:
    python3 verify-stale-flags.py --path ~/vault/blackgem/future-work FW-052 FW-061
    python3 verify-stale-flags.py --path ~/vault/blackgem/future-work --from-triage triage.md
    python3 verify-stale-flags.py --path ~/vault/blackgem/future-work --root /path/to/repo

Verdicts:
    LIKELY-STALE    a feature keyword from the entry body was found in
                    source -> the feature shipped; flip the frontmatter
    FALSE-POSITIVE  no keyword found anywhere in the repo -> still open;
                    leave the frontmatter alone and dispatch the fix
    INCONCLUSIVE    could not extract keywords or the referenced files do
                    not exist -> read the entry by hand

Exit code is always 0; parse the VERDICT column, do not rely on the
exit status.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

SKIP_DIRS = {
    ".git", "_build", "deps", "node_modules", ".elixir_ls", ".venv",
    "__pycache__", ".vscode", "cover", ".hermes", "assets",
}
SCAN_SUFFIXES = {".ex", ".exs", ".heex", ".eex", ".leex", ".sface",
                 ".js", ".ts", ".tsx", ".jsx", ".css", ".md"}

# Sections whose prose carries the feature description.
FEATURE_SECTIONS = ("## bug", "## expected", "## guess at source",
                     "## observed", "## symptom", "## what")

# Generic words that must never be treated as a feature keyword.
STOPWORDS = {
    "there", "these", "those", "which", "where", "when", "with",
    "from", "have", "been", "will", "would", "could", "should",
    "user", "users", "task", "tasks", "page", "pages", "file", "files",
    "line", "lines", "code", "test", "tests", "panel", "button", "field",
    "error", "errors", "issue", "issues", "entry", "entries", "thing",
    "things", "currently", "instead", "already", "still", "when", "also",
}

SNAKE_RE = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)+$")
CAMEL_RE = re.compile(r"^[a-z]+[A-Z][A-Za-z0-9]*$")
PASCAL_RE = re.compile(r"^[A-Z][a-z0-9]+(?:[A-Z][A-Za-z0-9]*)+$")
EVENT_RE = re.compile(
    r"""(?:handle_event|push_event|phx-click|phx-value|phx-target|events)\s*\(?\s*["']([\w\-]+)["']"""
)
MISSING_RE = re.compile(
    r"\b(?:no|missing|without|lacks?|absent)\s+([a-z][a-z0-9_]{2,})\b", re.I
)
SURFACE_RE = re.compile(
    r"\b([a-z][a-z0-9_]{2,})\s+(?:button|control|picker|panel|field|action|"
    r"affordance|widget|menu|tab|dialog|modal|column|badge|chip)\b", re.I
)
PATH_RE = re.compile(
    r"`([\w~/./-]+\.(?:ex|exs|heex|eex|leex|sface|js|ts|tsx|jsx|css|md))`"
)
DIRPATH_RE = re.compile(
    r"`((?:~/)?(?:[\w.-]+/)*(?:apps|lib|config|priv|test)/[\w./-]+)`"
)

#: The corpus lives in the vault, so its bodies name app code by the
#: absolute home path. Repo-relative paths are what the scanner walks, so
#: strip the prefix.
REPO_PREFIX_RE = re.compile(r"^(?:~?/)?(?:repos/)?(?:[\w.-]+/)*blackgem_v2/")


def _repo_relative(path: str) -> str:
    """`~/repos/blackgem_v2/apps/x.ex` -> `apps/x.ex`."""
    return REPO_PREFIX_RE.sub("", path)


def parse_frontmatter(text: str) -> dict:
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    out: dict = {}
    for line in text[3:end].splitlines():
        if ":" not in line or line.lstrip().startswith("#"):
            continue
        k, _, v = line.partition(":")
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def body_of(text: str) -> str:
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end > 0:
            return text[end + 4:]
    return text


def feature_sections(text: str) -> str:
    """Concatenate the sections that describe the missing feature."""
    body = body_of(text)
    lowered = body.lower()
    chunks: list[str] = []
    for marker in FEATURE_SECTIONS:
        idx = lowered.find(marker)
        if idx < 0:
            continue
        rest = body[idx + len(marker):]
        nxt = min(
            (rest.lower().find("\n## ") for _ in [0] if rest.lower().find("\n## ") >= 0),
            default=len(rest),
        )
        chunks.append(rest[:nxt])
    return "\n".join(chunks) if chunks else body


def extract_keywords(text: str) -> list[str]:
    """High-signal feature identifiers the entry claims are missing."""
    kws: set[str] = set()

    # Backticked identifiers that look like code, not paths.
    for m in re.finditer(r"`([^`\n]+)`", text):
        tok = m.group(1).strip()
        if "/" in tok or "." in tok or " " in tok:
            continue
        if SNAKE_RE.match(tok) or CAMEL_RE.match(tok) or PASCAL_RE.match(tok):
            if tok.lower() not in STOPWORDS:
                kws.add(tok)

    # Event / attribute names.
    for m in EVENT_RE.finditer(text):
        kws.add(m.group(1))

    # Prose phrasing: "no claim handler", "assignee picker".
    scoped = feature_sections(text)
    for rx in (MISSING_RE, SURFACE_RE):
        for m in rx.finditer(scoped):
            tok = m.group(1)
            if tok.lower() in STOPWORDS or len(tok) < 3:
                continue
            if tok.lower() in {"the", "and", "not", "any", "all"}:
                continue
            kws.add(tok)

    return sorted(kws)


def extract_ref_paths(text: str) -> list[str]:
    paths: list[str] = []
    for rx in (PATH_RE, DIRPATH_RE):
        for m in rx.finditer(text):
            p = _repo_relative(m.group(1))
            if p and p not in paths:
                paths.append(p)
    return paths


def iter_source_files(root: Path):
    for dirpath, dirnames, filenames in __import__("os").walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for fn in filenames:
            p = Path(dirpath) / fn
            if p.suffix.lower() in SCAN_SUFFIXES:
                yield p


def grep_keyword(root: Path, keyword: str, limit: int = 6) -> list[str]:
    """Return repo-relative paths whose content contains the keyword."""
    hits: list[str] = []
    needle = keyword.encode("utf-8")
    for p in iter_source_files(root):
        try:
            if needle not in p.read_bytes():
                continue
        except OSError:
            continue
        try:
            rel = p.relative_to(root).as_posix()
        except ValueError:
            rel = str(p)
        hits.append(rel)
        if len(hits) >= limit:
            break
    return hits


def find_entry(fw_root: Path, fw_id: str) -> tuple[Path, str] | tuple[None, None]:
    for p in sorted(fw_root.rglob("*.md")):
        if p.name.lower() == "readme.md":
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        fm = parse_frontmatter(text)
        if str(fm.get("id", "")).strip() == fw_id or fw_id in p.name:
            return p, text
    return None, None


def ids_from_triage(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    ids: list[str] = []
    for m in re.finditer(r"\|\s*\d+\s*\|\s*(FW-\d+)\s*⚠️", text):
        ids.append(m.group(1))
    if not ids:
        for m in re.finditer(r"\|\s*(FW-\d+)\s*\|", text):
            ids.append(m.group(1))
    seen: set[str] = set()
    return [i for i in ids if not (i in seen or seen.add(i))]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("ids", nargs="*", help="FW IDs to verify")
    ap.add_argument(
        "--path",
        default="~/vault/blackgem/future-work",
        help="FW folder. Absolute (or ~-prefixed) paths are used as-is; a "
             "relative path is resolved against --root. Default: the "
             "Blackgem vault corpus.",
    )
    ap.add_argument(
        "--root",
        default="~/repos/blackgem_v2",
        help="the application repo to search for the feature. Default: the "
             "Blackgem app repo - the corpus is in the vault, the code is not.",
    )
    ap.add_argument("--from-triage", help="triage markdown output to read IDs from")
    args = ap.parse_args()

    root = Path(args.root).expanduser().resolve()
    # The corpus may live outside the repo (the Blackgem vault): honour an
    # absolute or ~-prefixed --path.
    fw_path = Path(args.path).expanduser()
    fw_root = fw_path if fw_path.is_absolute() else root / fw_path
    if not fw_root.exists():
        print(f"error: FW folder not found at {fw_root}", file=sys.stderr)
        return 2

    ids = list(args.ids)
    if args.from_triage:
        ids += ids_from_triage(Path(args.from_triage))
    seen: set[str] = set()
    ids = [i for i in ids if not (i in seen or seen.add(i))]
    if not ids:
        print("error: no FW IDs to verify (pass IDs or --from-triage)", file=sys.stderr)
        return 2

    print(f"# Stale-flag verification — {len(ids)} entr{'y' if len(ids)==1 else 'ies'}\n")
    print("| ID | VERDICT | Evidence |")
    print("|---|---|---|")

    for fw_id in ids:
        path, text = find_entry(fw_root, fw_id)
        if path is None:
            print(f"| {fw_id} | INCONCLUSIVE | entry file not found under `{args.path}` |")
            continue

        fm = parse_frontmatter(text)
        status = str(fm.get("status", "?")).strip()
        kws = extract_keywords(text)
        refs = extract_ref_paths(text)

        if not kws:
            print(f"| {fw_id} | INCONCLUSIVE | no feature keywords extractable; "
                  f"status=`{status}`; read `{path.relative_to(root)}` by hand |")
            continue

        # Prefer the entry's own referenced files; fall back to a repo scan.
        ref_hits: list[tuple[str, str]] = []
        for ref in refs:
            rp = root / ref
            if not rp.exists():
                # try a suffix match against the repo layout
                for cand in iter_source_files(root):
                    if cand.as_posix().endswith(ref):
                        rp = cand
                        break
            if not rp.exists() or not rp.is_file():
                continue
            try:
                content = rp.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for kw in kws:
                if kw in content:
                    ref_hits.append((kw, ref))

        if ref_hits:
            ev = "; ".join(f"`{kw}` in `{ref}`" for kw, ref in ref_hits[:3])
            print(f"| {fw_id} | LIKELY-STALE | {ev} — feature present; flip frontmatter |")
            continue

        any_hits: list[tuple[str, str]] = []
        for kw in kws:
            for hit in grep_keyword(root, kw):
                any_hits.append((kw, hit))
            if any_hits:
                break
        if any_hits:
            ev = "; ".join(f"`{kw}` in `{hit}`" for kw, hit in any_hits[:3])
            print(f"| {fw_id} | LIKELY-STALE | {ev} — feature present (different file); flip frontmatter |")
            continue

        print(f"| {fw_id} | FALSE-POSITIVE | none of {len(kws)} keyword(s) "
              f"({', '.join('`'+k+'`' for k in kws[:4])}) found in the repo; "
              f"status=`{status}`; feature still MISSING — do NOT retire |")

    print("\n_LIKELY-STALE → verify by hand, then flip frontmatter + add `## Resolution` + "
          "git mv to closed/. FALSE-POSITIVE → leave frontmatter alone, dispatch the fix._")
    return 0


if __name__ == "__main__":
    sys.exit(main())
