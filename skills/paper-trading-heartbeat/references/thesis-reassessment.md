# Position thesis reassessment — don't auto-act intraday on Friday

## The trap

An open position's thesis-spent view (filed earlier in the week) gets
challenged by a fresh same-day catalyst (FDA approval the stock initially
sold off on, then reclaims + bounces on new related news). You see the
bounce, the GTC stop is far below, and you have a few options:
- (a) widen the stop to give the bounce more room
- (b) trim the position to lock in green
- (c) hold the existing stop and let the thesis play out

**Do not act on this on a Friday afternoon.** Queue the decision for the
next pre-market open.

## Why

Intraday Friday decisions are noise-trades — there's no next session for
you to observe the new catalyst play out. Tightening/loosening stops
without observing Monday's open price action removes the very information
that would justify either move.

## Concrete pattern (MRNA, 2026-08-07)

- **06:00 UTC tick**: "thesis is spent; FDA approval resolved favorably
  but stock sold 4 sessions = invalidation signal." GTC stop $52.00
  resting at broker.
- **17:00–20:00 UTC tick**: position bounced +3.97% to $59.17 on
  hantavirus vaccine research news (Stocktwits 8/7). Thesis-spent view
  is now genuinely challenged.
- **Correct action**: log a `note` with the re-evaluation options
  ((a) widen stop to $56 with target $66, (b) hold $52 stop, (c) trim
  50% Monday open). Do NOT auto-act.

## The handoff pattern

The note's `watchlist_next` list is the right handoff. The Monday pre-
market tick picks up the queued decision and acts with the open-price
information that Friday afternoon didn't have.

```python
"watchlist_next": [
    "MRNA: Monday pre-market decision on (a) widen stop to $56 with "
    "target $66, (b) hold $52 stop, (c) trim 50%. Not Friday."
]
```

## When it's OK to act same-day

- Position is at the GTC stop or within 1% of it. That's protection,
  not a thesis decision.
- Fresh same-day news fundamentally breaks the entry thesis (e.g.,
  the FDA *denied* the approval, not approved it; merger fell through,
  not closed). That's a thesis-invalidating event.
- The fresh news is a single-name catalyst the thesis explicitly
  required (e.g., "buy on FDA approval" → approval lands → sell into
  the news). That's the original trade plan executing.

The MRNA case is none of these — it's the *opposite* of thesis-
invalidation. The bounce is *consistent* with the entry thesis. That's
exactly when patience is the right read.