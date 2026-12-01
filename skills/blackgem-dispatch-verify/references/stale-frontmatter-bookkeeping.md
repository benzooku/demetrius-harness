# Stale-frontmatter bookkeeping recipe

When `future-work-triage --scope all --top N` (or `--scope bugs --top N`)
flags an entry as `⚠️ STALE` in the bottom section, that means the entry's
frontmatter still says `status: idea|accepted|discussed` but a fix-commit
exists on disk in some branch. Future triage runs will keep ranking this
entry as top work until the frontmatter is flipped and the file is moved
to `closed/`.

**Don't defer to a follow-up.** The bookkeeping is cheap, and the alternative
is that the next dispatch lands on a fake "fix the top issue" task that
turns out to already be fixed.

## Recipe

For each stale entry flagged by triage:

```bash
cd ~/repos/blackgem_v2

# 1. Read the entry to see the current frontmatter shape
entry="~/vault/blackgem/future-work/${category}/${file}.md"
cat "$entry" | head -20

# 2. Locate the fix-commit(s) per the triage's evidence column
#    (triage already cites the commit subject, e.g. "1a09772 feat(docker):
#    bg_api service + SKIP_MIGRATE entrypoint flag (FW-046)")
git log --all --oneline --grep="FW-XXX" | head -5

# 3. Edit the frontmatter:
#    - status: idea|accepted → status: fixed-in-<branch-name>
#    - add: fixed-by-commit: <sha>   (use the canonical close-out SHA on origin)
#    - update last-seen if applicable
# 4. git mv the file from category/ to closed/, renaming to use the canonical
#    FW-NNN-slug.md form (look at closed/ siblings for the convention)
git mv "$entry" "~/vault/blackgem/future-work/closed/${fw_id}-slug.md"

# 5. Update the README index:
#    - Remove the entry's row from ~/vault/blackgem/future-work/<category>/README.md
#    - Add a row to ~/vault/blackgem/future-work/closed/README.md matching the
#      sibling row shape (read closed/README.md first to see the columns)

# 6. Commit + push the bookkeeping as its own commit (NOT amended into the
#    original fix commit):
git add ~/vault/blackgem/future-work/closed/ ~/vault/blackgem/future-work/<category>/README.md
git commit -m "docs(v2): retire FW-XXX — fix landed via <branch> @ <sha>"
git push origin <branch>
```

## When NOT to do this

- The triage's "Evidence" column cites a commit on a branch you don't yet
  have. Fetch first:
  `git fetch origin <branch>` then re-check `git log origin/<branch> --oneline`.
- The commit is on a `phase/*` branch that hasn't been merged. If the fix
  is sitting in a feature branch that's not yet on main, the entry IS still
  open — leave the frontmatter alone, just note the branch in `## Suggested fix`.
- The fix-commit was reverted by a later commit on the same branch. Re-grep
  the source code to confirm the fix is still live; if not, the entry is
  legitimately re-open.

## Currently stale (2026-08-21)

| ID | Status | Should be | Evidence |
|---|---|---|---|
| FW-046 | accepted | fixed-in-phase/4.7-fw-046-bg-api-service | 1a09772 |
| FW-052 | idea | fixed-in-phase/4.8-fw-054-task-comments | 27b10df |
| FW-053 | idea | fixed-in-phase/4.8-fw-054-task-comments | 27b10df |

These should be flipped as part of the **next close-out** that touches the
relevant closed/ folder, not as standalone bookkeeping tasks. The cost is
small enough to fold in.

## Why the bookkeeping got behind

The pattern (per the 2026-08-20 triage close-out): when a sibling subagent
applies a fix on a sibling branch (e.g. FW-054 in branch `phase/4.8-…`
incidentally fixed FW-052 + FW-053), the fix branch's docs(v2) commit
covers the **primary** FW entry but doesn't always sweep the sibling
entries' frontmatter. The dispatcher absorbs the uncommitted status flip
on return — this is the "sibling-fix pattern" referenced in `task-dispatch`
Step 4a. The cost is ~10 minutes per stale entry; the alternative is
"highest-priority bug" being a ghost.

See `task-dispatch/SKILL.md` § "The sibling-fix pattern" for the canonical
recipe.