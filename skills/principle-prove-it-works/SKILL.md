---
name: principle-prove-it-works
description: "Apply after completing a task, before declaring done. Verify against the real artifact (run the feature, read the actual value, inspect the diff), not a proxy, self-report, or 'it compiles.'"
disable-model-invocation: true
---

# Prove It Works

Verify every task output by checking the real thing directly. Do not infer from proxies, self-reports, or "it compiles."

**Why:** Unverified work has unknown correctness. Indirect verification (file mtimes, output freshness, agent self-reports, cached screenshots) feels cheaper than direct observation. Acting on a wrong inference costs far more than checking the source.

**Pattern:** After completing any task, ask: "how do I prove this actually works?"

Check the real thing, not a proxy:
- Check process liveness directly, not indirectly through derived state
- Read the actual value, not a cached or derived representation
- When verification fails, suspect the observation method before suspecting the system

**Verify on the surface the user is on.** A change proven working on one
surface proves nothing about another — separate processes hold separate
state, so a plugin or hook can be live in one path and entirely absent in
another. Before reporting a fix as done, name the surface you verified and
confirm it is the surface the complaint came from. When a user says "still
broken" about something already reported fixed, the likely defect is the
verification, not the fix: re-verify on their surface before defending the
work or starting a fresh investigation.

Code and features:
1. Build it (necessary but not sufficient)
2. Run it and exercise the actual feature path
3. Check the full chain: does data flow from input to output?
4. For integrations, test the full communication path end-to-end

Delegation: trust artifacts, not self-reports.
When verifying delegated work, inspect the actual output artifact (git diff, file contents, runtime behavior), not the delegate's summary. Agents report what they intended, not always what happened.

## Proof has a stopping condition

Verification is a means, not a deliverable. It ends when the claim you made is
established on the surface the user cares about — not when you run out of
angles.

- **Scope the proof to the claim.** "This config change applied" needs proof
  that it applied and took effect. It does not imply proof that every unrelated
  subsystem still passes, and running the broader suite unprompted turns a
  finished task into an open-ended one.
- **One adequate proof is enough.** A second method confirming an
  already-established fact is not stronger evidence, it is delay. If the
  artifact is in hand and the check passed, say so.
- **Broader checks are separate work.** They can be valuable, but they are a
  different task from the one requested. Flag them as an offer — "the targeted
  test passes; want me to run the full suite?" — not as something to do
  unilaterally before reporting.
- **Clean up your own scaffolding.** Background processes, temp dirs, and probe
  scripts you spawned are part of your work product. Finish or kill them before
  reporting, or the user gets notified about work that is already finished and
  the loop restarts.

When a user says "you already did what I asked, stop," the defect is in the
stopping condition, not in the verification. Cut the extra checks, state
briefly what was already proven, and end the turn.

## Date the proof against the change

A verification run only proves something about the code it ran against.
When a check runs in the background and reports back later, confirm it
STARTED after the change landed — compare the run's start time with the
change's commit time. A green result from a run that began before the fix
is evidence about the OLD code and says nothing about the new one, however
many iterations it completed. When several runs overlap the change, none
of them is evidence; re-run after the fact.

**Why:** a hunt started before the fix and reported green is the most
comfortable possible result and the least informative one. Read as
confirmation, it closes a question it never touched.

## Rare failures: eliminate the mechanism, don't iterate

A failure that appears once in dozens of runs cannot be disproved by green
runs — twenty clean iterations are exactly what a 1-in-45 failure looks
like. "N runs were green" is not a claim about a rare bug.

Proof comes from the mechanism instead: read the code of the tool or
library that performs the operation, identify the exact step that produces
the fault, and show that step can no longer occur. "The deleting step now
runs somewhere the parent cannot see" is a claim about the rare bug; "we
ran it twenty times and it was fine" is not.

This is the one-adequate-proof rule working the other way: when the
mechanism proof is available, iterating is not extra confidence, it is
delay spent on a signal too weak to carry the conclusion.

## Attribute side effects with a baseline

Before blaming a suspect for writes, deletions, or state changes, measure
the same operation WITHOUT the suspect. A subprocess that appears to
rewrite a pile of build files may be doing exactly what every ordinary run
does. The baseline turns "the probe causes this" into a measured
difference, and it stops a real-but-unrelated effect from being charged
to the wrong culprit.

## A flag's name states intent, not mechanism

When a tool's behaviour is suspected, read the tool's source instead of
inferring it from the flag name or its documentation. A flag named
"no-compile" states intent; only the source shows whether every
compiling step honours it. Source reading also yields the exact line to
cite in the explanation, instead of a paraphrase.

## Script the check when you can

The strongest proof is a deterministic script that re-runs the same comparison, not a one-time eyeball. Write the script, run it, and keep its output as an artifact a reviewer can re-run instead of trusting your word. A script comparing the old and new compiled output catches what a glance misses.

Keep the artifact visible for the human. Commit it only for large or complex work where the trail has to be auditable later, like a big port or migration (the **show-me-your-work** skill). Most work just needs it visible, not committed.
