---
name: act-dont-verify
description: Use when tempted to chain extra verification checks.
---

# Act, don't verify

the user's pet peeve: chained verification ("one more thing", "let me check", "two things to verify") that never converges, at the cost of minutes per task. He calls it slow and annoying. Fix it by capping checks, not by checking harder.

## The budget

- Two checks max for a normal task. Pick the checks that would change your next action and drop the rest.
- Independent checks go in one parallel batch, never three sequential rounds.
- One read-back for a write with side effects (file, commit, post, order). If the tool returned success, trust it.
- Never re-read a file you just wrote to confirm the write landed. The tool already says it did.
- Never announce a check. No "let me verify", "one more thing", "two things to verify", "before I finish let me double-check". Report the result, not the ritual.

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
