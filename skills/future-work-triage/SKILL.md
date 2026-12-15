---
name: future-work-triage
description: Use when the user says "triage the backlog", "what should I work on next", "rank the open issues", "prioritize the future-work folder", "rank the bugs", or asks to work from the most-important item in a future-work folder. Reads FW-NNN entries with YAML frontmatter, factors in severity + dependency position + age + cost, and emits a ranked working-order list. The reference implementation expects `~/vault/blackgem/future-work/` (Blackgem v2 layout) but the algorithm is generic — pass `--path <dir>` to retarget any folder with `FW-NNN.md` entries + a `severity:` / `status:` / `captured:` / `related:` frontmatter schema. Pass `--scope <category>` to restrict to one folder.
version: 1.0.0
metadata:
  hermes:
    tags: [backlog, triage, ranking, planning, future-work, bugs]
---

# Future-Work Triage

Read every FW-NNN entry under `<project-root>/~/vault/blackgem/future-work/`,
factor in severity + dependency position + age + cost estimate, and
emit a **ranked working-order list**. The user picks from the top of the
list; the dispatcher can then dispatch the chosen entry.

Different from `task-dispatch` (which dispatches the *next numbered
task* from `09-BUILD-SEQUENCE.md` and assumes the work is already in
the build sequence). Different from `structured-test-plan-pass` (a
read-only test runner). This skill is for the **scheduling** decision:
*given the open backlog, what do we work on first?*

## When to use

- The user says "triage the backlog", "rank the open issues",
  "what should I work on next", "pick from important to benign"
- The project has a `~/vault/blackgem/future-work/` folder (Blackgem-style)
- The user explicitly wants to "easily work from important to benign"
- Before a Phase start, to surface what should be promoted into the
  build sequence for the upcoming phase

## When NOT to use

- The user wants to dispatch the next numbered task from the build
  sequence (use `task-dispatch`)
- The user wants to fix a specific bug they already named (use
  `task-dispatch` with `do task X.Y`)
- The user wants to run the test pass (use `structured-test-plan-pass`)
- The project has no `~/vault/blackgem/future-work/` folder (the skill is opinionated
  about that structure)

## How a future-work folder is structured

The algorithm assumes the standard FW-folder shape:

```text
~/vault/blackgem/future-work/
├── README.md                  # index of all open entries
├── ux/                        # one folder per category
├── bugs/
├── closed/                    # retired entries — NEVER appear in default triage
│   ├── README.md
│   └── FW-NNN-<slug>.md       # leading FW-NNN in filename so retired entries are grep-friendly
└── <other-categories>/
```

**Critical: `closed/` is the retired-entry home.** A future session's
`ls ~/vault/blackgem/future-work/*/` should ONLY show open work in the
category folders; closed entries are quarantined in `closed/` and
only surface when explicitly requested via `--include-closed` or
`--status all`. This separation is load-bearing — it makes "I fixed
that bug, don't re-fix it" visible at a glance instead of requiring a
`grep` for `fixed-in-*` across every category folder.

**The status lifecycle:**

```text
idea → accepted → promoted-to-task → fixed-in-<branch>
                ↘ rejected
                ↘ regressed-in-<branch>  (re-opened; re-fix in flight)
                ↘ review-blocked        (independent review said no;
                                          findings are inline in the entry;
                                          the branch is parked, unmerged)
```

`review-blocked` is the `blackgem-merge-gate` **cap** state: the fix loop ran
its maximum 4 rounds and the gate still FAILed, so the branch is parked and
the entry is escalated to the user with every round's findings in
`## Review findings`. (A FAIL inside the round cap does NOT set this status —
the dispatcher fixes and re-reviews the delta in the same session; binding
F6.) It is in the default status filter.

### Triage ranks in TWO tiers, not one score

**Tier 0 — unfinished business.** An entry lands here when EITHER:

- its status is `review-blocked` (an independent reviewer rejected it), OR
- its frontmatter names a `review-branch` that has **not been merged** into
  the integration branch (`development` by default; override with
  `--base-branch`).

**Tier 1 — everything else.** Fresh ideas, bugs, features, ranked by the
score (severity + dependency position + age + cost + category).

Tier 0 always outranks tier 1, no matter how severe a tier-1 entry is. A
fresh blocker does **not** jump the queue.

**Why the tier exists rather than a bigger score bonus:** a bonus competes
with severity, and severity is unbounded (a blocker scores 100). Any bonus
below the top severity weight loses to a fresh blocker of the same class —
exactly the wrong outcome. A rejected fix that is *already known broken* has
to be finished before new work starts, because every new feature built on
top of it inherits the unfixed defects the reviewer already found.

**Why the branch check exists rather than trusting the status:** the status
alone is not trustworthy. A fix session can flip `status: review-blocked` to
something else while the branch is still parked and unmerged. The branch is
the ground truth about whether the work actually landed.

### The gate

While any tier-0 entry exists, **no new FW feature or bugfix may be
implemented.** The tier-0 entries are worked first, each in its own fresh
session, and each must clear its own merge gate and land its branch. Fixing
one does not unblock the others — each branch merges separately.

The triage output prints a `## ⛔ Gate: unfinished business` section listing
every tier-0 entry with its finding count, its review branch, and whether
that branch has landed. When that section is present, the "Recommended next
step" is always a tier-0 fix, never a new feature.

The stale-frontmatter cross-check deliberately does NOT flag
`review-blocked` entries. A review-blocked entry legitimately has fix
commits on disk (the attempt that was rejected); those are not proof the
bug is fixed.

**Retirement protocol (when a fix lands):**

1. Flip `status: idea` → `status: fixed-in-<branch>` (full SHA or
   branch prefix; the latter is more grep-friendly).
2. Append a `## Resolution` section describing which commit/task
   closed it + the verify-by-revert evidence if any.
3. **`git mv` the file to `closed/`**, renaming to
   `<FW-NNN>-<slug>.md` so the FW ID leads the filename (a future
   session's `ls closed/` reads naturally as an index).
4. Update the parent README — move the row from the category section
   to the `closed/` section in `closed/README.md`.
5. Do NOT delete the entry. The record is the "why-we-fixed-it"
   trail.

**Re-opening protocol (when a fix regresses):**

1. Edit the file in `closed/` in place — don't move it back and forth.
2. Flip `status: fixed-in-<branch>` → `status: idea` (or
   `status: regressed-in-<branch>` for a new sub-status).
3. Add a `## Re-opened` section at the top of the body with: the new
   branch + commit SHA where the regression appeared + the diff
   between the fix and the regression + the regression-lock test that
   should have caught it but didn't.
4. `git mv` the file back to the category folder (drop the FW-NNN
   prefix from the filename; the ID is in the frontmatter).
5. Update both READMEs (parent + `closed/`).

This keeps the bug's full lifecycle together in one file rather than
scattering it across open/closed bounces.

## Inputs

- `--scope <all|bugs|ux|extensions|api|behaviour|security|performance|devops|observability|docs>` —
  restrict to one category (default: `all`)
- `--top <N>` — limit output to top N entries (default: 20)
- `--base-branch <name>` — the integration branch a `review-branch` is expected
  to land in (default: `development`). An entry whose `review-branch` is not
  merged into it is tier-0 unfinished business and blocks all new work.
- `--status <idea|accepted|discussed|review-blocked|all>` — which statuses to include
  (default: `idea|accepted|discussed|review-blocked` — excludes `fixed-in-*` and
  `rejected`. Pass `all` to see closed entries too — useful for an
  archive sweep or when re-opening a retired entry.)
- `--include-closed` — shortcut for `--status all`; surfaces the
  `closed/` subfolder entries with a `CLOSED` marker in the output
  table so they're visually distinct from open work
- `--path <dir>` — override the FW folder path (default:
  `~/vault/blackgem/future-work/`)
- `--out <file>` — write the output to a file in addition to stdout

## Output

A markdown table sorted by recommended work order:

```markdown
# Future-Work Triage — <scope> — <YYYY-MM-DD>

| Rank | ID | Title | Severity/Impact | Category | Why this ranks here | Path |
|---|---|---|---|---|---|---|
| 1 | FW-056 | No way to create an organization | blocker (high) | bugs | blocks entire first-run UX; touches public LV surface; ~3-day scope | bugs/13-organization-creation.md |
| 2 | FW-049 | Missing csrf-token meta tag → app.js crashes | blocker | bugs | blocks login + register for ALL fresh users; 1-line fix | bugs/06-csrf-token-meta-tag-missing.md |
| ... |
```

The "Why this ranks here" column is one sentence — the model-readable
justification. The "Path" column is the relative path from the FW
folder root (for click-through).

## Workflow

### Step 1 — Inventory

```bash
# Default: every entry under every category folder
ls <project-root>/<fw-folder>/<category>/*.md
```

If `--scope` is set, restrict the `ls` to that subfolder. If
`--status` is set, filter with grep on the frontmatter:

```bash
grep -lE "^status: ($STATUS_PATTERN)" <fw-folder>/<category>/*.md
```

### Step 2 — Parse frontmatter

Every FW entry has YAML frontmatter with at minimum `id`, `status`,
`captured`. Bugs entries add `severity` + optional `related` (linked
FWs) + `last-seen` (most-recent run). Other entries add a free-text
`source` and sometimes a `promoted:` line.

Build an in-memory table:

```python
entry = {
  "id": "FW-NNN",
  "status": "idea | accepted | fixed-in-X | rejected",
  "severity": "blocker | major | minor | cosmetic | nit",  # only bugs/
  "captured": "YYYY-MM-DD",
  "age_days": (today - captured).days,
  "title": "...",                 # from the first # heading
  "category": "ux | bugs | ...",  # from the folder name
  "related": ["FW-XXX", ...],     # from frontmatter
  "path": "<category>/<file>.md",
}
```

### Step 3 — Compute the rank score

For each entry, compute a numeric `score`. Higher = work on first.
The formula:

```text
score = severity_weight
      + dependency_position_bonus
      + age_penalty
      + cost_penalty
      + category_priority
```

| Factor | Value | Notes |
|---|---|---|
| `severity_weight` | `blocker: 100`, `major: 40`, `minor: 10`, `cosmetic: 3`, `nit: 1`, `none: 0` | Only applies to bugs/. For non-bug entries, use the frontmatter `impact:` field if present, else default to 20. |
| `dependency_position_bonus` | +30 per `related: FW-XXX` link pointing at another open entry | Catches "FW-056 blocks FW-052/FW-053/FW-054/FW-055" — those block others rank higher. |
| `age_penalty` | `-1 * age_days / 30` (capped at -10) | Old stale ideas drop; fresh bugs rise. |
| `cost_penalty` | `-cost_days_estimate` if the entry body contains a `**Cost:**` line; else 0 | Reads the existing `Cost: ~N days` line if present, default 0. |
| `category_priority` | `bugs: +15`, `security: +10`, `performance: +5`, others: 0 | User-discovered bugs rank above design-side ideas by default; security ranks above perf. |

Sort descending. The top entry is the recommended first work item.

### Step 3.5 — Git-history cross-check (the stale-frontmatter guard)

**This step is the single most important guard against the most
common incorrect triage result.** The frontmatter `status:` field is
the file's self-report of whether the entry is open. Files lie: a
backlog-migration commit can copy an entry across without flipping
the status field, leaving it `status: idea` even though the code has
been fixed for years on a different branch. The triage then ranks
the already-fixed entry above genuinely open work.

The rule: **never trust the frontmatter alone.** For each entry that
survives the `--status` filter (looks "open"), check git history for
a fix commit. If one exists, mark the entry `STALE` in the output
and surface a "Stale frontmatter detected" warning section.

**The script does NOT auto-fix the frontmatter.** It only flags. The
dispatcher (or the user) flips the status field afterward. This is
deliberate: silent rewrites would mask dispatcher mistakes and make
"why did the rank change" hard to debug. The script stays
read-only; the table footer tells the user what to flip.

**Algorithm (the script's actual implementation):**

For each candidate entry, the script runs two checks:

1. **`git log --all --oneline --grep=<ref>`** for every ticket ID
   mentioned in the bug file (the FW-ID plus any `ISSUE-NNN` /
   `BUG-NNN-N` references in the frontmatter or body — this catches
   fixes that were filed against the OLD issue ID before the
   migration renamed it to FW-NNN).
2. **For each matching commit:** if its subject starts with a
   conventional-commit verb (`fix`/`feat`/`chore`/`refactor`/`perf`,
   optionally with a scope like `fix(bg_web):`) AND the commit
   touches a file path the bug body mentions as the affected
   component, mark the entry `STALE`. The path-overlap check is the
   strongest signal — it ignores docs/migration commits that mention
   the ticket ID but didn't actually fix anything.

**The STALE flag is a heuristic, not proof.** File-path overlap
means the commit touched the file the bug entry references — it
does NOT mean the commit shipped the specific feature the bug entry
claims is missing. A bug entry says "the file lacks
`handle_event("claim_task", ...)`" and a commit modifies that file
for a completely unrelated reason (e.g., the Task 4.8 comments
write UI for `task_live/show.ex`); the cross-check matches, the
flag fires, and the entry is incorrectly demoted. Three Blackgem
entries (FW-052 claim task, FW-053 link task/document, FW-061
report-issue button) sat incorrectly flagged as STALE for months
this way — verified open by grepping for the feature keywords
(`claim`, `linked_docs`, `report_issue`) and finding nothing.

**The dispatcher MUST verify before trusting a STALE flag.** When
the script flags an entry STALE, the dispatcher's retire protocol
should:

1. `git show --stat <fix-commit-sha>` — confirm the path overlap
   the script saw.
2. **`grep` the entry's referenced file(s) for the entry's actual
   feature keywords** (extracted from the `## Bug` /
   `## Expected` / `## Guess at source` sections). If the keywords
   are absent, the STALE flag is a false positive — leave the
   frontmatter alone, treat the entry as open, dispatch the fix.
3. Only flip the frontmatter if the keyword grep confirms the
   feature actually shipped. The cost of a false-positive
   frontmatter flip is shipping-never for another cycle — worse
   than the cost of leaving the entry as `status: idea` for one
   more triage round.

The script could in principle do the keyword grep itself by
parsing the entry body for noun-phrase features, but that requires
natural-language extraction that's brittle across entries. Manual
verification at retire time is cheaper and keeps the script
read-only.

**The script's own footer directive is ADVISORY — override it.**
The triage output tells you "**DO NOT DISPATCH A FIX** — flip the
frontmatter" on a STALE row, and the warning section says "Do not
dispatch a fix for these — flip the frontmatter first". That is a
hard instruction to an irreversible action, but the detector only
matched on file-path overlap — it CANNOT know whether the specific
feature shipped. **Never act on that directive without a keyword
grep first.** On a 5-flag run every single flag was a false
positive, and all 5 were entries the triage had ranked at the top
of the working order; acting on the footer as written would have
closed five genuinely-open bugs permanently.

`scripts/verify-stale-flags.py` does the grep for you. Point it at
the FW folder and the flagged IDs (or at a saved triage output with
`--from-triage`):

```bash
python3 ~/.hermes/skills/future-work-triage/scripts/verify-stale-flags.py \
  --path ~/vault/blackgem/future-work FW-052 FW-061 FW-068
```

It extracts feature keywords from each entry's `## Bug` / `## Expected`
/ `## Guess at source` sections, greps the entry's referenced source
files (then the whole app repo - `--root` defaults to
`~/repos/blackgem_v2`, because the corpus is in the vault but the code
is not), and prints one of: `LIKELY-STALE`
(keyword hit → **verify the actual feature claim before flipping**),
`FALSE-POSITIVE` (keyword absent → still open, dispatch it),
`INCONCLUSIVE` (no keywords extractable → read the entry by hand).
Batch all flagged IDs in ONE invocation — a per-ID round trip is what
made this expensive.

**`LIKELY-STALE` is still a heuristic, not a verdict.** The script's
keyword extraction pulls generic identifiers out of the entry prose —
schema column names (`assignee_user_id`, `organization_id`), common
verbs (`save`, `select`), and feature frames (`fields`, `per`) — and
those exist in the referenced file for reasons unrelated to the
feature the entry is about. On a batch run of seven flagged entries
every row came back `LIKELY-STALE` and every one was a false
positive: the actual missing affordance (a `claim_task` handler, a
`report_issue` button, a `link_doc` block) was absent from the file.
So treat `LIKELY-STALE` as "a grep matched", not "the bug is fixed".
Before flipping, grep the file for the ONE concrete artefact the
entry promises (a handler/event name, a rendered control, a column
that is read) rather than the generic nouns. If that is absent, the
flag is a false positive and the entry is open.

**Read the entry's own `Triage note` before acting on its STALE flag.**
An entry can carry a paragraph naming the exact commits that caused a
false flag, and some entries do exactly that (a "Triage note: flagged
STALE because commits X/Y touched the file when the feature was
introduced, not fixed — treat as a false positive, do NOT flip"
paragraph). Check the body for that before the keyword grep; it is
the cheapest signal in the run.

Output:

- `STALE` table-cell marker on the offending row
- A new "⚠️ Stale frontmatter detected" section at the bottom of the
  output listing every stale entry with the commit evidence
- If the stale entry is also the top-ranked one, the "Recommended
  next step" footer changes from "Dispatch it" to a warning that
  says "don't dispatch, flip the frontmatter first"

**Skip the cross-check only if the user explicitly passes
`--no-stale-warning` / `--no-git-cross-check`** (rare — e.g. a
non-git project, or a repo that's been migrated out of git).

**Real-world example:** Blackgem v2's 2026-08-20 triage ranked
FW-049 (CSRF meta tag) as #1 because the bug file's frontmatter
said `status: idea` even though commit `8f8c261` (2026-08-17, on
`phase/testing-pass-bugfix`) had already fixed it. The fix was
filed against `ISSUE-007/008` and the migration renamed to
`FW-049` without updating the status. The cross-check now catches
this: it greps for both `FW-049` and `ISSUE-007`, finds the fix
commit, checks that the commit touches
`apps/bg_web/lib/bg_web/components/layouts/root.html.heex` (which
the bug body mentions), and flags the entry. The output table
shows `FW-049 ⚠️STALE` and the footer tells the user to flip the
status instead of dispatching. Without the cross-check, the
dispatcher would have spawned a subagent to "fix" an already-fixed
bug — exactly the failure mode this guard prevents.

### Step 4 — Filter and trim

Apply `--status` filter (default: exclude fixed-in-* and rejected).
Apply `--top` cap (default: 20). If `--top` is set, show the top N
*open* entries (not all entries).

After `--top`, the table MUST also include a "Closed (frontmatter
stale)" annex section listing any entries that were demoted by the
Step 3.5 cross-check, so the user can see what the script healed
and confirm the rewrite.

### Step 5 — Format output

The output table columns:

| Rank | ID | Title | Severity/Impact | Category | Why this ranks here | Path |

- **Rank** — 1-based position in the sorted list
- **ID** — `FW-NNN` (the FW ID is the join key)
- **Title** — from the first `#` heading in the entry body
| **Severity/Impact** — for bugs/ entries: `severity`; for design
  entries: a one-line impact summary from the `## Why` or `## What`
  section if present, else `medium`. For entries in `closed/`, the
  cell shows `CLOSED (status)` so a future session can tell at a
  glance which side of the fence the entry is on.
- **Category** — the folder name (`ux`, `bugs`, `extensions`, etc.),
  or `closed` for entries in the retired subfolder.
- **Why this ranks here** — one sentence combining the top 2-3 factors
  from Step 3. The model-readable justification.
- **Path** — relative path from the FW folder root, for click-through

### Step 6 — Offer the next step

After printing the table, print a footer:

```markdown
---

## Recommended next step

The top entry is **FW-NNN** — <title>. Three options:

1. **Dispatch it.** I'll run `task-dispatch` to spin up a subagent on this entry. Pass any extra context (deadline, scope tweak) and I'll fold it into the dispatch prompt.
2. **Promote + dispatch.** If FW-NNN is currently `idea`, flip it to `accepted`, append a row to `design/v2/09-BUILD-SEQUENCE.md` for the upcoming phase, then dispatch the new task row.
3. **Defer.** If you want to skip past it (maybe a Phase 5 dependency not yet met), tell me why and I'll add a `deferred: <phase-or-reason>` line to the entry.

Tell me which, or pass `--out <file>` to save this triage to
`.hermes/plans/<date>_triage-output.md` and pick later.
```

### Step 7 — Save the output (if `--out`)

If the user passed `--out <file>`, write the same table + footer to
`<file>` and confirm the path. Default output filename if not given:
`.hermes/plans/<YYYY-MM-DD>_triage-output.md`. This file is the
input the dispatcher will reference when the user picks an entry to
dispatch.

## Ranking order inside a tier (the user's standing priority)

Within a tier, the order is **broken features first, then bugs and bad
features, then new features**. Minor bugs are worked only when nothing
else is left. This is a standing preference, not a per-session call, and
it outranks the numeric score when the two disagree.

A feature that is *present but broken* outranks a fresh idea of any
severity, because a broken surface is a live defect users already hit.
The score's `severity_weight` still decides among entries of the same
class. Where the score would put a `minor` bug above a broken feature,
follow the priority order and say why in the "Why this ranks here"
column.

### Short entries for non-blocking findings (quick capture)

A `minor`/`nit` review finding or a real issue spotted in code while doing an
unrelated task gets a SHORT entry immediately — do not bury it in another
entry's Resolution. Shape: frontmatter (`id`, `status: idea`, `captured`,
`source`, `severity`, `related`) + one sentence naming the file:line and what
is wrong + one `**Fix:**` line. No repro, no cost, no alternatives. File it in
`bugs/` if it is a defect in shipped code, else its own category. This is
binding E9 in the blackgem repo; see `references/authoring-playbook.md`.

## Pitfalls

- **A triage run's own answer is not stable across flags, so never quote a stale-table count from memory.** The stale-frontmatter detector's output changes with `--root` and gets truncated by `--top`, so two runs minutes apart can report different row counts for the same corpus. When a count matters, re-run with a generous `--top` and the same `--root` you intend to act on, and quote the number from that run.
- **The stale-frontmatter footer directive is advisory, and on a clean corpus every row is a false positive.** The detector matches on file-path overlap, so it flags an entry whenever a commit touched the file the entry names, regardless of whether that commit shipped the entry's feature. Verify each flagged ID with `scripts/verify-stale-flags.py` in ONE batched invocation before flipping any frontmatter: a wrong flip closes a genuinely open bug permanently. Batch them — a per-ID round trip is what makes this expensive.
- **Don't dispatch directly from this skill.** This skill ranks; the
  `task-dispatch` skill dispatches. They're two steps. Some users
  will want to pick + dispatch in one shot (use the
  `dispatcher-absorbs-closeout` pattern), but the default is two
  steps so the user can sanity-check the rank.
- **The score is a hint, not gospel.** The factor weights above are
  tuned for Blackgem v2 (bugs-heavy, security-sensitive). For other
  projects, tweak the `category_priority` table at the top of
  Step 3. The score matters less than the rank order being
  defensible — the "Why this ranks here" column is what the user
  reads.
- **Frontmatter drift is real.** Some entries have `status: idea`,
  some `status: accepted`, some `status: fixed-in-phase/X-Y-slug`.
  Grep needs to handle all of them. `grep -lE '^status: (idea|
  accepted|discussed)'` is the default filter — extend if a project
  adds new statuses.
- **The script flags stale frontmatter but does NOT auto-fix it.**
  Step 3.5 mutates the output table only — it never rewrites the bug
  file. The dispatcher (or the user) flips `status: idea|accepted|discussed`
  → `status: fixed-in-<branch>` by hand after seeing the STALE row +
  the "⚠️ Stale frontmatter detected" warning section. This is
  deliberate: silent rewrites would mask dispatcher mistakes and make
  "why did the rank change?" hard to debug. The script's exit code is
  still 0; the stale entry stays in the output (with the STALE
  marker) so the user can see what the script flagged and confirm
  the demotion is correct before flipping the field.
- **Retire stale entries BEFORE dispatching the top-ranked one.** The
  Step 6 "Recommended next step" footer says to dispatch FW-NNN —
  but if the warning section lists STALE entries, the retirement is a
  prerequisite, not a parallel step. **However: a STALE row is a
  heuristic match, not a confirmed fix — see Step 3.5 above.** Before
  retiring, re-confirm the actual feature shipped by grepping the
  referenced file(s) for the entry's feature keywords from
  `## Bug` / `## Expected` / `## Guess at source`. If the keywords
  are absent, the STALE row is a false positive — do NOT retire,
  dispatch the actual fix instead. Recipe per *confirmed* STALE row:
  (1) re-confirm the path-overlap with `git show --stat <fix-commit-sha>`
  + the feature-keyword grep — Step 3.5 already proved the path match
  but the grep costs nothing; (2) flip frontmatter to
  `status: fixed-in-<branch>` + `fixed-by-commit: <sha>` and append
  a `## Resolution` section describing the fix shape + regression-lock
  locations; (3) `git mv` to `closed/` with the FW-NNN-prefixed
  filename; (4) update parent `README.md` (drop row from open index)
  and `closed/README.md` (append row to retired index); (5) commit
  under the project's binding author identity and push. **Then** re-run
  the triage to confirm a clean (no STALE) output and only then spawn
  the subagent. Skipping this and dispatching on a dirty triage means
  the next dispatcher sees the same stale entries, spends the same
  cycles cross-checking them, and loses confidence in the triage
  output as a whole. The 2026-08-20 session retired FW-051 (Oban.Plugins.Cron
  peer-name, fix landed 2026-08-17 in commit `5736ae9`) on this exact
  path — same trap that bit FW-049 the day before, both surfaced by
  the future-work backlog migration copying entries across without
  flipping their `status` field.
- **For very large backlogs (>200 entries), the score isn't enough.**
  If a project accumulates hundreds of FW entries, add a
  `--category-stats` mode that prints per-category counts and a
  `--random-sample 10` mode to spot-check the rank.
- **The dispatcher skill is a backstop, not a fix.** The `task-dispatch`
  skill has a Step 4a "Guard against re-dispatching closed work" that
  checks the entry's `status:` field before spawning a subagent.
  That's the dispatcher's last-line-of-defense against this skill's
  stale-frontmatter footgun — but it only fires when the user
  explicitly tells the dispatcher to dispatch a specific entry. A
  triage-driven top-of-list (Step 3a of `task-dispatch` →
  `hermes skill run future-work-triage`) does NOT route through
  Step 4a. The right fix is Step 3.5 here: catch the stale entry
  at ranking time, demote it, surface the demotion to the user.
  The dispatcher's Step 4a stays as a backstop.
- **Don't trust the FW folder for "what's been promised to users."**
  The FW folder is the team's working backlog. Customer-facing
  commitments live in `docs/promises/`, `CHANGELOG.md`, or wherever
  the project keeps those. Cross-reference those if the user asks
  for "what we promised for the v1.0 launch".

## Verification

The first time you run this skill end-to-end on a real project,
verify:

1. The `--scope all` run produces a table covering every open FW entry.
2. The `--scope bugs` run produces a table covering only the bugs/
   folder entries (with severity populated).
3. The `--top 5` cap limits the output to 5 rows.
4. The "Why this ranks here" column is non-empty and meaningful for
   every row.
5. The "Recommended next step" footer names the top entry and the
   three options.
6. The output is also written to `.hermes/plans/<date>_triage-output.md`
   when `--out` is passed (and the file is readable).

If any of these fail, fix the skill before running it again
unsupervised.

## Related

- `task-dispatch` — dispatcher for the *next numbered task* from the
  build sequence. Use this when the user picks an entry from the
  triage output.
- `structured-test-plan-pass` — read-only test runner. Use when the
  user wants to *find* bugs, not rank them.
- `code-review-verdict` — read-only code review. Use when the user
  wants to evaluate a PR, not a backlog entry.
- `diagnose` — disciplined diagnosis loop for hard bugs. Use when the
  user is *fixing* a specific bug, not triaging.

## Support files

- `templates/FW-entry.template.md` — copy-paste starter for new FW
  entries. Frontmatter field reference + body-section conventions.
- `references/authoring-playbook.md` — quick-reference playbook for
  filing new entries: which category to pick, how to dedupe across
  sources, how to capture cost in the body, how to cross-link
  aggressively, and how to do status transitions cleanly. Read this
  before creating a new FW entry.
- `references/stale-frontmatter-incident.md` — the 2026-08-20
  incident notes (FW-049 mis-ranked as #1 by the triager after a
  backlog-migration commit copy-pasted the file without flipping
  the status). The conceptual root-cause + how the cross-check
  was added.
- `references/stale-frontmatter-retirement-recipe.md` —
  copy-pasteable 5-step recipe for retiring a STALE entry the
  cross-check flags: frontmatter flip + Resolution section +
  git mv + 2 README updates + commit-with-binding-author +
  re-run-triage to confirm clean output. Worked example from
  the 2026-08-20 FW-051 retirement.
- `scripts/verify-stale-flags.py` — read-only probe that turns a
  STALE flag into a verdict (`LIKELY-STALE` / `FALSE-POSITIVE` /
  `INCONCLUSIVE`) by grepping the entry's feature keywords against
  the referenced source files and the repo. Run it on every flagged
  ID before acting on the script's footer directive.