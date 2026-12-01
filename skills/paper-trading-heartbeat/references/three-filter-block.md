---
name: three-filter-block
description: When three filters land on the same candidate at once (per-symbol cap, fresh-news freshness, counter-signal piece), the add thesis fails by construction. Worked tick example and the sector-lead-vs-sector-avg divergence signal.
---

# Three-filter block + sector-lead divergence

Worked patterns that emerged in production and which don't fully fit
the existing references (no-news-edge-trap covers "no catalyst";
cross-tick-escalation-check covers "thesis intact, setup maturing";
thesis-reassessment covers "open position thesis challenged"). This
reference captures the specific structural case where **multiple
filters all fire on the same candidate** at the same tick, and a
related market-structure signal about sector ETFs vs constituents.

## The three-filter block (MRNA add, 2026-08-17 15:00Z)

When ALL three of the following are true simultaneously, an add thesis
fails by construction even if each filter alone might be a thin
"could go either way":

1. **Per-symbol cap reached via price appreciation** (not by a
   hypothetical new buy). MRNA: 176 sh × $64.58 = $11,366 mv = 11.3% of
   equity vs 10% cap. Adding even 1 share (~$64) breaches
   `per_symbol_cap_exceeded`. Note: `risk.check()` only enforces
   post-fill, so a held position can drift over the cap via
   appreciation without auto-liquidation (see SKILL.md rule #7).
2. **Fresh-news reading is below the freshness threshold.** MRNA:
   hantavirus vaccine research headline dated 2 days ago (Sat
   04:39 GMT = Fri 11:39 ET). Early-stage research is many years from
   revenue — it neither dominates the news flow nor alters the
   analyst narrative in a way that justifies breaching the cap.
3. **A counter-signal piece exists the same day or week.** MRNA:
   SimplyWall.st published "MRNA looks pricey after 126% YTD" on
   the same Saturday. Even if the bullish piece is structurally
   stronger, the short-term risk/reward has two-sided input — adding
   above the cap is a 1-way bet against an experienced
   valuation-flagging piece.

In the worked tick, **all three fired at once**. The discipline
("position is working as-is, let the GTC stop decide the exit")
held up. No add.

### Decision label convention

The decision label remains `no_trade_no_catalyst_above_chase_filter`
(or `no_trade_at_position_cap` if the cap is the binding constraint
without a fresh-news question). But the `rejected_ideas` payload
entry should explicitly encode **which** subfilter(s) killed the
candidate, e.g.:

```json
{
  "sym": "MRNA_add",
  "reason": "add blocked by three filters landing: (1) per-symbol cap 11.3% vs 10% (breached via appreciation $56.91 -> $64.58), (2) hantavirus vaccine research is 2 days old & early-stage (below freshness threshold), (3) SimplyWall.st same day 'MRNA looks pricey after 126% YTD' counter-signal. Position working as-is; GTC stop discipline decides exit.",
  "blocked_by": "three_filter_block"
}
```

The `blocked_by` field conventions carry the new tag
`three_filter_block` so post-mortem can grep for this exact pattern
across ticks. Other common tags in this codebase:
`per_symbol_cap_exceeded`, `thesis_missing`, `thesis_already_priced`,
`no_chase_filter`, `mixed_signal`, `chasing_hot_name`, etc.

## Fresh-timestamp-no-impact generalises "no news"

A subtle but recurring extension: a headline dated *today* is not
the same as a market-mover. A news item at 08:59 ET saying "MPC
received a $42M gov contract" is fresh *and* true — but for a
~$50B mc refiner, $42M is ~0.08% of mc, rounding-error sized.

Practical heuristic when scanning fresh (≤24h) headlines:

- **Size/scale vs market cap**: is the news volume meaningful as
  a fraction of float / quarterly revenue? A $42M contract on $50B
  is not. An M&A offer at 25% premium is.
- **Differential vs prior day**: is this *adding* to information
  already in price? "MPC got a contract" today when MPC has
  averaged one similar contract per month is continuation, not
  news.
- **Counter-signal check**: see the three-filter block above.

If any of these kill a fresh-headline candidate, drop back to the
"no thesis" decision label and log which subfilter fired.

## Sector-lead-vs-sector-avg divergence

A subtle market-structure signal: when the sector ETF prints
flat-to-mild but top constituents print lead moves (e.g. XLE
+0.32% with PSX/MPC/VLO each +1.7-2.2%), the **refiners are
leading their sector** — a real structural rotation within energy,
not a broad-based sector breakout. The two patterns differ:

| Pattern | Interpretation | Fragility |
|---|---|---|
| Sector avg green + constituents green | Broad-based rotation; cleaner macro signal | Lower |
| Sector avg flat + constituents green | Leadership but consensus still cautious | Higher — can roll on a single negative headline |
| Sector avg green + constituents mixed | Rotation picking winners; laggards may fill or stall | Highest |

A *flat sector + green leads* tape is the kind of session where
the honest answer is often cash. The cross-tick escalation check
catches the post-fact manifestation (next-hour prices had already
reversed); this lead-vs-avg check catches the pre-fact signal at
tick time — useful for the close-of-decision trade-off on whether
to chase or stand down.

### Worked tick: PSX/MPC/VLO lead +0.32% XLE (2026-08-17 15:00Z)

PSX +2.23%, MPC +1.99%, VLO +1.76% versus XLE +0.32%. Refiner-lead
within an otherwise flat energy sector. Interpretation:
- The structural catalyst (MPC/PSX all-time-highs article from
  Aug 11, PSX 5-day +15% win streak from Aug 17) was already
  1-6 days old by tick time.
- RSI 78.9 (PSX) / 76.2 (MPC) / 74.8 (VLO) = all overbought.
- 60d momentum all > +30% = extended.
- The pattern says: **lead names have already absorbed their
  structural news**, sector avg catching up is the next call, but
  the lead-vs-flat signal means consensus isn't committed.

Decision: no fresh entry, the held MPC position is working but
at the per-symbol cap, no add path exists. Cash preserved.

## Related

- `references/no-news-edge-trap.md` — closest existing principle.
  This reference extends it into the multi-filter and
  fresh-timestamp-no-impact cases.
- `references/cross-tick-escalation-check.md` — post-fact
  companion to the lead-vs-avg pre-fact check.
- `references/position-cap-and-preopen-stops.md` — the per-symbol
  cap mechanics; this reference shows what happens when the cap
  is breached via appreciation AND the news block is fresh-timestamp
  but no-impact.
- `references/stale-context-data.md` — risk of reading prior-day
  prices when today's sector-lead-vs-avg check depends on live
  tape. Cross-check one name against the broker before acting.
- `SKILL.md` rule #1 (no-chase) and rule #7 (per-symbol cap
  post-fill only).
