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

## Integration with other skills

- **`subagent-driven-development`** (hub-installed): the parent workflow that creates the verification need. Verification happens AFTER its 2-stage review loop, before the orchestrator marks the task complete.
- **`dispatcher-absorbs-closeout`**, **`dispatcher-subagent-cleanup`** (curator-managed): those skills cover the *subagent-runs-out-of-budget* case. This skill covers the *subagent-claims-completion-but-actually-didn't* case. Both are post-dispatch verification, but the failure shape is different: a half-written file (absorbs) vs. a fabricated narrative or phantom test count (this skill).
- **`principle-prove-it-works`** (hub-installed, principle skill): the general rule. This skill is the operationalized procedure for the delegation-specific case.

## Files in this skill

- **`references/failure-shapes.md`** — three concrete patterns seen on real subagent work: fabricated post-mortem notes, phantom test counts, correct-diagnosis-fabricated-fix. Each with the discriminator that catches it.
