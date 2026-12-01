# Stop attachment — the discipline gap

The single most common discipline failure in this experiment is opening a
long position without attaching a GTC protective stop in the same tick.
The position is then unprotected for one tick (or one hour, or one day)
until the agent catches the gap. Documented twice on 2026-08-07:

| Entry tick | Position | Stop submitted | Gap |
|---|---|---|---|
| 2026-08-07 14:00 UTC | COR (30 @ $328.99) | 14:02 UTC (1 tick) | 2 min |
| 2026-08-07 17:00 UTC | EMR (6 @ $158.58)  | 18:03 UTC (1 hour) | 1 hr |

If this gap had been longer, and the market had opened hostile at the
next tick, the position would have been naked. With the existing
stop-disciplined entries (AMZN, MRNA) the gap was 0 because the entry
note carried an explicit stop-submission audit step.

## Detection (every tick, every position)

Always run this in the first 30 seconds of a tick, before any thesis
evaluation:

```python
positions = get_all_positions()              # via MCP
open_orders = get_orders(status="open")      # via MCP
symbol_set = {p.symbol for p in positions}

# For each open position, check it has a stop
for p in positions:
    has_stop = any(o.symbol == p.symbol
                   and o.side == "sell"
                   and o.type == "stop"
                   and o.status == "new"
                   for o in open_orders)
    if not has_stop:
        # STOP HYGIENE — submit before evaluating anything else
        submit_stop(symbol=p.symbol, qty=p.qty,
                    stop_price=original_thesis_stop,
                    client_order_id=f"{p.symbol.lower()}-protective-stop-{YYYYMMDD}")
        log_event("stop_attached", payload={...})
```

## The `order_sent` payload contract

Every `order_sent` event for a new long MUST include:

```json
{
  "symbol": "...",
  "side": "buy",
  "qty": N,
  "broker_id": "...",
  "stop_submitted": true,
  "stop_broker_id": "..."    // null only if explicit one-tick delay was intentional
}
```

If `stop_submitted` is false or absent, the next tick's first action is
stop hygiene, not thesis evaluation. This is non-negotiable.

## How to attach a stop (technical paths)

The `trading.alpaca` wrapper exposes only `submit_market_order` and
`submit_exit_order`. Three options to attach a stop:

1. **Extend the wrapper** with a `submit_stop_order(symbol, qty,
   stop_price, tif="gtc", client_order_id=None)`. Then commit it to
   source. This is the cleanest path and recommended for ongoing use.

2. **Submit directly via the alpaca-py SDK** in a one-off script. Use
   `StopOrderRequest` with `side=OrderSide.SELL`, `time_in_force=GTC`,
   `stop_price=...`, `client_order_id=...`. Run via
   `/tmp/alpaca_venv/bin/python` with the env file sourced (`set -a;
   source ~/.hermes/env/alpaca.env; set +a`). This is the path used
   2026-08-07 18:03 UTC for EMR.

3. **Use MCP `place_stock_order`** with `type="stop"`, `side="sell"`,
   `stop_price=...`, `time_in_force="gtc"`. ⚠️ BUG: the tool requires
   `qty` and `stop_price` as STRINGS, not ints. JSON int args trip a
   pydantic validation error and the MCP layer retries fail. Use path 1
   or 2 instead.

## Client-order-id convention

`<symbol-lowercase>-protective-stop-<YYYYMMDD>`:
- `amzn-protective-stop-20260806`
- `mrna-protective-stop-20260806`
- `cor-stop-967d82a8` (legacy, predates convention)
- `emr-protective-stop-20260807`

Unique IDs prevent duplicate-submission edge cases and make audit
lookups trivial.

## Slippage coda

Market orders on these entries showed 1-2% slippage vs estimate:
- COR: est $325.01, fill $328.99 (1.2% slip, pre-market fill)
- EMR: est $156.19, fill $158.58 (1.5% slip, normal hours)

If slippage matters, switch to `limit` orders with the estimate as the
ceiling. Current policy: accept the slippage for momentum plays where
the entry edge is the catalyst, not the fill price.
