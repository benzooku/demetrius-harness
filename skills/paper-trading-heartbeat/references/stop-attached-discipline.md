# Stop-attached discipline

## Why this exists

A "stop in the audit log" is not a stop at the broker. If you submit a
market order via Alpaca's simple endpoint, no protective stop is attached
automatically. The discipline gap:

1. Entry logged in audit with stop field filled in (intent).
2. Order submitted to broker (fill happens).
3. Stop order never submitted — position is naked.
4. Hours or days pass. Each subsequent note restates the stop field but
   never reconciles with `get_orders()`. The position is unprotected the
   entire time.

## This recurred twice on 2026-08-07

- **COR at 14:00 UTC**: day order submitted 07:02 UTC as "position
  opened"; stop was only attached at 14:00 UTC after the day-order
  actually filled at 04:00 ET pre-market and the next tick noticed the
  gap (broker_id `b7a284b0` for the COR GTC stop).
- **EMR at 18:00 UTC**: market order submitted 17:01 UTC; stop attached
  at 18:00 UTC on the next tick (broker_id `ea3906c3` for the EMR GTC
  stop).

The discipline failure is in the entry audit, not the stop logic. The
fix is the `stop_submitted` field on `order_sent` events.

## Checklist for a new long entry

1. Build Order with stop + target.
2. `risk.check()` → APPROVED.
3. Log `risk_check`.
4. Submit via `place_stock_order`.
5. Log `order_sent` with `stop_submitted=False` if the stop is *not* in
   the same call (Alpaca doesn't attach a stop via the simple market-order
   endpoint).
6. **On the very next tick**, if `stop_submitted=False`, submit the GTC
   stop *before* doing any thesis evaluation. Do not skip this step.
7. After stop is confirmed live, log a `stop_attached` event with the
   broker order ID.

## Suggested `order_sent` payload

```python
ev = Event.now("order_sent", payload={
    "symbol": "EMR",
    "side": "buy",
    "qty": 6,
    "type": "market",
    "time_in_force": "day",
    "broker": "alpaca_mcp",
    "broker_response": {...},
    "stop": 148.0,             # intended stop
    "target": 168.0,           # intended target
    "stop_submitted": False,   # <-- the discipline field
    "est_cost": 937.14,
    "thesis": "...",
})
```

A downstream tick can grep for `stop_submitted: false` and immediately
treat those positions as needing broker-hygiene attention.

## When you CAN attach the stop in the same call

Alpaca's `place_stock_order` MCP tool with bracket/OCO parameters does
attach both legs at submission. The simple `submit_market_order` wrapper
in `trading/alpaca.py` does not — it just submits the market leg. If
you're using the wrapper, you're always in `stop_submitted=False`
territory.

## Stop holds qty as `held_for_orders` — the reverse discipline gap

The discipline gap above is one direction (entry without stop). This is
the other direction: **a stop that's already there blocks partial market
sells of the position it's protecting.**

When you submit a GTC stop on a position, the broker doesn't just record
the trigger condition — it **reserves the full position qty** as
`held_for_orders` against that stop. From the broker's perspective, the
stop *could* fill the entire position at any moment, so the qty is
unavailable for any other sell-side action until the stop is canceled,
filled, or replaced.

### Failure mode

You decide to trim a winner (e.g. MRNA +12% gainer, intent: sell 100 of
176 sh). The position has a protective GTC stop from a prior tick at,
say, $52. You build the Order, run `risk.check()` (APPROVED), log
`order_intent`, call `mcp__alpaca__place_stock_order(type="market",
side="sell", qty=100)`. **The broker rejects with HTTP 403**:

```json
{
  "code": 40310000,
  "available": "0",
  "existing_qty": "176",
  "held_for_orders": "176",
  "message": "insufficient qty available for order (requested: 100, available: 0)",
  "symbol": "MRNA"
}
```

The available qty is 0 — the existing stop holds all 176 sh for its
potential fill, and the broker won't release any of it for a
competing market sell.

Hit live on MRNA 2026-08-13 14:23 UTC tick: order
`c7d668b2-19fe-4a38-9934-37ff39d681ad` log shows the replacement, the
prior 100-sh market sell attempt that 403'd is captured in the
surrounding `risk_check` + `order_intent` events. The same shape will
recur on every long position that has a live GTC stop, which after
2026-08-07 is all five book positions.

### Detection (every tick, every partial-sell intent)

Before any `place_stock_order(side="sell", qty=<less than full
position>)` call, query the open orders and check whether a stop holds
the qty you need:

```
mcp__alpaca__get_orders(status="open", symbols=["MRNA"])
# → if any returned order has type=="stop" and side=="sell",
#   its qty tells you the held-for-orders ceiling.
```

If `stop_qty >= intent_qty_for_market_sell`, the market sell cannot
execute without first resolving the stop. Pick a lever from the next
section.

### The three levers

**Lever 1 — `replace_order_by_id` (atomic retighten of the stop).**
This is the right move when the existing stop is *under-calibrated*
(e.g. $52 stop on a +12% gainer is leaving 18.7% of the gain on the
table). The MCP call atomically cancels the old stop and creates a new
one at the new trigger price. **The qty stays reserved the whole time,
so there's no naked gap.** Verified recipe (MRNA 2026-08-13 14:25 UTC):

```
mcp__alpaca__replace_order_by_id(
    order_id="<existing stop id, e.g. 12d68aa3-...>",
    qty="176",                # same qty as the position
    stop_price="60",          # new trigger
    time_in_force="gtc",
)
# → returns new order id, status="new", replaces="<old id>"
```

The response object always carries `replaces: "<old_order_id>"` so the
audit log can record the prior stop that was canceled as part of the
replace. There is no separate `canceled_at` on the old stop — the
replace IS the cancel, in one transaction.

**Lever 1 failure mode — a replace issued AFTER the regular-session
close can leave the OLD order stuck in `pending_replace` forever
(verified 2026-10-20 23:13Z, ISRG).** The new order is created
normally (`status=new`, `replaces=<old id>`), but the old order
parks at `status=pending_replace` and the broker then refuses to
cancel it: `42210000 "order pending replacement"`. This is a known
Alpaca **paper-account** bug — Alpaca community threads 19148 and
19347 both describe a replace submitted after the close leaving the
old order in `pending_replace` indefinitely, resolvable only by
Alpaca support. Alpaca's own docs state an order in `pending_replace`
cannot be replaced or cancelled.

Consequences, and what to do about them:

- **The position is still protected.** The NEW order holds the qty
  (`qty_available` goes to 0) and can still trigger, so the position
  never goes naked. `trading.trail.evaluate_all` is unaffected: its
  `ACTIVE_STATUSES` set does not include `pending_replace`, so the
  module correctly keeps using the new stop and reports no churn.
- **The old order may still fire.** It sits above the market in the
  repair case (a stop that has already crossed its trigger), so it
  can close the position at the next open at market. Bound the
  outcome: that is a market exit at roughly the current mark, not a
  gap loss, and it is materially better than leaving a crossed stop
  to fire unattended.
- **A leftover order cannot open a short.** The old order's
  `position_intent` is `sell_to_close`, so if it fills and closes
  the long, the surviving order is REJECTED for want of a long
  position rather than opening a short (same outcome as the
  documented duplicate-order case, Alpaca thread 5794).
- **Do not try to cancel it.** `cancel_order_by_id` returns 422
  "order pending replacement" and there is no API path around it.
  Escalate to Alpaca support if the account needs the state cleared.
- **Log it as a known broker state, not a failure.** Record both
  order ids and both statuses in the `order_sent` event, and hand the
  next tick an explicit instruction to re-verify with
  `get_orders(status="open", symbols=...)` BEFORE acting on that
  symbol, because the stale order may have already closed the
  position by then.

**Corollary — prefer replacing a stop BEFORE the close.** A replace
submitted during regular hours settles cleanly; the same call after
16:00 ET is what triggers the stuck state. When a stop needs
recalibrating late in the session, either do it before the bell or
accept that the repair may land in `pending_replace`.

Audit recipe:

```python
append(Event.now("risk_check",
    order={"symbol":"MRNA","side":"sell","qty":176,
           "est_price":63.89,"stop":60.0,"target":0.0,
           "strategy":"raise_protective_stop"},
    verdict="APPROVED", reason="all gates passed",
    thesis="Replace existing GTC stop ($52 from 2026-08-06) with $60 stop. "
           "Locks in +5.4% min profit on a +12.26% unrealized gain. ...",
    prior_stop="52.00", new_stop="60.00",
    locked_in_min_gain_pct=round((60.0/56.91-1)*100, 2),
))
append(Event.now("order_intent",
    action="replace_order",
    symbol="MRNA", qty=176, order_type="stop", side="sell",
    new_stop_price="60.00", prior_stop_price="52.00",
    prior_order_id="12d68aa3-3552-48aa-972b-381e21ade9ef",
    time_in_force="gtc",
    thesis="Raise protective stop from $52 to $60 ...",
    mode="live",
))
# ... call mcp__alpaca__replace_order_by_id ...
append(Event.now("order_sent",
    order_id="<new id>",
    symbol="MRNA", side="sell", qty=176, type="stop",
    stop_price="60", time_in_force="gtc",
    status="accepted",
    replaces="<old stop id>",
    submitted_at="<ISO>",
    note="Stop replaced atomically; old stop canceled as part of replace.",
))
```

**Lever 2 — cancel + replace with smaller qty, then market-sell the
released qty.** Use this when you want to *trim* (sell some shares and
keep the rest with a tighter stop). The dance:

1. Cancel the existing stop (`mcp__alpaca__cancel_order_by_id`).
2. Market-sell the trim quantity (no longer blocked — qty is free now).
3. Submit a new GTC stop for the remaining qty at a new (tighter)
   trigger.

There's a brief naked window between step 1 and step 3 where the
position has no stop. **If the market gaps against you in those ~100ms,
you eat the full move.** Acceptable for small trims on liquid names
during regular hours, NOT acceptable for fat-finger mistakes or
illiquid names. The leverage test is: "if step 3 fails for any reason,
can I live with the position being naked for an extended period?" If
no, use Lever 1 instead.

**Lever 3 — sell the entire position. CORRECTED 2026-10-20: this does
NOT work for a standalone GTC stop.**

**The original text here said:** "sell the entire position (the stop
cancels on fill)... a market sell of the full qty will succeed: when
the market sell fills, the broker auto-cancels the protective stop as
part of position close. This is the cleanest exit."

**That is wrong for a standalone (non-OCO) GTC stop, and the broker
proved it on 2026-10-20.** The full-quantity market sell of a 55-share
RTX position was rejected with:

```json
{"code":40310000,"available":"0","existing_qty":"55","held_for_orders":"55",
 "message":"insufficient qty available for order (requested: 55, available: 0)",
 "related_orders":["8a83362b-a48e-4c4e-bcbd-b1c87a0d2371"],"symbol":"RTX"}
```

The broker does **not** net a full-quantity sell against the stop's
`held_for_orders` reservation. It reserves the entire position qty
regardless of sell size, so `available = 0` and even a 100%-of-position
sell is blocked. The "auto-cancel on position close" behaviour belongs to
an OCO/bracket leg attached to the entry order — a hand-placed
standalone GTC stop has no such linkage.

**Corrected rule for a full exit on a position with a standalone GTC
stop: use Lever 2 (cancel-then-sell), not Lever 3.** Do it back-to-back
in ONE process to keep the naked window minimal, and keep a hard
fallback that re-creates the stop if the sell fails:

1. `cancel_order_by_id(stop_id)`
2. immediately `submit_market_order(full qty)`
3. if step 2 raises, immediately re-create the GTC stop at the same
   level, then bail and log

Verified on RTX 2026-10-20 19:32:39Z: stop cancelled at 19:32:39.267Z,
sell filled at 19:32:40.956Z, **measured naked window 0.434s**. The
fallback (re-arm the stop) existed in the script and did not trigger
because the sell filled. Log the measured window in the `order_sent`
event — it is the evidence that the position was never left unprotected
for a material time.

**Why it matters:** the decision tree below routes "EXIT" to Lever 3,
which would have 403'd on every full exit in this book — and a silent
403 on an exit means the position stays open while the audit log says
the exit was sent. The post-mortem would read "agent tried to exit,
position still there" with no explanation.

### Decision tree

```
Intent: SELL N shares of SYM (N < position_qty)
  │
  ├─ Has existing GTC stop on SYM with qty >= N?
  │    │
  │    ├─ NO  → market sell N (normal path)
  │    │
  │    └─ YES → do you actually want to EXIT, or just TRIM?
  │         │
  │         ├─ EXIT (intent is "close the position")
  │         │    → market sell the FULL position qty (Lever 3)
  │         │      ** CORRECTED 2026-10-20: for a STANDALONE GTC stop this
  │         │      403s (available=0, held_for_orders=full qty). Use Lever 2
  │         │      instead: cancel the stop, then sell, back-to-back in one
  │         │      process, with a re-arm fallback if the sell fails. **
  │         │    → (the "stop auto-cancels on fill" line applies only to an
  │         │      OCO/bracket leg attached to the entry order — NOT to a
  │         │      hand-placed standalone GTC stop.)
  │         │
  │         └─ TRIM (intent is "lock in some gain, keep some upside")
  │              │
  │              ├─ Existing stop is just under-calibrated
  │              │  (e.g. $52 on a +12% gainer — you want $60 instead)
  │              │    → replace_order_by_id (Lever 1, atomic)
  │              │    → no trim happens; you just raised the floor
  │              │
  │              └─ You actually want shares OUT, not just stop tighter
  │                   → cancel stop, market sell trim, replace stop
  │                     for remainder (Lever 2, naked window)
```

### Why this is not in the risk gate

`trading.risk.check()` only sees the slim `Position(symbol, qty,
market_value)` and `Account(cash, equity, last_equity)` shape — it has
no visibility into `held_for_orders` because that's a broker-side state
that the wrapper's `get_positions()` strips out. The full state is only
reachable via MCP `get_orders(status="open")` (per-order) or
`get_open_position(symbol)` (per-position). A future hardening would
add a `pre_trade_open_order_check()` helper that surfaces
`held_for_orders` from MCP and refuses a partial-sell Order when
`held_for_orders >= partial_qty` — but for now, treat this as a
discipline rule for the agent, not a gate.

### Audit-write failure modes when replacing a stop

Two things went wrong on 2026-10-20 while logging a Lever 1
replace; both produced *misleading* audit rows and are worth
hard-coding against.

**Never let a serialization failure be logged as a broker failure.**
`alpaca-py` returns `UUID` objects for `order.id` and
`order.client_order_id`. Passing them straight into
`Event.now(...)` raises `TypeError: Object of type UUID is not JSON
serializable` inside `audit.append` — and if that call sits inside
the same `try` block as the broker call, the `except` handler writes
an `order_rejected` event that reads as "the replace failed" when
the replace had in fact SUCCEEDED at the broker. **Cast every id to
`str()` before it enters a payload, and keep the broker call OUTSIDE
the `try` block that guards the audit append.** Verify the outcome
with a read-back (`get_order_by_id` on the NEW id) and log the real
status. Verified 2026-10-20 23:13Z (ISRG) — corrected by
`audit_correction` events, since the audit log is append-only.

**Never compare `OrderStatus` against a hardcoded lowercase string.**
`str(o.status)` renders as `"OrderStatus.NEW"`, not
`"order_status.NEW"`. A guard written as
`str(status) != "order_status.NEW"` therefore aborts a perfectly
healthy order. Test with `str(o.status).endswith("NEW")` or
`o.status == OrderStatus.NEW` (import `OrderStatus` from
`alpaca.trading.enums`). Same class of bug as pitfall 0f (units
silently inverted) — the failure is silent, the order is fine, and
the agent believes it did something. Verified 2026-10-20 23:09Z
(ISRG).

### Related

- SKILL.md pitfall 3c — the at-a-glance rule.
- `references/broker-reconciliation.md` — the entry-side "intent vs.
  verified fill" gap. This section is the exit-side "stop vs. partial
  sell" gap.
- `references/stop-attachment.md` — the original stop-attached
  discipline. Different problem (entry without stop) but same domain.
- `references/oco-bracket-lifecycle.md` — what happens to the stop leg
  when the entry leg fills; relevant for understanding bracket exit
  semantics.