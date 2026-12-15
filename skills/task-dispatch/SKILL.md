---
name: task-dispatch
description: Use when a project has a .hermes/PROJECT.md spine and the user says "next", "do task X.Y", "status", "stop, dump state", or "tick task X.Y". Reads the spine, dispatches a scoped subagent for the next/specified task, updates the spine on return, and reports a tight brief.
---

# task-dispatch

## Project adapter (read before acting)

This skill is project-agnostic. Every project-specific value it uses —
paths, commands, app names, branch conventions, the design-book layout,
the future-work home — comes from the **project adapter**, not from this
file. Values below are written as UPPER_SNAKE adapter keys (`$GATE_ALIAS`,
`$BUILD_SEQUENCE_DOC`, ...).

Resolve the adapter **once per session, before the first command**:

```bash
python3 ~/.hermes/skills/_projects/resolve.py --repo "$(pwd)"
```

That prints the adapter's values. If it exits **2**, no adapter matches
this repo: STOP and say so. Do not fall back to empty values, and do not
guess — an empty `$GATE_ALIAS` silently runs the wrong command.

To use the values inside a shell block, export them once:

```bash
eval "$(python3 ~/.hermes/skills/_projects/resolve.py --repo "$(pwd)" --export)"
```

Adapter directory: `~/.hermes/skills/_projects/`. One `<slug>.md` per
project (the values) plus a `notes:` key pointing at that project's notes
file (project-specific facts and worked examples). Read the notes file
when the dispatch touches that area — this skill keeps the rule, the notes
file keeps the blackgem incarnation of it.

The notes file does not have to live next to the adapter. For blackgem it
lives in the Obsidian vault, alongside the planning corpus and the
business/UX notes:

```
~/vault/blackgem/Notes/blackgem-notes.md     <- project facts, worked incidents
~/vault/blackgem/future-work/                <- the FW corpus (its own git repo)
~/vault/blackgem/Tasks.md                    <- the task board
```

The resolver prints the notes path; use it rather than guessing:

```bash
python3 ~/.hermes/skills/_projects/resolve.py --repo "$(pwd)" --notes
```

**The vault is the source of truth for planning.** Before dispatching
anything from the future-work corpus, read the entry itself out of
`$FUTURE_WORK_DIR` — the index, the status column and the entry body are
what say what is planned. The spine says which entry is next; it does not
restate the entry's contents.

**The corpus is tracked in its own git repository** (`$FUTURE_WORK_REPO`,
branch `$FUTURE_WORK_BRANCH`), not in the app repo. A write-back to an
entry is a commit in that repo:

```bash
git -C "$FUTURE_WORK_REPO" add future-work/...
git -C "$FUTURE_WORK_REPO" commit -m "docs(future-work): ..."
```

Anything that changes the spine stays in the app repo, and is a separate
commit.

The dispatcher for project work that uses a `.hermes/PROJECT.md` spine. Replaces
the workflow of re-pasting a session prompt + per-task handoff doc into every
new agent session.

## When to use this skill

Load when ANY of the following is true:

- User says `next`, `do task X.Y`, `status`, `stop, dump state`, or `tick task X.Y`
- User pastes a one-liner about a project task and the project has a `PROJECT.md`
- User invokes the skill explicitly by name

Do NOT load for:

- Ad-hoc questions that don't reference a task (answer from context)
- Code-review / debugging flows (use `requesting-code-review`, `diagnose`, etc.)
- Project setup work that happens *before* a spine exists (use `phoenix-webapp-from-scratch` etc.)

## What the spine must contain

`<project-root>/.hermes/PROJECT.md` with these sections:

1. **Current state block** (YAML fence) — `phase`, `current_task`, `current_task_name`,
   `current_task_plan`, `next_task`, `last_commit_sha`, `tests_passing`,
   `tests_failing`, `last_precommit`, `last_session`. This is the **only**
   block the dispatcher rewrites on every return.
2. **Backlog pointers** — pointers at the project's canonical future-work
   / bug-tracker homes (e.g. for Blackgem v2: `$FUTURE_WORK_DIR/`
   + the `bugs/` subfolder; for other projects: GitHub Issues, Linear,
   `docs/backlog/`, etc.). Read on every dispatch — the dispatcher should
   surface open items from these homes as candidate work alongside
   `next_task`.
3. **Stack** — pinned versions, key library requirements
4. **Architecture** — umbrella split / module ownership / forbidden imports
5. **Design-doc index** — table mapping slices to relevant docs
6. **Bindings** — high-recurrence rules (the ones that have already bitten)
7. **Workflow** — role-change summary for the user

See `references/PROJECT.md.template` for a starting template.

## Spine discipline: don't make the spine an audit log

> **Project-specific detail:** the blackgem-specific version of this
> section lives in the project notes —
> `$NOTES`, section
> "Spine discipline: don't make the spine an audit log".

## Workflow (the dispatcher)

### Step 1: Parse the user's intent

Map the user's message to one of these verbs:

| User says | Verb | Action |
| --- | --- | --- |
| `next` | NEXT | Look up the next unchecked task in `$BUILD_SEQUENCE_DOC` (or this project's equivalent task list). |
| `do task X.Y` | DO | Run a specific task by ID. |
| `status` | STATUS | Read the spine's Current state block, print it, return. |
| `stop, dump state` | STOP | Write a `.hermes/plans/<date>_dump.md` with current state and exit. |
| `tick task X.Y` | TICK | Add `✅` prefix + tick note to the task row, commit the doc change. |

### Step 2: Locate the project root

The agent's `workdir` is the project root. Verify:

```bash
test -f .hermes/PROJECT.md && echo "OK" || echo "MISSING"
```

If `MISSING`, tell the user the spine doesn't exist and offer to scaffold one
from `references/PROJECT.md.template`.

### Step 3: Read the spine

```bash
test -f .hermes/PROJECT.md && cat .hermes/PROJECT.md
```

Parse the YAML Current state block. Identify `current_task`, `next_task`,
`tests_passing`, `tests_failing`, `last_commit_sha`, `last_session`.

### Step 3b: Re-verify the spine's baseline against a fresh precommit run

> **Project-specific detail:** the blackgem-specific version of this
> section lives in the project notes —
> `$NOTES`, section
> "Step 3b".

# Run from the workdir, source the project's toolchain first
# ($TOOLCHAIN_MANAGER direnv, .envrc, etc., whatever the project uses)
$GATE_ALIAS 2>&1 | grep -E "tests, [0-9]+ failure" | tail -10
echo "exit: $?"
```

**A gate run with EMPTY output is not a baseline.** The evidence is the
per-app "N tests, 0 failures" lines. An exit-0 run that prints nothing
means the suite never executed — check the path form (the suite
directory, not the app directory) and the test partition's database
before you trust it. Never write a number into the spine from an empty
run: a poisoned baseline propagates into every later dispatch.

If the spine's `tests_passing` differs from the fresh run, **patch the
spine first, then dispatch.** Do NOT dispatch with a stale baseline —
the subagent will write code against an assumption that doesn't hold,
and the close-out will be polluted. The 60-second precommit is cheaper
than a re-dispatch.

**Edge cases:**

- Spine is `1340/0`, fresh run is `1321/0` → spine was contaminated.
  Patch before dispatch.
- Spine is `1321/0`, fresh run is `1321/0` → consistent. Dispatch.
- Spine is `1321/0`, fresh run is `1321/3` → there's a NEW
  reproducible failure. STOP and surface before dispatching a feature
  on a red gate. This is the inverse of the silent-contamination trap.
- Spine is `0` or missing → either a fresh project or the field was
  never populated. Treat the fresh run as the source of truth.
- **Spine is `1382/0`, fresh run is `1382/2`** (or any
  tests_passing-matches-but-failing-count-changed shape): **time-rotated
  test fixtures.** A fixture pins `@now` to a hard-coded `DateTime`
  while the code calls `Date.utc_today/0` for a wall-clock comparison;
  the two drift apart whenever the clock crosses a date the fixture
  assumed was "in the future". Tests fail on calendar drift, not on
  source regression. **Do NOT block dispatch on this; do NOT route it
  to a cleanup subagent from this skill either.** Stamp a deviation
  bullet in the plan file's "Pre-existing failure inventory" section,
  pass that text into the subagent prompt as explicit out-of-scope, and
  ship. Recognition pattern + the two remediation recipes (forward-date
  the fixture vs. inject `now` into the source — prefer the latter when
  the fn is already pure): `references/wall-clock-fixture-drift.md`.

**The mirror-side guarantee** is in Step 7a: re-run the gate on return,
compare to the spine's `tests_passing` *and* the pre-dispatch baseline,
and tick only when both match. The new failure mode to guard against is
the spine drifting silently between dispatches because nobody is
running the gate as a habit.

### Step 3a: Read the backlog pointers

The spine's **Backlog pointers** block names the project's canonical
future-work / bug-tracker homes. Surface open items from those homes as
candidate work alongside `next_task`. The dispatcher's job is to make
sure the user can pick from *all* outstanding work — not just the next
numbered task in the build sequence.

For a Phoenix umbrella project with a `$FUTURE_WORK_DIR/`
folder (Blackgem-style):

```bash
# All open FW entries (any category) — surfaces "what else could we work on"
# Skips the closed/ subfolder by design.
grep -lE '^status: (idea|accepted|discussed)' \
  $FUTURE_WORK_DIR/*/*.md

# Specifically the bugs/ folder (severity-tagged)
grep -lE '^severity:' $FUTURE_WORK_BUGS_DIR/*.md

# Ranked working order — use the $TRIAGE_SKILL skill
# Default behavior: excludes fixed-in-* and rejected entries.
# Use --include-closed if you want to see retired entries too.
hermes skill run $TRIAGE_SKILL --scope all --top 10
```

For projects using GitHub Issues:

```bash
gh issue list --label "needs-triage" --limit 20 --json number,title,labels
```

For projects using Linear / Jira / Notion: use the project's
`bin/backlog` helper or the equivalent MCP tool. The point is: the
dispatcher always knows what's in the queue before recommending
`next_task` to the user.

If the spine's Backlog pointers block is empty or missing, that's a
spine-author bug — surface it in the brief ("the spine has no backlog
pointers; ask the user to add them") and proceed with `next_task`
only.

### Step 3a-pre: the user's standing priority order

When more than one candidate is legal, rank by this order. It is standing
instruction, not a per-session preference:

1. **Fix broken features.** Something that exists and does not work.
2. **Fix bugs and bad features.** Works, but wrong or bad.
3. **Implement new features.**
4. **Minor bugs only when nothing else is left.**

This ranks candidates *within* what the gate allows. It never overrides
the unfinished-business gate below: a tier-0 review-blocked entry still
comes first, because the gate is about not building on known defects.

A consequence worth naming: when the gate is open, mechanical work that
needs no reviewer (frontmatter repairs, stale-number fixes, doc-claim
corrections) is legal and should be picked up rather than idling. The
gate blocks new features and bugfixes, not bookkeeping.

### Step 3b: The unfinished-business gate — check BEFORE resolving a target

**Never dispatch a new feature or bugfix while a review-blocked entry
exists.** Run triage first, and read its `## ⛔ Gate` section:

```bash
hermes skill run $TRIAGE_SKILL --scope all --top 10
```

The gate is open when ANY of these is true:

- an entry's frontmatter says `status: review-blocked`, or
- an entry names a `review-branch` that has **not been merged** into the
  integration branch (`development` by default).

The second condition matters because the status alone is not trustworthy —
a fix session can flip the status while the branch is still parked and
unmerged. The branch is the ground truth about whether the work landed.

**When the gate is open:**

1. The next dispatch is the **tier-0 fix**, not new work. Do not dispatch
   the build sequence's next row, and do not dispatch a fresh bug or
   feature — not even a fresh blocker. A new feature built on top of
   unfixed review findings inherits them.
2. The findings in the entry's `## Review findings` section are the
   acceptance criteria for that dispatch. Read them; do not re-derive them
   and do not carry them over from memory.
3. The entry is `review-blocked` only at the round cap (4) — a FAIL inside
   the cap is fixed and delta-re-reviewed in the SAME session (binding F6,
   merge-gate Step 5b). So the remaining findings ARE for a fresh session:
   read them, fix them, and re-enter the gate at the next round.
4. Every tier-0 entry must be fixed **and** its branch merged before the
   gate opens. Fixing one does not unblock the others — each branch merges
   separately. So the gate stays open until the LAST one lands.

**When the gate is open and the user asks for something new:** say plainly
that the gate is open, name the entry that blocks it, and offer the choice
— fix the blocking entry now, or explicitly defer the gate (record the
deferral in the entry so the next session sees it). Do not silently
dispatch new work over an open gate.

**When the gate is open, the spine's `next_task` is stale.** It still
points at the blocked work; that is correct — but the *dispatch target*
is the tier-0 fix, and the spine's `review_status` should say `fail`
until the branch lands.

**A capability or model test obeys the gate too.** "Test <model> on a
project task" is a normal dispatch on real work: when the gate is open, the
task IS the tier-0 fix (the review-blocked entry's findings), not a fresh
FW entry or build-sequence row picked because it looks easy. The test
dispatch works in place on the parked branch and pushes only that branch —
no merge, and no spine write until its result is verified.

### Step 4: Resolve the target task

For `NEXT`: read the build sequence (e.g., `$BUILD_SEQUENCE_DOC`),
find the first row without `✅` that hasn't been worked on. If `current_task`
is in flight (working tree dirty), resume it instead of starting a new one.

**When every numbered row is ticked, the build sequence is NOT the source
of the next task — the backlog is.** Follow the spine's `next_task` pointer
("re-run triage and pick the next entry"): run the triage, take the top
entry whose STALE flag was disproved by a keyword grep (Step 4a), and
promote it to the NEXT FREE row number (max existing + 1) in the active
phase's table in `$BUILD_SEQUENCE_DOC` as the task row the close-out will
add with its `✅`. Name that number in the plan header and branch
(`phase/X.Y-fw-NNN-<slug>`) before dispatching; without a pre-assigned row
number the child has no row to tick at close-out and invents its own.

For `DO`: parse `X.Y` from the message, look up the row.

For `STATUS` / `STOP` / `TICK`: skip this step.

### Step 4a: Guard against re-dispatching closed work

> **Project-specific detail:** the blackgem-specific version of this
> section lives in the project notes —
> `$NOTES`, section
> "Step 4a".

# If the entry is in closed/ OR has a retired status, ABORT.
fw_entry="$FUTURE_WORK_DIR/$fw_path"
if [[ -f "$fw_entry" ]]; then
  status=$(grep -E '^status:' "$fw_entry" | head -1 | awk '{print $2}')
  if [[ "$status" =~ ^fixed-in- ]] || [[ "$status" == "rejected" ]]; then
    echo "STOP: $fw_id is closed (status: $status)." >&2
    echo "Re-opening protocol: edit in place, flip status back to 'idea' or 'regressed-in-*', git mv back to category folder." >&2
    return 1
  fi
fi
```

**The frontmatter alone is NOT enough — files lie.** A backlog
migration commit can copy an entry across without flipping the
status field, leaving it `status: idea` even though the code has
been fixed for weeks on a different branch. The 2026-08-20
incident: FW-049 (CSRF meta tag) ranked #1 in the triage because
its frontmatter still said `status: idea`, and the dispatcher
promptly spawned a subagent to "fix" a bug that commit `8f8c261`
had already fixed on `phase/testing-pass-bugfix` 3 days prior. The
user pushed back — "are you sure about the issue?" — and the
dispatcher had to stop the subagent, revert its first edit, and
manually flip the frontmatter.

So Step 4a runs **two** checks, not one. The frontmatter check
above catches the obvious case. The git cross-check below catches
the stale-frontmatter case:

```bash
# Cross-check: any fix-relevant commit on any branch that the
# frontmatter hasn't caught? If yes, STOP — flip the frontmatter
# first, then re-dispatch.
fw_id=$(basename "$fw_path" | grep -oE 'FW-[0-9]+' | head -1)
python3 ~/.hermes/skills/$TRIAGE_SKILL/triage.py \
  --scope bugs --top 50 \
  | grep -F "$fw_id" | grep -q STALE \
  && { echo "STOP: $fw_id is STALE per cross-check — flip the frontmatter first."; return 1; }
```

Or simpler: just run the full triage and look at the bottom
"⚠️ Stale frontmatter detected" section. If the entry is listed
there, **do not dispatch**. Flip the frontmatter first.

This is a hard stop, not a warning. The dispatcher **must not** spawn
a subagent to "fix" an entry that's already fixed — that's the slow
loop we explicitly guard against. If a fix has reverted, the
re-opening protocol in `$FUTURE_WORK_CLOSED_README`
applies: edit the entry in place, flip the status, move it back to
the open folder, then re-dispatch.

The deeper self-healing happens in `$TRIAGE_SKILL` Step 3.5,
which cross-references `git log` for fix commits by FW ID and
flags the entry `STALE` in the output table. Always run the
triage-driven dispatch through Step 3a first; the cross-check is
already baked into the script's output. The explicit
`--no-stale-warning` opt-out exists only for non-git projects —
never use it on a real project to "save time."

**The STALE flag is a file-path-overlap heuristic, NOT proof.** The
triage script matches on whether a fix-commit touched a file the
entry references — not on whether the entry's *specific feature*
shipped. Two unrelated commits can edit the same file with
different intents (comments write UI, claim button, link-docs
panel, and report-issue button all touch `task_live/show.ex` —
none of the latter three shipped with the former). Before
trusting a STALE flag and treating the entry as closed, grep the
file for the entry's actual feature keywords (claim / link / report /
panel / etc., per the entry's `## Bug` section) and confirm the
shipped code matches. If the keywords are absent, the STALE flag
is a false positive — the entry is still open, leave the frontmatter
alone, dispatch the fix. Flipping the frontmatter on a false-positive
closes an open entry and the bug stays shipped-never for another
cycle.

**Batch the STALE-flag cross-checks — the false-positive rate is high.**
The keyword grep above is cheap; running it once per flagged entry
across several round-trips is not. When the triage flags N entries
STALE, grep every one of their feature keywords in ONE terminal call
before recommending any of them. The path-overlap heuristic flags on
"a fix commit touched a file this entry mentions", and several
unrelated features commonly share one file — a single LiveView
directory can be the referenced component for a claim button, a
link-to-document control, a report-issue button and an assignee
picker at the same time. Expect most or all of the flags to be false
positives, and expect the ones that are false to be exactly the
entries you would otherwise have put at the top of your
recommendation list. Verified open means the feature keyword is
absent from the referenced file: no `claim` handler, no
`assignee` surface, no `report_issue` affordance.

**The sibling-fix pattern.** When a sibling subagent applies the fix
on a sibling branch and leaves an uncommitted status-flip in the
working tree, the dispatcher does the bookkeeping: verify the fix
is in source, `git mv` the entry to `closed/`, update the parent
README + `closed/README.md`, commit, push. Full recipe in the
`$TRIAGE_SKILL` skill's stale-frontmatter retirement recipe.

**Cross-check against the triage output (Step 3a).** The top entry from
`$TRIAGE_SKILL --scope all --top 5` may be MORE urgent than
`next_task` — particularly when a high-severity bug blocks fresh-user
first-run UX (`blocker` severity bumps the score past any
`next_task` candidate). When that's the case, surface BOTH in the
brief as candidate work and let the user pick. Don't silently
substitute the FW entry for the build-sequence row; don't silently
ignore the FW entry either. The brief format:

```markdown
## Next-task candidate
- From build sequence: Task X.Y — <title> — <one-line why>
- From FW triage: FW-NNN — <title> — severity=<X> — <one-line why>

Which do you want to dispatch? Default = next_task.
```

### Step 4b: Cross-check the entry's `## Suggested fix` against actual code

> **Project-specific detail:** the blackgem-specific version of this
> section lives in the project notes —
> `$NOTES`, section
> "Step 4b".

### Step 4c: Bound the reconnaissance phase — pick the target BEFORE you dig

The spine's `next_task` field plus one triage run already give you a
**ranked candidate list**. That list is the deliverable of the
reconnaissance phase. Once you have it, the reconnaissance phase is
OVER.

- **Deep-dive exactly ONE candidate.** The Step 4b source
  cross-check (read every file the entry names, confirm each claimed
  gap against the file on disk, rewrite the scope around what's
  actually missing) is a per-candidate cost. Running it for four
  candidates before choosing quadruples the work and produces four
  half-verified scopes instead of one verified one.
- **Rank on cheap signals, not on code reading.** Dependency
  position, severity, age, and cost come from the entry's own
  frontmatter + `## Related` section. Read those, pick the top one,
  and only then open source.
- **The triage's dependency notes are load-bearing.** When entry A's
  `## Related` says "B should be closed as a duplicate when A lands",
  A outranks B regardless of the triage's severity sort — A subsumes
  B, so shipping A retires two entries with one dispatch. When C
  says it is "hollow without" A, C is blocked on A. These cross-
  references invert the raw ranking and are the cheapest signal you
  have.
- **A cheap "does it already exist?" grep settles most
  closed-vs-open questions in one call.** Batch every candidate's
  feature keywords into ONE terminal call (per Step 4a) rather than
  opening each candidate's files in turn.

**The failure this rule prevents:** answering "look at the next
tasks" with twenty tool calls of investigation across four
candidates and no dispatch. The user asked which tasks come next and
whether work can move — the answer is a decision plus a running
subagent, not a survey. Re-verification of a thing you already
verified reads as being stuck in a loop, and it is: the same
baseline gets re-checked while no new artifact is produced.

Corollary: **the Step 3b baseline check runs ONCE, before dispatch.**
It exists to catch a stale `tests_passing` field, not to be
re-run while you deliberate. If the fresh run matched the spine,
you have your baseline — carry the number forward and stop
re-measuring it.

### Step 4d. When the user points at a PATTERN, not a bug

the user sometimes points at a class of problem rather than a single
defect ("these doc mistakes", "this keeps happening"). The right
response has three parts, in this order:

1. **Establish provenance before answering.** Whether the defect came
   from your own work is a git question, not a memory question:
   `git log -S'<symbol>'`, `git blame`, `git log --oneline -- <file>`.
   Answer with the actual commits and dates. Exculpating yourself
   wholesale is as wrong as blaming yourself wholesale — if your commits
   produced part of it, say so.
2. **Fixing the instances is not the answer.** A one-off patch does not
   stop the next session from writing the same unchecked claim.
3. **File the systemic fix as a task.** The durable form is a backlog
   entry in the project's future-work home, PLUS a mechanical check
   that goes RED on the known-bad instances and GREEN once the rule is
   followed, PLUS a binding so the rule applies to future work. A rule
   written in prose is a rule nobody checks — that is the failure mode
   itself. Register the entry in the backlog index and record the
   mixed provenance in the entry, including the commits that were
   yours.

The mechanical check must be able to fail: feed it the known-bad cases
and see it reject them. A checker that passes everything is worse than
no checker, because it launders the problem into "verified".

### Step 5: Build the scoped subagent prompt

Compose a prompt (~3-5 KB, NOT the 11 KB handoff). Structure:

```
# Project context
[Stack + architecture from the spine — already short]

# Current task
Task X.Y — <title>
Spec: <path to the task row in build sequence>
Plan: <path to per-task plan file, if it exists>

# Sliced design-doc read order
[2-3 docs from the index, not the whole book]

# Skills to load (from 10-AI-CODING-GUIDE.md matrix)
[One or two skill names, with why]

# Rules of engagement
[Subset of bindings that apply to this task]

# Write like a human, not a model
Plain prose. No "Let's dive in", no "It's worth noting", no rule-of-three
lists, no em dashes, no "delve"/"leverage"/"robust", no title-case headings,
no chat-bot filler. Say the thing in one sentence and stop. If a fact does
not earn its place, cut it. Write to a colleague, not to a rubric.

# Deliverable
[Restate the task's exit criteria, verbatim from the build sequence]

# Reporting
Report: file paths, $GATE_COMMAND tail, test count, commit SHA(s),
        which docs were updated.
```

**Why the style block is in the prompt.** Hermes auto-loads the `unslop`
skill for **top-level** sessions, but a delegated subagent is a fork with
`skip_context_files` — the auto-load is skipped, so the subagent never sees
the style rules. Without this block the dispatched output comes back in
default model prose and the dispatcher has to rewrite it by hand. The block
is ~90 tokens; hand-rewriting a 2 KB report is not.

### Step 6: Spawn the subagent

Call `delegate_task` with a one-entry `tasks` list:

- `tasks[0].goal`: the scoped prompt from Step 5
- `tasks[0].context`: the spine's Current state block (so the subagent doesn't have to
  re-read it)
- `tasks[0].output_schema` (optional): a JSON Schema the final summary must validate against
- `tasks[0].option` (optional): the model route for the child (`middleware` / `executor` / `advisor`). It lives on the TASK object, not at the top level of the `delegate_task` call — a top-level `option` is ignored with a warning ("option: not a parameter of delegate_task and was probably ignored") and the child silently runs on the default route.

The subagent's role + toolset are determined by the parent's `delegation` config
(`delegation.max_concurrent_children`, the per-profile toolset in `~/.hermes/profiles/<name>/tools.yaml`).
By default a subagent inherits a leaf-worker toolset (`terminal` + `file` + `web`) and cannot
call `delegate_task` / `clarify` / `memory` / `cronjob` / `kanban_*` itself. Do not pass
`role` or `enabled_toolsets` as parameters — those are not part of the current
`delegate_task` schema. Encode tool restrictions in the prompt body if needed
(e.g. "DO NOT call delegate_task, clarify, memory, cronjob, or kanban_* tools").

The subagent does NOT inherit the parent's memory. Pass everything they need
in `context`.

**A leaf child dies at a hard turn/tool-call cap — size the dispatch to it.**
A child that hit the cap mid-edit is left with a non-compiling tree and
uncommitted work. A fix round carrying five or more independent findings (or
any task whose plan is several file edits plus tests each) needs either two
children (findings split so each is small enough to finish) or a dispatcher
who expects to finish the tail. Make each finding its own atomic commit and
tell the child to commit as it goes, so a cap hit leaves only the
in-progress finding uncommitted, not the whole round.

**No model names in the prompt or the prompt template.** Do not write a model,
reasoning effort, or route name ("the reviewer runs on M4", "option: advisor")
into a dispatch prompt, a skill, or a cron prompt. Routing is a host-level config
decision owned by `minimax-model-pairing`; the dispatch only picks a route when
it calls `delegate_task`. If the user's ask depends on which model the child
got, read it back from the tool result instead of asserting it.

**Raising `delegation.max_iterations` does not fix a stalled child.**
The knob is `delegation.max_iterations` in `~/.hermes/config.yaml`
(default 200 turns). When the user asks to "bump the turn limit, it
seems low", check first whether the child is actually turn-bound or
call-bound: a child issuing 4-6 parallel calls per turn burns calls
far faster than turns and stalls long before the cap. Raising the cap
on a stalled child buys more turns of the same non-progress — it
amplifies the stall rather than shortening it. Fix the stall (see
`references/stall-intervention.md`) before raising the ceiling; raise it
only for a child that is demonstrably making progress and needs room
to finish.

### Step 6b: Monitor the subagent while it runs — and intervene when it stalls

> **Project-specific detail:** the blackgem-specific version of this
> section lives in the project notes —
> `$NOTES`, section
> "Step 6b".

### Step 6c: Once the child is working productively, END THE TURN

> **Project-specific detail:** the blackgem-specific version of this
> section lives in the project notes —
> `$NOTES`, section
> "Step 6c".

### Step 6d: Don't expand scope while a child runs

> **Project-specific detail:** the blackgem-specific version of this
> section lives in the project notes —
> `$NOTES`, section
> "Step 6d".

### Step 7a: Verify the subagent's evidence before ticking the spine — DO THIS FIRST

Subagents lie. Not always maliciously, but they forget, mis-attribute, or
overstate green. The dispatcher is the only writer of the spine, so the
spine becomes true-or-false by what the dispatcher records. Do NOT skip this
step. Run every check; if ANY fails, the task is NOT closed — surface what
the subagent got wrong and either re-dispatch (with a steer) or fix inline
before ticking.

For Elixir/Phoenix code tasks, the minimum evidence chain is:

```bash
# 1. Branch + commit identity (the user wants $COMMIT_IDENTITY
#    on projects where that's the binding; in general: verify the author
#    matches what was committed, not what was claimed).
git log origin/<branch> --oneline -1
git log <branch> --pretty=format:'%h %an <%ae> %s' -5

# 2. precommit gate — RE-RUN YOURSELF on the live working tree, do NOT
#    trust the subagent's `$GATE_COMMAND green` claim. Exit code first,
#    last 10 lines after. Stamp the exit code on the spine.
$GATE_ALIAS 2>&1 | tail -10
echo "exit: $?"

# 3. Test count delta vs the previous spine's `tests_passing`. If numbers
#    don't add up, the subagent's count claim is wrong — find out why
#    before ticking.

# 4. Build-sequence row ticked? `grep` for the ✅ prefix on the row.
grep -n "✅" design/<plan-path> | head -10

# 5. Source diff vs base. If the subagent claims "no production code
#    changed" but `git diff --stat` shows lib/ files touched, the
#    claim is wrong.
git diff --stat origin/<previous-task-branch>..HEAD
```

For doc-only tasks (no `$GATE_COMMAND` obligation on the source, but the
gate still runs and the count must not shift):

- `wc -l` on the touched doc files + report in the brief
- `grep -n '^## ' <doc>` to verify every required section header is present
- Confirm the design-doc / cross-link targets the new doc references actually
  exist at those paths (no broken cross-links)

If the subagent reported drift between the new doc and the design source-of-
truth, surface EVERY drift bullet in the spine's `last_audit` field — the
design doc wins per the rule, and a follow-up reconcile needs to be tracked.

### Step 7b: The merge gate — independent review before `development`

**Nothing merges into `development` until an independent reviewer has
approved it.** After the subagent returns and the dispatcher has verified
the evidence (Step 7a) but BEFORE the branch is folded into the
integration branch, run the project's merge-gate skill.

For Blackgem v2: load `$MERGE_GATE_SKILL`. It spawns a fresh
reviewer subagent with the spec + diff (never the implementer's
summary), reads a structured verdict, and then either merges or writes
the findings into the FW entry.

```text
subagent returns -> Step 7a verify -> Step 7b merge gate (round 1)
                                          |
                                    PASS  |  FAIL
                                          v     v
                              close-out + merge   fix every BLOCKER/MAJOR
                              (integration branch) branch now, push, fresh
                                                  reviewer checks the DELTA
                                                  (round 2)
                                                    | PASS          | FAIL
                                                    v               v
                                              close-out+merge   fix again, round 3
                                                                ... until the
                                                                round cap (4)
                                                                -> park + ESCALATE
```

The gate is what makes "merge into development" mean something. A
subagent's own report that the work is done is a claim, not evidence —
and so is a reviewer's verdict if nobody checked that the reviewer
actually ran the gate and left the tree clean.

**If the project has no merge-gate skill**, do the equivalent inline:
dispatch a fresh reviewer subagent with the same independence rules
(spec + diff, no implementer narrative), require a structured verdict,
and treat an unparseable verdict as a fail.

#### The reviewer judges finished code; a FAIL is then FIXED in this session

This is the point of the gate, and it is easy to get wrong.

The reviewer is looking at finished code and judging it. It is **not**
a feedback channel to the coding agent during its implementation. The
implementer already made its decisions; a reviewer that could read those
decisions would just agree with them. That is why the reviewer gets the
spec and the diff and **never** the implementer's summary.

But once the verdict is FAIL, the job is not over. The flow is:

```text
implement -> commit -> verify -> REVIEW round 1
                                    | PASS -> close-out + merge
                                    | FAIL -> fix every BLOCKER/MAJOR finding on the branch
                                              (this session, same branch),
                                              push, FIX VERIFICATION round 2
                                              on the DELTA only
                                                | PASS -> close-out + merge
                                                | FAIL -> fix, round 3 ...
                                                          -> round cap (4):
                                                             park + ESCALATE
```

**The fix loop rules:**
- The dispatcher (or the implementer child it re-dispatches) fixes every
  BLOCKER and MAJOR finding of the round's union list on the branch before
  the next review. `minor`/`nit` findings do not block: each becomes a short
  FW entry (E9) when its round raises it, unless trivially fixed in passing.
  A behaviour fix ships a regression test that goes RED when reverted.
- `mix precommit --seed 0`, `mix format --check-formatted`, `wiki-stale`,
  `spine-lint` all green on the tip before the next reviewer is dispatched.
- Round N+1 is a **FIX VERIFICATION**: ONE fresh reviewer, checklist = the
  prior round's findings (fixed? which test locks it?) + the delta diff
  (`git diff <last-sha>..<new-tip>`) + defects a fix can introduce. Not a
  fresh audit of the whole branch. Two reviewers only if the delta itself
  touches authz / migrations / core queries / config.
- The review is still pinned to a SHA (`review-sha`), and the delta review
  is pinned to the last-reviewed SHA -> new tip.
- **Round cap = 4.** PASS at any round ends the loop. Still FAIL after
  round 4: no round 5 — write the findings into the FW entry with
  `status: review-blocked`, park the branch on origin unmerged, set
  `review_status: fail`, `next_task` = ESCALATE (to the user) with the rounds
  side by side (see `$MERGE_GATE_SKILL` "Loop guard").
- Do **not** soften the reviewer's severities on the way into the entry.
- Do **not** re-verify the findings before fixing them: the reviewer's list
  IS the record. The review is pinned to a SHA; if the branch moved since,
  the dispatcher fixes from the fresh tip and the delta reviewer covers the
  change. (Re-running the probe matrix to double-check is wasted budget —
  fix from the list, prove with the regression test.)
- Do **not** park the branch or stop the session on a FAIL that is still
  within the round cap. Parking is the cap's outcome, not a FAIL's.

The mechanical close-out of a **PASS** (tick the row, retire the FW
entry, merge, push) lands the approved code. The fix loop is what happens
when the verdict is FAIL: fix, gate, push, delta-re-review, until PASS or
the round cap.

#### The reviewer needs a budget

> **Project-specific detail:** the blackgem-specific version of this
> section lives in the project notes —
> `$NOTES`, section
> "The reviewer needs a budget".

### Step 7c: Update the spine — ONLY after 7a passed

Now write the new state block. Use `patch` (mode='replace') with the fenced
marker comments as anchors. The spine is the dispatcher's file — do NOT
ask the subagent to write it, do NOT let a sibling agent touch it.

If the spine write is BLOCKED by a runtime cross-profile guard (the
"approval prompt timed out" refusal), do NOT silently drop the update and
continue. Report the missed write as an open item in the brief with the
intended block pasted verbatim — the user can grant consent or hand-write
two failed `patch` calls with identical arguments will trigger a
tool-loop warning; that is the system telling you retrying won't help.

**After the write, verify two things** (both are cheap, both catch
silent corruption):
1. The state block still parses as YAML — see the parse check in
   Pitfalls. A `patch` that lands syntactically-broken YAML (unquoted
   value, a stray `#`-less line inside the fence) leaves the spine
   looking updated and reading stale.
2. Each state-block key still appears exactly once — `grep -c` each of
   `phase:`, `current_task:`, `last_commit_sha:`, `tests_passing:`,
   `last_precommit:`, `last_audit:`, `next_task:`. A count > 1 means a
   duplicate key slipped in; the YAML parser keeps the last occurrence,
   which is not necessarily the one you just wrote.

### Step 7d: When the spine's `last_audit:` line is multi-KB, swap by line index, not by character offset

> **Project-specific detail:** the blackgem-specific version of this
> section lives in the project notes —
> `$NOTES`, section
> "Step 7d".

# Lines are 0-indexed; a normal spine has 11–12 state-block lines
# before the audit. Verify by reading lines[66:84] first.
with open('.hermes/PROJECT.md') as f:
    lines = f.readlines()
# Discover the audit line dynamically:
audit_idx = next(i for i, l in enumerate(lines)
                 if l.startswith('last_audit:'))
# The new audit is a single string ending with '`'
new_audit = ('last_audit: `...full text...`\n')
lines[audit_idx] = new_audit
with open('.hermes/PROJECT.md', 'w') as f:
    f.writelines(lines)
```

This works no matter how embedded the old audit is (multi-KB, with
embedded `\n`, with backticks the YAML parser hates). The full patch
args stay small (single-line replacement of an indexed list slot);
the gate evaluation runs once.

If the audit line itself is the multi-thousand-chars payload, shrink
the new audit to a pointer-style summary (one paragraph) that points
at the closed/ FW entry's `## Resolution` section + the DATA-MODEL.md
§ Deviations bullet. The spine's discipline is "one-line summary in
`last_audit`, full trail in DATA-MODEL.md" — the audit stays a
navigation index, not an audit log.

### Step 7e: When the session budget is running out

A hard budget ceiling is a close-out trigger, not a reason to keep
implementing. When the user says the plan is exhausted — or you can see
the budget going — switch modes immediately:

1. **Stop all code work.** Do not start, finish, or polish an
   implementation. A half-finished edit is cheaper to abandon than to
   half-land.
2. **Salvage what the children produced, first.** Their findings,
   commits, and probe evidence are the session's value — and they live
   in the live transcripts, not in your context. Pull them out before
   anything else, because a budget cut can truncate the transcripts too.
   The extraction recipe lives in the `$MERGE_GATE_SKILL` skill, in
   its failure-writeback reference.
3. **Write the salvage into its durable home.** A finding that lives
   only in chat is a finding the next session never sees. If the
   children were implementing a future-work entry, that entry is where
   the partial state and the open findings belong — update it in place
   rather than leaving it `status: idea` with the truth living nowhere.
   If they were reviewing (within the fix loop), record the round's findings
   in the entry's `## Review findings` so a fresh session can continue the
   fix loop from there; only at the round cap does the entry become
   `review-blocked`.
4. **Push what is durable, park what is not.** Commit the docs/state
   writeback and push it. Leave the unfinished branch on origin,
   unmerged, with its SHA named in the entry so the next session
   cherry-picks the good commits instead of re-implementing.
5. **Report in one brief** — what landed, what is parked, what the next
   session must do, and anything you deliberately did not do.

The discipline: a budget-exhausted session that ends with a green
`development`, a parked branch, and a durable record of the open
findings is a SUCCESS. A session that keeps coding until the budget
dies mid-write leaves the repo in a state nobody can reason about.

**Do the writeback as a NEW edit to the target branch's copy of each
file** — `development` usually moved past the phase branch's base while
the review ran, so the same doc file can differ between them. Diff
before you apply; see the writeback pitfalls in `$MERGE_GATE_SKILL`.

### Step 8: Report

Send a tight brief to the user (in Discord, if that's the platform). Include
ONLY verifiable outcomes:

- ✅ / ❌ per task exit criterion
- `$GATE_COMMAND` tail (last 10 lines)
- Commit SHA(s)
- What got ticked
- What got deferred (with reason)

Do NOT include:
- The full plan file contents
- The full subagent transcript
- Generic "I worked on this" prose

## Pitfalls

> **Project-specific detail:** the blackgem-specific version of this
> section lives in the project notes —
> `$NOTES`, section
> "Pitfalls".

### Judge a child's liveness by transcript mtime, not by status

`delegate_task(action='list')` reporting `running` means the runtime has
not given up on the child. It does not mean the child is working. A
child that launched a long command in the background and then waited on
it sits at `running` for as long as the runtime tolerates, and if it
never polls the output file it stays there indefinitely after the command
has already finished.

Check the append-only transcript's mtime against the clock:

```bash
date '+%T'
stat -c '%y' ~/.hermes/profiles/hermes2/cache/delegation/live/<id>/task-0.log
tail -5 ~/.hermes/profiles/hermes2/cache/delegation/live/<id>/task-0.log
```

Under 10 minutes old is alive. 10 to 25 is slow but plausible for a long
probe; record it and leave it alone. Over 25 with the manifest still
saying `running` is stalled, and the remedy is a steer, not a wait:
tell the child to stop investigating and emit what it has, and paste in
any result you already hold so it does not have to re-derive it. A child
that burned its budget waiting on a finished background command will
happily take the steer and report, but it will not come back on its own.

Do not re-dispatch the same long task in response to a stall. Salvage the
transcript first: what it established before wedging is usually the
expensive half of the answer.

### A second session may own the checkout — land your docs elsewhere

Before editing a shared repo's tracked files (spine docs, design book) while
another session or a cron dispatch might be mid-cycle on the same checkout,
check ownership: `git branch --show-current`, `git status --short`, the newest
`cache/delegation/live/*/manifest.json` with a `running` task, and recent
messages in the profile's `state.db` for a live local session. If the repo is
owned (dirty tree, another branch checked out, a live delegation on it), your
edits either dirty the other session's clean-tree gate check or get swept into
its commits.

Land the change in a temporary git worktree on the target branch instead:

```bash
git worktree add <scratch>/wt-<name> development   # fails if development IS the branch checked out in the main tree
git apply <patch>            # edit, run the checkers (spine-lint / wiki-stale), commit, push
git worktree remove --force <scratch>/wt-<name>
```

A worktree can only check out a branch the main tree does not have checked out;
this works when the other session is on a phase branch and you need to commit
to `development`. If the working tree was accidentally edited first, back it out
with `git checkout -- <files>` (save the diff as a patch first) rather than
leaving the other session a dirty tree.

### Verification gate mechanics (when the spine-write gate fires)

> **Project-specific detail:** the blackgem-specific version of this
> section lives in the project notes —
> `$NOTES`, section
> "Verification gate mechanics".

### Project-specific patterns

> **Project-specific detail:** the blackgem-specific version of this
> section lives in the project notes —
> `$NOTES`, section
> "Project-specific patterns".

### Dispatch prompt hygiene

> **Project-specific detail:** the blackgem-specific version of this
> section lives in the project notes —
> `$NOTES`, section
> "Dispatch prompt hygiene".

### User-style gates

> **Project-specific detail:** the blackgem-specific version of this
> section lives in the project notes —
> `$NOTES`, section
> "User-style gates".

### Dispatcher bookkeeping

> **Project-specific detail:** the blackgem-specific version of this
> section lives in the project notes —
> `$NOTES`, section
> "Dispatcher bookkeeping".

### Dispatcher-absorbed close-out (subagent budget-cap pattern)

> **Project-specific detail:** the blackgem-specific version of this
> section lives in the project notes —
> `$NOTES`, section
> "Dispatcher-absorbed close-out".

## Templates

- `references/PROJECT.md.template` — starting point for a new project's spine
- `references/subagent-prompt.template` — scaffold for the scoped subagent prompt
- `references/stall-intervention.md` — diagnosing + steering a subagent that reads instead of writes
- `references/wall-clock-fixture-drift.md` — calendar-drift test failures and the two remediation recipes

## Verification

The first time you run this skill end-to-end on a real project, verify:

1. The spine exists and parses correctly.
2. The subagent's prompt is under 5 KB (counter `wc -c`).
3. The subagent completed the task.
4. The spine's Current state block was updated.
5. The user got a brief reply with verifiable outcomes.

If any of these fail, fix the dispatcher before running it again unsupervised.