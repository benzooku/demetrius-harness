---
name: stale-frontmatter-retirement-recipe
description: Step-by-step commands + paths for retiring a STALE FW entry flagged by the future-work-triage git-history cross-check. Worked example from the 2026-08-20 FW-051 (Oban cron peer-name) retirement — the exact patches, the git mv, the README updates, the commit author binding, and the re-run to confirm a clean triage. Use when the triage output prints "⚠️ Stale frontmatter detected" or you spot an FW entry whose frontmatter says `status: idea|accepted|discussed` but `git log` shows a fix commit touching the file the body names.
when_to_read: After the future-work-triage Step 3.5 cross-check flags a STALE row and you've decided to retire it (rather than re-dispatch). Pair with `stale-frontmatter-incident.md` for the conceptual root-cause / why-it-bit-us context.
---

# STALE FW entry retirement recipe

The triage cross-check catches the stale frontmatter. You do the
retirement. Five-step recipe, in order. Skipping a step
(e.g. only flipping the frontmatter without `git mv`, or only
moving the file without updating `closed/README.md`) leaves the
backlog in an inconsistent state — the next triage will still
flag it.

## Pre-flight (verify the cross-check is right)

The cross-check already grepped `git log --all --oneline
--grep=<FW-ID>` and verified path overlap. Re-confirm before
touching anything:

```bash
cd <project-root>
fix_sha=$(grep -E '^fixed-by-commit:' ~/vault/blackgem/future-work/<category>/<NN>-<slug>.md | awk '{print $2}')
git show --stat "$fix_sha"
```

The commit subject should be a conventional-commit verb
(`fix`/`feat`/`chore`/`refactor`/`perf`, optionally with a scope
like `fix(bg_core):`). The files-touched list should include the
file path the bug body names as the affected component (e.g. for
FW-051, `apps/bg_core/lib/bg_core/application.ex`).

If either check fails, the cross-check was wrong — DON'T
retire; investigate further. The retirement is reversible (re-open
protocol per `closed/README.md`), but doing it on a false positive
wastes a cycle.

## Step 1 — flip the frontmatter

In `~/vault/blackgem/future-work/<category>/<NN>-<slug>.md`:

```yaml
id: FW-NNN
status: fixed-in-phase/<branch-slug>      # was: idea | accepted | discussed
fixed-by-commit: <full-12-char-sha>       # NEW field
captured: 2026-08-17                      # unchanged
last-seen: 2026-08-17_1453                # unchanged (this is the last
                                           #   time the bug was seen, not
                                           #   the last time someone looked)
source: "testing pass 2026-08-17_1453, ISSUE-011"
severity: major                           # unchanged
related:                                  # unchanged
  - FW-XXX
```

The `status:` value should be the branch prefix, not the full SHA
— grep-friendly. `fixed-by-commit:` is the full SHA for traceability.

## Step 2 — append the `## Resolution` section

In the same file, before `## Run history`, add:

```markdown
## Resolution

**Closed YYYY-MM-DD** via `<sha>` on `<branch>`.
<one-paragraph description of the fix shape — what the commit changed,
  which functions/modules moved, why it works>

<one sentence about regression-lock locations — where the regression
  test lives, what anchor ID it has, what reverting the fix breaks>

Frontmatter stayed `status: <old>` after the <YYYY-MM-DD>
`14-FUTURE-WORK` migration (commit `<migration-sha>`) — the bug was
copied across without flipping the status. Caught by the triage
git-history cross-check on <YYYY-MM-DD> and resolved here.
```

Then update the `## Run history` to add a fix-date entry:

```markdown
## Run history

- `YYYY-MM-DD_HHMM` — NEW — surfaced via <how>.
- `YYYY-MM-DD_HHMM` — FIXED — `<sha>` on `<branch>`.
- `YYYY-MM-DD` — RETIRED — moved from `<category>/` to `closed/`,
  frontmatter flipped, fix-by-commit recorded.
```

## Step 3 — git mv to closed/ with FW-NNN-prefixed filename

```bash
cd <project-root>
# the corpus is its own repo now - the vault, not the app repo
git -C ~/vault/blackgem mv future-work/<category>/<NN>-<slug>.md \
       future-work/closed/FW-NNN-<slug>.md
```

The FW-NNN prefix on the closed/ filename makes `ls closed/` read
as an index. The original `<NN>-<slug>.md` filename (without the
FW-NNN prefix) is the convention in the category folders because
the frontmatter carries the ID; in `closed/` the prefix wins for
greppability.

## Step 4 — update both README indices

### 4a — parent `~/vault/blackgem/future-work/README.md`

Remove the open row (e.g. `| [FW-051](./bugs/08-oban-cron-peer-name-nil.md) | ...`)
and update the count line at the bottom:

```diff
- of retired entries (FW-044, FW-047, FW-049, FW-050 as of 2026-08-20).
+ of retired entries (FW-044, FW-047, FW-049, FW-050, FW-051 as of 2026-08-20).
```

### 4b — `~/vault/blackgem/future-work/closed/README.md`

Append a row to the index table:

```markdown
| [FW-NNN](./FW-NNN-<slug>.md) | <title> | fixed-in | `<branch>` | YYYY-MM-DD | <regression-lock locations>. Frontmatter stayed `<old>` after the corpus migration; triage git-cross-check caught it on YYYY-MM-DD. |
```

## Step 5 — commit + push (with binding author identity)

```bash
cd <project-root>
git config user.name "the user the user"
git config user.email "you@example.com"
git -C ~/vault/blackgem add future-work/
git -C ~/vault/blackgem commit -m "docs(future-work): retire FW-NNN — <one-line description of the fix>

FW-NNN (<title>) was fixed by <short-sha> on <branch> but the
frontmatter stayed \`<old-status>\` after the corpus migration
migration (commit <migration-sha>) copied the bug file across
without flipping the status. Same trap that bit FW-049 (and other
backlog-migration survivors).

- flip status: <old> → fixed-in-phase/<branch>
- record fixed-by-commit: <sha>
- append ## Resolution section with fix shape + regression-lock locations
- git mv to closed/, rename to FW-NNN-<slug>.md
- update parent README index (drop from open, add to closed roster)
- update closed/README.md index with new row

Caught by the future-work-triage git-history cross-check on
YYYY-MM-DD. No source changes; docs only."

# the vault has no origin - the corpus is committed locally
# (push it to the app repo's remote only if you later add one)
```

The corpus lives in the vault's own repo (`~/vault/blackgem`, branch
`main`). It has no `origin` remote, so a retirement is a local commit.
The spine's `last_commit_sha` for the entry still points at the fix
commit in the app repo.

The commit message is intentionally verbose on the why-this-matters
frontmatter-drift bit — the future session that opens `git log
-- <closed-file-path>` should immediately see "this entry was a
stale-frontmatter retire, not a real fix commit on this branch."

## Step 6 — re-run triage to confirm clean output

```bash
cd <project-root>
python3 ~/.hermes/skills/future-work-triage/triage.py --scope all --top 10
```

The output should now have ZERO rows in the
"⚠️ Stale frontmatter detected" warning section. If a STALE row
still appears, either the cross-check missed a fix-commit (more
likely: another commit on a different branch also touches the
file) or your frontmatter flip didn't land. Diff the file
(`git log -p -- <bug-file>`) to check.

## Worked example — FW-051 (2026-08-20)

FW-051 (`Oban.Plugins.Cron` crashes every minute with `No Oban
instance named nil`) was fixed 2026-08-17 by commit `5736ae9`
on `phase/3.10.y-oban-cron-boot`. The fix moved cron plugins
into the Oban child's `plugins:` option so the peer resolved
correctly. Regression locks: 3 ISSUE-011 anchors at
`apps/bg_core/test/bg/regressions/bg_test_310y_test.exs`.

The 2026-08-20 `14-FUTURE-WORK` migration (commit `9da4607`)
copied `bugs/08-oban-cron-peer-name-nil.md` across without
flipping the status. The future-work-triage cross-check on
2026-08-20 caught it as `STALE` with evidence `5736ae9 fix(bg_core):
thread Oban cron plugins via child plugins: option to fix nil-instance
crash` (path overlap on `apps/bg_core/lib/bg_core/application.ex`).

The 5-step recipe ran in ~3 minutes (frontmatter flip + Resolution
section + git mv + 2 README updates + commit + push). The
post-retirement triage re-run produced a clean output (no STALE
rows) and confirmed FW-056 as the new #1.

## Common pitfalls

- **Skip Step 1's pre-flight and trust the cross-check blindly.**
  The script is heuristic (conventional-commit verb + path
  overlap); false positives are rare but possible. Re-confirm
  before retiring.
- **Use `status: fixed` instead of `status: fixed-in-phase/<branch>`.**
  The branch prefix is load-bearing — it lets a future session
  `grep` for `fixed-in-phase/3.10.y` and find every entry closed
  by that branch.
- **Forget to update the count line in the parent README.** The
  parenthetical "(FW-044, FW-047, ...)" is hand-maintained; the
  dispatcher's `task-dispatch` Step 3a grep for closed entries
  doesn't care, but a future session's "what got retired lately"
  scan does.
- **Commit with the wrong author.** For the blackgem_v2 project
  (the user's), the binding is `Your Name <you@example.com>`.
  For other projects, check `.hermes/PROJECT.md` "Bindings"
  section. If you skip `git config user.name`/`user.email`, the
  subagent shell's default identity (often `bg-dev` or
  `task-X-Y`) leaks into the commit, and the user has to rewrite
  history later (per the dispatcher memory note from 2026-08).
- **Don't tick the build-sequence row for a docs-only retire.**
  This isn't a task in `09-BUILD-SEQUENCE.md`; it's bookkeeping
  on the FW backlog itself. The build-sequence ticking happens
  when the actual fix-task commits, not when you retire the
  entry post-hoc.
