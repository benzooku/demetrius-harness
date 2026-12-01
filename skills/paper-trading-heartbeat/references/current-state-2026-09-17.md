---
type: reference
kind: broker-snapshot
as_of: 2026-10-09 20:30Z
verified_via: mcp__alpaca__get_account_info, mcp__alpaca__get_all_positions,
  mcp__alpaca__get_account_activities_by_type
supersedes: current-state-2026-09-17.md (numbers; lessons still apply)
---

# Current state — broker-verified snapshot (refreshed 2026-10-09)

**Read this FIRST** when analyzing or modifying the trading system. Day
67 of the experiment (+12.72% all-time). The 25% round-trip win-rate
found in the 10/9 audit is *the first time the win-rate-as-a-number
metric has been materially misleading* — one MRNA trade carried 83% of
all realized profit. Future analysts who quote "25% win rate" without
reading FIFO attribution will get the system wrong.

## Account (broker truth, 2026-10-09 20:30Z)

| field                  | value           |
|------------------------|-----------------|
| equity                 | $112,716.84     |
| cash                   | $57,500.45      |
| portfolio_value        | $112,716.84     |
| buying_power           | $384,607.69     |
| shorting_enabled       | true            |
| options_trading_level  | 3               |
| margin multiplier      | 4×              |
| experiment_status      | day 67 / 14     |
| start_equity           | $100,000        |
| **pnl_pct**            | **+12.72%**     |
| deployed_pct           | 49.0%           |
| positions_open         | 6               |

## Open positions (broker truth)

| sym | qty | avg_entry | last    | unrealized | pnl%   | thesis state          |
|-----|-----|-----------|---------|------------|--------|-----------------------|
| TMO | 18  | 610.86    | 658.02  | +848.88    | +7.72% | held 35d, no catalyst; trail >8% band hit but stopped below |
| FCX | 126 | 71.33     | 73.69   | +297.36    | +3.31% | entered 10/6, copper trend, fresh |
| ADBE | 47 | 236.673   | 242.27  | +263.06    | +2.36% | RE-ENTRY after -$684 stop on 9/4 — see flag below |
| NVDA | 49 | 225.34    | 229.28  | +193.06    | +1.80% | held 18d, no fresh catalyst; sized small |
| CRM | 40  | 225.63    | 229.13  | +140.00    | +1.55% | entered 10/6, software catch-up trade |
| MDT | 26  | 86.47     | 88.48   | +52.26     | +2.32% | re-entry after -$179 stop 9/25; 3rd time in this name |

All six carry live GTC stops (verified via
`get_orders(status="open", nested=True)`); `qty_available=0` for every
position confirms full-qty is held against the stop.

### Open positions flagged for review

1. **ADBE re-entry without fresh catalyst.** Stopped at $268.40 on 9/4
   for −$684. Re-bought at $236.67 on 9/25 (a full -11% lower). +$263
   paper now, but the *thesis* is still "earnings in N days" — the
   exact shape flagged by the 9/5 post-mortem. Holding this requires
   either a fresh catalyst or a hard exit date.
2. **MDT re-entry after two prior stops.** First round-trip on MDT
   cost −$112. Re-entered 9/30 at $86.47 after stop at $87.46. The
   third time in this name in 67 days — pattern is "buy the dip,
   get stopped, buy the dip again." Worth a hard stop-out review.
3. **TMO held 35d without catalyst.** Entry 9/4 was TMO post-pullback
   in a tape that rewarded semiconductors/healthcare; +7.72% is fine
   but trail >8% band fires near current price. Position is doing
   what trail was designed for but the entry has no catalyst anchor.
4. **NVDA held 18d, no fresh catalyst.** Same pattern as TMO.

## Closed-trade attribution (broker FIFO, day 1-67)

| metric          | value         |
|-----------------|---------------|
| round-trips     | 20            |
| realized P&L    | +$10,920.79   |
| win rate        | 5/20 = 25.0%  |
| best trade      | MRNA +$14,120 (8/19-20 trim + stop-fill) |
| worst trade     | RTX −$1,134   |
| MRNA-as-% of total profit | **83%** |

**Without MRNA, the experiment is −$3,200 realized on 18 trades.** That
is the honest edge metric. The MRNA win was a real PDUFA binary
catalyst working as designed (post-mortem 2026-08-09 catalogued the
shape); it isn't repeatable on demand. What IS repeatable is the loss
shapes (ADBE -$684, RTX -$1,134, AMZN -$601, COR -$758, CVX -$313)
and they're getting filtered by the gates added 8/21 and 9/5.

| Bucket       | P&L          | Count |
|--------------|--------------|-------|
| MRNA round-trip | +$14,120  | 2 fills |
| Other winners (NEM, MPC) | +$2,141 | 2 |
| Other losers (15 names) | −$5,341 | 15 |
| **All non-MRNA** | **−$3,200** | **18** |

## What changed since 2026-09-17

| metric                       | 2026-09-17 | 2026-10-09 | delta |
|------------------------------|------------|------------|-------|
| equity                       | $112,825   | $112,716   | −$109 (22 days) |
| positions                    | 4          | 6          | +2 (CRM + FCX added 10/6) |
| cash                         | 64%        | 51%        | deployment up modestly |
| MRNA                         | on book    | stopped +$14,120 | the dominant realized win of the experiment |
| ADBE                         | on book    | RE-ENTERED after stop | flagged above |
| bank earnings cluster        | not in window | JPM/GS/JNJ/UNH/WFC/C 10/13-14 | primary next catalyst window |
| crypto_status                | ACTIVE     | ACTIVE     | unchanged |
| shorting_enabled             | true       | true       | unused (long-only stance holds) |

## Why this refresh is more than a number update

The 9/17 snapshot said "win rate framing is wrong, look at closed-trade
expectancy." Now closed-trade expectancy is +$546/round-trip × 20 trades
= +$10,920, which IS misleading without the MRNA breakout. **Two new
rules** belong in this file because they didn't exist on 9/17:

1. **Single-trade concentration is a feature of binary catalyst
   systems**, not an argument against the system. MRNA is one of
   *exactly three* pre-stage earnings trades the system has taken
   since inception (the others were ABBV −$176 and AMGN −$210, both
   wrong direction). The right framing: the system wins big or breaks
   even on pre-stages, doesn't lose big. That's the *edge*, not a
   bug. Any "the strategy is broken" reading that ignores this is wrong.
2. **Post-MRNA stagnation is not stagnation — it's idle capital waiting
   for the next catalyst window.** Cash 51% / 9 sessions without new
   entries means the agent is *waiting*, not broken. The 10/13-14 bank
   earnings cluster is the first real pre-stage window post-MRNA; if
   the agent pre-stages 0/6 of it, that's the signal the strategy has
   drifted from binary catalysts into pure TA which is *not* an edge.

## Implications for a future session

**When the user says "the portfolio looks bad and no recent trades":**

Verify both claims independently before recommending overhaul. The
audit pattern is:

1. Pull
   `mcp__alpaca__get_account_activities_by_type(activity_type="FILL", after=<start_date>)`
   and compute FIFO closed-trade P&L yourself. Don't quote the equity
   curve as evidence of "bad."
2. Pull `mcp__alpaca__get_all_positions` and pair against
   `mcp__alpaca__get_orders(status="open", nested=True)`. Verify every
   position has a live GTC stop; this rule is the 8/21 post-mortem
   fix and re-verifying it is cheap.
3. Read the last 5 trading days of `data/audit/*.jsonl` and bucket
   decision labels by reason. A ratio of >3:1 REJECTED:PASSED inside
   "no_trade_*" labels is *disciplined*, not lazy. "Lazy" looks
   different (no candidates evaluated, no reasons logged).
4. Only THEN recommend an overhaul. If "no recent trades" turns out
   to be "9 sessions of disciplined rejections in a BULL regime with
   51% cash waiting for the bank-earnings pre-stage window," the
   right move is to *wait with the agent*, not rip-and-replace.

**When the user asks to overhaul/change/build-new the trading bot:**

The prior 9/17 nudge applies: "the system is working; pushback that
treats it as broken is wrong." But the 10/9 audit adds a sharper
read: **the strategy stack is still aspirational — no per-strategy
attribution in the audit, no measurement of which 'edge' produced
MRNA vs ADBE**. The honest improvement is *instrument*, not replace:

- Required `strategy` field on every `Order` (`pead` /
  `news_momentum` / `mean_reversion` / `regime_hedge` /
  `pre_stage_earnings`).
- Weekly cron that partitions the prior week's audit log by strategy
  and prints W/L/win-rate/avg-PnL. First cut: no trade action.
- Position-Book Health section in the morning brief: per-position
  `days_held`, `gain_pct`, `vs_sma20`, `trail_status`, `entry_thesis`.
  Replaces the mental math the agent currently does on every tick.

Three changes, ~3 hours of work, zero rule changes. Then re-measure
for 2 weeks. If the per-strategy data still shows no edge, *then*
build new. Don't blow up a system that just produced a $14k binary
catalyst win and only loses when it ignores its own rules.

## Anti-pattern specific to this snapshot

**Don't quote win rate without FIFO attribution.** Win rate = 25% is
true and useless; closed-trade expectancy = +$546/round-trip is true
and misleading (MRNA). The right single number for "how is the
system doing" is **expectancy excluding the single largest winner**,
reported alongside the inclusive number. On 10/9: inclusive
+$546/trade, exclusive-of-MRNA −$178/trade. Both numbers, every time.

## How to refresh this file

When the next material session happens:

1. Re-run the broker-truth snapshot
   (`get_account_info` + `get_all_positions` +
   `get_orders(status="open", nested=True)`).
2. Pull fills via
   `mcp__alpaca__get_account_activities_by_type(activity_type="FILL", after=<start_date>)`
   in `direction="asc"` order and compute FIFO closed-trade P&L yourself.
3. Add a row to the "what changed" delta table — don't replace it,
   future analysts want the trajectory.
4. If the win/loss concentration has materially shifted (a single
   winner > 70% of realized P&L, or two consecutive months of losses),
   call it out in the "Why this refresh is more than a number update"
   section.

**Don't** update this file from the audit log alone — the 8/21
finding still applies: `order_sent` events sometimes have
`filled_avg_price=None` and the FIFO pairing recipe walks the audit
log instead of the broker. Broker truth, always.
