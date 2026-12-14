#!/usr/bin/env python3
"""Classify the drift between a live Hermes profile and a profile-distribution repo.

A full sync mirrors every capability directory, so the review has to start from a
list of what actually changed rather than from a raw tree diff. This compares the
profile and the repo file by file and sorts each file into:

  identical     byte-identical, nothing to review
  scrub-equal   differs only by identity tokens (the repo copy is the generalized one)
  real-drift    genuinely different content, review this
  only-profile  in the profile, missing from the repo
  only-repo     in the repo, missing from the profile

Usage:
  distribution-drift.py PROFILE_DIR REPO_DIR [--tree skills --tree plugins]
                      [--file SOUL.md --file config.yaml --file KEY-FACTS.md]
                      [--map TOKEN=PLACEHOLDER] [--rename PROFILE_NAME=REPO_NAME]
                      [--quiet]

Tokens are substituted on word boundaries, so "the user" does not corrupt "Bengali".
The defaults match this owner's repo convention; override with --map.

--rename pairs a skill directory that was renamed between the profile and the
repo, so the drift is reported as one renamed directory rather than an unrelated
"only in profile" plus "only in repo".
"""

import argparse
import difflib
import pathlib
import re
import sys

# Profile bookkeeping that must never reach a distribution repo.
EXCLUDE_PARTS = {
    ".curator_ledger.jsonl", ".curator_state", ".hub", ".locks",
    ".usage.json", ".usage.json.lock", "__pycache__",
}
EXCLUDE_SUFFIXES = {".pyc"}

# Longest key first: "the user the user" must be consumed before the bare "the user" rule.
DEFAULT_MAP = {
    "~": "~",
    "you@example.com": "you@example.com",
    "the user the user": "Your Name",
    "the user": "the user",
    "Big-B": "the-user",
    "big-b": "the-user",
    "the user": "the user",
}


def excluded(rel):
    return any(part in EXCLUDE_PARTS for part in rel.parts) or rel.suffix in EXCLUDE_SUFFIXES


def is_path_or_email(token):
    return token.startswith("/") or "@" in token


def build_map(pairs):
    mapping = dict(DEFAULT_MAP)
    for pair in pairs:
        if "=" not in pair:
            sys.exit(f"--map expects TOKEN=PLACEHOLDER, got {pair!r}")
        token, placeholder = pair.split("=", 1)
        mapping[token] = placeholder
    return mapping


def scrub(text, mapping):
    for token in sorted(mapping, key=len, reverse=True):
        replacement = mapping[token]
        if is_path_or_email(token):
            text = text.replace(token, replacement)
        else:
            text = re.sub(r"\b%s\b" % re.escape(token), replacement, text)
    return text


def changed_lines(left, right):
    """Count changed lines between two texts, counting an insert or delete once."""
    matcher = difflib.SequenceMatcher(None, left.splitlines(), right.splitlines())
    total = 0
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        total += max(i2 - i1, j2 - j1)
    return total


def tree_files(root, tree):
    base = root / tree
    if not base.is_dir():
        return {}
    out = {}
    for path in base.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(base)
        if excluded(rel):
            continue
        out[str(rel)] = path
    return out


def classify(profile_path, repo_path, mapping):
    profile_bytes = profile_path.read_bytes()
    repo_bytes = repo_path.read_bytes()
    if profile_bytes == repo_bytes:
        return "identical", 0
    try:
        profile_text = profile_bytes.decode("utf-8")
        repo_text = repo_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return "real-drift", 0
    scrubbed = scrub(profile_text, mapping)
    if scrubbed == repo_text:
        return "scrub-equal", 0
    return "real-drift", changed_lines(scrubbed, repo_text)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("profile_dir")
    parser.add_argument("repo_dir")
    parser.add_argument("--tree", action="append", default=None, help="capability dir to compare (repeatable)")
    parser.add_argument("--file", action="append", default=None, help="single file to compare (repeatable)")
    parser.add_argument("--map", action="append", default=[], dest="maps", metavar="TOKEN=PLACEHOLDER")
    parser.add_argument("--rename", action="append", default=[], dest="renames", metavar="PROFILE_NAME=REPO_NAME")
    parser.add_argument("--quiet", action="store_true", help="print only the real-drift and only-in lists")
    args = parser.parse_args()

    profile = pathlib.Path(args.profile_dir).expanduser()
    repo = pathlib.Path(args.repo_dir).expanduser()
    if not (profile / "config.yaml").is_file():
        sys.exit(f"no config.yaml in {profile}, is that a Hermes profile?")
    if not repo.is_dir():
        sys.exit(f"no such repo dir: {repo}")

    mapping = build_map(args.maps)
    renames = {}
    for pair in args.renames:
        if "=" not in pair:
            sys.exit(f"--rename expects PROFILE_NAME=REPO_NAME, got {pair!r}")
        old, new = pair.split("=", 1)
        renames[old] = new
    trees = args.tree if args.tree is not None else ["skills", "plugins"]
    singles = args.file if args.file is not None else ["SOUL.md", "config.yaml", "KEY-FACTS.md"]

    buckets = {"identical": [], "scrub-equal": [], "real-drift": [], "only-profile": [], "only-repo": []}
    drifted_lines = {}

    def compare(profile_path, repo_path, label):
        kind, lines = classify(profile_path, repo_path, mapping)
        buckets[kind].append(label)
        if kind == "real-drift":
            drifted_lines[label] = lines

    for tree in trees:
        p_files = tree_files(profile, tree)
        r_files = tree_files(repo, tree)
        # A renamed skill directory: match the profile side to the repo side by
        # the rename map before comparing, so its files are judged, not orphaned.
        p_rel_to_repo = {}
        for rel in p_files:
            head, _, tail = rel.partition("/")
            p_rel_to_repo[rel] = f"{renames.get(head, head)}/{tail}" if tail else renames.get(head, head)
        repo_by_rel = {f"{tree}/{k}": v for k, v in r_files.items()}
        matched_repo = set()
        for rel in sorted(p_files):
            repo_rel = f"{tree}/{p_rel_to_repo[rel]}"
            repo_path = repo_by_rel.get(repo_rel)
            if repo_path is None:
                buckets["only-profile"].append(f"{tree}/{rel}")
                continue
            matched_repo.add(repo_rel)
            compare(p_files[rel], repo_path, repo_rel)
        for rel in sorted(r_files):
            repo_rel = f"{tree}/{rel}"
            if repo_rel not in matched_repo:
                buckets["only-repo"].append(repo_rel)

    for name in singles:
        p_path, r_path = profile / name, repo / name
        if not p_path.is_file() or not r_path.is_file():
            missing = "profile" if not p_path.is_file() else "repo"
            buckets["only-profile" if missing == "profile" else "only-repo"].append(name)
            continue
        compare(name, p_path, r_path, name)

    if not args.quiet:
        for kind in ("identical", "scrub-equal"):
            print(f"{kind}: {len(buckets[kind])}")

    print(f"real-drift: {len(buckets['real-drift'])}")
    for label in buckets["real-drift"]:
        print(f"  {label}  (~{drifted_lines.get(label, 0)} lines)")

    print(f"only in profile: {len(buckets['only-profile'])}")
    for label in buckets["only-profile"]:
        print(f"  {label}")

    print(f"only in repo: {len(buckets['only-repo'])}")
    for label in buckets["only-repo"]:
        print(f"  {label}")


if __name__ == "__main__":
    main()
