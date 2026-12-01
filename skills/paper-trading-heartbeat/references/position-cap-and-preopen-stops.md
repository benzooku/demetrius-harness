# Position cap + pre-open stop discipline

Two related rules that govern the most common "no action" tick on this
experiment: 5/5 positions held (cap binds) and protective stops
sitting within striking distance of pre-market price.

## 5-position cap: a binding constraint, not a soft target

`LIMITS["max_positions"]` is a tunable config knob in
`src/trading/config.py` (was 5 from 2026-07-31 through 2026-08-21,
bumped to 10 on 2026-08-21). The experiment spent ~60% of cron fires
at the cap while it was 5. When at cap:

- **No new entries are possible** without first trimming or letting a
  stop fill. The "open new position" branch is closed regardless of
  how clean the focus-list candidate looks.
- **The honest decision is `no_trade_at_position_cap`** even when a
  candidate articulates an edge. Don't fabricate variation to look
  productive — log the cap explicitly with `positions: "5/5"` (or
  `N/10` after the bump), `slot_to_open: false`, and the focus-list
  candidate that *would* have triggered the entry if a slot were free.
- **The trim-or-stop question becomes the next decision.** When a
  stop fills or a trim executes, the cap re-opens and the next tick
  can evaluate fresh entries with a free slot.

### Diagnosing "is the cap the binding constraint?" from the audit

A future agent should sanity-check the cap value by counting decision
labels over the last 5-10 trading days:

```python
from collections import Counter
import glob, json
labels = Counter()
for p in sorted(glob.glob("data/audit/2026-*.jsonl"))[-10:]:
    for line in open(p):
        try:
            ev = json.loads(line)
            if ev["kind"] != "note":
                continue
            inner = ev["payload"].get("payload") if isinstance(ev["payload"], dict) else None
            d = ev["payload"].get("decision") if isinstance(ev["payload"], dict) else None
            d = d or (inner.get("decision") if isinstance(inner, dict) else None)
            if d:
                labels[d] += 1
        except Exception:
            pass
```

If cap-binding variants (`no_trade_at_position_cap`,
`no_trade_pre_open_at_position_cap`,
`no_trade_at_position_cap_with_justified_hold`) account for **>40%** of
trading-day decisions, the cap is structurally too tight for the
deployment regime the agent is trying to run. Realistic deployment at
the 50% total-exposure gate + 10% per-symbol cap = ~5-7 names at
7-10% sizing, which is exactly what the agent was asking for; bumping
`max_positions` from 5 to 10 unblocks the optionality without
relaxing the other gates.

### Bumping the cap (workflow, verified 2026-08-21)

1. Edit `src/trading/config.py` — change `LIMITS["max_positions"]`,
   keep the comment block with the rationale + date.
2. Update `tests/test_risk.py`:
   - The existing `test_max_positions_cap` test should be parametric
     over `int(LIMITS["max_positions"])` so it follows the config.
   - Add a sister test `test_max_positions_below_cap_allows_new_symbol`
     that asserts a fresh symbol APPROVES below the cap (regression
     guard so the cap value can't silently regress to zero).
3. Run `~/.hermes/mcp-venvs/alpaca/bin/python3 -m pytest tests/`
   (the system `python3` has no pytest).
4. Update `PLAN.md` + `AGENTS.md` to match.
5. Commit as a single atomic change with a rationale that cites the
   at-cap % from the decision-label histogram.

### Audit label vocabulary (so post-mortem can split causes)

| Decision label                                | Cause                                                       |
|-----------------------------------------------|-------------------------------------------------------------|
| `no_trade_at_position_cap`                    | `N/N` slots full (N from `LIMITS["max_positions"]`); cap binds regardless of edge |
| `no_trade_no_edge`                            | Slot free, no thesis articulates an edge in one sentence    |
| `no_trade_no_catalyst_above_chase_filter`     | Slot free, focus candidate passes hard filters but no fresh catalyst (news/earnings/FDA/M&A) |
| `no_trade_market_closed_pre_open`             | Before 13:30 UTC; queue for open, don't pre-stage MOO       |
| `no_trade_market_closed_weekend_overnight`    | Saturday/Sunday; queue for Monday open                      |
| `no_trade_pre_open_stops_in_strike_range`     | Pre-market + stops near price — defer to RTH open verdict   |
| `no_trade_data_quality_untradeable`           | Microstructure broken (10x+ spread, single-digit daily trades, days-old last trade) |
| `no_trade_mode_drift_re_check_pending`        | Brief says live, env says dry-run (or vice versa) — re-check env |

The first three are the most common. The split matters because the
"right next action" is different for each:
- `no_trade_at_position_cap` → wait for a stop fill or planned trim
- `no_trade_no_edge` → keep watching; next catalyst may unlock the slot
- `no_trade_no_catalyst_above_chase_filter` → name is structurally
  interesting but waiting for a binary event (earnings date, FDA PDUFA)

Conflating them — say, logging `no_trade_no_edge` when the cap was
actually the binding constraint — means post-mortem can't tell
whether the agent was lazy (didn't search for an edge) or
disciplined (cap binds, cash is the position).

### Worked example: 2026-08-14 13:07Z pre-open tick

- 5/5 positions (AMZN, COR, EMR, MPC, MRNA), cap binds
- Live quotes show wide after-hours spreads (AMZN bid $253.52 / ask
  $280.46, COR bid $288.58 / ask $327.46, several `ask=0` artifacts)
- Two stops in strike range (AMZN $0.49 below, COR already bid below
  stop at $305.00)
- Focus list top names (ABNB, MPC, VLO, PSX) all RSI >74 — no-chase
  gate blocks
- NFLX (Ackman 3.15M Pershing stake) and CRM (SaaSpocalypse
  beneficiary) are most actionable but need a free slot

Decision: `no_trade_pre_open_stops_in_strike_range`. The label
captures *both* binding constraints (cap + thin tape) without
collapsing them. Note payload included
`stops_in_strike_range: [{sym: AMZN, last: 264.99, stop: 264.50,
gap_pct: -0.19}, {sym: COR, last: 304.41, stop: 305.00, gap_pct: 0.19}]`
so post-mortem sees exactly which names were stop-adjacent.

## Pre-open with stops in strike range

When the cron fires before 13:30 UTC (or any time the market is
closed but about to open) and any protective stop is within ~1% of
the current price, **do not adjust or cancel the stop in the
pre-market tape**. The bid/ask spreads are typically 5–10%+ wide and
several quotes return `ask=0` artifacts (verified 2026-08-14 13:07Z).

### Three failure modes if you touch the stop in pre-market

1. **Cancel the stop and the position gaps 5–10% through your stop
   level** before you can replace it. Alpaca stops execute at the
   stop price or worse — the trigger is honored, but the slippage on
   the open is yours.
2. **Tighten the stop** to chase a perceived better exit; the thin
   tape prints a price the broker never actually filled at, and
   future-me reads a `stop_retightened` event without the slippage
  context.
3. **Replace with a stop-market at the same level**; functionally
   identical to what was already there. No reason to do it.

### Rule

If the open is < 30 min away and a stop is within ~1% of last, the
stop is doing its job. Let it. The first decision on a real RTH tape
is whether to hold the position *after* the stop fills (or doesn't),
not whether to pre-empt the stop. Log the proximity in the `note`
with `stops_in_strike_range: [{sym, last, stop, gap_pct}]` so
post-mortem can trace which names were "stop-adjacent" on entry to
the open.

### Same rule, opposite direction

If a stop is *well below* the current price (gainers locking in
profit, e.g. MRNA +11.9% with stop at $60 vs last $63.69), the
pre-market thin tape doesn't change that — leave the stop alone
unless you have a specific thesis for moving it. That thesis should
be a separate `note` event, not a one-line patch; otherwise the
journal can't tell a "moved stop up to lock in profit" decision from
a "moved stop because I panicked during thin tape" decision.

### When you DO want to touch a pre-open stop

The two legitimate reasons to cancel-and-replace a stop in
pre-market:

- **You have new information that materially changes the thesis.**
  Not "I saw the price moved" — actual news (earnings revision,
  guidance change, regulatory shift) that invalidates the stop
  level itself. Log the news headline + the new stop calc.
- **The stop is on the wrong side of price** (a long position's stop
  is *above* current price, or vice versa). That's a configuration
  bug from the prior session; fix it before the open with an
  explicit `note` event explaining what happened. Don't paper over it
  by leaving the wrong-direction stop in place and hoping for the
  best.

Neither case applies on a typical pre-open tick.

## Stop-with-entry: every buy must have a stop, by gate

**The risk gate currently does not enforce that a buy `Order` has a
protective stop.** `Order` exposes `stop: float` (default 0) and
`check()` only consults `stop` when present; a stop of 0 silently
passes the per-trade-risk math because `risk_per_share = max(0, price - 0)
= price` and the trade_risk math then trips on the 1% gate only as
a side-effect. There is no explicit rejection.

**The risk.** On 2026-08-21 17:00Z, three open positions (ABBV, MPC,
RTX) sat on the book with **no** GTC stop attached. RTX was already
-6.69% from entry ($210.66 vs $225.77) with undefined max-loss. The
agent had to remember to add stops as a separate tick
(`stops_added: [...]`); the audit shows this happened *after* the
position was already underwater. If the heartbeat had skipped that
tick — or the cron had failed between entry and 17:00Z — RTX would
have run uncapped.

### Rule (recommended gate change)

Add to `trading.risk.check()` after the cash check:

```python
# Stop-with-entry: every buy must define a protective stop.
if order.side == "buy" and order.stop <= 0:
    return Decision(
        Verdict.REJECTED,
        "stop-with-entry: buy Order requires order.stop > 0 "
        "(define max-loss before submitting)",
    )
```

Then:

- The submit-order path (Alpaca MCP / wrapper) must colocate the
  market buy and the protective GTC stop in the same `order_intent`
  block — never "buy now, add stop later."
- The protective stop should be GTC, not DAY, so a flat close doesn't
  silently cancel it overnight.
- For sells, this gate doesn't apply (closing trades shouldn't
  require a new stop; that's a separate "exit" decision).

### Detection assert

```python
# After every buy order, verify a GTC stop exists for the symbol.
from mcp__alpaca import get_orders
open_orders = get_orders(status="open")
sym_stops = {o["symbol"] for o in open_orders["data"]["result"]
             if o["type"] == "stop" and o["time_in_force"] == "gtc"}
for pos in open_positions:
    if pos["symbol"] not in sym_stops:
        log warning: f"{pos['symbol']} open without GTC stop"
```

Run this on every tick; if any position is missing a GTC stop,
treat it as a tick-level incident (add the stop in the same tick,
not later).

## Profit attribution: build closed-trade P&L when reviewing the experiment

The audit log does not natively produce per-trade closed P&L. The
`experiment_status.current_equity` field is a number without
attribution; knowing "MRNA +$904, AMZN -$254" requires pairing each
`order_filled` (or `order_sent` for stops that filled) with the
originating `order_sent` (the entry).

Recipe (verified 2026-08-21):

```python
import os, json, glob
from collections import defaultdict

os.chdir("~/repos/trading-service")
events = []
for path in sorted(glob.glob("data/audit/2026-*.jsonl")):
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    events.append(json.loads(line))
                except Exception:
                    pass

# Pair buys with subsequent sells per symbol (FIFO), using
# order_sent events where available, falling back to order_filled.
buys = defaultdict(list)
sells = defaultdict(list)
for e in events:
    if e.get("kind") != "order_sent":
        continue
    p = e.get("payload", {})
    sym = p.get("symbol") or p.get("payload", {}).get("symbol")
    side = p.get("side") or p.get("payload", {}).get("side")
    qty = p.get("qty") or p.get("payload", {}).get("qty")
    price = (p.get("filled_avg_price") or p.get("est_price")
             or p.get("stop_price") or p.get("limit_price"))
    if not sym or not side:
        continue
    if side == "buy":
        buys[sym].append((qty, price, e.get("ts", "")[:10]))
    elif side == "sell":
        sells[sym].append((qty, price, e.get("ts", "")[:10]))

# FIFO pair and compute P&L
for sym in sorted(set(buys) | set(sells)):
    bq = list(buys[sym])
    sq = list(sells[sym])
    pnl = 0.0
    while bq and sq:
        bqty, bprice, _ = bq[0]
        sqty, sprice, _ = sq[0]
        matched = min(bqty, sqty)
        pnl += matched * (sprice - bprice)
        bq[0] = (bqty - matched, bprice, _)
        sq[0] = (sqty - matched, sprice, _)
        if bq[0][0] == 0: bq.pop(0)
        if sq[0][0] == 0: sq.pop(0)
    print(f"  {sym:6s}  realized P&L (FIFO) = ${pnl:+,.2f}  "
          f"(unmatched: {len(bq)} buys, {len(sq)} sells)")
```

This produced the 2026-08-21 verdict: **MRNA +$904** (the only
winner), AMZN -$254, AMGN -3% (per agent reasoning). Use this when
reviewing the experiment for the lesson "what worked, what didn't."

## Related

- `SKILL.md` rule #6 (cash is the default state) — pairs with the
  cap-bound discipline here. Rule #6 is about *avoiding* the 5th
  position; this reference is about *living with* the cap once
  reached.
- `references/tick-pitfalls.md` Mode 1 — the Event.now payload
  nesting trap. The `templates/no-trade-note.py` template enforces
  flat payloads by construction; reaching for it sidesteps the bug.
- `references/stale-context-data.md` — the thin-tape quotes that
  make pre-open stop adjustments dangerous are the same after-hours
  artifact that breaks `dailyBar.c` vs `latestTrade.t` cross-checks.
- `references/stop-attached-discipline.md` — the MRNA 14:25Z trim
  worked because it used `replace_order_by_id` (atomic, no naked
  qty), not because it canceled-then-market-sold through the held
  qty.
