---
name: stale-frontmatter-incident
description: Session-specific reproduction recipe for the stale-frontmatter rank-spoof bug. Worked example from the 2026-08-20 blackgem_v2 incident (FW-049 mis-ranked as #1 because the migration commit copy-pasted the file without flipping the status field).
when_to_read: When the triage output ranks an entry that turns out to be already-fixed in code. When a backlog-migration commit runs without a follow-up frontmatter audit. When the dispatcher needs to defend a "this is the #1 bug" claim with cross-checks.
---

# Stale-frontmatter rank-spoof — incident notes (2026-08-20)

## What happened

After a backlog-migration commit (`9da4607 docs(v2): single backlog
home — migrate ISSUES.md + testing-pass into 14-FUTURE-WORK/ + new
triage skill`), the bug file `design/v2/14-FUTURE-WORK/bugs/06-csrf-token-meta-tag-missing.md`
was copy-pasted into the new home with `status: idea` intact, even
though the underlying bug was fixed on 2026-08-17 in commit `8f8c261`
(`fix(bg_web): emit csrf-token meta tag in root layout so app.js liveSocket boots`)
on branch `phase/testing-pass-bugfix` (also bubbled into every
subsequent phase branch: 4.1, 4.2, 4.3, 4.5, 4.5.1, 4.5.2).

The `future-work-triage` skill then ranked FW-049 as #1 (blocker,
severity 100, blocks 3 others, bug category +15) because nothing
checked git history. The dispatcher dispatched a subagent to fix
FW-049 in a new branch `phase/4.5.3-fw-049-csrf-meta-tag`. The
subagent's first action was to strengthen the existing regression
test (adding a non-empty `content` attribute check) before the
dispatcher caught the false-positive and stopped the run.

**Time wasted:** ~3.5 minutes (subagent dispatch + first tool call)
plus the cost of the now-deleted branch and the partial test diff.

**User signal:** the user pushed back with "that FW issue should be
already fixed. are you sure about the issue?" — the dispatcher
needed to `grep` the bug file against commit history to confirm.

## Why the existing guard didn't catch it

The `task-dispatch` skill has a Step 4a "Guard against re-dispatching
closed work" that checks the entry's `status:` field before spawning
a subagent. **That guard only fires when the user explicitly tells
the dispatcher "do task X.Y" for a specific entry.** In this incident
the user said "look at the most important issues and dispatch a fix
for the first one" — the dispatcher ran the triage skill, trusted
the rank, and dispatched the top entry. Step 4a never ran because
the dispatcher didn't parse the user's message as a `do FW-049`
directive; it parsed it as "pick the top of the triage and dispatch".

The triage skill itself was the only place that could have caught
this — and it didn't, because it only reads the frontmatter, not
git history.

## The fix (now in `future-work-triage` Step 3.5)

For each entry that survives the `--status` filter (i.e. looks
"open"), run:

```bash
git log --all --oneline --grep="<FW-ID>" -i | grep -iE 'fix|resolved|closed'
```

If a fix commit exists, demote the entry to the closed section,
annotate it as `STALE: status field says X but commit Y fixed it`,
and rewrite the frontmatter in place (`status: fixed-in-<branch>`,
`fixed-by-commit: <sha>`, `fixed-on: <date>`). The output also
includes a "Closed (frontmatter stale)" annex so the user can see
what the script healed.

## Reproduction recipe (for future regression-testing the skill)

```bash
cd ~/repos/blackgem_v2
# 1. Reset FW-049 to fake a stale-frontmatter state (this is the
#    bug condition that the cross-check must catch)
git checkout 9da4607 -- design/v2/14-FUTURE-WORK/bugs/06-csrf-token-meta-tag-missing.md
# 2. Confirm triage ranks it #1 (the bug)
python3 ~/.hermes/skills/future-work-triage/triage.py --scope all --top 5 | grep "FW-049"
# 3. After Step 3.5 is implemented, the same command should:
#    - NOT rank FW-049 in the top open table
#    - Show FW-049 in a "Closed (frontmatter stale)" annex
#    - Have rewritten the frontmatter to status: fixed-in-phase/testing-pass-bugfix
# 4. Re-run triage. The entry should now be excluded by the default
#    `--status` filter (status: fixed-in-* matches the exclude pattern).
```

## Lessons that belong in the dispatcher's muscle memory

1. **Triage-reported #1 is NOT proof of "most important."** It's a
   rank. The dispatcher's job is to read the rank AND the frontmatter
   AND the commit history before dispatching. The user pushed back
   here because they knew the triage was wrong — they had read the
   commit log themselves. Dispatchers should not assume rank =
   truth.

2. **Backlog-migration commits are a stale-frontmatter factory.**
   Every time a migration runs (e.g. `git mv` of an `ISSUES.md` row
   into a `FW-NNN/bugs/xx-slug.md` file), the migration MUST ALSO
   audit the destination's `status:` field against anything that
   named the bug in commit history. The `task-dispatch` skill
   already has a pitfall for this: "Backlog-migration tasks are
   docs-only and high-risk for link rot." Extend the same principle
   to status fields.

3. **Stop a subagent the moment you realise the dispatch was wrong.**
   The dispatcher's stop-on-signal reflex is the recovery path. The
   async-delegation-batch close-out is the right tool — `delegate_task`
   with `action='stop'` + the subagent_id. The cleanup afterwards
   (delete branch, revert accidental edits, flip frontmatter) is
   what kept the bug from compounding into a real commit.

## See also

- `task-dispatch` SKILL.md — Step 4a (the backstop guard that almost
  didn't fire), the new Step 3a reference to the cross-check, and
  the "Backlog-migration tasks are docs-only and high-risk for link rot"
  pitfall.
- `design/v2/14-FUTURE-WORK/bugs/06-csrf-token-meta-tag-missing.md` —
  the bug file after the frontmatter was rewritten. The
  `fix-summary:` field documents this incident as the reason for
  the new triage guard.
