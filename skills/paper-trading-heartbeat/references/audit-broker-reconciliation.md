# Audit-vs-broker reconciliation: a stop in the log is not a stop at the broker

Discovered 2026-08-06 23:00 UTC. The single most serious class of
error found in the experiment so far, because it is **silent, and every
tick note actively reinforces the false belief.**

## What happened

Both open positions had documented stops:

| Symbol | Entry tick | Documented stop | Documented target | Actually at broker? |
|---|---|---|---|---|
| AMZN | 2026-08-01 14:03 | $264.50 | $310.00 | **NO** |
| MRNA | 2026-08-03 15:54 | $52.00 | $68.00 | **NO** |

`mcp__alpaca__get_orders(status="open")` returned `[]`. Neither stop
had ever been submitted. AMZN had been unprotected for **5 days**,
MRNA for **3 days**.

The AMZN stop was not even in the `order_sent` payload — it lived only
in the `order_intent` and could be *reconstructed* from the risk_check
arithmetic: `trade_risk 254.88 / 36 shares = $7.08/share`, and
`est_price 271.58 - 7.08 = $264.50`. The gate had priced the stop into
its approval. Nobody had placed it.

## Why it stayed invisible for days

Every hourly no-trade note faithfully restated the stop levels:

> `'mrna_state': {... 'stop': 52.00}`
> `"stop at $405 remains the line"`

The audit log looked *healthy*. The notes cited stops, the risk_check
math included stop distance, and the tick procedure's "cite the prior
stance rather than re-derive it" discipline meant each tick copied the
stop forward from the previous note without ever verifying it against
broker state. **The continuity mechanism propagated the error.** This
is the dark side of the cross-day-stance rule: citing a prior tick is
only safe for *judgments*, never for *facts about external systems*.

The existing skill already said to pull `get_orders` — but only
"while a GTC bracket is live", i.e. conditioned on already believing an
order exists. When zero orders exist, that condition is never met and
the check never fires. **The bug was in the trigger condition, not the
check.**

## The rule

**On every tick with an open position, pull
`mcp__alpaca__get_orders(status="open")` unconditionally and reconcile
it against the stops your notes claim exist.** Not conditioned on
believing a bracket is live. Not only during market hours. Every tick.

Three possible outcomes:

1. **Order present at the documented level** → normal, note it.
2. **Order present at a different level than the notes claim** →
   the notes drifted or a prior tick replaced the order. Log a
   `stance_change` and reconcile which is authoritative.
3. **No order, but notes claim a stop** → **you are unprotected.**
   Submit the documented stop immediately. This is a risk-reducing
   sell; it passes `risk.check()` trivially and cannot increase
   exposure.

## Submitting the repair

A protective stop still goes through the gate — no exceptions to hard
rule 1. It will pass, because a sell reduces exposure:

```python
from trading.risk import Order, Account, Position, check
acct = Account(equity=99058.02, cash=79656.82, last_equity=99373.10)
pos  = [Position('AMZN', 36, 9797.40), Position('MRNA', 176, 9630.72)]
o = Order(symbol='MRNA', side='sell', qty=176, est_price=54.72,
          stop=52.00, target=68.00, strategy='protective_stop',
          thesis='Place the $52.00 stop documented at entry on 08-03 '
                 'but never actually submitted. Position unprotected.')
check(o, acct, pos)      # -> APPROVED, "all gates passed"
```

Then submit as a **GTC stop order** (not market, not day):

```
mcp__alpaca__place_stock_order(
    symbol="MRNA", side="sell", qty="176",
    type="stop", stop_price="52.00", time_in_force="gtc",
    client_order_id="mrna-protective-stop-20260806")
```

Response is `status: "accepted"`, `position_intent: "sell_to_close"`,
`expires_at` ~90 days out. **Verify with a second
`get_orders(status="open")` call** — a submit that returns `accepted`
is a claim, the listing is the confirmation.

Note: the MCP `place_stock_order` qty-string bug documented in the main
SKILL.md did **not** reproduce here — `qty="176"` as a string was
accepted on the first attempt for a stop order. The SDK path remains
preferred for entries; for a one-off protective stop the MCP tool is
fine and avoids the venv dance.

## Audit shape for the repair

Log `risk_check` and `order_sent` as normal, but include a `finding`
field naming the gap explicitly so the post-mortem can date it:

```python
append(Event.now('risk_check',
  verdict='APPROVED', reason='all gates passed',
  order={'symbol':'MRNA','side':'sell','qty':176,'stop':52.00,
         'type':'stop','time_in_force':'gtc',
         'strategy':'protective_stop'},
  finding='AUDIT-vs-BROKER RECONCILIATION GAP: 08-03 entry logged '
          'stop=52.00 but get_orders(status=open) returned []. No stop '
          'was ever submitted. Position unprotected since entry.',
  reasoning='Submitting the documented stop so the position carries '
            'the protection its own entry record claims.'))
```

## Prevention

Ideally every entry submits its protection atomically — the OCO
pattern in the main SKILL.md does this correctly and is why the
2026-08-05 AMGN trade *did* have a real stop (it triggered, as
designed). The 08-01 AMZN and 08-03 MRNA entries used plain market
orders and simply never followed up.

**Standing recommendation for future entries: use the OCO bracket
after every fill, so "stop in the log" and "stop at the broker" cannot
diverge by construction.** Where a plain market order is used, the very
next action in the same tick must be the protective stop submit —
never deferred to a later tick, because there may not be one.
