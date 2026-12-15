---
name: blackgem-merge-gate
description: Use when merging a blackgem branch into development.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [code-review, merge, git, blackgem, verification]
    related_skills: [blackgem-dispatch-verify, task-dispatch, future-work-triage]
---

# blackgem-merge-gate

The gate between "the task branch is done" and "the code is on
`development`".

A subagent implements; **a different subagent, with fresh eyes and no
knowledge of the implementer's narrative, decides whether the work is
allowed to land.** Pass -> merge into `development`. Fail -> the
dispatcher **fixes every BLOCKER/MAJOR finding on the branch in the same session**, then
a fresh reviewer re-checks ONLY the fix delta; repeat until PASS or the
round cap (4 rounds: round 1 = initial review, rounds 2-4 = delta
verification). Still failing at the
cap -> park the branch and escalate to the user. Nothing lands on `development`
until an independent reviewer says yes.

The rule that makes this worth the tokens: **the reviewer never sees the
implementer's summary.** It gets the spec, the diff, and the repo rules,
and forms its own judgment. A reviewer that reads "I implemented X, tests
are green, verified by reverting" is a rubber stamp with extra steps.

## When to use

- A `phase/X.Y-slug` branch has been implemented, verified by the
  dispatcher, and is ready to fold into `development`.
- The user says "merge it", "close it out", "fold it in", "ship the branch".

Do NOT use for:

- Doc-only diffs (no `apps/**` changes) -> the gate is skipped, see
  Step 1. A reviewer subagent on a markdown edit is a waste of 200
  tool calls.
- Hotfixes on `main` -> those follow the design-doc hotfix path, not
  the phase-branch path.
- Reviewing work that is not on a branch (dirty working tree) -> commit
  it to a branch first.

## Preconditions

- The branch is committed, pushed to origin, and the working tree is clean.
- `mix precommit --seed 0` is GREEN on the branch (the dispatcher ran it
  in `blackgem-dispatch-verify` Step 2, again after each fix round).
  Round 1 (the initial review) runs the gate once more to confirm it
  independently — ONE full gate run for that reviewer, no re-run after.
  Delta rounds (2-4) do NOT re-run the full gate: the dispatcher already
  ran it green on that exact tip; the delta reviewer runs only the
  targeted test files and checks the tip SHA first. A red gate never
  reaches the reviewer.
- The task has an identified FW entry (see Step 5b for the no-FW case).

## The flow

```
implementer subagent -> phase/X.Y-slug (committed + pushed)
        |
        v
dispatcher verifies (blackgem-dispatch-verify ladder)
        |
        v
[ THIS SKILL: the merge gate ]
   Step 1  applicability  -> skip for doc-only diffs
   Step 2  freeze branch  -> record SHA, ensure clean tree
   Step 3  dispatch reviewer(s) with the spec + diff, NO implementer narrative
   Step 4  read the verdict (fail-closed on unparseable)
        |
   PASS  -> Step 5a  close-out chore -> merge -> post-merge gate -> push -> spine
   FAIL  -> Step 5b  fix every BLOCKER/MAJOR finding NOW -> push ->
             re-review the FIX DELTA (round N+1, fresh reviewer) ->
             PASS -> Step 5a ; FAIL -> fix again, until the round cap (4)
             still FAIL at the cap -> park the branch + escalate to the user
```

## Step 1 — Applicability check

The question is not "does it touch `apps/**`" — it is "does this diff
change anything that runs". A CI workflow, a compose file, or a
`config/*.exs` line changes production behaviour and needs the gate
exactly as much as a LiveView does.

```bash
# Everything the diff touches, minus the markdown allowlist.
git diff --name-only development...BRANCH | grep -vE '\.md$'
```

- **Empty output -> skip the gate.** The diff touched only markdown
  (`design/**`, `*.md`) — no code, no config, no workflow. Record
  `review_status: skipped` on the spine and go straight to the
  close-out + merge. Doc-only diffs are verified by the dispatcher's own
  file checks, not by a subagent.
- **Any output -> the gate applies.** Run it.

### A grep on a FILE is not a check on CODE

When the branch adds a check that greps a source file for a string,
the string can live in a COMMENT. A test that asserts on a raw
substring of `mix.exs` passes while the thing it claims to pin is
deleted — because `mix.exs` explains the switch names in prose right
next to the steps.

Ask of every string-matching assertion: **could this pass with the
code absent?** If the file being grepped documents the very thing being
asserted, the answer is yes, and the assertion is vacuous.

The fix is to parse instead of grep. In Elixir that is
`Code.string_to_quoted/1` + `Macro.prewalk/3` to extract the AST — a
comment is not an AST node, so it cannot satisfy an assertion about a
list element. Assert on the exact element LIST, in order. Then add one
behavioural test that runs the real thing and watches it fail; shape
assertions alone can all be satisfied by a file that merely LOOKS
right.

This exact shape cost a full review round on 2026-11-28: the alias
test passed with the step deleted, and BOTH reviewers had to prove it
by reverting the fix.

### A test that shells out to `mix` fights the parent gate

A reviewer will sometimes find a test that runs `mix` in a SUBPROCESS
(the usual shape: prove a flag actually fails the build). That
subprocess shares the checkout and the `_build` with the parent
`mix precommit`, and there are three ways to get it wrong. Each one
produces a misleading PASS, so a reviewer must check all three:

1. **Probe file OUTSIDE the project tree.** `mix test` only compiles
   files INSIDE the project. A probe in `/tmp` produces no warning at
   all; the subprocess exits 0 with "0 tests" and a test asserting
   "exit code != 0" passes for a reason unrelated to what it claims.
2. **Probe file INSIDE the tree named `*_test.exs`.** The parent's own
   `test --warnings-as-errors` step loads every `*_test.exs` under
   `test/`, so it compiles the probe and the PARENT gate aborts with
   the probe's warning — the parent fails on a file it was never told
   about.
3. **Any probe inside the tree shares the parent's `_build`.** `mix
   test` consolidates protocols into `_build/<env>/consolidated/`, and
   Mix's consolidation does `File.rm_rf!` on that directory BEFORE
   rewriting it (mix/compilers/protocol.ex). `--no-compile` does NOT
   stop this — consolidation still runs and still deletes. The
   subprocess can therefore tear the parent's consolidated protocols
   mid-run, and any test loading one during that window fails. Symptom:
   an intermittent failure in a test file the probe never touched.

**The shape that works: probe in a STANDALONE Mix project in a temp
directory.** It has its own build dir and its own consolidation, so it
shares nothing with the parent. It compiles in under a second.
(`MIX_BUILD_PATH` also isolates the writes — 0 files touched — but
forces a cold compile of the umbrella, ~63s, which blows the 60-second
test timeout.)

**And require a CONTROL.** The same probe without the flag must exit
0. Without that comparison, "the subprocess exited non-zero" does not
show the flag caused the exit — an unrelated failure (missing mix.exs,
a path matching no file, a dependency that will not compile) satisfies
the same assertion.

**And assert the REASON, not just the exit code.** Name the specific
warning the probe planted, and Mix's own abort line. "The output
mentions a warning" is not "the output reports THE warning".

Seen in the wild on 2026-11-28: the behavioural half of the alias
test got all three wrong and still passed.

### A written rule can itself be the bug

The repo's own CONTEXT.md and BINDINGS.md carried a version of this rule
that was WRONG — it said to probe inside the tree, name the probe `.ex`
so the parent would not load it, and pass `--no-compile`. Following that
rule faithfully is what produced the intermittent failure, because the
third hazard survives `--no-compile`.

So when a reviewer finds a documented rule that conflicts with the code,
the finding is not "the implementer deviated from the rule" — it is "the
rule is wrong". Fix the rule in place, in the same change, and say in the
commit why the old wording misled. An appended "UPDATE: actually..."
section leaves two rules in the file, and the next reader follows the
wrong one.

**Check the rule's own advice against the source before shipping it.**
The wrong rule read plausible because it was specific and had a
mechanism attached. Plausibility is not verification.

`apps/**` is NOT the allowlist, and the old
`git diff --stat development...BRANCH -- apps/` check was wrong. On
2026-10-26 it would have skipped the gate on
`phase/4.6.x-release-prep` — which adds a GitHub Actions cosign release
workflow and rewrites the GHCR image path in `docker-compose.yml`. A
release pipeline that signs and pushes images is not a doc-only diff.

## Step 2 — Freeze the branch

### Step 2a — Mechanical hygiene runs BEFORE the reviewer, not after

**The reviewer judges code. A script judges docs.** Run the checkers
first and fix what they report before spending a reviewer on the branch.
Doc-drift findings are unbounded and self-renewing: every round's fixes
move the lines the docs cite, which manufactures the next round's
findings. A gate that reviews doc hygiene and code correctness in one
pass will churn on prose forever while the code underneath never gets a
verdict.

The checkers already exist. If they run AFTER the review, a reviewer keeps
finding by hand what a script should have refused. Run them now:

```bash
~/.hermes/bin/wiki-stale
~/.hermes/bin/spine-lint .hermes/PROJECT.md --fw-dir ~/vault/blackgem/future-work
export PATH="$HOME/.asdf/shims:$HOME/.asdf/bin:$PATH"
mix format --check-formatted      # exit 0: a non-format-clean tip fails CI's clean-tree step
```

Every FAIL must be fixed on the branch, or explicitly waived in the FW
entry with a reason, before the reviewer is dispatched. A branch that
reaches the reviewer with a red checker is a wasted review round.
`mix precommit` runs `mix format` as a WRITE, so a green local gate never
proves the tip is format-clean; `mix format --check-formatted` is the
checker that matches CI. Commit the format rewrite as its own commit
rather than reverting it — a reviewer can and will fail the branch for it.

**Any code change that shifts lines re-breaks the wiki, so run `wiki-stale` right after the fix commits, not only at review time.** `docs/code-wiki/*.md` cite `file.ex#L<n>` and `file.ex:<n>`; inserting lines in a cited function makes every citation below it stale, and the tool only tells you the old line and what is now there. Refresh in bulk: list the citations the checker reports, find each target's new line with `grep -n 'def <fn>' <file>` (or the quoted snippet), then script the `#L<old>` → `#L<new>`  replacement across the wiki files and re-run `wiki-stale` until it prints FRESH. Confirm `git diff --stat docs/code-wiki` touches only the wiki files before committing (`docs(wiki): refresh citation line numbers`).

**A behaviour change invalidates wiki PROSE, not just line numbers.** When the branch changes what a sentence says the code does (the wiki said the platform-admin clause fires only on a bare scope; the fix makes it fire regardless of org membership), a line-number-only refresh leaves a wiki page that states the old behaviour as truth. Fix the offending sentence in the same wiki commit and say so in the commit body. The diff will then be line-number shifts PLUS prose edits, which is correct — do not revert it to satisfy the "line numbers only" shape.

**`wiki-stale` validates markdown links only — it does NOT read `# path:line` comments inside fenced code blocks.** A wiki trap section that quotes the old code in a fenced snippet with its `# apps/.../authz.ex:184` comment still passes `wiki-stale` as FRESH after the function moved and its body changed. After editing any function the wiki quotes, grep the wiki for a distinctive token of the OLD body (`grep -n 'organization_member: nil' docs/code-wiki/*.md`) and update the snippet + its line comment by hand.

The same bite happens at close-out: the `03-DATA-MODEL.md` deviation bullet is inserted at the TOP of the Deviations section, so every line below it moves, and `wiki-stale` checks citations into design docs as well as into `apps/`. After the close-out commit and the merge, run `wiki-stale` on the merged tree again and re-point whatever shifted (both the `file.md#L<n>` and the `file.md:<n>` forms exist in the wiki) in a follow-up commit on `development`. A green wiki-stale before the close-out does not survive the close-out.
`spine-lint`'s `review-round-cap` FAIL fires only when `review_round` is past
the cap (4). While the fix loop runs, `review_round` counts the rounds so far;
do not edit it to silence a FAIL that is actually firing.

**Re-measure the numbers the spine records before trusting them.** A spine
that carries `tests_passing` / `last_precommit` measured at an older SHA is
stale about the branch that carries it, and the dispatcher reads those
fields as current. Compare the recorded count and SHA against a fresh run
on the tip; a one- or two-test drift is normal and must be corrected in
the same pass, not left for the reviewer to notice.

Two consequences for the reviewer brief:

- **Doc-hygiene findings are out of scope for the reviewer.** A citation
  that moved, a stale SHA, a claim with no file:line — the checkers own
  those. The brief says so, so the reviewer spends its budget on
  behaviour, authorization, tenancy, test quality and design.
- **A claim-audit pass stays in scope, but narrowed.** A reviewer still
  checks claims that are about BEHAVIOUR ("this guard raises before the
  write", "this path returns 403"), because no script can read a
  sentence and know what the code does. It does not re-check whether a
  line number in a markdown bullet still points at the right line.

```bash
git branch --show-current          # must be the phase branch
git status --short                 # must be empty
git rev-parse HEAD                 # the SHA the review is pinned to
git push origin BRANCH             # reviewer reads origin, not your tree
```

The review is pinned to **one SHA**. If the branch moves after the
review, the verdict is void — re-run the gate.

## Step 3 — Dispatch the reviewer

The reviewer is a **fresh `delegate_task` subagent**. Read the brief from
`references/reviewer-brief.md` and fill it in.

### Give the reviewer a budget

An unbounded reviewer does not finish. On 2026-10-26 the two Task 6.2
reviewers ran **107 minutes and 479 tool calls** and were both killed
by a provider 429 on the final turn — so the review produced findings
but no verdict, and the branch had to be parked on a salvage.

The brief must state a budget in the goal itself (not just in a
reference the child may not read):

```text
BUDGET: ~90 tool calls and ~45 minutes. Spend it on the checklist.
When you reach the budget, STOP investigating and emit the verdict with
whatever you have established. A partial review WITH a verdict is worth
more than a complete review with no verdict.
```

The dispatcher watches for the budget being hit (Step 6b of
`task-dispatch`): a reviewer past ~45 minutes with no verdict is
steered to emit what it has, not left to run.

### Three environment rules the brief MUST carry

These are not optional polish — each one cost real time on 2026-10-26:

1. **Run the full gate ONCE, first.** `mix precommit --seed 0` on this
   repo takes ~90 seconds clean and the reviewers ran it **25 times**
   between them (10 + 15), because every probe file they added or
   removed changed the tree and made the previous numbers look stale.
   The gate's numbers do not change unless the tree changes, and the
   reviewer does not change the tree. After the first gate run, use
   targeted `mix test <file>` — never the full suite again.
2. **Probe test files never go in the repo.** `apps/*/test/` is
   tracked. A probe file there changes the gate's test count, forces a
   re-run, and violates the read-only contract. Probes belong in the
   detached worktree (Step 7 of the brief), never in the checkout.
3. **Every `mix` command that touches the database needs
   `MIX_TEST_PARTITION`.** The test DB is one shared database for the
   whole host. Two reviewers on the same partition contaminate each
   other's rows and produce failures that vanish when the other
   process stops. Give each reviewer its own partition suffix
   (`_revprimary`, `_revadversarial`).

### The reviewer must audit the branch's CLOSE-OUT CLAIMS

Docs, code comments, commit messages and the build-sequence row all
make claims about code ("checks A and B", "raises Y here", "N commits
from SHA Z"). The next session reads those as truth, so the reviewer
CHECKS them against the code instead of reading them. Three shapes
recur: compound claims where one half was assumed, mechanism claims in
code comments, and numbers/SHAs that `git rev-list --count` and
`git rev-parse` settle mechanically.

Report each false claim as a finding WITH the commit that introduced
it: provenance separates a one-off slip from a systemic pattern, and
only the pattern justifies a task against the whole process.
Checklist: `references/claim-verification.md`.

Two reviewer roles. **Primary** always; **adversarial** conditionally.

```python
delegate_task(
    tasks=[{
        "goal": PRIMARY_BRIEF,        # from references/reviewer-brief.md
        "context": REVIEW_CONTEXT,    # repo, branch, base, spec paths, rules
        "output_schema": REVIEW_VERDICT_SCHEMA,
    }]
)
```

`REVIEW_VERDICT_SCHEMA` (use `output_schema` so the verdict is validated
mechanically — an unparseable verdict is a FAIL, not a guess):

```json
{
  "type": "object",
  "required": ["verdict", "summary", "findings", "gate_run"],
  "properties": {
    "verdict": {"type": "string", "enum": ["pass", "fail"]},
    "summary": {"type": "string"},
    "gate_run": {"type": "string"},
    "findings": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["severity", "file", "title", "detail", "suggestion"],
        "properties": {
          "severity": {"type": "string", "enum": ["blocker", "major", "minor", "nit"]},
          "file": {"type": "string"},
          "line": {"type": "string"},
          "title": {"type": "string"},
          "detail": {"type": "string"},
          "suggestion": {"type": "string"}
        }
      }
    }
  }
}
```

**Inline the JSON shape in the brief too — the schema param alone is not
enough.** `output_schema` tells the runtime what to validate against, but
the child writes prose unless the brief says otherwise. A reviewer that
returns a prose summary (or a fenced code block, or a top-level array)
fails validation with a shape error, and the runtime's retry re-runs the
review from scratch: the findings the reviewer already derived are lost
and the second pass costs as much as the first. So
`references/reviewer-brief.md` restates the exact object shape in both
briefs and requires the child's final message to be that object and
nothing else — no prose, no markdown fence.

**Spawn the adversarial reviewer too when the diff touches any of:**

- `apps/bg_web/**` importing `Ecto` or `Bg.Core.Repo` (the BG1001 boundary)
- `Bg.Authz`, `permission_keys`, `can?`, roles, bundles
- `priv/repo/migrations/**` (schema + rollback safety)
- `Bg.Core.Repo` queries (tenant isolation: is the org filter present?)
- `config/*.exs`, secrets, `String.to_atom`, `raw/1` in templates
- anything under `apps/bg_api/**` (public surface)

Both reviewers must pass. The adversarial brief is in
`references/reviewer-brief.md`.

### A re-review round judges the PRIOR round's findings ONLY

Round N+1 (after the dispatcher fixes round N's findings) is a FIX
VERIFICATION, not a fresh audit. Give the reviewer:
- the prior round's finding list (the union) — per finding: fixed or not,
  and which regression test locks it (a test that stays GREEN when the fix
  is reverted does not lock it; a finding with no such test is still open);
- the **delta diff only** (`git diff <last-reviewed-sha>..<new-tip>`);
- the defects-a-fix-can-introduce checklist: a guard skipped to match
  another path's semantics, a context gate that now refuses a legal caller,
  a rescuing `case` that swallows a real error, a test made vacuous.
It does NOT re-audit the whole branch and does not take the spec again.
Fresh child, same verdict JSON schema, same one-gate-run rule. Spawn ONE
reviewer, not two — unless the fix delta itself touches authz, migrations,
core queries or config (then the adversarial brief applies to the delta).

**A FAIL whose findings are all mechanical (format cleanliness, dead
scaffolding) is fixed in place, as a normal fix-loop round.** The
findings name no behaviour defect, the fix is one commit; fix it on the
branch, push, then dispatch the round-N+1 delta reviewer pinned to the
new tip. Its checklist is that delta diff only, `mix format
--check-formatted` exit 0, the gate green, `git status --short` EMPTY
after the gate run (the precommit alias runs `mix format` as a write, so
a dirty tree after the gate proves the format fix is incomplete), and no
new defect. Budget it small (10-15 calls, ~10 min). The reviewer is a
fresh child, not the reviewer that raised the finding and not the
dispatcher.

**Applying the confirm's nits moves the tip again.** Every commit made after
a PASS retires that verdict — including a nit fix or a docs commit. So when
the confirm returns PASS with nits: apply them, push, then run ONE MORE tiny
delta confirm (8-12 calls, ~6 min) pinned to the final commit before retiring
the FW entry and merging. Do not retire the entry (or bump its `merge-sha`
placeholder) while a confirm is still in flight: retirement marks `fixed`, and
the `review-sha` it records must be the tip that had a PASS.

### Reviewer route and an empty verdict

The reviewer must run on the profile's strongest reviewer route; pick it when
dispatching (see the `minimax-model-pairing` skill for which route that is).
The dispatch tool tells you which route the child actually got; if the user is
evaluating a model, confirm it rather than assume it.

**`option` goes inside the task entry, not at the top level of
`delegate_task`.** Pass it as a key of the task dict (`tasks=[{"goal": ...,
"option": "advisor", ...}]`). A top-level `option` is silently ignored —
the runtime returns a `_warning: "option: not a parameter of
delegate_task and was probably ignored"` and the child runs on the default
executor model. Check the delegated completion's `Model:` line: it names
the model the child actually got, so a primary reviewer that came back on
the executor route is a re-route, not a review you can accept.

**If the reviewer comes back with ZERO text, check the route first.** A model on
the anthropic endpoint can think until `max_tokens` and return nothing (measured:
3/3 samples, ~28k chars of thinking, `stop_reason: max_tokens`, `textlen=0`). An
empty verdict is not a "pass" and not a "fail" — it is a broken route, and Step
4's fail-closed rule would park a good branch over a transport problem.

### Independence rules for the dispatch:

- Do NOT paste the implementer's summary, its commit messages as prose,
  its test counts, or its "verified by reverting" claims. The reviewer
  verifies those itself.
- DO paste: repo path, branch name, base branch, the spec/plan file path,
  the build-sequence row path, the FW entry path, the toolchain PATH
  prefix, and the repo's hard rules.
- The reviewer runs read-only: it may run `mix precommit --seed 0`,
  `mix test`, `git show`, `git diff`, `grep`. It must NOT commit, push,
  merge, or edit **production** files.
- **But it MAY add test files.** A reviewer that proves the branch wrong
  and leaves the proof outside the tree has produced a finding nobody can
  reproduce — that is exactly what happened on FW-068: 12 findings, all
  probe-verified, every probe test written outside the tracked tree, so
  none of it could be re-run by anyone else. The rule is:
  - **MAY** create new test files (untracked additions under `test/`),
    and MAY modify them while iterating.
  - **MUST NOT** modify existing production code, existing tests that
    already pass, or any file the branch under review touched.
  - The probe tests must be **committed** with the findings, so the next
    session can re-run them.
- The reviewer runs in the SAME workdir (the branch is already checked
  out). Tell it to leave the tree clean and never to "fix what it finds".
- The goal string must not contain angle-bracket markup — the runtime
  rejects the whole dispatch for an unexpanded template marker. Write
  "the Layouts.app wrapper", never "the Layouts.app tag in angle
  brackets". Same for any placeholder.

## Step 4 — Read the verdict (fail-closed)

```text
verdict == "pass"             -> continue to Step 5a
verdict == "fail"             -> Step 5b (fix loop: fix now, re-review delta, round N+1)
unparseable / missing verdict -> Step 5b (treat as fail)
schema_valid == false         -> Step 5b (treat as fail)
```

A FAIL opens the FIX LOOP (Step 5b): the dispatcher fixes the round's findings
on the branch and re-reviews the delta. Only if the round cap is reached with
the gate still failing is the branch parked (Step 5c).

### If the child DIED, that is not a schema failure

Check the child's exit reason before you re-steer. A provider error
(429, "token plan usage limit", "not processed"), a budget cut, or a
crash means **the child is gone and there is nothing to re-steer** — it
will not answer another message. Go straight to the salvage path
(`references/failure-writeback.md`): read the transcript, recover whatever
findings it established, record them against that round in the FW entry,
and treat the round as FAIL — the fix loop fixes them and a fresh delta
reviewer runs the next round. Only a round that ends with no recoverable
findings and no verdict at the cap parks the branch.

Re-steer only when the child is ALIVE and its envelope was wrong.

**A schema rejection is not a bad review — it is an unreadable one.** The
runtime rejects a verdict whose shape does not parse, and the child's
retry starts the review over rather than reformatting what it already
found. So when `schema_valid == false`, the review work may be sound and
only the envelope is broken. Before parking a good branch, spend one
re-steer: hand the child the exact JSON shape plus the findings it
already derived (its own rejected summary carries them), and tell it to
re-emit them as the required object without re-reviewing. One re-steer.
If it does not produce a parseable verdict, Step 5b — fail-closed stands
for the merge decision either way; the re-steer only decides whether the
branch is parked or salvaged.

**The re-steer MUST paste the full schema, not just the error.** The
runtime's own retry message deliberately withholds the schema ("Reply
with ONLY the corrected JSON object matching the OUTPUT CONTRACT schema
from your task context") and the child's context has usually been
compacted by then — the compaction summary does NOT carry the OUTPUT
CONTRACT block, so the child cannot see the required keys and starts
re-deriving the entire review instead of reformatting it. On
2026-10-26 that cost ~95 tool calls re-reading files the reviewer had
already read. Your re-steer has to carry the schema itself:

- paste the full JSON schema inline (all four keys, the `findings`
  item shape, and every enum value),
- paste the findings the child already established,
- name the next action explicitly: emit this JSON as the final message,
  do not re-read the repo, do not re-run the gate.

**Check whether the child wrote a verdict file before you re-steer.**
Reviewers that write the JSON to a scratch file first survive a
compaction intact, and that file is a better source for the re-steer
than the live transcript:

```bash
ls -la ~/.hermes/cache/scratch/*verdict*.json 2>/dev/null
```

The glob must be loose. On 2026-10-26 the salvage file was written as
`fw-068-review-verdict.json`; the tight `review-*verdict*.json` glob in
this skill would have MISSED it and lost the whole review. Any
`*.json` in scratch with `verdict` in the name counts.

If one exists, hand its contents back to the child verbatim. If it does
not, fall back to the live transcript (below).

**The child's own final message is what makes the re-steer possible:** the
live transcript at
`~/.hermes/cache/delegation/live/<delegation_id>/task-N.log` keeps the
full text of every assistant message, including the rejected summary and
every probe it ran. Read it before deciding the review was worthless.

Any finding with severity `blocker` or `major` forces `fail` even if the
reviewer said `pass` — the dispatcher is the tiebreaker, not the
reviewer's self-assessment. `minor` and `nit` findings do not block the
merge. Each one still gets **its own short FW entry** filed in
`~/vault/blackgem/future-work/<category>/` (binding E9 in
`.hermes/BINDINGS.md`): frontmatter + one sentence naming file:line + a
`**Fix:**` line. File it **when the round raises it** — not at close-out —
so a later round or a cap-park cannot lose it. The FW entry's Resolution
section may also mention them, but the short entry is the record triage
reads — a finding that lives only in a closed entry is never ranked again.

Before accepting a PASS, the dispatcher checks the reviewer actually did
the work:

```bash
# A reviewer that edited PRODUCTION files is not a reviewer, it's a fixer.
# New test files are expected and required — they are the evidence.
git status --short                    # Only NEW test files may appear.
                                      # Anything else: capture the diff,
                                      # revert it, treat the verdict as FAIL.
```

**Exception:** new untracked test files under `test/` are the reviewer's
probe tests. They are the reproducible evidence for its findings and MUST be
committed alongside the findings — see Step 5b. A reviewer that adds zero
test files for a FAIL verdict has asserted findings nobody can re-run; treat
that as an incomplete review.

## Step 4c — Audit the close-out claims before landing

The close-out chore (ticking the build-sequence row, the DATA-MODEL
deviation bullet, the FW entry's Resolution) is hand-written prose
about code, so it carries the same failure mode the review found:
claims nobody checked. Before merging, verify that each named guard
exists on the path the text names, that every "checks A and B" has
BOTH halves reachable, that counts and SHAs match `git rev-list
--count` / `git rev-parse`, and that every "raises Y" raises on the
cited path. A close-out claim naming no implementing file and line is
a story, not a record: cite it or cut it.
`references/claim-verification.md`.

## Step 5a — PASS: land it

Order matters. The close-out chore commits on the **phase branch**, then
the merge brings it into `development`.

1. **Close-out chore** (if the implementer did not already do it):
   tick the `09-BUILD-SEQUENCE.md` row, append the `03-DATA-MODEL.md`
   deviation bullet, retire the FW entry (flip status, append the
   `## Resolution` section including the review verdict, `git mv` to
   `closed/`, update both READMEs). See `blackgem-dispatch-verify`.
2. **Commit + push the phase branch.**
3. **Merge into `development`:**

```bash
git checkout development
git pull --ff-only origin development
git merge --no-ff BRANCH \
  -m "merge: fold BRANCH into development" \
  -m "Source-of-truth SHA: SHA_HERE (N commits by Your Name <you@example.com>).
mix precommit --seed 0 GREEN at PASSED/FAILED.
Independent review: PASS (N reviewer(s), 0 blocking findings)."
```

4. **Post-merge gate** — the merge itself can break what the branch had
   green (conflicts resolved wrong, ordering effects):

```bash
export PATH="$HOME/.asdf/shims:$HOME/.asdf/bin:$PATH"
mix precommit --seed 0 2>&1 | tail -10
echo "exit: $?"
```

If the post-merge gate is RED, the merge introduced a regression:

```bash
git reset --hard PRE_MERGE_SHA_ON_DEVELOPMENT   # development is local, not pushed yet
```

then treat it as a FAIL (Step 5b) — but file it as a **merge** finding
(the branch was fine, the merge broke it), and re-run the gate after the
fix.

5. **Push:** `git push origin development` and `git push origin BRANCH`.
6. **Spine:** `review_status: pass`, `last_review` line, updated
   `last_commit_sha` / `tests_passing` / `last_precommit`.

**Name the merge commit in the close-out prose with a placeholder, then
fill it.** The spine's `last_commit_sha` / `last_commit_subject`, the
build-sequence row, the DATA-MODEL bullet, the CONTEXT phase table and
the vault FW Resolution all name the merge commit, which does not exist
until step 3 runs. Write `MERGE_SHA_PENDING` in the close-out commit on
the branch, merge `--no-ff`, then commit on `development` replacing the
placeholder with the short merge SHA in every file (app repo AND vault),
and push. Cleaner than the amend cascade in
`blackgem-dispatch-verify`: no published history is rewritten, and a
grep for the placeholder proves none is left. Also: `spine-lint`'s
`sha-consistency` check requires `last_commit_sha` to resolve AND its
subject to match, so the placeholder fails the lint until the fill-in
commit lands — expected mid-flight, not a finding.

## Step 5b — FAIL: fix every BLOCKER/MAJOR finding now, re-review the delta, repeat to the cap

A FAIL is not a stop. The dispatcher that ran the gate fixes every
BLOCKER and MAJOR finding of the round on the branch in the SAME session,
pushes, and dispatches a fresh reviewer to check ONLY the fix delta
(round N+1). Minor/nit findings do not block (see the fix loop below;
E9 short entries). Then:
PASS -> Step 5a. FAIL -> fix again. Repeat until PASS or the round cap
(4 rounds, see below). Only at the cap is the branch parked and the entry
marked `review-blocked` for the user.

The findings are still durable work items, not chat text: each round's
union list goes **into the FW entry's `## Review findings` section** (one
subsection per round), so the trail survives a crash and the next session
can read what was raised and what was done about it.

### Write the findings down CORRECTLY

The write-back is the record of the round. A wrong write-back is worse
than no write-back, because the next reader trusts it and skips work it
was supposed to do. Four rules:

1. **Every finding makes it in.** Take the reviewer's finding list and
   walk it item by item. Do not drop one because it seems minor, and do
   not drop one because the reviewer's summary mentioned it in passing.
   On 2026-10-26 the salvage verdict file held **7** findings and the
   FW-068 entry was written with **9** — including two probe-verified
   MAJORs (the activity-log emit that raises `Forbidden` *after* the
   row is already committed, and `create_task/2` writing no activity-log
   row at all) that never made it into the entry. The next session
   would have read the entry and fixed 7 of 9 defects.
   **A round with two independent reviewers carries BOTH finding lists, and
   the count is their UNION.** Each list looks complete on its own, so the
   write-back silently keeps only the one it found first, and every count
   check still passes while the other reviewer's MAJOR findings are gone.
   Enumerate the reviewers of the round before writing, and attribute the
   findings to them in the body.
2. **The counts must agree everywhere.** The FW entry's finding count,
   the spine's `last_review` line, and the commit subject all state the
   same number. The Task 6.2 close-out said "7 findings" in the spine
   while the entry listed 9 — two different numbers for the same
   review, which is how a reader ends up unsure which is true.
3. **Keep the severity the reviewer assigned** unless you have a
   concrete reason to change it, and say so in the entry when you do.
   The severity drives the triage ranking.
4. **Every finding carries its evidence** — the probe line or command
   output that proves it. A finding with no evidence is a lead, not a
   finding.
5. **Write the reviewer's findings VERBATIM. Do not re-verify them.**
   The reviewer's finding list IS the record of what is wrong with the
   branch. Do not re-run its probe tests, re-apply its revert matrix, or
   re-read the code to decide whether a finding is still true. Do not
   re-derive, re-word, re-rank or re-count the findings. Do not try to
   prove a finding is a false positive before writing it down.

   The review is pinned to a SHA. It describes THAT tree. If the branch
   has moved on since, that is not a reason to re-verify — the entry
   records the SHA the findings were raised against, and the next
   session re-checks them when it fixes them. Re-verifying costs an
   hour of tool calls and changes nothing: you either re-derive the same
   findings, or you contradict an independent reviewer with no new
   evidence.

   The ONLY checks you run on the finding list are mechanical:

   - the COUNT is identical on every surface (entry frontmatter, entry
     headings, spine `last_review`, spine `next_task`, commit subject)
   - the SEVERITY BREAKDOWN is identical on every surface
   - the reviewer's severity is preserved, unless you can name a concrete
     reason to change it (and then the entry says why)
   - any `blocker` or `major` forces `fail` even if the reviewer wrote
     `"verdict": "pass"`

   If a finding's evidence is thin, write it down as thin and mark it
   "re-verify before fixing". That note is for the next session — it is
   not a licence for this session to run a second review.

### The fix loop — same session, fresh reviewer per round

On FAIL the dispatcher fixes the findings itself (or via the implementer
child, one commit per finding or one commit for the round), on the branch:

**Start the fix branch fresh when `development` has moved.** The FAIL
writeback put a commit on `development` (the spine, the plan file), so
the parked branch no longer fast-forwards — and it must stay as it is,
because its SHA is what the round-1 verdict names. Cut
`phase/X.Y.x-<slug>-fixes` from `development`, cherry-pick the parked
branch's round-1 commits, then add the fix commits on top:

```bash
git checkout development && git pull --ff-only origin development
git checkout -b phase/X.Y.x-<slug>-fixes
git log --oneline development..phase/X.Y-<slug>     # the round-1 commits
git cherry-pick <sha1> <sha2> ...                   # all of them, in order
```

Leave the parked branch and the `review-branch` field pointing at it; the
round-2 verdict and the final merge name the new branch.

1. **Fix every BLOCKER and MAJOR finding in the round's union list.** Walk
   it item by item; an unfixed blocker/major fails the next round again.
   Each behaviour fix ships a regression test that goes RED when the fix is
   reverted.
   **`minor` and `nit` findings do not block the merge.** Each one gets its
   own SHORT FW entry (binding E9) **when the round raises it** — not at
   close-out, so a later round or a cap-park cannot lose it. Fix one in the
   loop only if it is a one-line thing you are already touching; otherwise
   leave it to the short entry and move on. Do NOT let a minor finding
   extend the loop.

   To confirm RED without losing the working tree: `git stash push -q --
   <the production files you edited>`, run the targeted test file with
   your own `MIX_TEST_PARTITION`, read the failure list for the new test
   names, then `git stash pop -q`. This is only safe while no reviewer is
   running its gate in the repo (see Pitfalls) — a reviewer's
   verify-by-revert still goes in a detached worktree.
2. **Gate + checkers:** `mix precommit --seed 0` (own partition), then
   `mix format --check-formatted`, `wiki-stale`, `spine-lint`; fix what
   they report before the reviewer sees the tip. Commit identity is
   `Your Name <you@example.com>` with the "Assisted by an AI assistant."
   credit line.
   Bump the spine's `review_round` (1-based) as each round starts so
   `spine-lint`'s `review-round-cap` (cap 4) sees where the loop is. Do not
   edit it to silence a FAIL that is actually firing.
3. **Push the branch** and record the new tip SHA.
4. **Round N+1 is a FIX VERIFICATION, not a fresh audit.** Dispatch ONE
   fresh reviewer (adversarial only if the fix delta itself touches authz,
   migrations, core queries or config). Its checklist is:
   - the prior round's finding list — per finding: fixed or not, and which
     regression test locks it (a test that stays GREEN when the fix is
     reverted does not lock it);
   - the **delta diff only** (`git diff <last-reviewed-sha>..<new-tip>`),
     looking for defects the fixes themselves introduced (a guard skipped
     to match another path's semantics, a gate that now refuses a legal
     caller, a test that passes vacuously).
   It gets the spec, the prior finding list, the delta diff, and the repo
   rules — never the dispatcher's narrative.
   **It does NOT re-run the full `mix precommit`** — the dispatcher ran it
   green on this exact tip and pushed it; the delta reviewer runs only the
   targeted test files (with its own partition) and checks `git rev-parse
   HEAD == new tip` first (a moved tip is fail-closed, re-pin). Budget
   ~20-30 calls, ~10-15 min. The delta brief is in
   `references/reviewer-brief.md` ("Delta re-review brief").
5. **Still FAIL after round N:** fix again, push, round N+1, until PASS or
   the round cap. **PASS at any round ends the loop** -> Step 5a.
6. **At the cap (4 rounds), park and escalate.** No further fix round.
   Write the findings into the FW entry with `status: review-blocked`,
   park the branch unmerged on origin, set the spine's `next_task` to
   ESCALATE (to the user) and hand him the rounds side by side.

### A cap-parked entry opens a gate on all other work

A `review-blocked` entry is **tier-0 unfinished business** in
`future-work-triage`: it outranks every fresh idea, bug, and feature —
including a fresh blocker. While it is open, **no new FW feature or
bugfix may be implemented**; the tier-0 fix comes first, and it does not
unblock the queue until its branch is merged into `development`.

That is deliberate, not punitive. New work built on top of unfixed
review findings inherits them, and the review already told us they are
there. The triage script detects the gate from the `review-branch`
field (not only from `status:`), so the branch must stay parked and
unmerged until the fix lands — do not merge it early to "clear" the
entry. See `task-dispatch` Step 3b.

1. **Locate the FW entry.** The FW ID comes from the spine's
   `current_task` line, the plan file header, or the build-sequence row
   (e.g. "Task 6.5 - FW-065 ..."). Look for the file in
   `~/vault/blackgem/future-work/<category>/`.

2. **Rewrite the FW entry in place** (it stays in its open category
   folder — `closed/` means DONE, and this is not done):

```yaml
---
id: FW-065
status: review-blocked          # new status — see the lifecycle below
captured: 2026-10-12
last-seen: 2026-10-12
source: "the user smoke browse 2026-10-12 (webapp walkthrough)"
severity: major                 # raised to the worst finding's severity
review-blocked-on: 2026-10-26
review-branch: phase/6.5-fw-065-conversation-markdown-only
review-sha: a100bfd
related:
  - FW-064
---
```

Append a `## Review findings (YYYY-MM-DD)` section. Format and worked
example: `references/failure-writeback.md`. When the fix loop ran, the
section carries one numbered subsection per round (round 1 = the initial
review; rounds 2-4 = each fix-verification delta), each with that round's
finding list and the status of each finding after the next round
(fixed / still open).

3. **No FW entry?** The task was a pure build-sequence task. File a NEW
   entry in `~/vault/blackgem/future-work/bugs/` with the next free FW ID
   (scan all frontmatter for the max, add one — do not reuse IDs), the
   same frontmatter shape, and the findings as the body. Add its row to
   `~/vault/blackgem/future-work/README.md`'s index table.

4. **Update the parent README index row** for the entry (Status column
   -> `review-blocked`).

5. **Park the branch.** Leave it on origin, unmerged. Do NOT delete it —
   it holds the partial work and the reviewer's findings reference it.
   Note in the FW entry that the branch exists with the SHA, so the next
   session can cherry-pick the good commits onto a fresh branch cut
   from `development` rather than re-implementing from scratch.

6. **Commit the writeback.** The FW entry lives in the VAULT repository
   (`~/vault/blackgem`, branch `main`) — that is where the next session's
   triage reads it. The spine lives in the application repository, so it
   is a second, separate commit:

```bash
# the entry, in the vault repo
git -C ~/vault/blackgem checkout main
git -C ~/vault/blackgem add future-work/...
git -C ~/vault/blackgem commit -m "docs(future-work): FW-065 review-blocked — N findings from independent review"

# the spine, in the app repo
git checkout development
git add .hermes/PROJECT.md
git commit -m "docs(spine): the FW-065 review is blocked with N findings"
git push origin development
```

The vault repo has **no `origin` remote** (`git remote -v` lists only `app`,
which points at the application repo). The entry commit is local only — do
not try to push it, and say so in the report rather than retrying.

7. **Spine:** `review_status: fail`, `last_review` line naming the FW
   ID, the finding count, the branch and the SHA. `current_task` stays
   on the same task; `next_task` names the FW entry as the fix target;
   `backlog_gate` says OPEN naming the FW ID. Bring the plan file onto
   `development` in the same commit if it lives only on the parked
   branch — `current_task_plan` otherwise fails `spine-lint` F1.

8. **Report to the user:** the findings, in one line each, with file
   refs. Say plainly that nothing was merged.

## The `review-blocked` FW lifecycle

```text
idea -> accepted -> promoted-to-task -> fixed-in-<branch>
                |
                +-> review-blocked   (round cap (4) hit still FAIL;
                |                     the entry stays in its open
                |                     category folder, findings inline)
                      -> the SAME session fixes, or a later session resumes
                         the fix loop from the entry's Review findings
                      -> fixed-in-<branch> (lands)
```

`review-blocked` is in the triage script's default status filter, so it
surfaces at the top of the next session's ranking. It is deliberately
**not** matched by the stale-frontmatter cross-check (a `review-blocked`
entry legitimately has partial fix commits on disk — those are the
attempt that was rejected, not a proof the bug is fixed).

## Loop guard — the round cap (4)

The fix loop is bounded: **4 review rounds max** (round 1 initial review,
rounds 2-4 fix-verification rounds). `review_round` in the spine state block
counts rounds so far (1-based). `spine-lint`'s `review-round-cap` caps at 4.

- Round FAIL -> dispatcher fixes every BLOCKER/MAJOR finding, pushes, round
  N+1 (Step 5b).
- PASS at any round -> Step 5a, done.
- After round 4 still FAIL -> **no round 5**. Park the branch, write the FW
  entry `status: review-blocked` with every round's findings, set `next_task`
  to ESCALATE (to the user), and hand the user the rounds side by side.

**What the park-and-escalate owes the user**, in this order:
1. The finding sets per round, side by side, with the round each came from.
2. Your read: which findings are the same defect in different words, which
   are genuinely new (a count that does not fall is the signal).
3. A specific question — "is the spec wrong?" or "the approach?" — not a
   status report.
4. The branch, parked, with its fixes. Nothing is thrown away.

**Why the cap exists.** FW-068 ran five rounds (12 -> 9 -> 13 -> 12 -> 8)
with the backlog gate hard-blocked the whole time; a gate that cannot stop
is not a tool. The cap makes the loop terminate: fix until it passes, and if
it cannot pass in 4 rounds, the disagreement is about the spec or approach,
which is the user's call.

**the user's override.** When the user explicitly orders the branch finished and merged
after the cap is past, run one more round anyway (same independence rules)
and record in the spine that the round ran because he called it; leave the
`review-round-cap` FAIL visible as the record. When he says to come back only
once it is closed, run the whole remaining chain without check-ins: fix,
re-review, close-out, merge, post-merge gate, push, one report.

## Pitfalls

- **Never run `mix` in the repo while a reviewer is running its gate.**
  A `mix compile` / `mix test` / `mix precommit` in the same checkout
  while a reviewer runs its own gate produces *race* damage that looks
  like real code defects: a half-replaced `_build` yields
  `module Bg.ChatFixtures is not loaded and could not be found`, and
  concurrent test processes yield failures in files the branch never
  touched. Treat a red gate reported by a reviewer as *unverified* until
  you re-run it yourself with nothing else running. Re-run the gate
  alone; if it is green, the reviewer's red result was interference —
  say so plainly and re-pin the verdict rather than parking a good
  branch.
- **Never symlink the shared `_build` into a probe worktree.** The
  probe's `mix test` recompiles into the SHARED build directory, wiping
  the beams the reviewer is about to load. Symlink `deps` only, and give
  the probe its own `MIX_BUILD_PATH` — or better, don't run mix in the
  repo at all while a review is in flight.
- **A fresh `bg_web` build in a separate worktree loses the
  `Phoenix.HTML.FormData` impl for `Ecto.Changeset`.** `phoenix_ecto` is
  a `bg_core` dep, NOT a `bg_web` dep, so a `bg_web` compiled in
  isolation raises
  `protocol Phoenix.HTML.FormData not implemented for Ecto.Changeset`
  on every `to_form(changeset)`. This produces phantom failures in
  files the branch never touched. The main checkout's warm build has
  the impl (bg_core pulls it in). **Do not diagnose a `FormData`
  Protocol.UndefinedError from an isolated worktree** — re-run in the
  main checkout with `MIX_TEST_PARTITION` set to an isolated DB before
  believing it.
- **Deleting a corpus or directory on a branch leaves dangling pointers everywhere else, and they do not show up in the conflict list.** A branch that deletes a whole tree conflicts only on the files the base branch happened to modify. Every OTHER reference to that tree — in a spine, a plan file, an install doc, a CONTEXT section — survives the merge as a live link to a path that no longer exists, and `spine-lint`'s `prose-paths` check only covers paths named in spine fields, not prose in other files. Before merging a deletion, inventory the references across the merged tree and re-point them in the same change:

  ```bash
  git grep -n '<deleted-dir>' $(git merge-tree --write-tree development BRANCH | head -1) -- 2>/dev/null
  ```

  Report the count of live references, not the count of conflicts. A merge that resolves two conflicts and leaves forty dangling pointers is not done, and the next session reads those pointers as truth.

  **Check whether each referenced path ever existed in this repo before blaming the deletion.** A pointer can be stale for a second reason: the path was never in this repo's history at all, because the history was recreated or the doc was written against a different layout. `git log --all --format=%H -1 -- <path>` returning nothing means the deletion did not break it, so there is nothing to re-point and no recipe to write. Confusing the two produces a re-point plan full of invented targets, and a later session spends its budget mapping slugs to files that do not exist. Establish which case you are in per path, then act only on the ones the deletion actually orphaned.

- **Determine which side of a state-block conflict is newer before taking `--ours` or `--theirs`.** The side names are not a chronology: in a merge of the base branch INTO the phase branch, `--theirs` is the base and `--ours` is the branch, which is the opposite of what a reader assumes. Diff each side against the merge base and read what each actually changed (`git diff $(git merge-base HEAD OTHER)..OTHER -- <file>`), then compare the field sets. A side that changed nothing outside the state block and carries an older review state is superseded, whatever its name. Check any size budget the file must satisfy on BOTH sides before choosing: the wrong side can be a few bytes over a limit the right side passes, so following a "resolve on the base copy" instruction can produce a file that fails its own checker. Record which side won and why in the merge commit message.

- **Never take a child's word for what a branch contains when deciding the merge sequence.** A child characterising another branch as "almost empty" or "redundant" may have read a truncated diff. Verify with `git diff --stat development..OTHER` before dropping a branch from the sequence — the cost is one command and the cost of being wrong is a lost branch or a broken merge order.
- **Never paste the implementer's summary into the reviewer brief.** It
  converts an independent check into a confirmation-bias check. The
  reviewer re-derives the claims.
- **A reviewer that edits PRODUCTION files is a FAIL — but check whether the
  brief told it to.** The brief asks for verify-by-revert (revert the fix,
  confirm the test goes RED, restore) AND forbids editing production files.
  Run the revert in a DETACHED WORKTREE, not the checkout, and the two
  instructions stop conflicting. Without that, the reviewer resolves the
  contradiction by editing the checkout, and the pinned-SHA guarantee the
  whole gate rests on is broken for as long as the file is mutated.
  After the reviewer returns, `git status --short` may show **new test
  files only** — those are its probe tests and they are wanted. Any
  modification to an existing file: capture the diff, `git checkout -- .`
  to restore, and record a finding. The reviewer role does not include
  fixing.
- **Probe tests belong in the repo, committed with the findings — as round
  scaffolding, not as permanent suite members.** On
  FW-068 every one of the 12 findings was probe-verified — and every probe
  test was written outside the tracked tree, so the next session could not
  re-run a single one of them. A finding nobody can reproduce is a rumour.
  The brief must say: *write the probe test under `test/`, commit it with
  the findings, and do not touch production code.* But probe files are
  diagnostic prints with zero assertions and expectations written against the
  buggy code: they pass forever and go stale once the findings are fixed.
  When the round's findings are resolved, delete the probe files or convert
  the ones that state a real boundary into asserting regression tests.
- **A reviewer killed by a provider 429 loses its findings — salvage
  them from the transcript, don't re-review.** On 2026-10-26 both
  reviewers of Task 6.2 were terminated by a provider HTTP 429 ("Token
  Plan usage limit reached") on their final turn. Both had ALREADY
  completed the review: one wrote a full prose summary with 9
  probe-verified findings; the other had a clean green gate and a
  classified finding list. The 429 hit the turn that was supposed to
  emit the JSON, so the runtime's output-contract validator then
  rejected the retry ("Response is not valid JSON") — because the 429
  notice is prose, not JSON. Net effect: `schema_valid == false`,
  status `failed`/`completed` with the error text as the summary, and
  the branch parked for a review that had in fact been performed.
  Two rules follow:
  1. When `schema_valid == false` and the child's summary is a
     provider error (429 / rate-limit / "not processed"), the review
     work is NOT worthless — it is recoverable from the live
     transcript. Read
     `~/.hermes/cache/delegation/live/<delegation_id>/task-N.log` and
     the child's session rows in `state.db` (the compaction summary
     also carries the full findings list). **Salvage the FINDINGS, not
     the verdict.** A reviewer killed before it reached a conclusion
     never produced one, and synthesizing a pass/fail it did not reach
     fabricates a review outcome — the one thing the gate exists to
     prevent. When the findings are concrete and probe-backed they are
     still real evidence: if the round was a delta re-review and the child
     died before a verdict, treat the round's findings as the round's result
     (fix them and run a fresh delta reviewer). Only when the child reached a
     verdict and lost the envelope reconstruct it from the verdict file.
  2. Do not re-dispatch a whole review because the verdict envelope
     broke. The findings are probe-verified, and re-deriving them
     costs another 300+ tool calls.
  The extraction recipe (grep patterns for the reasoning lines and the
  `PROBE <X> ... = <value>` evidence lines, plus the transcript's
  long-line truncation caveat) is in
  `references/failure-writeback.md` § "When the reviewer produced
  findings but no verdict". The general lesson: a provider 429
  mid-review is an ENVIRONMENTAL failure, exactly like the
  shared-`_build` corruption. Exclude it from findings and salvage the
  work — do not let a transport failure masquerade as a code defect.
- **A self-restoring revert still breaks the pinned-SHA guarantee for
  the seconds it is mutated.** On 2026-10-26 a reviewer ran
  verify-by-revert IN the checkout: `git status --short` showed
  `apps/bg_core/lib/bg_core/tasks.ex` modified (the `Dispatch.call`
  line replaced by `_ = Dispatch`) and then, ~20 seconds later,
  `apps/bg_web/lib/bg_web/live/task_live/new.ex` modified — each one
  restored by the next step of its own matrix. The tree was clean on
  every check that happened to land between mutations. That is not
  reassuring: the reviewer was reading and mutating the SAME tree the
  dispatcher reads, so a dispatcher that reads a file mid-revert sees
  the MUTATED version, and a verdict pinned to a SHA is describing a
  tree that was briefly not that SHA. Do not treat "it restored itself"
  as compliance. Two checks: (a) `git status --short` must be empty
  BEFORE the review starts AND after it ends — sample it during the
  review too, because the window is short; (b) the revert must happen
  in a detached worktree. If the tree is dirty at any sample, the
  verdict is pinned to a moving target — re-run the gate and re-pin.
- **Pin the verdict to a SHA.** If the branch moves after the review,
  the verdict no longer describes the code being merged. Re-run.
- **A branch that moved DURING the review has two SHAs in the write-back.**
  `review-sha` stays the SHA the verdict describes; the entry and the
  spine also name the current tip and say that no verdict covers it.
  Recording only the pinned SHA makes an unreviewed tip look reviewed.
- **Clean up the reviewers' detached worktrees when the round closes.**
  Each reviewer creates its own detached worktree under scratch
  (`rev-primary`, `rev-adversarial`) and may leave it behind. They pin
  the reviewed SHA and clutter `git worktree list` on the checkout.
  After the verdicts are in and before returning the checkout to
  `development`: `git worktree remove --force <path>; git worktree prune`.
- **Fail-closed.** Unparseable verdict, schema failure, a reviewer that
  crashed mid-run, a timeout — all of these mean "do not merge". Never
  infer a pass from silence.
- **The post-merge gate is not optional.** A branch can be green and its
  merge can be red. `git reset --hard` back to the pre-merge SHA on
  `development` is the recovery; `development` is local at that point
  (nothing pushed yet).
- **A FAIL is fixed in the same session — the branch is NOT parked mid-loop.**
  The fix loop (Step 5b) fixes, pushes, re-reviews. Parking on the first FAIL
  is the old behaviour and it stalls work for a whole session. Park only at
  the round cap.
- **Do not retire the FW entry before the gate passes.** Retirement
  means "fixed". If the review fails, the entry must stay in the open
  category folder with its findings.
- **Destroy a prepared retirement chore — never stash it.** If you
  wrote the retirement (the `git mv` to `closed/`, the frontmatter
  flip, the README edits) before the gate ruled, that preparation is a
  landmine: one `git stash pop` from a later session closes a bug that
  is still open, and the pop looks like harmless bookkeeping. Drop it
  with `git stash drop` and keep the recipe in this skill — the
  retirement is re-derived after the gate passes anyway, because it
  must name the final verdict and the final SHAs.
- **The writeback lands on `development`'s copy of the files, not the
  parked branch's.** By the time the review finishes, `development` has
  usually moved past the branch's base — the review is slow and the
  integration branch is not. The same doc file can differ between the
  two, so copying the branch's version over `development` silently
  reverts newer content. Diff first, then re-apply the edits to
  `development`'s version:
  ```bash
  git diff development..BRANCH --stat -- .hermes/
  git checkout development && git pull --ff-only origin development
  # re-apply each edit to development's copy; do not copy files across
  ```
  The rule: a writeback is a NEW edit to `development`, never a
  transplant of the branch's working tree.
- **A green gate and a green review are not the same as correct.** The
  suite can be 100% green while the change is wrong in ways no test
  observes — a permission check that lives in the LiveView instead of
  the context, an assertion that passes on a redirect body, a guard
  that raises after the write. Treat "the suite is green" as the
  floor, never the ceiling.
- **A gate run that prints no test counts did not run.** The evidence
  is the per-app "N tests, 0 failures" lines. An exit-0 run with EMPTY
  output means the suite never executed — usually a path form that
  matched no test file, or a test partition whose database does not
  exist yet. Never record a baseline, a spine count or a verdict from
  an empty run.
- **A reviewer that died with NO findings and NO verdict is not a
  salvage case.** Provider credit exhaustion mid-run leaves nothing to
  salvage: there is no findings list and no broken envelope to rebuild.
  Switch the delegation to a route whose provider has credit (see the
  `minimax-model-pairing` skill for the routes and how to pick one; the
  provider's API key must be present in the agent's env, `~/.hermes/.env` — the
  key value itself is never written down) and re-dispatch a fresh reviewer. The salvage path in
  `references/failure-writeback.md` covers the other case: a reviewer
  that PRODUCED findings and lost its envelope.
- **Do not file findings in chat only.** A finding that is not in the FW
  entry is a finding the next session will never see.
- **A build-sequence row must not name a tip SHA or commit count that
  the same branch will invalidate.** The row is a reviewed claim like
  any other: a reviewer runs `git rev-list --count development..BRANCH`
  and `git rev-parse` against it, and a row saying "N commits to tip X"
  where the branch then adds a docs or wiki commit fails the round on a
  stale tip. Either name the source commits by SHA and describe the
  rest ("all commits by Your Name <you@example.com>: the round-1
  commits <s1>..<s2>, the fixes <s3>, <s4>, and the close-out docs"), or
  write the final count after the last commit — never a count you
  already know is one commit short, and re-check it after every amend.
  **And never let a docs commit message claim what the file does not
  contain.** A subject like "row 6.7 names its final tip and commit
  count" is itself a claim the reviewer checks against the row; if the
  row names no tip, the subject is a false close-out claim and costs a
  round. Either make the edit the subject describes, or describe what
  the edit actually did.
- **`review-blocked` is not `fixed-in-*`.** Do not `git mv` a
  review-blocked entry into `closed/`.
- **A "close X as its duplicate when this lands" note in an entry is a
  hint, not a fact.** An entry can name a related FW as its duplicate
  while the actual feature (a claim-to-self button, say) was never
  built. Before retiring the related entry, grep the source for the
  feature it describes; if no code implements it, retire only the entry
  that shipped and leave the other open, noting why in the Resolution.
  Retiring a real open entry is the one close-out mistake that loses work.

## Verification

- [ ] The gate ran (or was legitimately skipped for a doc-only diff) and
      the spine says which.
- [ ] On PASS: `development` contains the branch's commits, the
      post-merge `mix precommit --seed 0` is GREEN, and origin has it.
- [ ] On PASS: the FW entry is retired and its `## Resolution` names the
      review verdict.
- [ ] On FAIL mid-loop: the dispatcher fixed every BLOCKER/MAJOR finding of
      the round on the branch (minor/nit -> E9 short entries), gate green,
      pushed, and round N+1 reviewed the delta only.
- [ ] Only at the round cap (4) still FAIL: nothing merged, FW entry in the
      open category folder with `status: review-blocked` and the findings
      inline, branch on origin unmerged, spine `next_task` = ESCALATE.
- [ ] On cap-park: `hermes skill run future-work-triage` ranks the
      review-blocked entry in the top rows.

## References

- `references/reviewer-brief.md` — the primary and adversarial briefs
- `references/failure-writeback.md` — writing findings back, and salvaging a reviewer that produced findings but no verdict
- `references/claim-verification.md` — auditing the close-out claims: what the docs and comments say about the code
- `scripts/fw-entry-sync.py` — derive one copy of an FW entry from the other and check the finding count in one pass. Run it as `python3 ~/.hermes/profiles/hermes2/skills/blackgem-merge-gate/scripts/fw-entry-sync.py --app-copy <app> --vault-copy <vault> [--write]` (the file is not marked executable, so invoke it through python3).

## Related

- `blackgem-dispatch-verify` — the verification ladder that runs BEFORE
  this gate, and the close-out chore recipe.
- `task-dispatch` — the dispatcher that calls this gate.
- `future-work-triage` — ranks the backlog; `review-blocked` entries
  surface here.
- `subagent-claim-verification` — the general rule that a subagent's
  claim is not evidence; this skill applies it to the reviewer's verdict.