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
