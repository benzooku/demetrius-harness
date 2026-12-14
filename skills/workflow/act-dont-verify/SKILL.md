---
name: act-dont-verify
description: Use when tempted to chain extra verification checks.
---

# Act, don't verify

the user's pet peeve: chained verification ("one more thing", "let me check", "two things to verify") that never converges, at the cost of minutes per task. He calls it slow and annoying. Fix it by capping checks, not by checking harder.

## Answer "is X still in the config?" with a config read, not source archaeology

A state question about a config key has a cheap decisive answer: read the
config. One grep or one `read_file` settles whether the key is present. The
expensive mistake is treating "the key is there but the feature does not work"
as the same question and going spelunking through the source tree — that is a
second, different question, and it can eat an entire turn's tool budget.

Order it as two rounds, not one long drip:

1. One batched read of the config surface that answers the literal question
   (the config file, plus the profile's cache/state files if the feature reads
   those). Report that answer.
2. Only if the config answer contradicts the observed behaviour, find the code
   path that consumes it. That is a separate investigation and it deserves its
   own explicit framing — and the honest report can end at round 1 with "the
   key is there; the behaviour is coming from somewhere else, next step is X".

When you do go to the source, aim at the file that WRITES the behaviour, not
every file that mentions the symbol. Grep the config key first — the writer of
a key is usually the only place that reads it — and let that name the file to
open. Grepping the whole tree for a model id or a symbol and reading every hit
is how a turn ends with a directory listing instead of an answer.

## The budget

- Two checks max for a normal task. Pick the checks that would change your next action and drop the rest.
- Independent checks go in one parallel batch, never three sequential rounds.
- One read-back for a write with side effects (file, commit, post, order). If the tool returned success, trust it.
- Never re-read a file you just wrote to confirm the write landed. The tool already says it did.
- Never announce a check. No "let me verify", "one more thing", "two things to verify", "before I finish let me double-check". Report the result, not the ritual.

## Inventory a tree in one pass, not one call per directory

The classic budget killer is a wide inventory: diff every file, check every
subdirectory, grep every match. Each is a separate call, and the count scales
with the tree, so the turn runs out of budget mid-inventory with the shape of
the problem still unknown.

Write ONE program that walks the tree and prints the classification you need.
A single `execute_code` that walks both trees, buckets every file, and prints
counts plus the outliers costs one call and returns the whole picture. The
per-file follow-up reads then run only against the bucket that needs a human
eye.

Signal that you have drifted into this mode: you are on your fourth or fifth
call and still naming directories rather than answering the question. Stop,
write the walker, and run it.

A blocked tool call mid-inventory is this failure showing up late. The budget
cut the turn off before the work was done, so the shape was known but the
sync never ran.

## Investigate in batches, not in a drip

The drip is the failure mode that ends a task half-done: one tool call per
question, each answering a small piece, until the budget is gone and the
write never happened. The inventory above in ONE program exists for this.

Three habits keep a long task inside the budget:

- **Write one program that answers the whole question, not one call per
  sub-question.** A walker that classifies every file, prints the outliers and
  the counts costs one call. The same answer asked as ten greps costs ten.
- **Run independent probes in the same round.** Comparing a profile tree to a
  repo tree, checking two config files and diffing one skill are one round, not
  three rounds.
- **Answer the decisions before the details.** When the user's scope is
  ambiguous, the scope answers are worth a round on their own; a per-file
  inventory of a tree that is about to be rewritten is not.

The trap specific to a WRITE task: the inventory feels like the work, so it
expands to cover every file, and then the actual change — the edit, the
verification, the commit — has no budget left. Decide what the change is,
make it, then verify exactly that. Do not inventory a tree you are about to
overwrite wholesale.

A per-turn tool-call cap turns this from slow into lost work: the turn ends with
every read done and none of the writes, so the report can only list what is
left to do. When a request has several independent parts, land each part's
write as soon as its one decisive check returns, instead of investigating all
of them and writing at the end. Five parts is five small read-then-write
cycles, not one long read phase followed by a write phase that may never run.

A turn that ends with "here is the shape of the problem, give me the go" has
spent its budget on investigation. That is the moment to notice, not the
moment to summarise.

## Separate the modelling from the auditing

Some questions are estimates, and an estimate needs modelling, not proof. "How long would
this drive take", "what would this trip cost", "roughly how many people fit" want a
defensible order of magnitude plus the assumptions behind it. Those questions get one
modelling pass, then the answer.

The trap is that a modelling question looks like a fact-finding question, so it pulls you
into validating every input before you say anything. That is how a five-minute estimate
turns into a twenty-minute wait. When the user answers a request for an estimate with "just
give a guess", he is telling you the modelling was already enough and the verification
was the part he did not want.

So for an estimate: do the modelling in one or two batched passes, write the number, and
offer the deeper version as a follow-up rather than doing it unasked. Reserve deep
cross-validation for the input the conclusion actually rests on, not for every input.

A rule of thumb for picking what to verify: verify the thing that would change the answer
if it were wrong, and skip the things that would only make the answer prettier.

## Re-reading what you already have

A skill, a file or a doc you loaded earlier in this session is already in your context. Re-reading it costs a tool call and can trip the runtime's idempotency guard, which then refuses the call outright. If a read comes back "same result as before, stop repeating it", the answer is not to try again — it is to use the copy already in context, or to ask for the one part you do not have (`file_path` for a reference file, a different query for a search).

The one exception: a context compaction dropped it. Then a single reload is correct, and one is enough.

## After a check fails

Fix it and move on. Do not rerun the same check hoping for a different answer, and do not go hunting for adjacent edge cases nobody asked about. A failing check is information, not a reason to start a new investigation.

If a tool caps or blocks you (a search-rate limit, a quota, a refusal), treat that as the
end of the evidence you were going to gather. Say what you have, note the gap in a line,
and answer. Do not spend the remaining budget trying to work around the block, and do not
ask the user to run your checks for you.

## When the budget goes up

More than two checks are worth it only when being wrong is real and irreversible: money, credentials, destructive deletes, a human-visible record, a graded system. Two checks there still beat twenty elsewhere.

## Output

Do the thing, then one short report: what you did, what you saw, what stays open. No checklist of verification steps. If a task genuinely needs more than two checks, say that in one line and proceed.

## Ask for scope as numbered decisions, not open questions

When a task has a few genuine forks, list them as numbered decisions with a
recommendation on each and let the user answer in numbers. A user who answers
"1. yes 2. no 3. remove X" is telling you the shape of the change, and that
format removes the chance of a paraphrase drifting from the intent.

Keep the list short and the decisions real:

- **Each item is a decision, not a question.** "Ship the renamed skill
  scrubbed, or keep the profile's name?" is a decision. "How should I handle
  the skill name?" is a question that asks the user to design the solution.
- **Put a recommendation first on each.** Otherwise the user has to do the
  analysis you were hired to do.
- **State the cost of the non-recommended option in one clause.** The user
  picks between trade-offs, not blind.
- **Number the items in the order you would do them**, so a partial answer
  still tells you where to start.

Then act on the answers without re-asking. If an answer reveals a decision
you did not offer, make the call, say which you made and why in one line, and
keep going. A fork you resolve yourself is a decision to report, not a
reason to stop.
