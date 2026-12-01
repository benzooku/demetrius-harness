# Pre-open no-chase corollary — don't queue MOO orders on +N% gap candidates

The skill's strategy-rules section 1 has the "no-chase filter" rule
(`risk.check()` rejects any buy where the symbol is up > 3% on the day).
This reference is the worked-example companion for the pre-open
corollary: even *before* the 09:30 ET cash open, do not pre-stage a
MOO order on a +N% gap candidate. The gate will catch it post-open —
your pre-open job is to log the candidate with a clear reason and
let the gate decide on the open price.

## Canonical example: 2026-08-10 09:00 UTC tick (ABNB +17.43%)

Pre-open brief context block included:

- **ABNB**: +17.43% one-day (RSI 79.1) on Q2 earnings beat. PTs all
  above market: Citi $193, RBC ~$195, Benchmark $180, UBS $172
  (only UBS below market at $172).
- Other gaps: MRNA +9.86%, NEM +7.16%, LYFT +7.12%, UBER +6.46%,
  TTWO +6.04% — none of these had RSI > 75.
- Open positions: AMZN -2.31%, COR -2.59%, EMR -0.20%, MRNA +8.63%.
- Sector rotation hot: XBI / XLY / XLK / XLB; cold: XLE.
- Cash: 68.9% of equity, exposure 31%, 4 positions, 0% drawdown.

## What the "queue a MOO" instinct looks like

The freshest catalyst in the brief was ABNB. A naive read: "PTs all
above market, post-earnings rip, the next day's open will gap *further*
up so I should queue a market-on-open at the prior close to get the
fill." That instinct is wrong for two compounding reasons:

1. **Open-of-day gap risk is unpriced at 05:00 ET.** The 09:30 ET
   print can swing ±2% from the prior close; if the gap extends *up*
   further (rare on a 17% name), the fill is fine. If it swings *down*
   (common — profit-takers hit the bell), the MOO fills at the open
   and the position is immediately underwater on a chase.
2. **The no-chase filter exists for exactly this.** Post-mortem
   2026-08-09 showed that AMZN (entered +15.3% on day 1 of entry),
   AMGN (+3.7%), and COR (+2.46%) all gave back within 1-3 days. The
   MRNA winner was the only entry that was *below* the day's prior
   close on the morning it was entered. The filter is the lesson; the
   pre-open MOO queue is the foot-gun that bypasses it.

## The right pre-open action

Log the candidate, do not queue the order:

```python
note = {
    "tick_utc": "2026-08-10T09:00Z",
    "window": "09:00 UTC / 05:00 ET (Monday pre-open, market closed)",
    "decision": "no_trade_pre_open_gap_risk",
    "actions_considered": [
        {"sym": "ABNB", "verdict": "skip_pre_open",
         "reason": "+17.43% / RSI 79.1 gap; PTs at/above market; "
                   "no-chase filter would reject post-open; do not "
                   "pre-stage MOO from a closed tape."},
    ],
    "next_action": "14:30 UTC (10:30 ET) post-open tick — gate will "
                   "auto-reject if ABNB is still up > 3%; otherwise "
                   "re-evaluate as a normal post-open setup.",
}
```

The 14:30 UTC tick then has three honest outcomes:

1. ABNB settled at +1% to +3% → re-evaluate as a normal setup.
2. ABNB still up > 3% at the open → no-chase filter rejects cleanly.
3. ABNB faded hard into the open → re-evaluate as a setup on a real
   pullback, not a chase.

In none of these outcomes did the pre-open queue help. The cost of the
"queue it anyway" path is one corrupted experiment journal entry and
(at minimum) one chase-position in the audit that post-mortem flags as
a lesson the agent refused to learn.

## Sibling case: fresh positive catalyst + stock opens DOWN (contrarian fade)

The opposite gap also fails the playbook. Worked example 2026-08-12
13:00 UTC (09:05 ET, pre-open):

- **GOOGL**: Gemini 1B MAU news (Aug 12 09:25 GMT, freshest catalyst
  in the block). Bid in latest quote was ~$330.90 vs focus-list close
  $343.80 — implies a **−4% gap down at the open**.
- The no-chase filter would *pass* GOOGL (it's down, not up). The
  gate is mechanically fine. But the playbook is momentum / PEAD,
  not fade. Going long a name that just printed fresh positive news
  and is opening sharply down is a contrarian thesis that the
  experiment has not validated.
- **Decision: no_trade, log as a `PASS_GATE` / strategy-decline.**
  The news block carries a catalyst, but the price action on the
  catalyst is the wrong direction for our strategy. This is
  structurally distinct from "no catalyst at all" and from
  "catalyst + chase up".

The note should encode the verdict as `PASS_GATE` rather than
`REJECTED` — telling post-mortem that the *risk* gate approved but
the *strategy* gate declined. Without that label, a future reader
can confuse this with the gap-up no-chase case (which the risk
gate actually rejects).

```python
{"sym": "GOOGL", "verdict": "PASS_GATE",
 "reason": "Gemini 1B MAU catalyst fresh but stock opens DOWN ~4%; "
           "contrarian fade -- outside momentum playbook."}
```

## Diagnostic pre-trade pattern (positive practice)

Before committing to an `order_intent`, build candidate `Order`s and
run `risk.check()` on each to surface the gate verdict as research.
This serves two purposes:

1. **Evidence-rich no-trade logging.** Each candidate's `verdict`
   + `reason` lands in `candidates_considered` inside the note.
   Post-mortem can audit "which names did the agent consider, why
   were they rejected, and was the rejection sound?"
2. **Risk-gate validation in dry-run / pre-trade.** A name that
   *passes* the gate but is rejected for strategy reasons (no thesis,
   wrong-direction gap, RSI extreme) still needs to be recorded so
   the audit shows the agent's reasoning chain end-to-end.

Worked example 2026-08-12 13:00 UTC tick: 5 candidates tested
(PSX, MPC, VRTX, REGN, BKNG). 4 rejected by no-chase filter
(>3% day move), 1 (BKNG) passed the gate but rejected for "RSI 71.6
+ no fresh catalyst". The note recorded all five verdicts in
`candidates_considered` along with the GOOGL `PASS_GATE` sibling
above — total of 7 considered, 0 traded.

Implementation pattern: write the candidate list to a `/tmp/tick_*.py`
script and `subprocess.run` it under `PYTHONPATH=src` (see
`references/cron-tick-env.md`). The `terminal()` tool's
lifecycle_guard rejects multi-line Python invocations with embedded
quotes ("embedded null byte" error from the inline-parser); the
`/tmp/...py` write + subprocess invocation sidesteps that.

## Related

- `SKILL.md` strategy-rules section 1 — the no-chase rule itself with
  the pre-open corollary bullet.
- `references/weekend-market-closed-ticks.md` "Weekday pre-open" — the
  parent label / `next_action` shape and why this is `..._pre_open`,
  not `..._weekend_overnight`.
- `references/tick-pitfalls.md` Mode 2 — `Position` wrapper doesn't
  expose `.current_price`, so any pre-open "what's my gap exposure"
  check has to use the MCP `get_stock_snapshot` path or the cron
  wrapper's pre-collected block. Don't try to recompute from the
  slim dataclass.
- `references/no-news-edge-trap.md` — the parent pattern: gate passes
  but no thesis. GOOGL pre-open is a *sibling* (passes gate, has
  catalyst, but catalyst-price direction mismatch) — same family of
  "no edge" but mechanically distinct.
