# Periodic audit + profit-leak post-mortem

A reusable methodology for "what's actually happening with the experiment?"
sessions. Distinct from the daily tick flow: this is *human-driven
analysis*, runs every 5-10 trading days or whenever the user says "evaluate
the system." Verified 2026-08-21 (day 14 of the experiment, +12.7%
closed-equity, +14.92% peak intra-day, 5 open positions) and re-verified
2026-08-26 (broker-truth round-trip; the 8/21 numbers had MRNA wrong by
16x — see `references/post-mortem-2026-08-26.md`).

The discipline has four phases. Skip a phase only if the prior one
proves it unnecessary.

## Phase 0: Broker-vs-audit cross-check (added 2026-08-26)

**Do this BEFORE Phase 1.** The audit log is *derived* data; the broker
is *ground truth*. They disagree silently — the most expensive lesson
from the 2026-08-21 post-mortem was the MRNA close reported as +$904
when the actual broker fills show +$14,130.

The cross-check has three steps. None take more than a minute:

```python
# 1. Pull broker history for the experiment window
from mcp__alpaca__get_orders import get_orders   # or subprocess to alpaca-py
broker_orders = get_orders(status="all", limit=500)

# 2. Sum realized P&L FIFO from broker fills
from collections import defaultdict
buys = defaultdict(list)
realized = 0.0
for o in broker_orders:
    if not o["filled_at"]: continue
    qty, price = float(o["filled_qty"]), float(o["filled_avg_price"])
    if o["side"] == "buy":
        buys[o["symbol"]].append([qty, price])
    elif o["side"] == "sell":
        remaining = qty
        while remaining > 0 and buys[o["symbol"]]:
            lot_qty, lot_price = buys[o["symbol"]][0]
            take = min(lot_qty, remaining)
            realized += take * (price - lot_price)
            buys[o["symbol"]][0][0] -= take
            if buys[o["symbol"]][0][0] == 0:
                buys[o["symbol"]].pop(0)
            remaining -= take

# 3. Compare to the prior post-mortem's reported number
# If the delta > 5% of equity, the prior post-mortem is wrong.
# DO NOT proceed with Phase 1-4 until the discrepancy is resolved.
```

**Three places this catches:** (a) `filled_avg_price=None` in the
audit log when the broker has a real fill (the MRNA error — the audit
log stored the broker `filled_avg_price` as None on several entries);
(b) fills the broker recorded but the audit log never captured
(silent dropped events); (c) the audit log captured an order but the
broker rejected it (silently abandoned intents). **Don't trust any
post-mortem number that didn't pass this cross-check.**

## Phase 1: Live state snapshot (don't trust memory)

Fire the actual heartbeat script and capture the rendered brief. This
is the same stdout a cron tick reads. **Never describe the brief from
cached knowledge** — each LIMITS bump, each gate change, each
focus-list schema change can silently drift the rendered output.

```bash
cd ~/repos/trading-service && \
PYTHONPATH=src ~/.hermes/mcp-venvs/alpaca/bin/python3 -m trading.context
```

The script needs the env vars; source the file first if not via cron:

```bash
set -a; source ~/.hermes/env/alpaca.env; set +a; \
PYTHONPATH=src ~/.hermes/mcp-venvs/alpaca/bin/python3 -m trading.context
```

Capture stdout (8-15 KB is normal). Save to a date-named file so
the human can re-read cold.

Also query the broker directly to fill fields the brief doesn't show
(buy/sell fills, avg entry price, open order list with protective
stops, and the GTC stop-price distance from current price):

```
mcp__alpaca__get_account_info
mcp__alpaca__get_all_positions
mcp__alpaca__get_orders(status="open")
```

The broker fields the brief strips (`avg_entry_price`, `current_price`,
`unrealized_pl`, `held_for_orders` for stop-attached qty) are exactly
the fields you need to compute profit attribution and stop-distance.

## Phase 2: Audit-log inventory

Walk `data/audit/YYYY-MM-DD.jsonl` files and produce the standard
five-question table. All recipes run in `execute_code` with the
`json` + `glob` stdlib — no pandas needed.

### 2a. Event-kind distribution per day

```python
import os, json, glob, collections
os.chdir("~/repos/trading-service")
events = []
for path in sorted(glob.glob("data/audit/2026-*.jsonl")):
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    e = json.loads(line)
                    e["_file"] = os.path.basename(path)
                    events.append(e)
                except Exception:
                    pass

kinds = collections.Counter(e.get("kind") for e in events)
for k, v in kinds.most_common():
    print(f"  {v:5d}  {k}")
```

A healthy experiment shows ~25-30 events per weekday (1 session_open +
~8 hourly heartbeats + ~1 note per tick + occasional risk_check +
occasional order_sent). Weekends show only session_open/session_close
+ the Sunday-preview planning tick.

### 2b. Decision-label distribution (the most useful table)

```python
def deep_decision(p):
    if not isinstance(p, dict): return None
    d = p.get("decision")
    if d: return d
    inner = p.get("payload")
    if isinstance(inner, dict): return inner.get("decision")
    return None

labels = collections.Counter()
for e in events:
    if e.get("kind") != "note": continue
    d = deep_decision(e.get("payload", {}))
    if d: labels[d] += 1

for d, c in labels.most_common():
    print(f"  {c:4d}  {d}")
```

The split that matters:
- `no_trade_hold_existing` (largest cluster, healthy)
- `no_trade_at_position_cap` *and variants* (cap binding — see
  `references/position-cap-and-preopen-stops.md` for the recipe
  that decides "is the cap too tight?")
- `no_trade_no_catalyst_above_chase_filter` (name structurally
  interesting, waiting for binary event)
- `no_trade_no_edge` (cash heavy, no thesis — keep watching)
- `no_trade_market_closed_*` (weekend / pre-open)

If the top label is `no_trade_hold_existing` or any of the `no_trade_*`
variants, the experiment is *disciplined*, not lazy. If the top label
is `opened_<sym>_*`, the agent is over-trading.

### 2c. Closed-trade P&L via FIFO pairing

> **DEPRECATED for ground-truth attribution** — see Phase 0. This
> recipe walks the audit log's `order_sent` events, but several
> entries have `filled_avg_price=None` when the broker actually has
> a real fill. Use the Phase 0 broker-truth recipe for the canonical
> P&L number; this recipe is still useful for **decision-pattern
> attribution** (which decisions led to which trades), not for the
> dollar figure.

```python
buys = collections.defaultdict(list)
sells = collections.defaultdict(list)
for e in events:
    if e.get("kind") != "order_sent": continue
    p = e.get("payload", {})
    sym = p.get("symbol") or p.get("payload", {}).get("symbol")
    side = p.get("side") or p.get("payload", {}).get("side")
    qty = p.get("qty") or p.get("payload", {}).get("qty")
    price = (p.get("filled_avg_price") or p.get("est_price")
             or p.get("stop_price") or p.get("limit_price"))
    if not sym or not side or not qty: continue
    if side == "buy": buys[sym].append((qty, price, e.get("ts","")[:10]))
    elif side == "sell": sells[sym].append((qty, price, e.get("ts","")[:10]))

for sym in sorted(set(buys) | set(sells)):
    bq = list(buys[sym]); sq = list(sells[sym]); pnl = 0.0
    while bq and sq:
        bqty, bprice, _ = bq[0]
        sqty, sprice, _ = sq[0]
        matched = min(bqty, sqty)
        pnl += matched * (sprice - bprice)
        bq[0] = (bqty - matched, bprice, _)
        sq[0] = (sqty - matched, sprice, _)
        if bq[0][0] == 0: bq.pop(0)
        if sq[0][0] == 0: sq.pop(0)
    print(f"  {sym:6s}  realized FIFO P&L = ${pnl:+,.2f}  "
          f"(unmatched: {len(bq)} buys, {len(sq)} sells)")
```

The convention: positions still open have unmatched buys; closed
trades have matched pairs and a realized number. Use this to
attribute the experiment's P&L per name, not just the equity curve.

## Phase 3: Pattern audit (where is profit leaking?)

Once you have the closed-trade P&L + the decision-label histogram,
look for these repeating patterns. Each one has a documented fix or
gate that addresses it.

### Pattern A: "No-chase filter violations" (losses from entries on +N% day)

Check each closed loss in `2c`: did the entry happen on a day when
the symbol was already up > 3%? Verified losses from this pattern:
AMZN (+15.3% entry day, -$254), AMGN (+3.7% day, -3%), COR (+2.46%
day, -6% still open). The only winner — MRNA — entered at the day's
LOW on accumulation, not the gap high. Fix: the no-chase gate
(`LIMITS["max_entry_day_chg_pct"]`) is already in place; tighten by
adding a thin-RVOL sub-filter for prior_day_chg > 2% if COR-class
trades keep appearing.

### Pattern B: "Cap-binding blocks" (missed entries due to N/N slots)

Look at the at-cap variants in `2b`. If they account for > 40% of
weekday decisions, the cap is structurally too tight for the
deployment regime the agent is trying to run. Realistic deployment
at the 50% total-exposure gate + 10% per-symbol cap = ~5-7 names at
7-10% sizing. Bumping `max_positions` from 5 to 10 unblocks the
optionality without relaxing the other gates. Recipe:
`references/position-cap-and-preopen-stops.md` § "Bumping the cap."

### Pattern C: "Position without protective stop" (the RTX-style leak)

Scan `mcp__alpaca__get_orders(status="open")` and pair every open
position against the stop orders. Any position with no GTC stop is
a tick-level incident — fix it in the same tick, not later. The
stop-required gate (`LIMITS["stop_required"]` semantic, added
2026-08-21 in commit `725fbb6`) prevents this at order-time; the
broker reconciliation is the belt-and-suspenders check.

### Pattern D: "Trim discipline lag" (gains given back)

Find each closed winner that gave back > 50% of its peak gain. The
3x ATR target / 2x ATR trail-to-breakeven rule (skill § "Target-exit")
is encoded; verify the agent *applied* it, not just *knew* it. If
the audit shows `trail_mrna_stop_to_*` or `REPLACED_*_STOP_AT_*`
events on a position, those are the discipline firing. If not,
that's a coaching gap — not a code fix.

## Phase 4: Recommendation report

Format the output as a markdown report saved to
`data/audit/<today>-<topic>.md` AND attached to the Discord reply.
The structure that worked on 2026-08-21:

1. **Account state right now** — equity, cash, deployed %, position count.
2. **Closed-trade P&L** — the FIFO table from `2c`.
3. **Open positions** — table with current price, entry, pnl%, stop distance.
4. **Where profit is leaking** — the 3-5 patterns from Phase 3 that fired.
5. **Recommendations (prioritized)** — 🟢 (cheap, do now) / 🟡 (medium,
   needs design) / ⚪ (low leverage). Each one with one-sentence
   rationale + estimated P&L lever.
6. **What the system gets RIGHT** — important, because the
   post-mortem should not be all-bug. The discipline (no-trade
   holds, audit log density, pure-function risk gate) is the reason
   the experiment is +12.7% on a $100k start.

End the reply with "Want me to dispatch the top recommendation?"
The user typically says yes or "okay do that" — both have happened.

## Anti-patterns (don't do these)

- **Don't re-derive everything from a single tick.** The audit log
  has 500+ events; sample the last 5-10 days, not the last 1 tick.
- **Don't conflate `no_trade_at_position_cap` with `no_trade_no_edge`.**
  Different causes, different "right next action" for the agent.
  Post-mortem needs the split.
- **Don't quote a P&L number that isn't in the audit log.** If the
  closed-trade math doesn't tie, mark it "estimated" and explain
  the gap (e.g. "MRNA exit is a stop-fill, est_price from the
  order; not a confirmed broker fill price").
- **Don't recommend changes without showing the closed-trade
  evidence.** "Add VIX" is not actionable; "AMZN lost $254 chasing
  +15% day → recommend no-chase gate, would have blocked this entry"
  is.

## When the experiment is over (or near)

Phase 1 captures the final equity. Phase 2's `2c` becomes the
attribution table for the post-mortem. Phase 3's patterns become
the "what we'd do differently" list for the next experiment.
Phase 4's report is the deliverable. Total wall time: 1-2 hours
for a 14-day experiment with ~500 audit events.

## Related

- `SKILL.md` § "N-position cap is a binding constraint" — pairs with
  Pattern B above. Both reference the same `LIMITS["max_positions"]`.
- `references/position-cap-and-preopen-stops.md` — the cap-bumping
  recipe (verified 5→10 on 2026-08-21) and the stop-with-entry gate
  rationale that addresses Pattern C.
- `references/tick-pitfalls.md` Mode 5 — the "don't describe the
  brief from memory" lesson. Phase 1 is the disciplined version.
- `references/post-mortem-2026-08-09.md` — the canonical worked
  example from the first 10 days, used as the template for this
  recipe.
- `references/post-mortem-2026-08-26.md` — the broker-truth round-trip
  that surfaced the 16x MRNA P&L error. The cautionary tale for any
  future post-mortem that wants to skip Phase 0.
- `references/equity-drawdown-attribution.md` — the single-window
  drill-down: "how did equity get from X to Y?". Use this when the
  question is about one specific move rather than the whole
  experiment; it carries the tie-out identity, the REST fill pull, and
  the beta split.