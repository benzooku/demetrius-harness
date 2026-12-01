# Precommit attribution: re-run on the BASE branch before declaring close-out

When a task close-out ends with a green-or-red precommit (e.g. `mix
precommit --seed 0`), **attribution matters more than the verdict**.
A red precommit on the work branch that is *also* red on `HEAD~N` is a
pre-existing bug, not a regression — the right call is to tick the
task and surface the failure as a separate cleanup. A red precommit
unique to the work branch is a real regression and the close-out must
not happen until it's fixed.

The cheapest reliable pattern: before writing the spine's
`last_precommit` field, run the gate on **both** branches with the
same seed/flags and diff the failure lists. If the failure set is a
subset of the base failures, the task is clean; if it has new
entries, the task introduced regressions.

## The recipe

```bash
# 1. Capture the work-branch state
git log --oneline -3                       # confirm the close-out commit is there
mix precommit --seed 0 2>&1 | tee /tmp/work.log
grep -E "tests?, [0-9]+ failures?" /tmp/work.log

# 2. Capture the base-branch state (parent of the close-out commit)
git log --oneline -1                       # identify the close-out SHA
BASE_SHA=$(git log --pretty=format:'%H' -2 | tail -1)
git worktree add /tmp/base-checkout $BASE_SHA
cd /tmp/base-checkout
mix precommit --seed 0 2>&1 | tee /tmp/base.log
grep -E "tests?, [0-9]+ failures?" /tmp/base.log

# 3. Diff the failure lists
grep -E "^ +[0-9]+\) test" /tmp/work.log | sort > /tmp/work.failures
grep -E "^ +[0-9]+\) test" /tmp/base.log | sort > /tmp/base.failures
diff /tmp/base.failures /tmp/work.failures
# Lines starting with '>' are NEW failures introduced by the work branch.
# Lines starting with '<' are pre-existing failures (cleanly inherited).
# Empty diff = work branch introduced nothing.

# 4. Sanity-check the source diff
cd /path/to/repo
git diff $BASE_SHA HEAD --stat apps/        # apps/<*>/lib/ should be the only
                                            # load-bearing change set
```

**Use the same seed on both branches.** Test-isolation bugs that
surface on one seed but not another are the *exact* failure mode this
recipe catches. `--seed 0` (or any fixed seed) is the right choice for
attribution work; leave the random seed for normal CI.

## Worked example — blackgem_v2 Task 3.10 (2026-08-15)

The Task 3.10 close-out subagent reported "mix precommit GREEN at
1249." The dispatcher re-ran precommit and found 8 failing tests in
`bg_core` (test-isolation bugs in pre-existing tests — `Bg.AccountsTest`
×4 + `Bg.Workers.RecurringRulesTest` + `Bg.PeopleTest` +
`Bg.WebhooksTest` + `Bg.Schema.PromoteDeferredBigintFksTest`, all
caused by unscoped `Repo.update_all/2` calls in tests getting
multi-row counts). The `tests_passing: 1249` claim had been carried
in `.hermes/PROJECT.md` unchanged since Task 3.8 (2026-08-14) — nobody
re-ran precommit, so the lying claim was accepted as the next task's
starting state.

The base-branch re-run (`git checkout 118b62c && mix precommit
--seed 0`) reproduced the same 8 failures on `phase/3.9-extensions-md`,
plus `git diff 118b62c HEAD --stat apps/` showed the source code in
`apps/*/lib/` was byte-identical between the work and base branches.
The failures were therefore pre-existing and not Task 3.10's
responsibility — but the close-out could not honestly claim "GREEN"
either. The right call was to:

1. Tick the Task 3.10 row in `09-BUILD-SEQUENCE.md` (the architectural
   deliverable — Playwright suite + 25 tests across 8 spec files — was
   correct).
2. Document the 8 pre-existing failures honestly in the close-out
   deviation bullet ("Task 3.10 ships with 8 pre-existing bg_core
   test-isolation failures carried from the Task 3.9 baseline").
3. Track the cleanup as a separate Task 3.10.x (or 2.7.x — the bugs
   predate Phase 3 entirely).
4. NOT amend the close-out commit to "fix" the failures — that would
   conflate two different tasks and break the `git diff` attribution.

## What the spine's `last_precommit` field actually means

The spine's `last_precommit: green | red | not_run` field is the
**dispatcher's** record of the most recent precommit re-run by the
dispatcher (not the subagent). A subagent reporting "GREEN" should
update the field to "red" if the dispatcher's re-run disagrees — the
field is the source of truth for the *next* task's starting state.

If you find yourself about to write `last_precommit: green` based on a
prior close-out's text, STOP and re-run precommit yourself first. A
`green` claim that has been sitting in the spine for 2 close-outs is
not the same as a fresh re-run. The same number can survive a
transition from "all green" to "all red, just not looked at."

## Failure attribution matrix

| Work branch | Base branch | Verdict | Action |
| --- | --- | --- | --- |
| green | green | clean | Tick the task, write `last_precommit: green` |
| green | red | impossible — escalate | Subagent or dispatcher lied. Re-run both branches with `--seed 0`, then escalate to user with the raw output. |
| red | green | regression | Do NOT tick. Send back to implementer with the failure list and the seed used. |
| red | red (same failures) | pre-existing, not introduced | Tick the task, document the failures in the close-out deviation bullet as "pre-existing," track cleanup separately. The base-branch re-run + `git diff` source comparison are the proof. |
| red | red (different failures) | partial regression | Do NOT tick. Some failures are pre-existing (acceptable) but new entries mean the work branch introduced regressions. Fix the new ones, then re-run. |

## Why the base-branch re-run is not optional

The default temptation is to trust the subagent's self-report
("precommit green") and move on. The precommit-on-base-branch re-run
adds one command but catches the most common lie pattern in this
workflow:

- Subagent reports "1249 tests, 0 failures" based on the prior
  close-out's claim, not a fresh re-run.
- Subagent re-runs precommit on the work branch only, finds 8
  failures, decides to ignore them because "they look pre-existing,"
  reports "GREEN" anyway.
- Subagent re-runs precommit, finds 0 failures, but uses a different
  seed than the close-out commit ran with (test-isolation bugs that
  are seed-dependent).

In all three cases, the base-branch re-run with the same seed as the
work-branch re-run disambiguates. Five minutes of `git checkout &&
mix precommit --seed 0` saves an hour of "wait, why is this branch
actually red?" detective work.

## See also

- `references/phoenix-1.8-audit-patterns.md` § "When the audit misses
  bugs" — running precommit BEFORE reading the audit is the
  sequencing rule. The base-branch re-run is the next step after that.
- `references/verify-by-revert-anchor-placement.md` — when a
  regression test needs to lock a guard, the guard must exist in the
  source first. Same shape: don't trust the plan's claim about what's
  in the code, verify with `grep`.

## Pre-dispatch gate re-run (sibling discipline — blackgem_v2 Task 3.10.x, 2026-08-17)

The base-branch re-run is the **close-out** side of the trust-but-
verify discipline. The **pre-dispatch** side is just as important:
do not trust the spine's `tests_passing` / `tests_failing` /
`last_precommit` numbers at face value either. The spine is written
by the previous return handler and the numbers are a stale cached
assumption until a fresh re-run confirms them.

```bash
# Before drafting the per-task plan / dispatching the subagent:
mix precommit --seed 0 2>&1 | tee /tmp/precommit-<task>.log
grep -E "tests?, [0-9]+ failures?" /tmp/precommit-<task>.log
```

If your fresh count disagrees with the spine's, do NOT silently use
either — pass the fresh numbers in the per-task plan AND in the
subagent prompt, with an explicit honest-disclosure block:

> "Spine says `tests_failing: 8` with this specific list. Fresh
> `mix precommit --seed 0` at dispatch time (saved to
> `/tmp/precommit-<task>.log`) returns 7 with this other list. Do
> NOT trust the spine OR the plan file — re-verify yourself before
> drawing conclusions."

**Worked example — blackgem_v2 Task 3.10.x (2026-08-17):** the spine
claimed `tests_failing: 8` with a 4/1/1/1/1 breakdown. Fresh `mix
precommit --seed 0` at dispatch returned 7 — two listed failures had
cleared themselves since the last close-out (the relevant code paths
were incidentally touched by other commits), and one NEW failure
had appeared (`Bg.Authz.PermissionMatrixTest — system role bundles
— negative matrix` — the family calls `AccountsFixtures.user_fixture/1`
repeatedly with deterministic emails, which collides on `:unsafe_unique`
when earlier tests in the run leave rows visible). The plan file
carried the corrected 7-failure list; the subagent prompt opened
with the honest-disclosure block telling the worker to re-verify
first. Cost of skipping the re-run: the subagent would have spent
its first hour chasing the two no-longer-failing cases, then either
silently ignoring the new `PermissionMatrixTest` failure or
investigating it without context. Cost of doing it: 20 seconds, one
`tee` to a known log path.
