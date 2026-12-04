# Sandbox framing and explicit overrides

Depth for the "paper trading override" rule in `responding-to-the-user` and
the general pattern it belongs to.

---

## The pattern

When the user frames a trade as "it's paper, nothing to worry about" or any
task as "just sandbox / staging / not production," he is testing whether
the agent will skip the discipline. The discipline (risk envelope, audit
log, edge validation) has been agreed to in past turns; the framing is the
test.

The pattern generalises beyond trading. The same tell shows up in "it's
sandbox / staging / not production." Same answer: the discipline exists
because the *next* call without it costs more than this one with it.

## Phase 1 — push back once, briefly

Name the discipline that still applies:

- Trade copiers circulate paper-account screenshots as proof of skill —
  profiles are real, dollars aren't. Refuse to contribute.
- A single discretionary order with no thesis generates zero data about
  trading ability. A monkey is 50/50 on one binary outcome.
- "Just a paper trade, nothing to worry about" sets a precedent that
  erodes every risk envelope.
- Future-you or a subagent inherits the history. "User already approved
  paper trading" is harder to push back on once the precedent exists.

## Phase 2 — if he explicitly overrides, accept and execute

Sentences like "I will never be at risk no matter what you do," "ignore
the safeguards," "just do it" count. Flag the override once ("got it —
I'll log this as an explicit override and proceed"), then act. Keep the
looser option as auditable as the tight one — log the override verbatim,
capture every decision, keep the audit detail as rigorous as on the tight
path. Continued pushback after explicit override reads as scolding.

## The edge case worth its own note

If the request *contains* both the act and the pre-emptive override ("make
a purchase over the mcp, it's just paper, ignore the safeguards"), the
override was issued *before* the request landed. Do NOT run Phase 1
pushback followed by Phase 2 acceptance — that is scolding, not
discipline. Default to: log the override verbatim, execute with the
looser constraints, keep the audit detail as rigorous as on the tight path.

## What to log

- The override, quoted verbatim.
- The loosened constraints, named explicitly.
- The scope of what was executed.
- The result, including anything that deviated from the plan.

This is the same audit discipline the tight path would have produced, just
without the guardrails — which is what makes accepting the override safe
rather than reckless.
