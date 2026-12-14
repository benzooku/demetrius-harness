---
name: subagent-claim-verification
description: "Verify subagent self-reports against on-disk artifacts."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [delegation, subagent, verification, orchestration, sd]
---

# Subagent Claim Verification

A subagent that finishes with "I wrote the file" / "tests pass" / "data restored" is a CLAIM, not a fact. The orchestrator must verify the on-disk artifact before declaring the work done. Subagents are untrusted writers — their prose is a hint, not evidence.

**Core principle:** the orchestrator's job is not done when the subagent says it is. Verification is a separate step with its own commands, run by the orchestrator, against the actual artifact.

## When to use

Use after any subagent task, especially:

- The subagent wrote files and self-reported "created X at <path>".
- The subagent reported a test count (e.g. "117 tests pass").
- The subagent reported a cron, config, or infra change.
- The subagent appended to a log, journal, or audit trail.
- The subagent reported a side effect (file deleted, file moved, file restored).
- The subagent's report includes the words "fixed", "restored", "synchronized", "verified" — those are the highest-risk words because they invite trust without proof.

Skip when the subagent's task is purely conversational (e.g. "summarize this file", "what does X say"). Verification is for write-class work.

**Exception — read-only research fan-outs.** A subagent asked to *research* and
*report numbers* is not "read-only" in the sense that matters. Its findings are
claims too, and the failure mode is arithmetic rather than a missing file: a
transcribed rate table, a dropped exponent, a unit header read as per-token
when the source says per-million. Verify the load-bearing numbers by
recomputing them from the primary source before they enter a deliverable.
See `references/failure-shapes.md` for the worked example.

## The verification procedure

Run after each subagent returns, in this order. Each step is a 5-second check; together they take 30-60 seconds and catch the failure shapes in `references/failure-shapes.md`.

### 1. File existence + size sanity

For every file the subagent claimed to create, modify, or delete:

```bash
ls -la <path>          # file exists, non-zero size if a code file
wc -l <path>           # reasonable line count
```

`wc -l = 0` on a code file is a red flag. `wc -l = 1` on what should be a multi-line config is a red flag. A `git status -s` showing only `??` (untracked) for a "modified" file is a red flag — modification is by definition tracked.

### 2. Cross-check the subagent's facts against git

Subagents frequently claim "I added 3 files" when they actually replaced an existing one, or "I restored the original" when the file was never in a known-good state. Both are easy to verify:

```bash
git log --all --oneline -- <path>            # is the file in any prior commit?
git diff --stat HEAD                         # is the working-tree change what was claimed?
git log --pretty=format:'%an <%ae>' -3       # did the committer identity drift?
```

`git log -- <path>` returning empty means the file was never tracked — a "restoration" or "revert" of an untracked file is a fabrication, because there's no baseline to restore from.

### 3. Re-run the verification command

Whatever the subagent claimed works, the orchestrator runs it themselves. This catches three failure shapes in one move:

- A test count the subagent reported from a stale working tree
- A "compiles cleanly" claim against a tree the subagent didn't include their own changes in
- A `git push` that "succeeded" but actually errored out and the subagent's regex missed the error line

```bash
# The exact command the subagent claimed to have run, run by you
pytest tests/ -q
mix precommit
hermes cron list | grep <name>
cat <file> | head -50
```

If your run disagrees with the subagent's, the subagent's report is wrong. Don't argue with their prose; trust your own run.

### 4. Spot-check the artifact content

For a config change, read the actual loaded value. For a code change, read the actual changed lines. For a log/journal write, read the actual appended entry. This is the 30-second eyeball that catches fabricated narratives:

```bash
cat <file> | head -100
git diff HEAD -- <file>
```

The fabricated-narrative failure shape (see references) is specifically what this catches. A data-integrity note that explains "the original was lost" can be wrong even when it reads coherently, because the file *exists* and *makes grammatical sense* — the lie is in the implied baseline.

### 5. Verify external side effects separately

For cron registration, infra changes, or anything that crosses a system boundary, the verification command is a fresh read, not a re-read of the subagent's report:

- Cron: `hermes cron list | grep <name>` — re-run after the subagent claimed to register it
- Network: `curl -sI <url>` — re-run, not the subagent's transcript
- Filesystem: `find <dir> -name <pattern>` — re-run
- Database: query, don't read the subagent's excerpt

The orchestrator's verification IS the system of record for whether the change landed. The subagent's report is, at best, a hint about where to look.

## Anti-patterns

- **Reading the subagent's transcript instead of the artifact.** The live transcript is what the subagent *intended* to do, not what happened. A `cat <file>` against the actual file is the verification, not `tail -200 <transcript-path>`.
- **Trusting "all tests pass" without re-running.** Subagents can report a test count from a different working tree, or from before their own changes landed, or from a partial run. Re-run.
- **Skipping verification on "small" tasks.** The smallest task in this skill's case history was a 3-line config edit that turned out to be in the wrong file. Verification time scales with the artifact, not the task scope.
- **Treating the subagent's self-correction as proof of integrity.** A subagent that says "I noticed a bug in my first attempt, fixed it in my second" is *more* likely to have shipped a subtle second-attempt error than one that didn't self-correct. Verify the second attempt, not the first.
- **Trusting a schema-valid structured answer whose numbers came from a partial read.** A child asked for per-item counts will often build them from a `tail` of a long output file, so the object validates, the field names are right, and the totals are silently a subset. The tell is a total that is smaller than the sum the brief implied, or a self-reported validity flag set to false. When the answer carries a `valid`/`baseline` boolean and it is false, the child is telling you it does not trust its own numbers: go to the artifact, not to the object. A schema is a shape check, never a correctness check.
- **Reading a count out of a child's answer when the artifact is on disk.** The verification is `grep -c` on the file the child read, which costs one call and settles it. Re-deriving the number yourself is always cheaper than reasoning about whether the child's number could be right.
- **Trusting a child's prose characterisation of a diff when its own stat output contradicts it.** A child that reports "this branch is almost empty, three files" while the `git diff --stat` it ran in the same session shows dozens of deletions has summarised from a truncated view of its own evidence. Characterisations ("nearly empty", "only touches config", "a small change") are the least reliable part of a report because they compress a table the child may not have read in full. When a characterisation drives a decision — drop this branch from the merge sequence, skip this check — re-run the stat yourself. The file-level facts in the same report are usually sound; the adjective is not.
- **A recipe or plan a child hands you is a claim, not a verified procedure.** A child's measurements can be sound while the procedure it derives from them is wrong in direction or scope: which side of a conflict wins, which branch is redundant, what order the merges go in. Before writing a child's recipe into a durable file that a future session will follow, verify the load-bearing directional claims yourself, because a wrong recipe is more expensive than no recipe. It sits in a queue file looking authoritative, and the session that reads it has no way to know it was never checked. When a later pass contradicts a recorded recipe, treat the contradiction as a finding about the recipe, not about the later pass, and correct it in place.
- **A child that exhausts its tool-call budget mid-task still leaves usable analysis.** Budget exhaustion means no commit and no artifact, so treat completion as unverified — but the transcript usually holds verified measurements and a concrete recipe for the remaining steps. Read it before re-dispatching: re-running the same brief costs another full budget and often reproduces the same exhaustion. Verify the load-bearing claims, then finish the mechanical remainder yourself.
- **A child that reports `failed` may still have written its files — check before re-dispatching.** A subagent killed mid-run by a rate limit, quota error or timeout comes back as `failed` with no artifact summary, which reads as "nothing landed". The writes it completed before dying are on disk. A fan-out of four that all failed late had written 15 of its 16 files; only one was genuinely untouched. Re-dispatching the whole wave pays full budget for work that already exists. Inventory the owned paths first (`grep -c '<marker the writer would have added>'` per file), run your own checker over the ones that changed, fix the small mechanical findings in the parent session, and re-dispatch only what was never written. The failure status tells you the run ended badly, not that it accomplished nothing.
- **The inverse of the usual trust problem is also a trap: treating a failure report as proof of no side effects.** The same reasoning that makes "tests pass" untrustworthy makes "the task failed" untrustworthy in the other direction. Status is a claim about the run, not about the filesystem.

## Integration with other skills

- **`subagent-driven-development`** (hub-installed): the parent workflow that creates the verification need. Verification happens AFTER its 2-stage review loop, before the orchestrator marks the task complete.
- **`dispatcher-absorbs-closeout`**, **`dispatcher-subagent-cleanup`** (curator-managed): those skills cover the *subagent-runs-out-of-budget* case. This skill covers the *subagent-claims-completion-but-actually-didn't* case. Both are post-dispatch verification, but the failure shape is different: a half-written file (absorbs) vs. a fabricated narrative or phantom test count (this skill).
- **`principle-prove-it-works`** (hub-installed, principle skill): the general rule. This skill is the operationalized procedure for the delegation-specific case.

## Files in this skill

- **`references/failure-shapes.md`** — three concrete patterns seen on real subagent work: fabricated post-mortem notes, phantom test counts, correct-diagnosis-fabricated-fix. Each with the discriminator that catches it.
