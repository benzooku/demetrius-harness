#!/usr/bin/env python3
"""Future-Work Triage — rank the FW-NNN entries by recommended work order.

Algorithm + CLI flag semantics are documented in SKILL.md. This script
is the reference implementation; the skill is the spec.

Usage:
  python3 triage.py [--scope SCOPE] [--top N] [--status STATUS] [--path PATH]
                    [--out FILE] [--root DIR] [--cross-check-git] [--no-stale-warning]

Defaults assume the Blackgem layout (the vault corpus at
~/vault/blackgem/future-work/).

The `--cross-check-git` flag (default ON) runs `git log --all --oneline
--grep=<FW-ID>` for every entry whose frontmatter `status` is in the
open filter (idea|accepted|discussed) and tags any entry that has a
matching commit on disk but a stale frontmatter. The footgun this
prevents: a bug fix lands in code on e.g. phase/testing-pass-bugfix on
2026-08-17, but the FW entry's frontmatter never gets flipped from
`status: idea` to `status: fixed-in-...`. The next triage still ranks
it as open and the dispatcher dispatches a redundant fix. Cross-check
surfaces the discrepancy so the dispatcher can flip the status instead
of spawning a no-op subagent.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None  # we'll fall back to a minimal frontmatter parser

# ---------------------------------------------------------------------------
# Tweakable constants (the score formula)
# ---------------------------------------------------------------------------

SEVERITY_WEIGHT = {
    "blocker": 100,
    "critical": 100,  # alias for blocker
    "major": 40,
    "high": 40,       # alias for major
    "minor": 10,
    "medium": 10,     # alias for minor
    "low": 3,
    "cosmetic": 3,
    "nit": 1,
}
SEVERITY_DEFAULT = 20  # for non-bug entries without an explicit impact

# A `review-blocked` entry is work an independent reviewer already
# rejected once. It has a concrete fix plan (the findings are inline in
# the entry) and it is known-broken.
REVIEW_BLOCKED_BONUS = 45

# --- Priority tiers -------------------------------------------------------
# Triage ranks in TWO tiers, not one score.
#
# Tier 0 — "unfinished business": an entry an independent reviewer rejected,
#   or one whose review branch is still open (the work exists, was reviewed,
#   and did not land). These are known-broken work with the findings already
#   written down.
# Tier 1 — everything else: fresh ideas, bugs, features. Ranked by score.
#
# Why a separate tier and not a bigger bonus: a bonus competes with severity,
# and severity is unbounded (a blocker scores 100). Any bonus below the top
# severity weight loses to a fresh blocker of the same class — exactly the
# wrong outcome. A rejected fix that is ALREADY KNOWN BROKEN must be finished
# before new work starts, because every new feature built on top of it
# inherits the unfixed defects the reviewer already found.
TIER_REVIEW_BLOCKED = 0
TIER_OTHER = 1

# The integration branch a review branch is expected to land in. Used to
# decide whether a branch is still "open" (unmerged -> still blocking) or
# already folded in (-> the entry's block is resolved).
DEFAULT_BASE_BRANCH = "development"

CATEGORY_PRIORITY = {
    "bugs": 15,
    "security": 10,
    "performance": 5,
    "behaviour": 2,
    "api": 2,
    "extensions": 2,
    "devops": 1,
    "observability": 1,
    "ux": 1,
    "docs": 0,
}

COST_RE = re.compile(r"\*\*Cost:\*\*[^\n]*?~(\d+)\s*(?:days?|hours?|d|h)\b", re.IGNORECASE)

# ---------------------------------------------------------------------------
# Frontmatter parser (yaml when available, else minimal regex fallback)
# ---------------------------------------------------------------------------


def parse_frontmatter(text: str) -> dict[str, object]:
    """Parse YAML frontmatter between `---` fences."""
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    fence = text[3:end].strip()
    if yaml is not None:
        try:
            return yaml.safe_load(fence) or {}
        except yaml.YAMLError:
            pass
    # Minimal fallback (handles simple key: value + list-of-strings)
    out: dict[str, object] = {}
    current_key = None
    for line in fence.splitlines():
        if line.startswith("- "):
            if current_key:
                out[current_key] = (out.get(current_key) or []) + [line[2:].strip().strip('"').strip("'")]
            continue
        if ":" in line:
            key, _, value = line.partition(":")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if value == "":
                current_key = key
                out[key] = []
            else:
                current_key = None
                out[key] = value
    return out


# ---------------------------------------------------------------------------
# Entry inventory + title extraction
# ---------------------------------------------------------------------------


def first_heading(text: str) -> str:
    """Return the first `# ...` heading in the body (after frontmatter)."""
    in_body = text.startswith("---")
    if in_body:
        end = text.find("\n---", 3)
        if end > 0:
            text = text[end + 4 :]
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("# "):
            title = line[2:].strip()
            # Strip parenthetical " (migrated from ...)" for the table cell
            title = re.sub(r"\s*\([^)]*\)\s*$", "", title).strip()
            return title
    return "(untitled)"


def category_impact_from_body(text: str) -> str:
    """For non-bug entries, return a one-line impact hint from the body."""
    for marker in ("## Why", "## What", "## Impact"):
        idx = text.find(marker)
        if idx < 0:
            continue
        snippet = text[idx : idx + 400].splitlines()
        if len(snippet) > 1:
            line = snippet[1].strip()
            if line:
                return line[:120]
    return "medium"


def cost_days(text: str) -> int:
    m = COST_RE.search(text)
    if m:
        return int(m.group(1))
    return 0


def age_days(captured: str | None, today: dt.date) -> int:
    if not captured:
        return 0
    try:
        d = dt.date.fromisoformat(captured.strip())
        return max(0, (today - d).days)
    except ValueError:
        return 0


# ---------------------------------------------------------------------------
# Git cross-check (stale-frontmatter detector)
# ---------------------------------------------------------------------------


_GIT_LOG_CACHE: dict[str, list[str]] = {}


def git_log_for_id(fw_id: str, root: Path) -> list[str]:
    """Return the list of `git log --all --oneline --grep=<fw_id>` lines.

    Cached per process so a 200-entry backlog doesn't trigger 200 git
    invocations. Empty list on any git error (no repo, no commits, etc.)
    — silent failure is fine here because the cross-check is advisory.
    """
    if fw_id in _GIT_LOG_CACHE:
        return _GIT_LOG_CACHE[fw_id]
    lines: list[str] = []
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "log", "--all", "--oneline",
             f"--grep={fw_id}", "-i"],
            capture_output=True, text=True, timeout=10,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            lines = proc.stdout.strip().splitlines()
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        pass
    _GIT_LOG_CACHE[fw_id] = lines
    return lines


def _git_subject(sha: str, root: Path) -> str:
    """Return the subject line of a commit, or empty string on error."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "log", "-1", "--format=%s", sha],
            capture_output=True, text=True, timeout=5,
        )
        if proc.returncode == 0:
            return proc.stdout.strip()
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        pass
    return ""


def branch_is_merged(branch: str, base: str, root: Path) -> bool | None:
    """True when ``branch`` is fully contained in ``base``.

    None when the answer cannot be determined (no git, no such branch, no such
    base, timeout) — the caller must treat None as "unknown", not as "merged".
    A branch that is not merged is still blocking.
    """
    if not branch or not base:
        return None
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "merge-base", "--is-ancestor", branch, base],
            capture_output=True, text=True, timeout=10,
        )
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return None
    if proc.returncode == 0:
        return True
    if proc.returncode == 1:
        # Definitively NOT an ancestor of base. Only trust that when the
        # branch actually exists — otherwise "bad revision" would look like
        # "not merged".
        exists = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--verify", "--quiet", f"{branch}^{{commit}}"],
            capture_output=True, text=True, timeout=10,
        )
        if exists.returncode == 0:
            return False
        return None
    return None


def _git_files_touched(sha: str, root: Path) -> list[str]:
    """Return the list of repo-relative paths the commit touches.

    Uses `--name-only --format=` so we get just paths. Empty on error.
    """
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "show", "--name-only", "--format=", sha],
            capture_output=True, text=True, timeout=5,
        )
        if proc.returncode == 0:
            return [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        pass
    return []


# File paths (substrings) that hint at a *fix* rather than a meta-commit.
# If a commit touches one of these, the cross-check is much more likely to
# be a real fix than a docs/migration commit.
FIXY_PATH_HINTS = (
    "lib/", "test/", "apps/", "config/", "priv/",
    ".ex", ".exs", ".heex", ".eex", ".leex", ".sface",
)

# Conventional-commit verb prefixes that indicate a non-trivial change.
FIXY_VERB_RE = re.compile(
    r"^(fix|feat|chore|refactor|perf)(?:\b|\()", re.IGNORECASE
)


#: The corpus lives in the vault, so its bodies name app code by the
#: absolute home path. Git reports repo-relative paths, so strip the prefix
#: to get back to a path the cross-check can compare.
REPO_PREFIX_RE = re.compile(r"^(?:~?/)?(?:repos/)?(?:[\w.-]+/)*blackgem_v2/")


def _repo_relative(path: str) -> str:
    """`~/repos/blackgem_v2/apps/x.ex` -> `apps/x.ex`."""
    return REPO_PREFIX_RE.sub("", path)


def _extract_paths_from_bug_body(text: str) -> list[str]:
    """Pull repo-relative file paths out of the bug body.

    Heuristic: scan lines for backtick-delimited paths that look like
    repo files (start with `apps/`, `lib/`, `config/`, `priv/`, `test/`,
    or contain `lib/`, `apps/`, or a `.ex`/`.exs`/`.heex`/`.eex` extension).
    Also pulls plain paths that match those patterns without backticks.
    Paths may carry the `~/repos/blackgem_v2/` prefix; it is stripped so
    the result stays comparable with git's repo-relative paths.
    """
    paths: list[str] = []
    # Paths in backticks
    for m in re.finditer(r"`([\w~/./_-]+\.(?:ex|exs|heex|eex|leex|sface|po|tmpl))`", text):
        paths.append(_repo_relative(m.group(1)))
    for m in re.finditer(r"`((?:~/)?(?:[\w.-]+/)*(?:apps|lib|config|priv|test)/[\w./_-]+)`", text):
        paths.append(_repo_relative(m.group(1)))
    # Plain paths (no backticks) — use a stricter pattern to avoid false positives
    for m in re.finditer(
        r"(?<![`\w])(/)?((?:~/)?(?:[\w.-]+/)*(?:apps|lib|config|priv|test)/[\w./_-]+\.(?:ex|exs|heex|eex|leex|sface))",
        text,
    ):
        paths.append(_repo_relative(m.group(2)))
    # Dedupe while preserving order
    seen = set()
    out = []
    for p in paths:
        if p and p not in seen:
            seen.add(p)
            out.append(p)
    return out


def _commit_overlaps_paths(sha: str, anchor_paths: list[str], root: Path) -> list[str]:
    """Return the subset of anchor_paths the commit actually touched.

    Cheap O(n*m) check is fine here — both lists are small (< 100 each).
    """
    if not anchor_paths:
        return []
    touched = _git_files_touched(sha, root)
    if not touched:
        return []
    hits: list[str] = []
    for anchor in anchor_paths:
        # Match on suffix — bug files may reference paths with or without
        # leading "apps/" if the bug is in a different layout.
        anchor_suffix = anchor.lstrip("/")
        for t in touched:
            if t.endswith(anchor_suffix) or anchor_suffix.endswith(t):
                hits.append(anchor)
                break
    return hits


def _extract_ticket_refs(text: str) -> list[str]:
    """Pull all FW-NNN / ISSUE-NNN / BUG-NNN-N ticket IDs out of the bug body.

    These are used as alternate grep targets so the cross-check still
    catches a fix that was filed against the OLD issue ID (before the
    migration renamed it to FW-NNN). The bug file's `source:` field and
    body still mention the original IDs; we use those.
    """
    return list(set(re.findall(r"\b(?:FW|ISSUE|BUG)-\d+(?:-\d+)?\b", text)))


def _git_log_for_any_refs(refs: list[str], root: Path) -> list[tuple[str, list[str]]]:
    """For each ref, return (ref, matching-oneline-lines). Empty on git error.

    Reuses the _GIT_LOG_CACHE so the read path stays cheap.
    """
    out: list[tuple[str, list[str]]] = []
    for ref in refs:
        if ref in _GIT_LOG_CACHE:
            lines = _GIT_LOG_CACHE[ref]
        else:
            lines = []
            try:
                proc = subprocess.run(
                    ["git", "-C", str(root), "log", "--all", "--oneline",
                     f"--grep={ref}", "-i"],
                    capture_output=True, text=True, timeout=10,
                )
                if proc.returncode == 0 and proc.stdout.strip():
                    lines = proc.stdout.strip().splitlines()
            except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
                pass
            _GIT_LOG_CACHE[ref] = lines
        if lines:
            out.append((ref, lines))
    return out


def is_likely_stale(entry: dict[str, object], root: Path, body_text: str = "", full_text: str = "") -> tuple[bool, list[str]]:
    """Cross-check whether an idea/accepted/discussed entry has a fix on disk.

    The heuristic is: an entry is "stale" if at least one matching commit
    (a) starts with a conventional-commit verb like `fix/feat/chore/refactor/perf`
    AND (b) touches a file that the bug body explicitly mentions as the
    affected component.

    To handle the migration from ISSUE-NNN → FW-NNN (where the commit that
    landed the fix was filed against the OLD issue ID), we also grep for
    every ISSUE-NNN / BUG-NNN-N reference the bug file mentions. This is
    how FW-049 stays detected: the fix commit (8f8c261) was filed against
    ISSUE-007/008, not FW-049.

    This is much more robust than grepping the commit message alone because
    the file paths in the bug bodies stayed accurate across the migration.
    """
    status = str(entry.get("status", "")).strip()
    if not status.startswith(("idea", "accepted", "discussed")):
        return False, []
    fw_id = str(entry["id"])
    # Pull alternate ticket refs from the FULL text (frontmatter + body) so we
    # catch pre-rename commits whose only mention of the original id is in
    # the `source:` frontmatter field. The path extractor still uses the
    # body-only view to avoid noise.
    refs = _extract_ticket_refs(full_text or body_text)
    if fw_id not in refs:
        refs.insert(0, fw_id)
    ref_matches = _git_log_for_any_refs(refs, root)
    if not ref_matches:
        return False, []
    anchor_paths = _extract_paths_from_bug_body(body_text)
    seen_shas: set[str] = set()
    evidence: list[str] = []
    for ref, lines in ref_matches:
        for line in lines:
            sha = line.split()[0] if line else ""
            if not sha or sha in seen_shas:
                continue
            seen_shas.add(sha)
            subject = _git_subject(sha, root)
            if not FIXY_VERB_RE.match(subject):
                continue
            # Anchor path overlap is the strongest signal.
            if anchor_paths:
                hits = _commit_overlaps_paths(sha, anchor_paths, root)
                if hits:
                    evidence.append(f"{line}  (touches {hits[0]} via {ref})")
                    continue
            # Subject mentions the ticket ID directly.
            if re.search(rf"\b{re.escape(fw_id)}\b", subject, re.IGNORECASE):
                evidence.append(f"{line}  (subject mentions {fw_id})")
                continue
            # Subject mentions the alt ticket ID we grepped for.
            if re.search(rf"\b{re.escape(ref)}\b", subject, re.IGNORECASE):
                evidence.append(f"{line}  (subject mentions {ref})")
    return bool(evidence), evidence# ---------------------------------------------------------------------------
# Main ranking
# ---------------------------------------------------------------------------


def main() -> int:
    p = argparse.ArgumentParser(description="Triage the FW backlog by recommended work order.")
    p.add_argument("--root", default=".", help="project root (default: cwd)")
    p.add_argument(
        "--path",
        default="~/vault/blackgem/future-work",
        help="FW folder path. Absolute (or ~-prefixed) paths are used as-is; "
             "a relative path is resolved against --root. Default: the "
             "Blackgem vault corpus.",
    )
    p.add_argument("--scope", default="all", help="scope filter: all, bugs, ux, extensions, api, behaviour, security, performance, devops, observability, docs")
    p.add_argument("--top", type=int, default=20, help="limit output to top N entries")
    p.add_argument("--status", default="idea|accepted|discussed|review-blocked", help="status regex (default: idea|accepted|discussed|review-blocked). Pass 'all' to include closed/rejected entries too.")
    p.add_argument("--include-closed", action="store_true", help="shortcut for --status all; closed entries are visually marked CLOSED in the output table")
    p.add_argument(
        "--cross-check-git", dest="cross_check_git", action="store_true", default=True,
        help="(default ON) run `git log --all --grep=<FW-ID>` for every open entry "
             "and flag any whose frontmatter status is `idea|accepted|discussed` BUT a "
             "fix-commit exists on disk. Prevents re-dispatching work that's already "
             "landed but whose frontmatter was never flipped.",
    )
    p.add_argument(
        "--no-stale-warning", dest="cross_check_git", action="store_false",
        help="opt out of the git cross-check (e.g. running outside a git repo, "
             "or when you trust the frontmatter explicitly).",
    )
    p.add_argument("--out", help="also write output to this file")
    p.add_argument(
        "--base-branch", default=DEFAULT_BASE_BRANCH,
        help=f"integration branch a review branch is expected to land in "
             f"(default: {DEFAULT_BASE_BRANCH}). An entry whose `review-branch` "
             f"is not merged into it counts as tier-0 unfinished business.",
    )
    args = p.parse_args()

    # The corpus may live outside the repo (the Blackgem vault), so honour an
    # absolute or ~-prefixed --path. A relative --path stays relative to
    # --root, which is also the repo the git cross-check reads.
    fw_path = Path(args.path).expanduser()
    fw_root = fw_path if fw_path.is_absolute() else Path(args.root) / fw_path
    if not fw_root.exists():
        print(f"error: FW folder not found at {fw_root}", file=sys.stderr)
        return 2

    categories = (
        [args.scope]
        if args.scope != "all"
        else sorted(d.name for d in fw_root.iterdir() if d.is_dir() and d.name not in ("README.md", "closed"))
    )

    today = dt.date.today()
    status_re = re.compile(rf"^status:\s*({args.status})", re.MULTILINE)

    # If --include-closed or --status all, also scan closed/
    closed_entries: list[dict[str, object]] = []
    if args.include_closed or args.status == "all":
        closed_dir = fw_root / "closed"
        if closed_dir.is_dir():
            for path in sorted(closed_dir.glob("*.md")):
                if path.name.lower() == "readme.md":
                    continue
                text = path.read_text(encoding="utf-8", errors="replace")
                fm = parse_frontmatter(text)
                status = str(fm.get("status", "")).strip()
                captured = str(fm.get("captured", "")).strip()
                age = age_days(captured, today)
                related = fm.get("related") or []
                if isinstance(related, str):
                    related = [related]
                related = [str(r) for r in related]
                # closed entries get a neutral score so they sort after open ones
                closed_entries.append(
                    {
                        "id": str(fm.get("id", path.stem)),
                        "status": status,
                        "severity": "CLOSED",
                        "category": "closed",
                        "title": first_heading(text),
                        "factors": f"retired ({status}); age {age}d",
                        "score": -1000,  # always after open work
                        "path": f"closed/{path.name}",
                        "absolute_path": str(path),
                        "age_days": age,
                        "cost_days": 0,
                    }
                )

    entries: list[dict[str, object]] = []
    for category in categories:
        cat_dir = fw_root / category
        if not cat_dir.is_dir():
            continue
        for path in sorted(cat_dir.glob("*.md")):
            if path.name.lower() == "readme.md":
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            fm = parse_frontmatter(text)
            status = str(fm.get("status", "")).strip()
            if not status_re.search(f"status: {status}"):
                continue
            severity = str(fm.get("severity", "")).strip().lower()
            captured = str(fm.get("captured", "")).strip()
            related = fm.get("related") or []
            if isinstance(related, str):
                related = [related]
            related = [str(r) for r in related]

            # severity weight (only for bugs/) + impact for non-bug
            if severity:
                sev_w = SEVERITY_WEIGHT.get(severity, 0)
                sev_label = severity
            else:
                sev_w = SEVERITY_DEFAULT
                sev_label = category_impact_from_body(text)

            # dependency-position bonus
            dep_bonus = 30 * len(related)

            # age penalty (-1 per ~30 days, capped at -10)
            age = age_days(captured, today)
            age_pen = -min(10, age // 30)

            # cost penalty (estimate from Cost: line)
            cost = cost_days(text)
            cost_pen = -cost

            cat_bonus = CATEGORY_PRIORITY.get(category, 0)

            # `review-blocked` = an independent reviewer rejected the work
            # once. It is known-broken with a fix plan inline.
            blocked_bonus = REVIEW_BLOCKED_BONUS if status.startswith("review-blocked") else 0

            # --- Tier 0: unfinished business ------------------------------
            # Two ways an entry lands in tier 0:
            #  (a) its status says an independent reviewer rejected it, or
            #  (b) it names a review branch that has NOT landed in the
            #      integration branch yet.
            # (b) matters because the status alone is not trustworthy: a
            # fix session can flip `status: review-blocked` to something
            # else while the branch is still parked and unmerged. The
            # branch is the ground truth about whether the work landed.
            review_branch = str(fm.get("review-branch") or "").strip()
            merged: bool | None = None
            if review_branch:
                merged = branch_is_merged(review_branch, args.base_branch, Path(args.root))
            branch_open = merged is False
            is_blocked = status.startswith("review-blocked") or branch_open
            tier = TIER_REVIEW_BLOCKED if is_blocked else TIER_OTHER

            score = sev_w + dep_bonus + age_pen + cost_pen + cat_bonus + blocked_bonus

            # "Why this ranks here" — top 2 factors
            factors = []
            if is_blocked:
                # Tier 0 explains the rank on its own; severity is noise here.
                if branch_open:
                    factors.append(f"review branch `{review_branch}` NOT merged into `{args.base_branch}`")
                if status.startswith("review-blocked"):
                    factors.append("review-blocked")
                if not factors:
                    factors.append("unmerged review branch")
            elif severity == "blocker":
                factors.append(f"severity=blocker ({sev_w})")
            elif severity in SEVERITY_WEIGHT:
                factors.append(f"severity={severity} ({sev_w})")
            else:
                factors.append(f"impact={sev_label}")
            if blocked_bonus and not is_blocked:
                factors.append(f"review-blocked (+{blocked_bonus})")
            if dep_bonus:
                factors.append(f"blocks {len(related)} other entry/entries (+{dep_bonus})")
            if cat_bonus:
                factors.append(f"category={category} (+{cat_bonus})")
            if cost:
                factors.append(f"cost ~{cost}d (-{cost})")
            if age_pen:
                factors.append(f"age {age}d ({age_pen:+d})")

            # Cross-check against git history (default ON)
            stale_flag = ""
            stale_evidence: list[str] = []
            if args.cross_check_git:
                # Strip the frontmatter so the path extractor only sees the
                # body content (less noise from incidental path mentions
                # in the YAML footer). The ticket-ref extractor still gets
                # the full text because the `source:` field and other
                # frontmatter fields often contain the original ISSUE-NNN.
                body_for_paths = text
                if text.startswith("---"):
                    end2 = text.find("\n---", 3)
                    if end2 > 0:
                        body_for_paths = text[end2 + 4:]
                is_stale, evidence = is_likely_stale(
                    {"id": str(fm.get("id", path.stem)), "status": status},
                    Path(args.root),
                    body_text=body_for_paths,
                    full_text=text,
                )
                if is_stale:
                    stale_flag = "STALE"
                    stale_evidence = evidence

            entries.append(
                {
                    "id": str(fm.get("id", path.stem)),
                    "status": status,
                    "severity": sev_label,
                    "category": category,
                    "title": first_heading(text),
                    "factors": "; ".join(factors[:3]),
                    "score": score,
                    "tier": tier,
                    "is_blocked": is_blocked,
                    "review_branch": review_branch,
                    "branch_merged": merged,
                    "review_findings": fm.get("review-findings"),
                    "path": f"{category}/{path.name}",
                    "absolute_path": str(path),
                    "age_days": age,
                    "cost_days": cost,
                    "stale": stale_flag,
                    "stale_evidence": stale_evidence,
                }
            )

    # Tier first, then score. Tier 0 (unfinished business) always outranks
    # tier 1 no matter how severe a fresh idea is.
    entries.sort(key=lambda e: (e["tier"], -e["score"], e["category"], e["id"]))
    entries = entries[: args.top]

    # Closed entries (only shown when --include-closed or --status all)
    if closed_entries and (args.include_closed or args.status == "all"):
        closed_entries.sort(key=lambda e: (e["category"], e["id"]))
        # Closed entries go BELOW the open top-N; they're a separate section.
        # They don't count toward --top.
        pass

    today_iso = today.isoformat()
    stale_entries = [e for e in entries if e["stale"]]
    cross_check_note = (
        "git-cross-check ON" if args.cross_check_git else "git-cross-check OFF"
    )
    lines = [
        f"# Future-Work Triage — {args.scope} — {today_iso}",
        "",
        f"_Scope: `{args.scope}` · Status filter: `{args.status}` · "
        f"Top: {args.top} · Source: `{fw_root}/` · {cross_check_note}_",
        "",
        "| Rank | ID | Title | Severity/Impact | Category | Why this ranks here | Path |",
        "|---|---|---|---|---|---|---|",
    ]
    for i, e in enumerate(entries, 1):
        stale_marker = f" ⚠️{e['stale']}" if e["stale"] else ""
        blocked_marker = " ⛔" if e["is_blocked"] else ""
        lines.append(
            f"| {i} | {e['id']}{stale_marker}{blocked_marker} | {e['title']} | {e['severity']} | "
            f"{e['category']} | {e['factors']} | `{e['path']}` |"
        )

    # Tier-0 entries are the gate. When any exist, no new feature/bugfix may
    # start until every one of them is fixed AND merged.
    blocked_entries = [e for e in entries if e["is_blocked"]]
    if blocked_entries:
        lines += [
            "",
            "---",
            "",
            "## ⛔ Gate: unfinished business — this blocks all new work",
            "",
            "The following entries were rejected by an independent review, or their review "
            "branch has not landed in the integration branch yet. **No new FW feature or "
            f"bugfix may be implemented until every one of them is fixed AND its branch is "
            f"merged into `{args.base_branch}`.**",
            "",
            "| ID | Title | Findings | Review branch | Branch state | Path |",
            "|---|---|---|---|---|---|",
        ]
        for e in blocked_entries:
            findings = e["review_findings"] if e["review_findings"] else "?"
            if e["branch_merged"] is False:
                branch_state = f"⛔ not merged into `{args.base_branch}`"
            elif e["branch_merged"] is True:
                branch_state = f"✅ merged into `{args.base_branch}`"
            else:
                branch_state = "❓ unknown"
            br = e["review_branch"] or "—"
            lines.append(
                f"| {e['id']} | {e['title']} | {findings} | `{br}` | {branch_state} | "
                f"`{e['path']}` |"
            )
        lines += [
            "",
            "Each row is a *fresh-session* fix job: the findings in the entry are the "
            "acceptance criteria, and the fix must clear its own merge gate. Fixing one "
            "does not unblock the others — each branch merges separately.",
        ]

    lines += [
        "",
        "---",
        "",
        "## Recommended next step",
        "",
    ]
    if blocked_entries:
        top = blocked_entries[0]
        lines += [
            f"⛔  **{len(blocked_entries)}** entr{'y is' if len(blocked_entries) == 1 else 'ies are'} "
            f"blocking new work. The first is **{top['id']}** — {top['title']}.",
            "",
            f"Read `{top['path']}` § Review findings first — that is the spec for the next attempt. "
            f"The rejected branch is parked on origin (unmerged); cherry-pick the good commits "
            f"rather than re-implementing.",
            "",
            "1. **Fix it.** Dispatch a fresh subagent on this entry with the findings as the "
            "acceptance criteria, then run the merge gate again.",
            "2. **Re-scope.** If the findings say the approach itself is wrong, rewrite the entry's "
            "`## What` section first, then dispatch.",
            "3. **Do NOT start new feature work.** While this gate is open, the next FW feature "
            "or bugfix stays queued — even a fresh blocker does not jump the queue, because it "
            "would be built on top of the defects the reviewer already found.",
        ]
    elif entries:
        top = entries[0]
        if top["stale"]:
            lines += [
                f"⚠️  The top entry **{top['id']}** — {top['title']} — has a fix-commit on disk but its frontmatter still says `status: {top['status']}`. **DO NOT DISPATCH A FIX** — instead, flip the frontmatter to `status: fixed-in-<branch>` and re-run triage. Evidence:",
                "",
                *[f"  - `{ln}`" for ln in top["stale_evidence"][:3]],
                "",
                f"Path: `{top['path']}`. Once the frontmatter is flipped, the next triage will skip this entry and rank the real open work at the top.",
            ]
        else:
            lines += [
                f"The top entry is **{top['id']}** — {top['title']}. Three options:",
                "",
                "1. **Dispatch it.** I'll run `task-dispatch` to spin up a subagent on this entry. Pass any extra context (deadline, scope tweak) and I'll fold it into the dispatch prompt.",
                f"2. **Promote + dispatch.** If {top['id']} is currently `idea`, flip it to `accepted`, append a row to `design/v2/09-BUILD-SEQUENCE.md` for the upcoming phase, then dispatch the new task row.",
                "3. **Defer.** If you want to skip past it (maybe a Phase 5 dependency not yet met), tell me why and I'll add a `deferred: <phase-or-reason>` line to the entry.",
                "",
                "Tell me which, or pass `--out <file>` to save this triage to `.hermes/plans/<date>_triage-output.md` and pick later.",
            ]
    else:
        lines.append("_No open entries matched the current filter — backlog is empty or all entries are `fixed-in-*` / `rejected`._")

    output = "\n".join(lines) + "\n"

    if closed_entries and (args.include_closed or args.status == "all"):
        # Append a closed-entries section AFTER the open-work table.
        closed_lines = [
            "",
            "---",
            "",
            "## Closed entries (retired from the open backlog)",
            "",
            "_Entries below are kept for the historical trail. They do not appear in the working-order rank above._",
            "",
            "| ID | Title | Status | Age | Path |",
            "|---|---|---|---|---|",
        ]
        for e in closed_entries:
            closed_lines.append(
                f"| {e['id']} | {e['title']} | {e['status']} | {e['age_days']}d | `{e['path']}` |"
            )
        output = output.rstrip() + "\n" + "\n".join(closed_lines) + "\n"

    # Stale-entries warning section (always emitted when cross-check ran and
    # found entries whose frontmatter is open but a fix is on disk).
    if stale_entries:
        stale_lines = [
            "",
            "---",
            "",
            "## ⚠️ Stale frontmatter detected",
            "",
            "These entries are ranked as `open` by their frontmatter but a fix-commit exists on disk. "
            "Either the frontmatter never got flipped when the fix landed, or the migration copied them "
            "across without updating the status. **Do not dispatch a fix for these** — flip the frontmatter "
            "first (`status: fixed-in-<branch>` + `fixed-by-commit: <sha>`), then re-run triage.",
            "",
            "| ID | Status | Path | Evidence |",
            "|---|---|---|---|",
        ]
        for e in stale_entries:
            evidence = ", ".join(f"`{ln[:80]}`" for ln in e["stale_evidence"][:2])
            stale_lines.append(
                f"| {e['id']} | {e['status']} | `{e['path']}` | {evidence} |"
            )
        output = output.rstrip() + "\n" + "\n".join(stale_lines) + "\n"

    print(output)

    if args.out:
        out_path = Path(args.out)
        if not out_path.is_absolute():
            out_path = Path(args.root) / out_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output, encoding="utf-8")
        print(f"\n_saved to `{out_path}`_", file=sys.stderr)

    return 0


if __name__ == "__main__":
    sys.exit(main())