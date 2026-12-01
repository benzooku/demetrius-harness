# Trim/sell flip-flop discipline — same thesis, consecutive ticks, no change → don't re-decide

## The trap

You wanted to trim/sell X at 13:00Z. Risk gate APPROVED. You logged
the intent. Then a wrinkle (existing GTC stop held qty, cash
insufficient, market illiquid, whatever) blocked execution — not the
thesis. The next tick at 14:00Z you re-logged the same intent. The
tick after at 14:25Z you pivoted to a related move (e.g. retighten the
stop instead of trimming). The 15:00Z tick was `no_trade`. Now at
16:00Z the candidate is back on the table: **the thesis hasn't changed,
the wrinkle (stop) has been resolved, and you're tempted to trim "now
that the path is clear."**

**Resist it.** Re-deciding the same trim on every consecutive tick —
especially after a `no_trade` resolution in the immediately prior tick
— is the flip-flop pattern. It's worse than either decision held
consistently. If you flip from `trim` → `pivot to retighten stop` →
`no_trade` → `trim` → `no_trade` across four ticks, you have no
discipline at all; you're just choosing a different verb each hour to
look busy.

## Why this is different from the entry-side cross-tick escalation check

`references/cross-tick-escalation-check.md` covers the **entry**
direction: "the same long setup has gotten MORE expensive since last
tick; chase now, skip." That's a single direction (entry-side, price
moving against you).

Trim/sell flip-flop is the **exit** direction: the same trim/sell
thesis is **equally valid now as it was an hour ago**, because:
- The position's per-symbol exposure hasn't materially changed (you
  haven't sold anything; the price moved a fraction of a percent).
- The per-trade risk envelope hasn't changed (the stop is in place;
  per-trade risk is bounded).
- No new negative catalyst has appeared on the long thesis that would
  *strengthen* the trim case beyond what you already had.
- No new positive catalyst has appeared that would *weaken* the trim
  case beyond what you already had.

When the trim case is *equally valid now as it was*, the decision is
not driven by new information — it's driven by the LLM wanting to
produce a different output than the prior tick. That's a process
failure, not a trading failure.

## Worked example — MRNA 2026-08-13

| UTC tick | Decision | Reasoning |
|---|---|---|
| 13:00Z | `risk_check` APPROVED, `order_intent` SELL 100 MRNA | Per-symbol 11.2% over 10% cap; trim to 76 sh → 4.84% |
| 14:00Z | `risk_check` APPROVED, `order_intent` SELL 100 MRNA | Same thesis; quote held at $64.26 vs $64.00 |
| 14:25Z | pivoted to REPLACE STOP $52 → $60 | Existing $52 GTC stop held 176 sh as `held_for_orders` → market sell blocked with "insufficient qty"; retightened stop to $60 (atomic replace) |
| 15:00Z | `no_trade` | 5/5 cap + no fresh catalyst + no-chase filter all aligned; "the hard part is not finding a trade, it's refusing to invent one" |
| 16:00Z | `no_trade` | Same state; explicitly logged that re-deciding the MRNA trim would be flip-flop. Held the no-trade line. |

The thesis ("trim MRNA to bring per-symbol under 10%") was **equally
valid at 13:00Z and 16:00Z**. The only thing that changed was the
path: 13:00Z was blocked by the $52 stop, 14:25Z pivoted to a
related-but-different action (retighten stop), 15:00Z decided no
trade. Re-trimming at 16:00Z would be re-deciding a settled question.

## The decision rule

If the **prior tick's note** explicitly resolved the candidate as
"considered, deferred, no change" (e.g. `decision: no_trade` with the
candidate listed in `rejected_setups`), then on the current tick:

1. **Read the prior note's `rejected_setups` list** (or whatever field
   the prior tick used to mark the deferred candidate).
2. **If the rejection reason still holds** (no new catalyst, no
   material price move, no position change), **carry the same
   rejection forward.** Do not re-build the Order. Do not call
   `risk.check()`. Just log the note with the same `rejected_setups`
   entry.
3. **If a material change has occurred** (new catalyst on the
   long/short side, position has been changed by a prior fill, stop
   triggered, etc.), **then re-decide** — but frame it explicitly as
   "the prior tick deferred this because X; X has now changed to Y,
   so the decision re-opens."

## Logging the discipline

When you hold the no-trade line on a candidate that was previously
considered, the note should make it explicit that you're carrying the
prior decision forward, not just re-deciding by inertia. Example:

```python
{
  "decision": "no_trade",
  "summary": "...",
  "prior_tick_carry_forward": [
    {
      "candidate": "MRNA trim 26sh",
      "prior_tick_utc": "2026-08-13T15:00Z",
      "prior_decision": "no_trade",
      "prior_reason": "deferred at 15:00Z; gate does not force-sell; "
                      "thesis unchanged; $60 stop brings per-trade "
                      "risk to 0.69% (compliant)",
      "current_state_change": "none — same quote, same thesis, same stop",
      "current_decision": "carry_forward_no_trade",
    },
    # ...
  ],
  "rejected_setups": [
    # (carries the same candidate for grep continuity)
    {"idea": "trim_MRNA_26sh_to_9.56%",
     "why_no": "carried forward from 15:00Z; no state change"},
  ],
}
```

The `prior_tick_carry_forward` field is the audit-trail marker that
future-you reading the journal cold can grep for: "on this tick, the
agent deliberately held the prior decision." Without it, the journal
looks like a series of independent re-evaluations; with it, you can
see that the discipline was *applied* even when no action resulted.

## When it's OK to re-decide the same candidate

- **New catalyst on the long side has weakened the trim case.** E.g.
  the original "trim because MRNA was a one-day pop" thesis is
  strengthened by new bullish news — you'd want to **hold the trim,
  not execute it.** Re-decide the rejection, not the trim.
- **New negative catalyst on the long side has strengthened the trim
  case beyond what the prior tick considered.** E.g. MRNA gets an FDA
  delay — now a trim from "discipline to bring per-symbol under 10%"
  to "thesis is challenged" is justified. Re-decide the trim.
- **A prior tick ACTUALLY executed** (order_sent event in the journal
  between the deferred tick and now) and the state has moved.
- **The stop triggered** between ticks — that's a fresh state, not a
  re-decision of an old question.
- **The original thesis was explicitly time-bound** ("trim into
  Friday close," "trim if price > $70") and the time/price condition
  has been hit. That's a trigger, not a flip-flop.

## Related

- `references/cross-tick-escalation-check.md` — the entry-side
  complement (setup got more expensive → chase, skip).
- `references/thesis-reassessment.md` — the case where the thesis
  *has* changed; that's a real re-decision trigger, not flip-flop.
- `references/no-news-edge-trap.md` — same-discipline thinking for
  entries; "valid setup but no catalyst = no trade, not 'let me find
  a different valid setup.'"
- `templates/no-trade-note.py` — extend with `prior_tick_carry_forward`
  optional field if you want the template to enforce the discipline
  by construction.