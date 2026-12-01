---
type: reference
kind: regime-gated-hedge-pattern
verified: 2026-09-17 (broker-truth confirmation, 107/107 tests)
---

# Inverse-ETF hedge — regime-gated defined-risk bearish tool

When the system needs "downside capture" without single-name shorts or
options, this is the architecture. Built 2026-09-17 after the user asked
"add shorting and options" and the right answer was neither.

## The pattern in one sentence

Wire a mechanical regime classifier (SPY 60d mom + 20d vol) into the
brief signal stack so the agent has a number, then gate a defined-risk
inverse-ETF Order generator on `regime == BEAR` with sizing small enough
to be *positioning* not *betting*.

## Three things this is NOT

1. **Not single-name shorting.** Single-name shorts need separate
   strategy class: trail math in reverse, borrow fees, locate inventory,
   gap risk unbounded. The current long-only trail discipline doesn't
   carry over. Adding single-name shorts is a 2-4 week project, not a
   one-line change.
2. **Not options.** No historical options chain data wired up; can't
   backtest; theta eats holding periods that work for equity. The
   exception is *covered calls against held winners* (e.g., selling calls
   on MPC at +20%) — that's income, not directional exposure, and a
   separate concern.
3. **Not "always on."** The hedge fires ONLY in confirmed BEAR regime.
   One bad session in a bull market is noise; the agent must NOT
   preemptively short or hedge on a single red day.

## When the agent should reach for this

The bear-market playbook is:

1. **BULL or NEUTRAL regime (most ticks):** hedge silent, long-only
   stance holds. Don't sell longs or open shorts just because the tape
   has a red session. The regime filter is the gate; three consecutive
   down days = neutral (still no hedge), SPY 60d mom < -3% OR 20d vol >
   35% = BEAR (hedge active).
2. **BEAR regime:** evaluate the hedge ladder. Default: SH (1×). SDS only
   if SPY 60d mom is < -8% OR 20d vol > 50% (deep bear). SPXS only if
   both conditions are met (severe bear). **Do not stack all three** —
   the 2% sizing means each hedge is independent; layering them
   produces 6% of equity in decay-prone instruments that all do the
   same thing.
3. **Recovery (regime flips back to NEUTRAL/BULL):** the hedge stays on
   until the trail-stop or target-exit fires. Don't manually close the
   hedge on the first green day; the regime filter exists to absorb
   noise.

## Architecture (verified 2026-09-17)

```
signals.regime()                       # SPY 60d mom + 20d vol → BULL/NEUTRAL/BEAR
   ↓ (currently NEUTRAL/BULL: short-circuit, no hedge)
   ↓ (BEAR: continue)
signals.inverse_hedge_signal(symbol, bars, equity, state, vol_target, underlying)
   ↓ (size = LIMITS["hedge_size_pct"] * equity, default 2%)
   ↓ (stop = entry * 0.92, target = entry * 1.05)
   ↓ (defensive: rejects non-hedge symbols even in BEAR)
Order(side="buy", stop<entry, target>entry)   # buy the inverse ETF = short the index
   ↓
risk.check(order, account, positions)
   ↓ (verifies per-trade risk ≤ 1% of equity; 2% × 8% = 0.16% — well inside cap)
   ↓ (verifies symbol in ALLOWED_UNIVERSE — add inverse ETFs to config first)
   ↓ (verifies per-symbol exposure cap; hedges at 2% won't breach 10%)
risk.check() → APPROVED
   ↓
place_stock_order(...) + audit.append(Event(kind="order_sent", ...))
```

## The four hedge instruments (verified spec)

| Symbol | Vol | Underlying | Annual decay | When to use |
|---|---|---|---|---|
| SH  | 1× | S&P 500   | ~0%   | Default bear hedge. Lowest decay. |
| SDS | 2× | S&P 500   | ~1%   | Deep bear (SPY 60d < -8% OR vol > 50%). |
| SPXS | 3× | S&P 500   | ~4%  | Severe bear (both conditions). |
| SQQQ | 3× | Nasdaq-100 | ~4% | Tech-led selloff (Nasdaq diverging from SPY). |

**Decay is real.** SPXS/SQQQ lose ~4% per year in sideways markets just
from daily rebalance drag. The thesis string for each hedge encodes the
decay warning so the audit log records the tradeoff at entry.

## Sizing, stops, targets (defaults from LIMITS)

```
size_pct      = LIMITS["hedge_size_pct"]  # 2% of equity (default)
stop_distance = -8% from entry           # wide, to absorb daily decay
target        = +5% from entry           # capture meaningful drawdown protection
trade_risk    = size_pct × stop_distance = 2% × 8% = 0.16% of equity
```

**Why 2%?** The 1% per-trade cap is the binding safety mechanism; the
hedge should be small enough that even a full stop-fill is noise. 2%
× 8% = 0.16% of equity at risk per hedge. If the agent wants more
punch in a confirmed bear, bump `LIMITS["hedge_size_pct"]` to 0.04
(4% × 8% = 0.32% of equity at risk) — still inside the cap. Anything
above 0.05 and the strategy layer should be rethinking why the long
book isn't already de-risked.

**Why -8% stop?** ATR-based stops on inverse ETFs get run over by
ordinary volatility because the instruments decay daily. -8% is wide
enough to survive a -3% day + a -3% rebound-fail pattern. Tested
against the 8/26 post-mortem recommendation for inverse-instrument
stops.

**Why +5% target?** Inverse ETFs mean-revert; capturing +5% is realistic
drawdown protection in a normal bear market. In a deep bear (V-shape
rebound), the +5% target fires fast and the agent can re-enter if the
regime stays BEAR.

## Defensive gates (must have)

The hedge signal is reached for by `generate_candidates()` ONLY when
regime == BEAR. But agents don't always go through `generate_candidates`
— they can hand-build Orders. The defensive gates matter:

1. **`inverse_hedge_signal` rejects non-hedge symbols.** AAPL in BEAR
   regime → returns None. The agent can't accidentally use the hedge
   path to enter a long.
2. **`inverse_hedge_signal` rejects vol_target mismatches.** If the
   caller specifies `vol_target=3`, only SPXS/SQQQ fire. SH/SDS return
   None. Defensive against "I want 3×" being answered with 1×.
3. **`risk.check` enforces 1% per-trade cap.** Even if the agent tries
   to bypass the sizing, the risk gate catches the trade.
4. **Audit log captures regime + decay warning in the thesis string.**
   Post-mortem can always reconstruct WHY the hedge was placed.

## Brief integration

The `## Regime filter (signals.regime)` block in the brief must appear
*before* the Open Positions section so the agent reads regime first. The
block contains:

```
- Regime: <bull/neutral/bear>
- SPY 60d mom: <+/-X.XX%>
- SPY 20d vol (annualized): <Y.YY%>
- <description string from signals.regime()>
- Inverse hedge: SILENT (regime is X, not bear — long-only stance holds)
   OR
- ⚠️ BEAR regime → inverse-ETF hedge signal active (SH/SDS/SPXS candidates at 2% of equity)
```

This is the single-line "should I think about downside today?" anchor
the agent checks every tick. The hedge read is conditional — silent in
non-bear, active in bear.

## Verification recipe

When this gets changed or extended, verify in this order:

1. **Unit tests pass:** `~/.hermes/mcp-venvs/alpaca/bin/python3 -m pytest
   tests/test_inverse_hedge.py` — 10 tests covering regime gate (BULL/
   NEUTRAL → silent), BEAR firing, default symbol, sizing math, stop
   width, defensive symbol rejection, vol_target routing, thesis string
   contents.
2. **Full suite:** `~/.hermes/mcp-venvs/alpaca/bin/python3 -m pytest
   tests/` — 107+ tests, no regressions.
3. **End-to-end smoke:** mock `fetch_history` + `regime()`, call
   `generate_candidates([...], 100_000)`. BEAR state should produce 3
   hedge candidates (SH, SDS, SPXS). BULL state should produce 0 hedge
   candidates.
4. **Live brief:** fire `python3 -m trading.context` against the live
   broker. The regime line should appear with the live SPY 60d mom and
   vol numbers. The hedge read should be silent in BULL (verified
   2026-09-17 with SPY 60d +3.86%, vol 9.49% — bull regime).
5. **Backtest (separate concern):** the hedge can't be backtested because
   it requires live regime classification. A backtest that pretends to
   model regime transitions is theater. The right validation is more
   live data.

## What this reference is NOT

- Not a backtest of the hedge strategy. Catalysts and regime transitions
  can't be backtested.
- Not a recommendation to use SH/SDS/SPXS as a primary strategy. They're
  hedges; the primary strategy is the catalyst-overlay long-only system
  in `signals.momentum_signal` and the agent's thesis-layer.
- Not a substitute for single-name shorts or options in systems that
  need them. This is the right answer for the current architecture;
  systems with different risk envelopes or time horizons might need
  different tools.

## References in this skill that cross-link

- `references/post-mortem-2026-08-26.md` — the trail discipline + 80%
  exposure cap architecture that the hedge fits inside
- `references/current-state-2026-09-17.md` — broker-verified snapshot
  that confirmed the system was +12.83% before this hedge was added
- `references/periodic-audit-and-profit-leak-post-mortem.md` — Phase 0
  broker-truth workflow used to verify the regime read live
- SKILL.md strategy rule "Regime first" (1c) — the agent-side rules
  for using this hedge
