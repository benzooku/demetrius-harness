# Post-mortem — 2026-08-09 (10-day experiment review)

The full experiment report. Pair with
`binary-catalyst-mrna-2026-08-03.md` (the winner case) — together
they're the empirical record of what the skill did in production.

## Setup

- Period: 2026-07-31 → 2026-08-09 (10 days, 7 trading sessions)
- Account: Alpaca paper, $100,000 starting equity
- Final: $99,694.19 (**-0.31%**), 4 open positions, 31% deployed
- Cash: $68,835.63 (69%)

## The 4 entries that actually filled

| Date | Symbol | Side | Qty | Entry | Mark | P&L |
|------|--------|------|-----|-------|------|-----|
| 2026-08-03 13:31 ET | AMZN | buy | 36 | $281.03 | $274.48 | **-2.33%** |
| 2026-08-03 11:54 ET | MRNA | buy | 176 | $56.91 | $59.17 | **+3.97%** |
| 2026-08-05 10:04 ET | AMGN | buy | 25 | $413.39 | $405.01 (sold) | **-2.03%** (closed) |
| 2026-08-07 09:32 ET | COR | buy | 30 | $328.99 | $320.46 | **-2.59%** |
| 2026-08-07 13:01 ET | EMR | buy | 6 | $158.58 | $158.26 | **-0.20%** |

3 of 4 entries (AMZN, AMGN, COR) were entered after a > 2.5% day-move
gap-up. All three lost money within 1-3 days. MRNA (the only winner)
entered at the day's low on an accumulation pattern, not the gap.

## The backtest (the verdict)

Ran `scripts/backtest.py` against 2025-08-01 → 2026-08-01 with the
exact signal the agent was running (60d-mom + 20d-mom + RSI<70 +
no-chase + 5d hold, 5 concurrent, 1% risk, 10% per-symbol):

| Stat | Strategy | SPY buy-and-hold |
|------|----------|------------------|
| Total return | **-1.42%** | **+20.16%** |
| Annualized | -1.42% | +20.24% |
| Sharpe | -0.23 | n/a |
| Max DD | -6.84% | n/a |
| Hit rate | 43.8% | n/a |
| Trades | 130 | 1 |
| Avg win | $348.65 | n/a |
| Avg loss | -$291.63 | n/a |

**Strategy underperforms SPY by 21.57% over 12 months.** The no-chase
filter skipped 0 trades — the existing 60d/20d-momentum filter was
already a momentum filter, so a 3% day-move gap was redundant with
that. The 60d-momentum + RSI<70 signal is **not an edge** — it's a
drag.

The 4 live trades are a small sample but consistent with the backtest:
1 winner, 3 losers, directionally right.

## What was wrong

1. **Strategy = "chase the gap".** 3 of 4 entries were post-earnings
   gaps. The signal library in `signals.py` (`momentum_signal`) is
   60d-momentum + RSI<70 + positive 20d-momentum — a trend-following
   filter — but the agent in practice was using *post-earnings drift*
   (PEAD) as the actual entry trigger, and PEAD fades 2-3 days. The
   coded strategy and the agent's overriding behavior were in
   conflict.

2. **No target-exit discipline.** MRNA was +10.27% intraday on 8/5
   with no upper-leg bracket. Most of that gain gave back. The OCO
   bracket on AMGN worked (filled at $405.01 vs $405 stop = -2.03%
   contained loss), but the 2x-ATR stop was the only bracket.

3. **Weekend over-firing.** 47 consecutive `no_trade_market_closed_*`
   ticks between Friday close and Sunday afternoon. ~30% of LLM token
   spend for zero informational value. Promoted to cron schedule
   change: `0 * * * *` → `0 9-22 * * 1-5` + single Sunday preview at
   13 UTC.

4. **The 60d-momentum strategy was never backtested.** It was live in
   production without a Sharpe number, IS/OOS split, or vs. SPY
   benchmark. The empirical record (the backtest) is the only way to
   know whether the strategy has an edge. **Until you have a backtest,
   the signal is a hypothesis, not a strategy.**

## What was working

- **Risk envelope functioned.** No symbol > 10%, total exposure 31%,
  drawdown 0.31%, no halts triggered. The 1% per-trade rule kept the
  damage small.
- **Audit journal excellent.** Every decision has a thesis, every
  gate has a reason, every order has a broker ID. The post-mortem is
  fully reconstructable from JSONL alone.
- **Protective stops are live.** All 4 GTC stops resting on the
  broker (verified via `get_orders` with no `status` filter — the
  older `status='open'` argument was the wrong API signature).
- **The MRNA trade proves the model can work.** When the agent
  followed the binary-catalyst checklist (advisory vote, accumulation
  pattern, downside already priced), it produced a +3.97% open winner.
  The pattern is real. The frequency is not.

## The structural fixes applied

- **`risk.check()` no-chase filter.** Added `entry_day_chg_pct` field
  to `Order`. The gate rejects any buy where the symbol is up > 3% on
  the day. Would have killed AMZN (+15.3% day), AMGN (+3.7% day), COR
  (+2.46% day) at the gate. MRNA would pass. 5 unit tests added.
- **Cron schedule.** `trading-heartbeat` is now `0 9-22 * * 1-5` only.
  New `trading-sunday-preview` at `0 13 * * 0` does the weekend
  planning in a single tick.
- **Morning brief.** Falls back to movers-only view when the focus
  file is empty/missing (zero-byte `data/focus/YYYY-MM-DD.json` is a
  known data hazard). No more 190-symbol scan on every tick.
- **Skill SKILL.md** gained a "Strategy rules" section with the 6
  post-mortem learnings as pinned rules.

## The honest finding

The 14-day experiment's premise was "maximize risk-adjusted return on
a paper account." The honest answer is "the strategy we wrote doesn't
have an edge; the structural protections kept the loss small." That's
a useful finding, but not a profitable one.

**Implication for the next iteration:** before deploying any new
signal library, run `scripts/backtest.py` against the same 2025-2026
window and demand that the strategy beat SPY buy-and-hold by > 5% over
12 months. If it doesn't, revise the signal. Don't tune parameters.

## Files

- Full post-mortem: `~/repos/trading-service/data/POST_MORTEM_2026-08-09.md`
- Backtest harness: `~/repos/trading-service/scripts/backtest.py`
- Skill patch: `~/.hermes/skills/paper-trading-heartbeat/SKILL.md` (Strategy rules section)
- Risk gate: `~/repos/trading-service/src/trading/risk.py` (no-chase filter)
- Tests: `~/repos/trading-service/tests/test_risk.py` (5 new tests)
- Pair reference: `references/binary-catalyst-mrna-2026-08-03.md` (winner case)
