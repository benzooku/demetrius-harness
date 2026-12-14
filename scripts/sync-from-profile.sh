#!/usr/bin/env bash
# Refresh this repo from a live Hermes profile.
#
#   bash scripts/sync-from-profile.sh [profile_dir]
#
# Default profile_dir is $HERMES_HOME, else ~/.hermes/profiles/hermes2.
# Run it on the machine whose profile is the source of truth, then commit.
#
# The machine-specific parts live in .sync-policy.json (gitignored): the
# identity tokens and addresses that must not ship, the skills that stay on one
# box, the rename map, and the config keys this distribution does not carry.
# The repo therefore never holds those values itself.
#
# The host sudo password is read from the profile's .env and rewritten to
# $SUDO_PW everywhere, so it never has to be passed on a command line and
# never reaches the tree.
#
# SOUL.md is NOT copied. The shipped SOUL is a hand-neutralised rewrite of the
# profile's (they/them, "the user"); copying the profile's would put a real
# name and pronouns back in. It is maintained by hand here.
#
# memories/MEMORY.md is NOT copied: it is that person's environment facts. Only
# the generalized USER.md travels, and it is hand-maintained in this repo.
#
# cron/ is deliberately NOT synced and NOT shipped: scheduled jobs carry Discord
# channel ids, delivery targets and pause history that are per-machine state.
# gateway.profile_routes is dropped for the same reason.
set -euo pipefail

PROFILE="${1:-${HERMES_HOME:-$HOME/.hermes/profiles/hermes2}}"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
POLICY="${SYNC_POLICY:-$REPO/.sync-policy.json}"

[ -f "$PROFILE/config.yaml" ] || { echo "no config.yaml in $PROFILE" >&2; exit 1; }
[ -f "$POLICY" ] || { echo "no policy file at $POLICY" >&2; exit 1; }

echo "profile: $PROFILE"
echo "repo:    $REPO"

python3 - "$PROFILE" "$REPO" "$POLICY" <<'PY'
import fnmatch
import json
import pathlib
import re
import shutil
import sys

profile, repo = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
policy = json.loads(pathlib.Path(sys.argv[3]).read_text())

# --- policy ---------------------------------------------------------------
REPLACEMENTS = [(r[0], r[1], r[2] if len(r) > 2 else "literal") for r in policy.get("replacements", [])]
# Longest pattern first so a full name wins over the given name alone.
REPLACEMENTS.sort(key=lambda r: len(r[0]), reverse=True)
IDENTITY_TOKENS = policy.get("identity_tokens", [])
EXCLUDE_PATHS = tuple(policy.get("exclude_paths", []))
EXCLUDE_GLOBS = tuple(policy.get("exclude_globs", []))
RENAME_PATHS = dict(policy.get("rename_paths", {}))
KEY_FACTS = policy.get("key_facts", {})
CONFIG_REMOVE_KEYS = [tuple(k) for k in policy.get("config_remove_keys", [])]

# Profile bookkeeping: curator state, hub cache, usage counters, locks, bytecode.
EXCLUDE_NAMES = {
    ".curator_ledger.jsonl", ".curator_state", ".hub", ".locks",
    ".usage.json", ".usage.json.lock", "__pycache__",
}
EXCLUDE_SUFFIXES = {".pyc"}


def excluded(tree: str, rel: pathlib.Path) -> bool:
    if any(part in EXCLUDE_NAMES for part in rel.parts) or rel.suffix in EXCLUDE_SUFFIXES:
        return True
    name = rel.as_posix()
    if any(name == prefix or name.startswith(prefix + "/") for prefix in EXCLUDE_PATHS):
        return True
    candidates = (name, f"{tree}/{name}")
    return any(fnmatch.fnmatch(c, glob) for c in candidates for glob in EXCLUDE_GLOBS)


def scrub(text: str) -> str:
    for pattern, repl, mode in REPLACEMENTS:
        if mode == "word":
            text = re.sub(rf"\b{re.escape(pattern)}\b", repl, text)
        else:
            text = text.replace(pattern, repl)
    return text


def is_text(path: pathlib.Path) -> bool:
    try:
        path.read_text()
    except (UnicodeDecodeError, OSError):
        return False
    return True


def target_for(rel: pathlib.Path) -> pathlib.Path:
    """Apply the rename map to a profile-relative path."""
    name = rel.as_posix()
    for old, new in RENAME_PATHS.items():
        if name == old or name.startswith(old + "/"):
            return pathlib.Path(new + name[len(old):])
    return rel


def renamed_tree(rel: pathlib.Path) -> bool:
    name = rel.as_posix()
    return any(name == old or name.startswith(old + "/") for old in RENAME_PATHS)


# --- the host sudo password ------------------------------------------------
def env_secret(profile: pathlib.Path) -> str:
    """The plaintext sudo password from the profile's .env, if it has one."""
    env = profile / ".env"
    if not env.exists():
        return ""
    for line in env.read_text(errors="replace").splitlines():
        for key in ("SUDO_PASSWORD", "SUDO_PW"):
            if line.startswith(key + "="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


SECRET = env_secret(profile)
if SECRET:
    print(f"scrubbing a {len(SECRET)}-char sudo secret")


def scrub_secret(text: str) -> str:
    if not SECRET:
        return text
    text = text.replace(f"echo {SECRET} | sudo -S", "printf '%s\\n' \"$SUDO_PW\" | sudo -S")
    return text.replace(SECRET, "$SUDO_PW")


def write_text(target: pathlib.Path, text: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)


# --- frontmatter ----------------------------------------------------------
def fix_frontmatter(text: str, skill_name: str | None) -> str:
    """Keep `name:` in step with a renamed directory, and drop identity tokens
    from the tag list."""
    if not text.startswith("---"):
        return text
    end = text.find("\n---", 3)
    if end == -1:
        return text
    head, rest = text[:end], text[end:]
    if skill_name:
        head = re.sub(r"^name:.*$", f"name: {skill_name}", head, count=1, flags=re.M)

    def drop_tag(match: re.Match) -> str:
        tags = [t.strip() for t in match.group(1).split(",")]
        kept = []
        for tag in tags:
            norm = re.sub(r"[^a-z0-9]", "", tag.lower())
            if norm and any(norm == re.sub(r"[^a-z0-9]", "", tok.lower()) for tok in IDENTITY_TOKENS):
                continue
            kept.append(tag)
        return "tags: [" + ", ".join(kept) + "]"

    head = re.sub(r"tags:\s*\[([^\]]*)\]", drop_tag, head)
    return head + rest


# --- KEY-FACTS.md ---------------------------------------------------------
def drop_sections(text: str, names: list) -> str:
    for name in names:
        pattern = re.compile(rf"^##\s+{re.escape(name)}\s*$.*?(?=^##\s|\Z)", re.M | re.S)
        text = pattern.sub("", text)
    return text


def drop_paragraphs(text: str, needles: list) -> str:
    for needle in needles:
        blocks = text.split("\n\n")
        text = "\n\n".join(b for b in blocks if needle not in b)
    return text


# --- config.yaml ----------------------------------------------------------
def find_block(lines: list, key: str, indent: int):
    """(start, end) of a YAML key at the given indent, including its children."""
    for i, line in enumerate(lines):
        stripped = line.strip()
        if not stripped.startswith(key + ":"):
            continue
        if len(line) - len(line.lstrip()) != indent:
            continue
        end = i + 1
        while end < len(lines):
            child = lines[end]
            if not child.strip():
                end += 1
                continue
            if len(child) - len(child.lstrip()) <= indent:
                break
            end += 1
        return i, end
    return None


def remove_key(text: str, path: tuple) -> str:
    """Remove a YAML key by path, with everything indented under it."""
    lines = text.splitlines(keepends=True)

    def descend(chunk: list, remaining: tuple, indent: int) -> list:
        if not remaining:
            return chunk
        block = find_block(chunk, remaining[0], indent)
        if block is None:
            return chunk
        start, end = block
        if len(remaining) == 1:
            return chunk[:start] + chunk[end:]
        inner = descend(chunk[start + 1:end], remaining[1:], indent + 2)
        return chunk[:start + 1] + inner + chunk[end:]

    return "".join(descend(lines, tuple(path), 0))


# --- mirror skills/ and plugins/ -----------------------------------------
for tree in ("skills", "plugins"):
    src_root, dst_root = profile / tree, repo / tree
    kept = set()
    for path in sorted(src_root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(src_root)
        if excluded(tree, rel):
            continue
        target_rel = target_for(rel)
        target = dst_root / target_rel
        if is_text(path):
            text = scrub_secret(scrub(path.read_text()))
            if target_rel.name == "SKILL.md":
                text = fix_frontmatter(text, target_rel.parent.name if renamed_tree(rel) else None)
            write_text(target, text)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
        kept.add(target_rel)
    for path in sorted(dst_root.rglob("*"), reverse=True):
        rel = path.relative_to(dst_root)
        if path.is_file() and rel not in kept:
            path.unlink()
        elif path.is_dir() and not any(path.iterdir()):
            path.rmdir()
    print(f"{tree}: {len(kept)} files")

# --- KEY-FACTS.md ---------------------------------------------------------
kf = profile / "KEY-FACTS.md"
if kf.exists():
    text = kf.read_text()
    text = drop_sections(text, KEY_FACTS.get("drop_sections", []))
    text = drop_paragraphs(text, KEY_FACTS.get("drop_paragraphs_containing", []))
    write_text(repo / "KEY-FACTS.md", scrub_secret(scrub(text)))
    print("KEY-FACTS.md: written")

# --- config.yaml ----------------------------------------------------------
cfg = profile / "config.yaml"
text = cfg.read_text()
for key_path in CONFIG_REMOVE_KEYS:
    text = remove_key(text, key_path)
write_text(repo / "config.yaml", scrub_secret(scrub(text)))
print("config.yaml: written")

# --- memory-seed ----------------------------------------------------------
(repo / "memory-seed").mkdir(exist_ok=True)
for name in ("MEMORY.md",):
    for stale in (repo / "memory-seed" / name, repo / "memories" / name):
        if stale.exists():
            stale.unlink()
PY

echo
echo "synced. review with: git -C $REPO status --short"
