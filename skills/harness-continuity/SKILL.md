---
name: harness-continuity
description: "Read the agent-harness notes before starting or resuming long work. Use when a task spans sessions, after a compaction, or when picking up anything the user asked to be structured across sessions."
---

# Continuity

Before you start or resume long work, read these two files. They are the state of the world
and the plan; nothing else carries that context across a compaction.

- `~/repos/agent-harness/NOTES.md` — running log: what was found, what changed, what is open.
- `~/repos/agent-harness/PLAN.md` — the plan and the decisions behind it.

Then: append to `NOTES.md` after every meaningful change (what you did, what you saw, what
stays open), and commit. Do not rewrite history there — it is a log, not a document.

Two lines of house style that follow from it: report the result, not the ritual of checking;
and never leave a decision undocumented — write it down where the next session will find it.

## Answering "what did we change again?"

A question about a past config decision ("what did we remove from the config
again?", "what was that setting for?") is answered from the written record, not
from memory and not from the live config alone. The live config shows the
current state only; it does not show what was removed or why.

Search in this order:

1. `grep -rn '<keyword>' ~/repos/agent-harness/NOTES.md` — the running log.
2. `grep -rn '<keyword>' ~/repos/hermes-distribution/` — the distribution ships
   plugin `HANDOFF.md` files and skill references that carry the full
   before/after of every harness change, including which sub-blocks of a
   removed prompt block were deliberately kept.
3. `~/.hermes/backups/config/` — dated snapshots of `config.yaml`, useful for
   diffing what a key looked like before a change.

Then answer with the mechanism (what the setting does, where it is read), not
just the key name, and name the file that carries the full write-up so the
user can read it himself.

## When memory is full, the notes are the fallback

Persistent memory has a hard character budget and its consolidation can refuse
repeatedly. Do not keep retrying a rejected write: after the second refusal,
put the fact where the next session will look, and say so in the report.

Order of preference:

1. `NOTES.md` in the repo the work belongs to — a durable fact about a project
   belongs in that project, not in global memory.
2. A skill, when the fact is a procedure or a preference.
3. Global memory only for facts that apply to every session regardless of task.

A fact that could not be saved to memory is not lost if it went into `NOTES.md`
and the report says where it went. Name the location in the reply; the next
session reads the notes.

When memory refuses a write because the budget is full, that is a signal to
consolidate stale entries in ONE batch (remove or shorten the stale ones and
add the new one together), not to abandon the store. The budget is checked
against the final result, so a batch that both trims and adds succeeds where
adding alone fails.
