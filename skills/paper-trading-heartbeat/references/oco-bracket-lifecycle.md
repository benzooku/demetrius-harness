# Post-Fill OCO Bracket Lifecycle — Verification & Reconciliation

The OCO bracket (`place_stock_order` with `order_class=OCO` after a
market-fill, or `LimitOrderRequest(order_class=OCO, take_profit=..., stop_loss=...)`)
has a life of its own once submitted. The agent that places the bracket
is not the only observer once the cron starts firing across multiple
agents or across session boundaries. This file is the worked procedure
for verifying a live bracket's state on every tick and reconciling
the audit when the brackets trigger between agent observations.

## When this matters

- You submitted a market order and immediately attached an OCO
  stop + take-profit as protection (the right pattern for any
  unfilled entry where the original thesis has a defined invalidation).
- The cron fires hourly. Between fires, the bracket can trigger
  on a stop-loss (price hit the stop) or take-profit (price hit the
  limit), and the agent has no other signal that the position is
  closed except by querying `get_orders(status="all")`.
- Without explicit polling, the agent logs `no_trade_hold_existing`
  for the next several ticks with the position still on the books
  and the bracket still listed as "open" — i.e. the audit trail
  silently disagrees with the broker state.

## The reconciliation gap (worked example: 2026-08-05 AMGN)

Submit chain:

```
14:04:37  market BUY 25 sh @ $413.39 (filled)
14:07:01  OCO attached: TP $430 (limit), SL $405 (stop)
14:08 tick: noted AMGN OCO live, stop $405, target $430
15:00 tick: positions list shows AMZN + MRNA + AMGN; audit shows
            OCO still held; note logged `stop at $405` as if it
            were the live order
15:32:51  ACTUAL STOP TRIGGERED, filled $405.01 (realized -$209.50)
15:33-15:59  no agent fires (cron schedule gap)
16:00 tick: re-pulled get_orders; discovered the 15:32 fill
           retroactively logged `order_filled` with `ack_lag_min=28`
```

The 15:00 tick had no way to know the stop was about to trigger —
the position was still held at the time of the tick. But a *parallel*
`get_orders(status="all", symbols="AMGN")` call would have shown
`status="new"`, "held", "filled" — and the 15:00 tick could have
included a `bracket_status` field in the audit note that future-you
would see as evidence the bracket was alive.

## The right pattern: every tick that fires with a held GTC bracket

```python
# Inside step 3a (snapshot pull) of the tick procedure.

# Standard checks
positions = mcp__alpaca__get_all_positions()
held_with_brackets = [p.symbol for p in positions if p.qty > 0]

# NEW: parallel order-state pull for each held symbol
if held_with_brackets:
    open_orders = mcp__alpaca__get_orders(
        status="all",
        symbols=",".join(held_with_brackets),
    )
    for o in open_orders:
        if o.order_class == "oco":
            # Record bracket_status in the per-tick note
            # so the audit records the bracket WAS alive at this tick
            bracket_status = {
                "order_id": o.id,
                "client_order_id": o.client_order_id,
                "status": o.status,
                "filled_qty": o.filled_qty,
                "filled_avg_price": o.filled_avg_price,
                "limit_price": o.limit_price,
                "stop_price": o.stop_price,
                "submitted_at": o.submitted_at,
            }
            # If a leg has transitioned to 'filled' or 'canceled' since
            # the last tick, log an `order_filled` event with the full
            # parent/leg chain
            if o.status in ("filled", "canceled"):
                log_order_filled(bracket_status, o)
```

## The post-fill `order_filled` event shape

When a bracket leg triggers, log an `order_filled` event with the
parent entry details so the audit records the full entry → trigger
sequence without reconstruction:

```python
from trading.audit import Event, append

ev = Event.now("order_filled",
    symbol="AMGN",
    side="sell",
    qty=25,
    fill_price=405.01,
    order_id="50fb50cc-12f7-4522-b52a-722de7f4ef85",
    filled_at="2026-08-05T15:32:51.187109Z",
    order_class="oco",
    position_intent="sell_to_close",
    time_in_force="gtc",
    stop_price=405.0,
    parent_entry_id="9a6551f6-21a3-4b94-9af7-c13738f678cb",
    parent_entry_fill=413.39,
    parent_entry_qty=25,
    realized_pnl_usd=-209.50,
    realized_pnl_pct=-2.03,
    trade_duration_min=88,
    note="OCO stop triggered during consolidation post-earnings drift; "
         "original thesis intact but post-slippage anchor tight")
append(ev)
```

The fields:

- `parent_entry_id` — the market-buy order ID from the same morning
- `parent_entry_fill` — what the entry actually filled at (NOT the
  `est_price` from the risk check — the actual fill is what matters
  for the realized P&L math)
- `parent_entry_qty` — same as the standard `qty` field but explicit
  for audit grep-ability
- `realized_pnl_usd` / `realized_pnl_pct` — the closed-trade P&L,
  computed against `parent_entry_fill` (not `est_price`)
- `trade_duration_min` — minutes between entry and exit; useful for
  the post-mortem to flag "stopped out within 90 min" vs "held for 3
  days then stopped"
- `note` — single-line trigger explanation; the future-you reading
  the audit should be able to understand WHY the stop hit without
  re-reading the original entry note

If the tick that logs the `order_filled` happens more than a few
minutes after the actual fill (e.g. the 16:00 tick noticing the 15:32
fill), include `ack_lag_min` so the post-mortem can see the gap
between the broker event and the agent's audit reconciliation.

## The OCO stop-triggered math

Alpaca's `stop` order triggers when the last trade price reaches or
crosses the `stop_price`. The fill is usually at the stop price (or
\$0.01 above/below) but can be worse in fast markets. Always read
`filled_avg_price` from the order response, not `stop_price`. Verified
worked example: AMGN stop \$405.00 → filled \$405.01 (the \$0.01 drift
is the bid-ask spread at the trigger level, not a slippage bug).

For a SHORT-protection OCO (sell with TP below + SL above), the rule
flips: stop_price > limit_price. The bracket model is one-directional
protection for the position side; verify the OCO structure is
appropriate for the side before submitting.

## When the bracket re-placed (not first-submitted)

If you cancel + replace a bracket (e.g. moved the stop from $405 to
$410 after the position moved in your favor), the new OCO has a
different `order_id` and `client_order_id`, but the same
`parent_entry_id`. The audit's `order_filled` event should record
the *new* OCO's `order_id` (the one that triggered) and an
`oco_replaced` flag with the prior OCO's `order_id` for audit
traceability. The `stop_price` field in the event is the new stop,
not the original — the slippage re-anchor happened on the new stop.

## Anti-patterns

- **Logging `order_filled` without `parent_entry_id`** — the audit
  event is detached from the entry note. Future-you can't reconstruct
  why the position was held or what the original thesis was.
- **Logging `order_filled` with `realized_pnl_usd` computed against
  `est_price` instead of `parent_entry_fill`** — the P&L is wrong
  by the slippage amount. The 2026-08-05 AMGN trade would have
  recorded -$580 (-7.4%) instead of -$209.50 (-2.03%) if the
  realized P&L was computed against the $390.02 est_price.
- **Re-evaluating a stopped-out name in the same tick as the
  `order_filled` event** — the broker has triggered the stop, the
  position is closed, and the next tick (or even this tick) is a
  fresh entry decision. Don't bundle the stop-out log with a
  "should I re-enter at $405?" re-entry in the same event — log
  them separately, with the `order_filled` first and the re-entry
  attempt (or skip) as a follow-up `note`.
- **Computing `trade_duration_min` from the entry event's `ts`
  instead of from the broker's `filled_at` timestamp** — the
  audit's `ts` is when the agent logged the event, not when the
  broker filled the order. The broker's `filled_at` is the
  authoritative minute for the trade-duration calculation; the audit
  log's `ts` is for the audit flow.

## Verification commands (read-only)

```python
# Verify a held bracket is still alive
res = mcp__alpaca__get_orders(status="all", symbols="AMGN")
for o in res:
    if o.order_class == "oco":
        print(o.id, o.status, o.limit_price, o.stop_price,
              o.filled_qty, o.filled_avg_price)
        # Two legs: limit TP (status='new') and stop SL (status='held')
        for leg in (o.legs or []):
            print("  leg", leg.id, leg.type, leg.status,
                  leg.stop_price or leg.limit_price)
```

The `legs` field is populated on the parent OCO when ALPaca returns
the multi-leg shape. If `legs` is None, query the leg orders directly
using the `legs_ids` field (the parent order IDs the OCO creates are
returned in `legs` array, but the simpler path is to query by parent
client_order_id and walk the response).

## Reference shape: the 2026-08-05 AMGN OCO response

For the worked example, the OCO submission at 14:07:01 returned:

```
parent_order_id: 75d8f3a6-a779-4e8c-8fbf-cfb829d1c24e
parent_status:   new (later: filled_at 15:32:51 → canceled)
leg_take_profit: 75d8f3a6-a779-4e8c-8fbf-cfb829d1c24e (limit sell 25 @ $430)
                  status new → canceled (when stop triggered)
leg_stop_loss:   50fb50cc-12f7-4522-b52a-722de7f4ef85 (stop sell 25 @ $405)
                  status held → filled (at $405.01)
```

The two legs are mutually exclusive — when one fills, the other is
auto-canceled by Alpaca. The `status` flip on the un-triggered leg
(`canceled`) is the signal that the other leg triggered. Querying
`get_orders(status="all")` shows BOTH outcomes in the same response
(parent + leg), and the audit should record the parent's actual
outcome (the leg that filled) as the trade close.
