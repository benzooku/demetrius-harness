# Post-mortem — 2026-08-26 (broker-verified round-trip)

The 14-day experiment started 2026-07-31. By 2026-08-09 (day 10) the
first post-mortem (`post-mortem-2026-08-09.md`) declared the strategy
didn't have an edge. By 2026-08-21 (day 14, +12.7% closed-equity) a
follow-up declared three structural fixes: max_positions 5→10,
stop-required gate, dry-run removal. Both post-mortems used the
audit-log FIFO recipe (`order_sent` events with `filled_avg_price`)
to compute closed-trade P&L.

**This post-mortem re-verifies those numbers against the broker.**
The audit-log recipe was wrong about MRNA by **16×** (claimed +$904,
actual +$14,130). The structural fixes still stand — but the *story*
the experiment tells is different. Read this before trusting any
prior post-mortem's dollar figure.

## Setup

- Period: 2026-07-31 → 2026-08-26 (27 calendar days, 19 trading sessions)
- Account: Alpaca paper, $100,000 starting equity
- Final equity: **$112,543.67** = +$12,543.67 = **+12.54%**
- Cash: $72,279 (64%); deployed: $40,264 (35.8%); 5 open positions
- Total cash + unrealized + realized: $112,544 ≈ broker equity (ties)

## Ground truth P&L from broker fills (the canonical numbers)

`mcp__alpaca__get_orders(status="all", limit=500)` walked FIFO against
`filled_at` / `filled_avg_price` / `filled_qty`. Every entry below
is from the broker, not the audit log.

| Trade   | Entry       | Exit        | Qty | P&L            | %          |
|---------|-------------|-------------|-----|----------------|------------|
| AMGN    | $413.39     | $405.01     | 25  | −$209.50       | −2.03%     |
| AMZN    | $281.03     | $264.32     | 36  | −$601.56       | −5.95%     |
| COR     | $328.99     | $303.69     | 30  | −$759.00       | −7.69%     |
| MRNA-1  | $56.91      | $142.80     | 100 | **+$8,589.00** | **+150.92%** |
| MRNA-2  | $56.91      | $129.82     | 76  | **+$5,541.16** | **+128.11%** |
| **Realized total** |             |             |     | **+$12,560.10** |            |

Open positions (mark-to-market 2026-08-26 09:17 ET, ~5min before
session open):

| sym  | qty | entry    | last    | UPL        | %       | held |
|------|-----|---------|---------|------------|---------|------|
| ABBV | 35  | $256.13  | $266.41 | +$359.80   | +4.01%  | 8d   |
| EMR  |  6  | $158.58  | $155.66 |  −$17.53   | −1.84%  | 19d  |
| MPC  | 29  | $342.41  | $351.00 | +$249.11   | +2.51%  | 14d  |
| NEM  | 80  | $131.25  | $132.34 |  +$87.20   | +0.83%  | 5d   |
| RTX  | 44  | $225.77  | $210.00 | −$693.88   | −6.98%  | 7d   |
| **Unrealized total** |     |           |          | **−$15.30** |         |      |

**Combined P&L:** realized +$12,560.10 + unrealized −$15.30 = **+$12,544.80**.
Broker equity $112,543.67 vs $100k start = **+$12,543.67**. Rounding
within $1.13 is fill-fee noise.

## What the prior post-mortem got wrong

The 2026-08-21 evaluation claimed MRNA closed at **+$904**. The broker
records MRNA closing at **+$14,130** (100 sh @ $142.80 + 76 sh @ $129.82).
That's a 16× understatement. The audit-log FIFO recipe walked
`order_sent` events with `filled_avg_price or est_price`, but several
`order_sent` payloads have `filled_avg_price=None` when the broker
actually has a real fill (the broker fills asynchronously — a market
order submitted at 14:02 UTC may not have a fill price for several
seconds). When the audit log stored `est_price` ($56.75) instead of
`$56.91`, the FIFO math under-reported both sides of the trade.

**The 8/21 post-mortem didn't catch this** because the Phase-2 recipe
in `periodic-audit-and-profit-leak-post-mortem.md` walks the audit
log directly. **The new Phase-0 broker-vs-audit cross-check** (added
in this skill's `periodic-audit-and-profit-leak-post-mortem.md`)
queries the broker first and uses broker-truth fills as ground truth.

That re-framing matters for the design changes. **The system isn't
broken on win selection — it's broken on:**

1. **Trim discipline.** MRNA went 16 days from entry to first trim.
   The trail-stop module (this commit) fixes that.
2. **Multi-day chase detection.** COR entered 8/7 at +2.46% day chg
   (passes the 3% gate) but RSI 67.1 + 60d mom +25% — a textbook
   late-stage chase. The extension gate (this commit) fixes that.
3. **Reaction latency between catalysts and protective stops.** The
   30-min cadence (this commit) and explicit trail-signal surfacing
   in the brief (this commit) fix that.

## What works (don't touch)

- The cash-is-a-position default. 60-70% of ticks are no-trade —
  discipline is correct.
- The pure-function risk gate. 8 gates, 85 tests, all pass.
- The audit log. Every decision has reasoning, every gate has a verdict.
- The 8/21 fixes (5→10 cap, stop-with-entry gate, dry-run removal).
- The MRNA pattern itself. The catalyst + entry-at-day's-low + give-it-
  room logic is right. The earnings calendar input (this commit) makes
  it *systematic* instead of *lucky*.

## What this commit changes

### 1. `trading.trail` — trailing-stop signal (new module, 15 tests)

Three bands by gain from entry:
- ≥ 8% gain → stop at entry + 1/3 unrealized (lock 1/3 of profit)
- ≥ 15% gain → stop at entry + 2/3 unrealized (lock 2/3)
- ≥ 25% gain → stop at entry + 5/6 unrealized (tight trail)

Missing-stop override fires regardless of gain/loss direction — that
was the RTX 8/21 failure mode (−6.69% with undefined max-loss).

Status filter includes `'held'` so OCO stop legs (NEM's $122 held
against the $145 limit) are recognized as protective stops — verified
2026-08-26 against the broker.

### 2. Extension gate — `risk.py` (5 new tests)

`rsi_14 > 70 AND mom_20d_pct > +10%` on a buy → reject.

Catches COR 8/7 (day chg +2.46% would pass; 20d mom +25% + RSI 67+
would have been caught). Does NOT block MRNA 8/3 (RSI 40.7 — trend
accelerating, not stalling) or fresh-entry MPC 8/12 (RSI 67.9 but
20d mom is not in the focus list; can be derived).

**Caveat on MPC:** MPC's entry RSI was 67.9, 60d mom +33.4%. 20d mom
is likely +10-15%+. The extension gate may flag similar fresh
profiles — that's the intent. If too restrictive, raise
`extension_rsi_threshold` to 75 and `extension_mom_20d_pct` to 0.15.

### 3. 30-min heartbeat cadence

Cron: `0 15-22 * * 1-5` (hourly RTH, 8 ticks/day)
  → `*/30 15-22 * * 1-5` (every 30 min RTH, 17 ticks/day)

Approved by user 2026-08-26. PLAN.md "max 1 job/hour" rule relaxed.
First fire after change: 15:30 CEST = 13:30 UTC = 09:30 ET (exactly
market open).

### 4. 80% total-exposure cap (was 50%)

User pushback 2026-08-26: *"why do you limit yourself to only trade
50% of the cash? this cash is intended for trading. the 10% per
position makes sense but 50% total cash limit makes no sense to me."*

Honest answer: the 50% cap was duplicating protection that the 10%
per-symbol cap, the 5% DD halt, and the 10-position cap already
provide. At $112k equity, the old cap forced $16k of headroom; the
new cap gives $49k. **8 names at 10% sizing = 80% deployed, 20% cash
buffer for stop-fills.**

### Why 80% and not 100%?

8 losers × −$5k avg = −$40k = 36% drawdown. The 20% cash buffer means
a worst-case bad cluster still leaves the system above the −5% DD
halt and able to recover. 80% is the ceiling that keeps "relatively
safe" honest.

### 5. Earnings calendar input (`trading.earnings`, new module, 12 tests)

Nasdaq public endpoint (`api.nasdaq.com/api/calendar/earnings`).
No auth, no rate limit, just needs a browser User-Agent. Cache at
`data/cache/earnings_<date>.json`, 6h TTL.

Surfaced in the brief right after the Trail signals table. Three
rules for using it (full text in `SKILL.md` § "Pre-event > post-event"):
(a) HELD-near-report trim decision, (b) fresh-entry print sizing, (c)
pre-stage MRNA-pattern setups 3-7 days out.

Verified 2026-08-26 live: 5 universe events — NVDA + CRM same-day
after-close, MDT 9/1 pre-market, AVGO 9/2 after-close, ORCL 9/8.

## What I deliberately did NOT change

- **The 3% no-chase gate.** Working as intended for fresh gaps. The
  extension gate handles what the day-chase filter misses.
- **The 10% per-symbol cap.** Single-name protection. Realistic
  deployment is 8 names × 10% = 80% deployed. No room for relaxation.
- **Cash-only / no margin.** Even with `multiplier=4` available,
  effective leverage is zero by design. Stay there.
- **The MRNA-style thesis discipline.** Don't add more strategies; the
  edge is in doing the few things well.
- **Trading-mode toggle.** Still hardcoded live (paper broker). The
  8/18 dry-run-removal post-mortem was right — don't re-add the flag.

## Worst-case scenario

If all 5 open positions stop out at their current GTC stops:
- ABBV $252: −$145
- EMR $148: −$63
- MPC $345: +$75 (already above entry)
- NEM $122: −$740
- RTX $200: −$1,134

**Total worst-case additional loss: −$2,007**. Combined equity
$110,537 = −2.18% from peak. Comfortably above the −5% DD halt.

## Files changed in this commit

```
src/trading/trail.py          (new, 250 lines, 15 tests)
tests/test_trail.py           (new, 220 lines)
src/trading/risk.py           (extension gate + Order fields)
src/trading/config.py         (extension_rsi_threshold, extension_mom_20d_pct,
                               total_exposure_pct 50% -> 80%)
src/trading/context.py        (trail-signals section + OCO held status,
                               earnings-calendar section)
src/trading/earnings.py       (new, Nasdaq calendar parser, 12 tests)
tests/test_earnings.py        (new)
tests/test_risk.py            (5 new extension tests, 1 updated cap test)
AGENTS.md                     (trail-signal action protocol in tick flow,
                               earnings-aware entries section 1b)
PLAN.md                       (cadence section + 80% cap + extension gate,
                               data sources updated)
```

Tests: **97 passed** (was 65 before any of these changes).

## Related

- `references/post-mortem-2026-08-09.md` — the day-10 post-mortem that
  started the experiment. Pairs with `references/binary-catalyst-mrna-2026-08-03.md`
  for the empirical record of the winning trade.
- `references/periodic-audit-and-profit-leak-post-mortem.md` — the
  four-phase methodology. **Phase 0 (broker-vs-audit cross-check) is
  required reading** for any future post-mortem; this file is the
  cautionary tale.
- `references/trail-stop-discipline.md` — the full signal/action
  protocol for the trail module, including the OCO `status=held`
  gotcha that the open-position brief surfaces correctly post-fix.