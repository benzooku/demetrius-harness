# Broker reconciliation — the gap between "intent" and "verified fill"

This is the recurring failure mode of an LLM-driven heartbeat: the agent
trusts `submit_order()` returning an id as proof that the position is
established, when in reality the order may still be a pending day order
that fills later — possibly in pre-market — without any callback to the
agent. By the time the next tick runs, the position exists, *and so
does the missing protective stop*.

## The minimal reconciliation step (mandatory)

After every trade-intent tick, the next tick MUST do all three:

1. **Verify fill status.** `get_order_by_id(client_order_id)` and check
   `status == FILLED` and `filled_qty > 0`. Do not trust the previous
   tick's "opened" claim.
2. **Verify protective stop exists at the broker.** `get_orders(status=OPEN)`
   should show a stop order for the new symbol. If not, submit one
   immediately (don't wait for the next heartbeat).
3. **Verify position is actually in `get_positions()`.** The day order
   may have filled but the order may show as filled without the position
   reflecting it for one extra cycle. Belt-and-suspenders.

If any of these three checks fails, log a `reconciliation` event and
fix the gap before doing anything else.

## The specific failure this captured

At 07:00 UTC a day order for COR was submitted (status `new`,
filled_qty=0). The 07:02 UTC tick logged "COR opened" and added it to
`open_positions_after` — but the order was still pending. The order
filled at 08:00:28 UTC (04:00 ET pre-market) at $328.99. The protective
stop was never submitted for the position. The 08:00 UTC tick flagged
this as "one known mismatch" but did not submit the stop — it was the
14:00 UTC tick (10:02 ET intraday) that finally noticed and submitted
the GTC stop at $305.00. The position was unprotected for **~6 hours**.

The cause: the 07:02 UTC tick treated the act of *submitting* the order
as proof the position was *held*. The audit log conflated "intent" with
"established position" with "protected position." Three separate states
that need three separate verifications.

## Pre-market verses open fill timing

Day orders (`time_in_force=DAY`) submitted while the cash session is
closed will often fill during pre-market if the limit/market price is
reached. The pre-market fill print is NOT a tradable price in the same
way as a regular-hours fill — bid/ask spreads may be 5-15% wide — but
the fill is recorded by the broker as a real position. This is why
`get_positions()` returns the symbol an hour before the cash session
opens.

Implication: if the agent believes its day order will fill at the
13:30 UTC cash open, it must still check `get_positions()` from that
moment onward, not assume the order waits.

## Per-symbol cap is not static

The cap is `0.10 * equity / current_mark`. As the mark drifts, the
share count that fits under the cap can change. In the 14:00 UTC tick
AMZN had drifted from 9.89% to 10.03% of equity without any new shares
being bought — the math just shifted. The risk gate uses the current
mark, so re-running the gate after a price move may flip a previously
APPROVED add to REJECTED.

Implication: do not assume a position that was at 9.9% of equity last
tick is still addable this tick. Re-check the cap each tick.

## Pre-market quotes are not tradeable

A pre-market `latest_quote` for a focus-list name frequently shows
bid/ask spreads of 5-15% (e.g. PH bid 1023 / ask 1090, GE bid 356 / ask
397). These are not Tradable prints — they reflect resting orders in
the pre-market crossing network, not the open price. Do not use
`latest_quote` mid-price to estimate fill price for a day order that
will execute at the 09:30 ET open. Use the prior close and a small
premium, or look at `daily_bar.close` from the most recent session.
