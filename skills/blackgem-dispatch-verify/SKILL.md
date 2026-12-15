---
name: blackgem-dispatch-verify
description: Dispatch + verify blackgem task subagent returns. Use after.
version: 1.1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [dispatch, verification, blackgem, elixir, phoenix, release]
    related_skills: [task-dispatch, blackgem-merge-gate, future-work-triage, dispatcher-absorbs-closeout]
---

# blackgem-dispatch-verify

## When to use

Load this when working on `~/repos/blackgem_v2` and any of
these is true:

- You are about to dispatch a subagent for a numbered Task or an
  FW-NNN entry, and you need the prompt shape, the branch-cutting
  rules, and the commit-identity binding.
- A subagent has returned and you must verify its evidence before
  ticking anything — the verification ladder below is the contract.
- You are folding a phase branch into `development` (the ladder's
  steps 6-7, plus the merge gate).
- You are doing a close-out chore: ticking the build-sequence row,
  appending the DATA-MODEL deviation bullet, or retiring an FW entry
  to `closed/`.
- You are preparing the v2.0.0 release half (see
  `references/release-half.md`).

Do NOT load for the merge review itself (that is `blackgem-merge-gate`),
or for picking which task comes next (that is `task-dispatch`).

The working protocol for dispatching a numbered task on the Blackgem Suite v2
Phoenix umbrella project (`~/repos/blackgem_v2`) and verifying the
return. Born from Task 3.1 (deleg_9234f7e4) + Task 3.1 follow-up (deleg_e4e18c40)
+ Task 3.2 (deleg_ec095705).

## Pre-dispatch

1. Read `.hermes/PROJECT.md` spine → identify `current_task` + `next_task`.
2. Write the per-task plan file to `.hermes/plans/<date>_task-X-Y.md`. **This is
   the real scope**; the subagent prompt is just orientation.
3. Cut the branch from `development` (the integration branch per the
   2026-10-10 branch strategy change — the user Discord: "Make a new branch
   named development, merge all the pending branches into that. From now on
   you will create new branches from the development branch."). The sequence:
   `git checkout development && git pull --ff-only origin development && git checkout -b phase/X.Y-<slug>`.
   Push to origin FIRST (binding rule corrected from Task 3.1 which stayed
   local-only). For pre-2026-10-10 tasks still mid-flight on
   `phase/<X.Y-1>-<slug>` (none should exist after the `development` fold,
   but check `git branch --list 'phase/<X.Y-1>-*'`), cut from that branch
   instead.
   **Exception — a review-blocked fix round.** When the spine's `next_task`
   names the parked `phase/...` branch and its findings, the fix round runs
   IN PLACE on that branch: confirm it is still conflict-free against
   `development`, do not cut a new branch, and the child pushes only that
   branch at the end (never `development`, never a merge).
3b. **Commit the plan file on the branch and push it BEFORE dispatching.**
   An untracked plan file exists only in the working tree: origin, the
   reviewer and the next session cannot see the spec the worker followed.
   `git add .hermes/plans/<date>_task-X-Y-<slug>.md && git commit -m "docs(plan): Task X.Y — <title>" && git push -u origin phase/X.Y-<slug>`
   (commit message ends `Assisted by an AI assistant.`). This becomes commit
   1 of the branch; the implementation commits stack on top of it.
4. Lock author identity in the subagent prompt:
   `git config user.name "the user the user" && git config user.email "you@example.com"`
   verify with `git log --pretty=format:'%an <%ae>'`.

## Subagent prompt (orientation, NOT scope)

3-5 KB. Structure:
- Project context (stack locked at Elixir 1.19.5-otp-28, Phoenix 1.8.6, Ecto 3.13)
- Current task ID + plan file path (do NOT re-derive scope)
- Design-doc read order (2-3 slices max)
- Branch + identity commands
- Skills to load (per `design/v2/10-AI-CODING-GUIDE.md` matrix)
- Binding subset of rules
- Deliverable list (verbatim from plan file)
- Reporting format

## On return — verify BEFORE ticking

**Do NOT trust the subagent's `mix precommit`.** Re-run it yourself. The spine
binding documents this from Task 2.3 — the subagent has twice now left
production-code fixes uncommitted.

The verification ladder:
0. **Export the toolchain PATH first.** `mix` is not on the bare PATH on
   this host (asdf-shimmed). Prefix every `mix` call with
   `export PATH="$HOME/.asdf/shims:$HOME/.asdf/bin:$PATH"`. The same
   prefix must appear in the subagent dispatch prompt, or the subagent
   burns tool calls rediscovering the gap. Confirm with
   `command -v mix` before assuming the gate can run.
1. `git status` — confirm everything is committed (subagent should NOT leave
   uncommitted work; if it did, pick it up and commit yourself).
2. `mix precommit` (foreground, generous timeout) — must be GREEN.
2b. **Run `~/.hermes/bin/wiki-stale` on the branch and re-point whatever moved.** The plan's close-out step should name the wiki refresh, but the child often still leaves it stale — one inserted comment block moves every citation below it (a 12-line comment in `authz.ex` left 13 stale citations in `docs/code-wiki`). Always re-run the checker yourself; a child that reports "nothing left" will still have left the wiki stale. Re-point the lines (and any wiki sentence whose described behaviour the change altered — see `blackgem-merge-gate` Step 2a) in a `docs(wiki):` commit before the reviewer is dispatched, or the reviewer spends its budget on doc-hygiene findings the checkers own.
3. `git log --oneline phase/<X.Y>-<slug> ^phase/<X.Y-1>-<slug>` — count commits,
   confirm 4-6 atomic commits by the user the user.
4. Verify-by-revert on the contract test's anchors:
   - Revert the fix → targeted test → MUST go RED.
   - Restore → targeted test → MUST be GREEN.
   - **Run the revert in a DETACHED WORKTREE when a subagent is still
     running on the branch.** The child's working tree, branch, and HEAD
     must not move while you verify. `git worktree add --detach
     <scratch-dir> <sha>` pins the verification to the exact artifact
     that was pushed; symlink `deps/` in (it is gitignored, so a fresh
     worktree has none and every `mix` call fails with "the dependency
     is not available"). Stage explicit paths there — the `deps` symlink
     is NOT covered by the trailing-slash ignore rule, so `git add -A`
     would commit a symlink to an absolute path.
   - **Partition the test database when anything else is running tests.**
     `config/test.exs` builds the DB name as
     `"blackgem_v2_test#{System.get_env("MIX_TEST_PARTITION")}"` — one
     shared database for the whole host. A dispatcher run and a
     concurrently-running subagent therefore hit the SAME database and
     the SAME tables, so one side's uncommitted rows are visible to the
     other's assertions. The symptom is a single unexplained failure
     that vanishes when the concurrent run stops — i.e. a FLAKE that is
     actually cross-contamination, not a code regression. Run the
     dispatcher's verification with `MIX_TEST_PARTITION=_verify` to
     get a separate database. **Do not report a flaky failure to the
     user before ruling this out** — a "1 failure" that no seed
     reproduces is the fingerprint of the collision, not of the code.
5. `git push origin phase/<X.Y>-<slug>` — confirm the push landed.

6. **Run the merge gate** (`blackgem-merge-gate`) — independent review
   before the fold. PASS -> continue. FAIL -> findings into the FW
   entry, branch parked, nothing merged. **On FAIL this session
   stops** — the dispatcher that worked on the code does not fix the
   findings. See `task-dispatch` Step 7b.

   Give the reviewer a budget in the dispatch goal (roughly 90 tool
   calls / 45 minutes) and the environment rules it needs: a
   per-reviewer `MIX_TEST_PARTITION`, "run the full gate ONCE", and
   "probe files never go inside `apps/*/test/`". An unbounded reviewer
   does not finish — the Task 6.2 reviewers ran 107 minutes and 479
   tool calls between them and both died on a provider 429 with no
   verdict.

7. **Fold into `development`** (only after a PASS):

```bash
git checkout development
git pull --ff-only origin development
git merge --no-ff phase/<X.Y>-<slug> \
  -m "merge: fold phase/<X.Y>-<slug> into development" \
  -m "Source-of-truth close-out SHA: <sha> (N commits by Your Name <you@example.com>).
mix precommit --seed 0 GREEN at <passed>/<failed>.
Independent review: PASS (N reviewer(s), 0 blocking findings)."

# Post-merge gate — the merge itself can break what the branch had green.
export PATH="$HOME/.asdf/shims:$HOME/.asdf/bin:$PATH"
mix precommit --seed 0 2>&1 | tail -10
echo "exit: $?"

git push origin development
git push origin phase/<X.Y>-<slug>
```

If the post-merge gate is RED, the merge introduced a regression:
`git reset --hard <pre-merge-sha-on-development>` (nothing pushed yet),
then treat it as a review FAIL and file it as a MERGE finding.

**Also confirm the source actually changed the way the summary claims.**
A feature claim is cheap to assert and expensive to fake: a subagent
that reports "the plaintext selector is removed" but leaves the
`bg_select` in the file passes every test in step 2 if the test does
not assert on it. Spot-check the literal thing the task was about
(`grep -c 'bg_select' <the LV file>` → 0 for a removal task;
`search_files` with `target='files'` for a new module on an addition
task) alongside the test run. The gate proves the suite is green, not
that the feature shipped.

- **The spine's Current state block must still parse as YAML** after
   the close-out write. The blackgem spine shipped for months with a
   state block that NO parser could read (a field value in backticks
   instead of double quotes, plus a close-out block pasted into the
   fence without its `#` comment prefix). Nothing in the dispatcher
   path parses it — the fields are read by regex — so a broken block
   silently serves stale numbers to the next dispatcher. Check with
   `yaml.safe_load` on the fenced block (recipe in `task-dispatch`'s
   Pitfalls) and confirm each state key appears exactly once via
   `grep -c`.

- **A review write-back also touches CONTEXT.md.** The spine's state
   block and the `.hermes/CONTEXT.md` section about the same review are
   two surfaces for one fact. Updating only the spine leaves CONTEXT.md
   asserting something the entry contradicts, and CONTEXT.md is what the
   next session reads for the project's memory. Find the section by
   heading (`### 3.2 <task> review round`), replace the whole section,
   and keep the count identical to the entry's heading count.

- **A spine write-back can breach the spine's byte budget.** The spine
   has a hard size cap (F6 in `spine-lint`, 12 KiB). A write-back that
   carries more findings than the one it replaces grows the prose, and
   the lint then fails on SIZE while every count is correct. Write the
   entry first, size the spine prose to fit, and trim the fields that
   are pure history (`working_tree`, `last_hotfix`) rather than the
   fields that carry the count.

## Where a durable fact belongs

The `memory` tool is for facts that hold in EVERY session regardless of
task. A fact about THIS repo's build, its probe shapes, its gate
mechanics is not that — it belongs in the repo's own context files, and
those files are versioned, reviewable, and travel with the code.

So when a session learns something non-obvious about this repo, write it
to `.hermes/CONTEXT.md` (how things work) or `.hermes/BINDINGS.md` (rules
that have already bitten) in the same change that learned it. That is a
better home than global memory even when the memory tool is available:
the fact is scoped, diffable, and checked by `spine-lint`.

Corollary: if the `memory` tool rejects or locks a write, that is not a
blocker for the session. The project-specific fact has a better home
already, and the global-memory version would have been the wrong place
for it anyway. Note it in the repo file and move on — do not spend
attempts re-shaping an unrelated global entry to make room for a
project-scoped fact.

## The release half (Task 4.6.x) — two one-way doors

The v2.0.0 release half (GH Actions cosign workflow + `CHANGELOG.md` +
the GHCR path fix) is NOT a normal close-out: cutting the tag and
pushing to the registry are irreversible, and the spine marks it
"pending the user's call". Prepare and verify everything; leave the tag
and the push to him.

The full recipe — what already exists (don't rebuild it), the GHCR
path verification that caught a non-existent org, the compose vs
registry-path distinction, the `INSTALL.md` test pin, the
worktree pattern for working a second branch while a subagent holds
the first, and the CHANGELOG claim-verification checklist — is in
`references/release-half.md`.

**The one that bites hardest:** three files disagreed about the GHCR
image path and the most-repeated one pointed at a GitHub org that
does not exist (`api.github.com/orgs/<org>` -> 404 while the owner is
a `User`). A release workflow written against that path fails only
after the tag is cut. Verify the target exists before writing the
workflow that pushes to it.

## Close-out amend pattern (binding)

The spine's `last_commit_sha` always lags one amend behind the actual HEAD —
this is accepted per the precedent set by Task 2.3/2.4/3.1. The flow:

1. Commit close-out: tick row, deviation bullet, spine update → SHA X.
2. Amend the close-out commit to record the FINAL SHA in the spine:
   `git add .hermes/PROJECT.md && git commit --amend --no-edit` → SHA Y.
3. Accept that the recorded SHA points at the previous amend (X), not the
   current HEAD (Y). The spine's `working_tree: clean` line documents the
   absorb pattern.

Don't loop. One amend is the precedent.

### The cascade variant — when 2 amends are correct (Task 4.9 precedent)

A single amend assumes the subagent's first docs(v2) commit references a SHA
that exists on the branch at commit time. That assumption breaks when the
subagent's docs(v2) commit includes its **own self-reference** — e.g. the
subagent writes `fixed-by-commit: pending-amend` then amends, or the docs(v2)
commit references the row's "Source-of-truth commit" with a SHA that only exists
once the amend lands. The cascade shape (verified Task 4.9, FW-048):

1. Subagent commits `71b2778` (docs(v2)) with `fixed-by-commit: pending-amend`
   placeholder + `Source-of-truth commit: 71b2778` self-reference. Branch has
   3 commits on origin.
2. Subagent amends `71b2778` to fill in the placeholder with the real SHA:
   `de0d805`. Branch is fast-forwardable, push as normal.
3. Dispatcher reads the close-out brief, notices `Source-of-truth commit:
   de0d805` and `fixed-by-commit: de0d805` reference the pre-amend SHA, not
   the canonical HEAD. Dispatcher amends once more to record the FINAL SHA:
   `a544099`. Force-push with `--force-with-lease`.

This is a **1-amend subagent + 1-amend dispatcher** cascade. Don't loop after
the dispatcher's amend. The spine records the FINAL HEAD; the row's
`Source-of-truth commit` records the source-fix SHA; both are correct.

**Detecting the cascade before you tick the spine:**

```bash
# After the subagent's final push:
git log origin/phase/<X.Y>-<slug> --pretty=format:'%h %s' -3
# Look for: docs(v2) commit + check if its body references an earlier SHA
# in this branch's history (not just the canonical HEAD).

# Cross-check the row's "Source-of-truth commit" against actual commits:
git log origin/phase/<X.Y>-<slug> | grep -F "<sha-in-row>"
# If the SHA exists in the branch's history but isn't HEAD, you're in the
# cascade variant. Expect to amend the docs(v2) commit once more to align
# the recorded SHAs with HEAD.
```

The `dispatcher-truthfulness` skill says "stop amending at SHA N+2" — this is
the rule that prevents loop bugs. Task 4.9's cascade had 3 distinct SHAs
(placeholder → first-amend → second-amend), but only **2 amend actions**
happened (one by the subagent, one by the dispatcher); the third SHA is the
post-amend commit, not a third amend.

## New commits on a re-cut branch are not necessarily new work

When a phase branch is re-cut from `development` and the parked work is
re-applied onto it, the re-applied commits appear in `git log` as fresh
SHAs. Reading them as new progress is wrong on two counts:

- **Their AUTHOR date is the original date.** A commit authored weeks ago
  and committed minutes ago shows the old date in `git log --oneline`.
  Judge recency by the COMMITTER date:

  ```bash
  git log --format="%h | ad:%ad | cd:%cd | %s" --date=iso -5
  ```

- **They duplicate the parked branch.** Before counting them toward the
  task, confirm the content is actually different:

  ```bash
  git branch --contains <sha>          # is it on both branches?
  git diff --stat <parked-branch> <new-branch>
  ```

  A fix that only exists on the parked branch has NOT landed on the new
  one yet, however many commits the new branch shows.

Report per-item status honestly: **not done / partially done / not started /
still running**. A dispatched subagent that is still writing to its log is
in flight, not finished — say which branch it holds, what it has committed,
and that the merge gate has not been re-run.

## Stale-frontmatter bookkeeping (ongoing)

The `future-work-triage --scope all --top N` cross-check surfaces entries with
`status: idea|accepted|discussed` that have a fix-commit on disk but whose
frontmatter hasn't been flipped. These are transient — each confirmed one
gets retired on its close-out, so the list below is a set of EXAMPLES, not
a live inventory. Re-run the triage to see the current state.

**The STALE flag is a heuristic, not proof** — see `task-dispatch` Step 4a
pitfall. Entries that the triage flags STALE but that are NOT actually
stale, each verified by grepping the referenced file for the feature
keyword and finding nothing:

- **FW-052** claim task — the triage matched on file-path overlap with
  `27b10df` (Task 4.8 comments write UI); the claim feature is still open.
- **FW-053** link task/document — same overlap, same file, still open.
- **FW-061** report-issue button — same overlap, same file, still open.
- **FW-065** conversation markdown-only + wiki-links — flagged STALE
  because the Task 6.1 markdown commits touched the same conversation LV
  for a different reason; the plaintext-selector removal and the
  `[[doc]]` linking were still open. Shipped as Task 6.5.
- **FW-068** task assignee UI — flagged STALE because the Task 5.6 kanban
  board commits touched `task_live/` while `assignee_user_id` still had no
  LV surface. That one was a false positive too: the entry was still
  open at the time, and it closed later on its own merits via Task 6.2.x.
  (The example is kept to show a false STALE flag can point at a real,
  still-open entry.)

The pattern: one LiveView directory is the referenced component for
several unrelated features at once, so any commit that touches it
matches every entry that names it. **Batch the keyword greps** — one
terminal call checking all flagged entries' keywords — before
recommending any of them to the user, and expect most flags to be
false positives.

When the triage output shows a STALE entry in the bottom section, the
dispatcher must **verify the entry's specific feature actually shipped** by
grepping for the feature keywords before flipping the frontmatter. The cost
of flipping a false-positive frontmatter is shipping-never for another
cycle, which is worse than the cost of leaving the entry as `status: idea`
for one more triage round.

Pattern for a *verified* stale entry: when you see `⚠️ STALE` next to an
entry in the triage output AND the feature-keyword grep confirms the fix
shipped, do the frontmatter flip + closed-folder move as part of the
**current close-out** rather than scheduling it. The cost is small (3-line
frontmatter edit + `git mv` to `closed/` + README index update), and the
alternative is that future triage runs keep ranking closed entries as top
bugs. Full recipe at
[`references/stale-frontmatter-bookkeeping.md`](references/stale-frontmatter-bookkeeping.md).

## The merge gate — review BEFORE the fold into `development`

**Binding from 2026-10-26 (the user): nothing lands on `development` until an
independent reviewer has approved it.** The verification ladder above
proves the subagent's work is *present and green*; the merge gate proves
it is *correct*. Both run, in that order.

After the ladder passes and BEFORE folding the phase branch into
`development`, run the `blackgem-merge-gate` skill:

1. The gate spawns a fresh reviewer subagent (primary + adversarial when
   the diff touches authz / migrations / core queries / config) with the
   spec + diff and NO implementer narrative.
2. The verdict is structured and fail-closed: `pass` merges, `fail`
   (or unparseable, or a reviewer that edited files) does not.
3. On FAIL: the findings are written into the FW entry with status
   `review-blocked` and the branch is parked on origin, unmerged. The
   next session's triage surfaces it.

**Do not retire the FW entry before the gate passes.** Retirement means
"fixed" — retiring an entry whose merge was blocked files a closed bug
that is still open. The retirement chore below is the LAST thing before
the merge, not part of the implementer's work.

**Do not fold the branch into `development` before the gate passes.**
The whole point of the gate is that `development` only receives code an
independent reviewer approved.

### The second review-block ESCALATES to the user — it does not loop

When the same FW entry comes back `review-blocked` a SECOND time, the
correct next step is to hand the decision to the user, not to run a third
review round and not to fix the findings in the same session. Two failed
reviews on one entry mean the disagreement is about scope or about what
"done" means, not about a missing patch — another agent cycle will not
resolve it.

Concretely, in that state:

- The entry stays `review-blocked`, the branch stays parked on origin,
  unmerged. Do not retire it.
- The spine's `next_task` reads ESCALATE (to the user), and the spine's
  `review_status` stays `fail`.
- The findings from BOTH review rounds live in the entry, with their
  counts and severities agreeing everywhere they are stated (the
  spine, the entry frontmatter, the commit subject) — the spine linter's
  F3 check fails when the numbers disagree.
- **The union, not the last round.** When round 2 adds a second
  independent reviewer, the entry carries BOTH rounds' findings and the
  count is their union. A write-back that takes only the newest
  round's list looks complete — every count check passes — while the
  first round's MAJORs are silently gone. Count the headings, not the
  prose, and attribute the findings to the round that raised them.
- **The spine and CONTEXT.md are one write.** CONTEXT.md's section for
  the review round is prose that names the count too ("N findings were
  open, all now fixed"). Leaving it describing round 1 while the spine
  and the entry describe the union is how the next session reads a
  stale "all fixed" claim as truth. Update the spine's state block and
  the matching CONTEXT.md section in the same pass, or the durable
  record contradicts itself.
- **The report to the user names the disagreement**: which findings each round
  raised, which of them are new, and what decision is needed.

**When you are inspecting a dispatcher run that is sitting on a
second-block, check this specifically.** The failure mode to watch for
is the run quietly starting a third fix round or editing app code where
the contract says "write the findings down and stop" — a dispatcher that
loops here burns hours and leaves the entry's finding count contradicting
itself. The recipe for reading a live dispatcher's phase (execution row, session
messages, delegation manifests, per-call latency) lives in the
`hermes-cron-jobs` skill, under `references/running-job-inspection.md`.

## Close-out chore (dispatcher-side, runs AFTER the gate passes)

Only on a PASS. The order inside the phase branch is: tick the
build-sequence row -> append the DATA-MODEL deviation bullet -> retire
the FW entry -> commit -> push -> fold into `development`.

**An FW-promoted task has no build-sequence row yet.** When the dispatch
came from an FW entry (every numbered row is already ticked), the plan's
close-out step is to ADD the next free row to Phase 6's table in
`09-BUILD-SEQUENCE.md` with its `✅` tick and the real source-commit SHA —
not to tick an existing row. Pick the number as max(existing) + 1, name it
in the plan header and branch (`phase/X.Y-fw-NNN-<slug>`), and require the
matching `03-DATA-MODEL.md` deviation bullet in the same close-out.

## FW retirement is a dispatcher-side chore, not a subagent deliverable

Subagent close-outs produce three artifacts: the source fix commits,
the build-sequence row tick, and the DATA-MODEL.md deviation bullet.
They routinely leave the FW entry still in `status: idea` in
`~/vault/blackgem/future-work/bugs/` (or wherever the entry lives), with
no `## Resolution` section and no `git mv` to `closed/`. The next
triage run then re-ranks the just-fixed entry as top work.

**Verification step on every close-out**, before declaring done:

```bash
# If this returns the entry path/file the subagent just fixed,
# the retirement was skipped and the dispatcher must do it.
git -C ~/repos/blackgem_v2 \
  grep -l '^status: idea' ~/vault/blackgem/future-work/*/*.md \
  | xargs grep -F "<entry-slug-or-keyword>"
```

**The dispatcher absorbs the retirement** as a chore commit on the
phase branch before merging into `development`. The full move:

1. `git mv <category>/<NN>-<slug>.md closed/<FW-NNN>-<slug>.md`
2. Flip frontmatter `status: idea` → `status: fixed-in-phase/<X.Y>-<slug>`
   + add `fixed-on: <date>` + `fixed-by-commit: <source-commit-sha>`
3. Append `## Resolution` section to the entry body: 9 atomic SHAs
   by `Your Name <you@example.com>` with one-line commit summaries,
   the `mix precommit` baseline + delta, the 3 verify-by-revert
   anchors, architectural deviations, and the explicit out-of-scope
   carry-over list
4. Drop the row from parent `~/vault/blackgem/future-work/README.md`
   open index; append the row to `closed/README.md` with the
   close-out notes paragraph
4b. **File every non-blocking finding as its own short FW entry** (binding
   E9 in `.hermes/BINDINGS.md`): a `minor`/`nit` review finding, or any
   real issue spotted in code outside the task's scope, gets a new
   `<category>/<NN>-<slug>.md` with frontmatter (`id`, `status: idea`,
   `captured`, `source`, `severity`, `related: <this FW>`) + one sentence
   naming file:line + one `**Fix:**` line, plus an index row in the
   future-work README. Next free FW-NNN across all categories. The
   closed entry's Resolution may also mention them, but the short entry
   is the record triage ranks.
5. Fold a `mix format` fixup of any file the subagent committed with
   unformatted multi-line calls (this is a recurring 1-line
   divergence — check `mix format --check-formatted` on the diff)
6. Single chore commit: `chore(future-work, ...): retire FW-NNN + <small-fixes>`
   by `Your Name <you@example.com>`

This is the predictable 4th-and-5th commit on every phase branch —
the dispatcher always knows it's coming.

**Only run this chore after the merge gate passes.** A retired FW entry
means "this bug is fixed and the code is on `development`". Retiring it
before the gate has passed files a bug as closed that is still open.

## INSTALL.md `Bg.Ops.InstallMdTest` pin (Task 4.9 / ongoing)

When the task touches INSTALL.md (the customer-facing install/upgrade/backup/
restore guide), `Bg.Ops.InstallMdTest` at
`apps/bg_core/test/bg/ops/install_md_test.exs` pins:

- `## Quickstart` block must exist with the literal `docker compose up`.
- All four section names (`## Install`, `## Upgrades`, `## Backups`, `## Restore`)
  must appear as level-2 headings (regex-pin `^## #{name}\b`).
- `## Backups` body must reference `backup` service OR `pg_dump`.
- `## Restore` body must include `pg_restore` OR `mix bg.org.import`.

Workflow changes (e.g. bake `docker compose build --no-cache app` into
Quickstart) must preserve every pin point. Adding new content above
`docker compose up` is fine; removing the line itself is not.

`mix test apps/bg_core/test/bg/ops/install_md_test.exs --seed 0` is the
regression lock. Run in isolation — the full precommit runs all bg_core tests,
the install_md_test runs in ~0.03s.

Full pin recipe + three-arm pattern at
[`references/install-md-test-pin-recipe.md`](references/install-md-test-pin-recipe.md).

Reference: when a fix would otherwise re-shape the Quickstart (e.g. add a
mandatory `--build` flag), the dispatcher's job is to wrap the new step in
**both the docs AND a small bash helper** (`bin/dev-up`-style) for the dev
loop. The customer path stays untouched; the working-tree path gets the
rebuild-by-default wrapper. Three-arm pattern: docs change + helper script +
deliberately NOT touch the test pin.

## Common failure modes (learned from Task 3.2)

- **`mix precommit` is a write: `mix format` rewrites committed files that
  were left unformatted.** A baseline gate run on a clean branch can leave
  `git status` dirty (typically the review's committed probe test files).
  Check `git status -s` after any gate run and `git checkout -- <paths>` the
  churn before dispatching or checking out another branch — the concurrency
  guard blocks on a dirty tree, and the child must start from a clean tree.
- **The gate passing is NOT the tip being format-clean.** `mix precommit`
  runs `mix format` (a write), not `mix format --check-formatted`, so a branch
  whose tip has an unformatted file still exits 0 locally while CI's
  clean-tree step (`git diff --exit-code` after `mix precommit`) goes red.
  Before dispatching a reviewer run `mix format --check-formatted` (exit 0)
  and, if it rewrites anything, commit that as its own `chore:`/`style:`
  commit — do not revert it. After any gate run `git status --short` must be
  EMPTY; a dirty tree means the format fix is incomplete.
- **Reviewer probe files are round scaffolding, not suite members.** A
  probe test file committed to preserve a review round's evidence (zero
  assertions, `IO.puts`/`IO.inspect` output, expectations written against the
  BUGGY code) passes forever and goes stale the moment the findings are
  fixed. Once the findings are resolved, delete the probe files or convert the
  ones that state a real boundary into asserting regression tests; keep them
  out of the suite otherwise — they also dirty the tree on every format run.
- **Never `git commit --amend` or `-a` on a commit that is already on origin.** `--amend` on a pushed branch rewrites published history, and `-a` silently sweeps every modified tracked file into the commit you meant for one file. If an amend already landed on a pushed branch by mistake: `git reset --mixed origin/<branch>` (keeps the working-tree edits, drops the rewritten commit), re-stage only the intended paths, commit fresh, push. Check `git status -sb` for "behind N" before amending, and stage explicit paths rather than `-a` whenever more than one file is dirty.
- **`async: true` + a LiveView mount = a fake "not logged in" redirect.**
  `Ecto.Adapters.SQL.Sandbox.start_owner!(Repo, shared: not async)` — in
  async mode the sandbox is NOT shared, so the LiveView's `mount/3` (which
  runs in a SEPARATE process) cannot see the uncommitted session-token row.
  `Accounts.get_user_by_session_token/1` returns nil, `mount_current_scope`
  assigns a nil user, and `on_mount(:require_authenticated)` halts with a
  302 to `/users/log-in`. The symptom is
  `** (MatchError) no match of right hand side value: {:error, {:redirect,
  %{to: "/users/log-in"}}}`, which looks exactly like a missing
  `log_in_user(conn, user)` — it is NOT. The fix is `async: false` on the
  test module (the repo precedent is
  `apps/bg_web/test/bg_web/live/user_live/onboarding/index_test.exs`).
  **Never "fix" this by downgrading the test to an HTTP-level assertion** —
  that silently leaves `handle_event/3` uncovered, so a broken event
  handler stays green. Prove the mount works with `async: false` first,
  then keep the LiveView-level test.
- **Symlink `deps/` into a probe worktree — but NEVER `_build/`.** A probe's
  `mix test` recompiles into a symlinked `_build`, wiping the beams a
  concurrently-running reviewer/subagent is about to load. The symptom is
  a half-replaced build: `module Bg.ChatFixtures is not loaded and could
  not be found`, or failures in files the branch never touched. Symlink
  `deps` only, and give the probe its own build dir.
- **A test that shells out to `mix` needs a STANDALONE project, not a
  probe file in this repo.** `mix test` consolidates protocols into
  `_build/<env>/consolidated/` and Mix's consolidation does `File.rm_rf!`
  on that directory BEFORE rewriting it, so a subprocess sharing the
  parent's `_build` can tear the parent's consolidated protocols
  mid-run — `--no-compile` does not prevent it. Give the subprocess its
  own Mix project in a temp dir (own build dir, own consolidation); it
  compiles in under a second. `MIX_BUILD_PATH` also isolates the writes
  but forces a cold compile of the umbrella, which blows the 60-second
  test timeout. Full shape and the required CONTROL run: see
  `blackgem-merge-gate` § "A test that shells out to `mix`".
- **A fresh `bg_web` build in an isolated worktree loses the
  `Phoenix.HTML.FormData` impl for `Ecto.Changeset`** — `phoenix_ecto` is
  a `bg_core` dep, not a `bg_web` dep, so a `bg_web` compiled in
  isolation raises `protocol Phoenix.HTML.FormData not implemented for
  Ecto.Changeset` on every `to_form(changeset)`. Phantom failures in
  files the branch never touched. The main checkout's warm build has the
  impl. Re-run in the main checkout before believing such an error.
- **OpenApiSpex.Responses / Paths are typed maps, NOT structs.** Using
  `%Responses{200 => ...}` is a compile error. Use plain `%{200 => ...}`.
- **OpenApiSpex struct field names are camelCase atoms** (`:securitySchemes`),
  but the JSON-serialized form uses string keys (`"bearerAuth"`). Tests that
  access the spec both ways must use the right key for each.
- **bcrypt randomizes salts** — `WHERE hashed_token = ^bcrypt(plaintext)` only
  matches by coincidence. Add a separate deterministic `lookup_hash` column
  (HMAC-SHA256 keyed on `BG_API_TOKEN_PEPPER`) for O(log n) lookup.
- **The `bg_core` app owns `api_tokens`**, not `bg_api`. Don't wire
  `BG_API_TOKEN_PEPPER` in `bg_api/lib/bg_api_web/...` — it belongs in
  `bg_core`'s runtime config if anywhere.
- **Subagents regularly leave compile errors in OpenApiSpex structs on the
  first attempt.** The verify step is the gate.
