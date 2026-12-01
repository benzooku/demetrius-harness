---
name: analyze-strategy
description: Audit + gate + signals + cron + backtest first.
---

# Analyze a Trading Strategy

When the user asks you to review a trading strategy (e.g. "review the
trading task you did, analyze the trades and make corrections"), the
default move is to make changes. **Don't.** First, walk the whole
surface in this order. Only then propose changes. Then validate with
a backtest.

## When to use

- User asks for a strategy review ("review the trades", "what went
  wrong", "make corrections to the strategy")
- User asks why a strategy is underperforming
- Pondering a strategy change to a live system

## The 5-step walk (do all of them, in order)

### 1. Read the audit log

The audit log is the source of truth. It's where every decision,
every gate verdict, every order, every fill — and every no-trade —
gets serialized. Parse it:

- **event counts by kind** — how many risk checks, how many intents,
  how many fills, how many rejects? Ratio of intents to fills is the
  conversion rate.
- **distribution of rejection reasons** — if 60 of 90 risk checks
  were rejected for "total exposure > 50%", the strategy is fine;
  the position sizing is the problem.
- **the actual fills** — what got traded, what was the entry, the
  stop, the target, the thesis string? This is what the agent
  *actually* did, not what it said it would do.
- **the no-trade notes** — read 5-10 of them. They tell you what the
  agent was thinking and what it was ignoring. Look for patterns:
  same boilerplate? Different reasoning each time but no action?

### 2. Read the risk gate

The risk gate is a pure function. Read it. What does it enforce?

- per-trade risk cap
- per-symbol exposure cap
- total exposure cap
- max positions
- drawdown halt
- cash-only
- universe-only

Then ask: **what does the gate ALLOW that the agent is exploiting in
a bad way?** The 10% per-symbol cap allows 10% in any single name.
If the agent puts 10% into a >3% gap-up chase, the gate did its job
(enforced caps) but the strategy didn't (picked a bad entry).

**Look for missing gates.** The original `risk.py` had no
"no-chase" guard. The first 4 entries all chased gaps. Adding a
3% day-change filter as a hard gate is a structural fix that the
agent can't bypass. **Identify gaps in the gate, not just
configuration of the gate.**

### 3. Read the signal library

The signal library is the strategy's theory. Read it.

- What conditions does it check?
- What universe does it scan?
- What does it size to?
- **Is it implemented as code, or as agent judgment?** This matters —
  if the agent is supposed to follow the signals but is overriding
  with thesis-based decisions, you've found a mismatch.

For each signal, ask: **has this been validated against historical
data?** A 60d-momentum + RSI<70 signal that nobody has backtested
is a hypothesis, not a strategy. Until you have a Sharpe number
from historical data, it's not an edge.

### 4. Read the cron schedule

The cron schedule tells you:

- **Cadence** — every hour × 24 = 168 ticks/week. Way too many.
  Weekend ticks when the market is closed are zero-information.
- **Overlap** — multiple jobs at the same hour, or jobs that fire
  each other in a loop
- **Tools restrictions** — `--enabled-toolsets` can cut token cost
  80% if the job doesn't need terminal access

For an hourly trading experiment, the schedule should be:

- **Weekday cash session** (e.g. 09:00-22:00 UTC): heartbeat
- **Sunday pre-open preview** (single tick): planning
- **Daily briefs** (morning 09:30 ET, post 16:30 ET): no-agent
- **Weekly review** (Sunday 18:00 ET): no-agent

Don't run the LLM agent on weekends. Don't run it overnight. The
information value is zero and the token cost is real.

### 5. Run a backtest

**This is the most important step.** Before you propose any strategy
change, write a tiny backtest harness that replays the strategy
against historical data and reports:

- Total return
- Annualized return
- Sharpe ratio
- Max drawdown
- Hit rate
- vs. SPY buy-and-hold

If the strategy underperforms SPY by >5% over 12 months, the
strategy is wrong. Don't tune parameters; revise the signal library.

The backtest harness is a one-afternoon script. ~150 lines of Python.
Reuses the existing `fetch_history` + `signals._position_size_for_risk`
+ `risk.check` functions. Single file. Outputs a plain-text report.

## Then propose changes

**Now** you have the evidence. Make changes in this order:

1. **Structural** (encode in the risk gate, the cron schedule, the
   config) — these are the agent can't bypass them.
2. **Procedural** (encode in the skill, the prompts) — these can be
   overridden by an LLM under pressure.
3. **Strategic** (rewrite the signal library) — these need a
   backtest before re-deployment.

Each change should be small enough to verify with one runtime tick
or one test run before the next one.

## Pitfalls

### Don't conflate sample size with edge

4 trades in 10 days is a sample size of 4. Don't write a 50-page
post-mortem that says "the strategy is broken because AMGN stopped
out." AMGN stopped out because the entry was bad. The strategy is
broken because **the backtest says so**. Use the backtest, not the
recent trades, as the primary evidence.

### Don't fabricate completeness

The user will appreciate the truth that the strategy has no edge more
than they will appreciate a happy face. "The structural protections
kept the loss small" is a useful finding; "the strategy is working"
is a lie.

### Don't trust the agent's "no-trade" reasoning

The agent writes 226 notes for 4 trades. Most are weekend
boilerplate. Looking through them is a kind of archaeology. Look for
whether the **reasoning is consistent** across similar contexts or
whether the agent is inventing variation to justify a no-action. If
the reasoning is identical across 47 consecutive weekend ticks,
the cron schedule is the problem, not the agent.

### Don't propose changes without a test

Every change should:
- Touch the smallest possible surface
- Have a unit test if it's code (the existing test suite is fast)
- Have a one-tick verification if it's a cron change
- Be reverted if it fails

The repo has pytest infrastructure. Use it.

## Files this skill applies to

- `~/repos/trading-service/` — the paper-trading experiment
- Any future trading repo with audit log + risk gate + signal lib
- The strategy-review style of "review the trading task" in general
