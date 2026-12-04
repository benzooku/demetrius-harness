#!/usr/bin/env bash
# Refresh this repo from a live Hermes profile.
#
#   SUDO_PW_LITERAL=<the host sudo password> \
#     scripts/sync-from-profile.sh [profile_dir]
#
# Default profile_dir is $HERMES_HOME, else ~/.hermes/profiles/hermes2.
# Run it on the machine whose profile is the source of truth, then commit.
#
# SUDO_PW_LITERAL is the plaintext sudo password that lives in the profile's
# memory and NixOS skills. It is passed in rather than hardcoded so this repo
# never carries it, and it is rewritten to $SUDO_PW everywhere on the way out.
#
# cron/jobs.json is deliberately NOT synced: the repo copy is newer than the
# live one (the live news-briefing job still asks for a browser toolset that
# this profile disables). Copy it by hand if the live profile is the one you
# actually want to ship.
set -euo pipefail

PROFILE="${1:-${HERMES_HOME:-$HOME/.hermes/profiles/hermes2}}"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SECRET="${SUDO_PW_LITERAL:-}"

[ -f "$PROFILE/config.yaml" ] || { echo "no config.yaml in $PROFILE" >&2; exit 1; }
[ -n "$SECRET" ] || { echo "set SUDO_PW_LITERAL to the password to scrub out" >&2; exit 1; }
echo "profile: $PROFILE"
echo "repo:    $REPO"

install -m 0644 "$PROFILE/SOUL.md" "$REPO/SOUL.md"
install -m 0644 "$PROFILE/config.yaml" "$REPO/config.yaml"
install -m 0644 "$PROFILE/KEY-FACTS.md" "$REPO/KEY-FACTS.md"
install -m 0644 "$PROFILE/memories/MEMORY.md" "$REPO/memory-seed/MEMORY.md"
install -m 0644 "$PROFILE/memories/USER.md" "$REPO/memory-seed/USER.md"

# No rsync dependency: the host this runs on does not have it. Mirror the two
# trees in Python, dropping profile bookkeeping (curator state, hub cache, usage
# counters, locks, bytecode) and deleting repo-side files the profile no longer has.
python3 - "$PROFILE" "$REPO" "$SECRET" <<'PY'
import pathlib
import shutil
import sys

profile, repo, secret = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]

EXCLUDE_NAMES = {
    ".curator_ledger.jsonl", ".curator_state", ".hub", ".locks",
    ".usage.json", ".usage.json.lock", "__pycache__",
}
EXCLUDE_SUFFIXES = {".pyc"}


def excluded(rel: pathlib.Path) -> bool:
    return any(part in EXCLUDE_NAMES for part in rel.parts) or rel.suffix in EXCLUDE_SUFFIXES


for tree in ("skills", "plugins"):
    src_root, dst_root = profile / tree, repo / tree
    kept = set()
    for path in src_root.rglob("*"):
        rel = path.relative_to(src_root)
        if excluded(rel) or not path.is_file():
            continue
        target = dst_root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        kept.add(rel)
    for path in sorted(dst_root.rglob("*"), reverse=True):
        rel = path.relative_to(dst_root)
        if path.is_file() and rel not in kept:
            path.unlink()
        elif path.is_dir() and not any(path.iterdir()):
            path.rmdir()
    print(f"{tree}: {len(kept)} files")

subs = [
    (f"echo {secret} | sudo -S", "printf '%s\\n' \"$SUDO_PW\" | sudo -S"),
    (f"sudo '{secret}'", "sudo password in $SUDO_PW"),
    (secret, "$SUDO_PW"),
]
changed = []
for path in repo.rglob("*"):
    if not path.is_file() or ".git" in path.parts:
        continue
    try:
        text = path.read_text()
    except (UnicodeDecodeError, OSError):
        continue
    out = text
    for old, new in subs:
        out = out.replace(old, new)
    if out != text:
        path.write_text(out)
        changed.append(str(path.relative_to(repo)))
print("scrubbed:", ", ".join(sorted(changed)) or "nothing")
PY

if grep -rInF --exclude-dir=.git -- "$SECRET" "$REPO"; then
  echo "scrub failed: the plaintext password is still in the tree" >&2
  exit 1
fi

echo
echo "synced. review with: git -C $REPO status --short"
