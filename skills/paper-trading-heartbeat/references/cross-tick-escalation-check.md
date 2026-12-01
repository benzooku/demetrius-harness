# Cross-tick escalation check: did the setup get cheaper or more expensive?

**Discovered 2026-08-11 16:00 → 17:00 UTC.** Two consecutive no-trade
ticks on the same Western Gateway Pipeline FID catalyst (PSX+KMI+DINO
$5B, 2029 in-service, announced 11:14 ET) found that the "cleanest
setup" candidates had all gotten MORE expensive between fires:

| candidate | 16:00 UTC | 17:00 UTC | Δ |
|---|---|---|---|
| MPC | +3.52% intraday | +4.01% intraday | +0.49pp |
| PSX | +2.89% | +3.16% | +0.27pp |
| VLO | +2.10% | +2.53% | +0.43pp |
| HD  | ~flat | +1.19% | +1.19pp |
| LYFT | +2.72% | +2.09% | -0.63pp (slight easing, still chase) |

A name that *might* have been a defensible entry at 16:00 — "MPC has
cleaned up, RSI isn't at extreme, fresh catalyst, willing to take the
setup with a tight stop" — was already a chase at 17:00 because the
RSI had crept from 67 to 68.4, the day move from +3.52% to +4.01%, and
the structural catalyst was 4 hours more absorbed.

The pattern generalises: **most candidates that survive the no-chase
filter at hour N will be more expensive at hour N+1, because the
catalyst that made them interesting is still working.** Tracking the
direction of the move is the only way to know whether your "fresh
setup" from the last tick is still a fresh setup or has quietly
matured into a chase.

## The discipline (cheap, runs in <30 seconds)

After the canonical tick flow but before deciding, build a tiny
delta-vs-prior-tick table for every candidate you considered last
hour. Source of truth is the briefing's "top movers (1d, focus list)"
close column — that table is the live tape (see
`references/stale-context-data.md` for why the focus file's
`intraday_chg_pct` is NOT the live tape during a session).

```python
# Extract from the current briefing and the prior tick's note:
prior = {
    "MPC":  {"day_chg_pct":  3.52, "rsi": 67.0, "close": 321.86},
    "PSX":  {"day_chg_pct":  2.89, "rsi": 70.9, "close": 209.81},
    "VLO":  {"day_chg_pct":  2.10, "rsi": 66.1, "close": 316.39},
    # ...
}
now = {
    "MPC":  {"day_chg_pct":  4.01, "rsi": 68.4, "close": 333.17},
    "PSX":  {"day_chg_pct":  3.16, "rsi": 71.2, "close": 222.32},
    "VLO":  {"day_chg_pct":  2.53, "rsi": 66.7, "close": 322.93},
    # ...
}

for sym in now:
    p, n = prior[sym], now[sym]
    delta_chg = n["day_chg_pct"] - p["day_chg_pct"]
    delta_rsi = n["rsi"] - p["rsi"]
    print(f"{sym:6s} chg {p['day_chg_pct']:+5.2f} -> {n['day_chg_pct']:+5.2f} "
          f"({delta_chg:+5.2f}pp)  rsi {p['rsi']:.1f} -> {n['rsi']:.1f}")
```

Decision rule of thumb:

| prior chg | now chg | RSI direction | interpretation |
|---|---|---|---|
| < 1.5% | < 1.5% | flat | "cleanest setup" — entry candidate, build Order |
| < 1.5% | 1.5-3% | rising | thesis still intact but chase risk rising; tighten stop, smaller size |
| 1.5-3% | > 3% | rising | **chase setup now** — even with valid catalyst, skip |
| > 3% | > 3% | rising | no-chase filter should have already blocked; if it didn't, the filter is broken |
| any | falling | falling | **pullback entry** — only if fresh catalyst intact + volume confirmation |

The last row is the only one where the *falling* price is constructive.
In the 16:00→17:00 cross-tick, **HUM** moved from -2.06% to -3.02%
(falling price) but had no fresh negative catalyst — provider retention
headline (Stock Titan 12:00 ET) was POSITIVE. So it was a "falling
knife without a floor," not a thesis-supporting pullback. Falling
price without a news leg is a trap.

## When the discipline flips the decision

The most useful output of the cross-tick check is **rejecting a
candidate that the current briefing alone would have accepted**.
Example walkthrough:

- 16:00 tick: "MPC +3.52%, just under the 3% no-chase filter at the
  time the briefing was rendered (filter rejected at exactly 3.0%, MPC
  at 3.52% so was already blocked). Wait, scratch that — the gate
  blocked at >3%, MPC at 3.52% was already blocked. So no entry."
- 17:00 tick: "MPC +4.01%, RSI 68.4, even worse setup than 16:00.
  Would not have been tradeable even if the no-chase filter had
  cleared at 16:00."

The cross-tick check doesn't change THIS tick's verdict, but it
catches the case where an LLM would have looked at 17:00 in isolation
and reasoned "MPC is up 4.01% but RSI 68.4 isn't extreme, fresh
catalyst, let me build an Order" — without noticing that 30 minutes
ago the setup was cleaner. The cross-tick table makes the worsening
explicit and forces the rejection.

## Why this isn't already captured

- The `no-news-edge-trap.md` reference covers "no catalyst = skip" but
  not "yes catalyst, but the catalyst has been pricing in for 4 hours
  and the entry is now worse than it was."
- The `stale-context-data.md` reference covers "the data is wrong day"
  but not "the data is right day, right tape, but the setup has
  matured."
- The risk gate's no-chase filter (`max_entry_day_chg_pct = 3%`) is a
  point-in-time check; it doesn't know whether the move has been
  trending up for 4 hours or just printed in the last 10 minutes.

The cross-tick escalation check is the human-side complement to the
no-chase filter: the filter catches "this is too expensive right now";
the cross-tick check catches "this was potentially OK an hour ago but
is no longer OK."

## Logging the cross-tick check in the audit note

When the discipline flips the verdict (or would have flipped it),
record the deltas in the `candidates_rejected_with_reason` payload
key. Example from the 17:00 tick:

```python
candidates_rejected_with_reason={
    "MPC": "extended further since 16:00 (+3.52% -> +4.01%); "
           "Mizuho PT $304 below market; 60d mom +33.9% chase",
    "PSX": "extended further (+2.89% -> +3.16%); Western Gateway FID "
           "already absorbed; RSI 71.2 overbought; 60d mom +29.6%",
    # ...
}
```

The "+3.52% -> +4.01%" form is the load-bearing field. Future-you
reading the audit cold sees the cross-tick escalation written into the
journal without needing to correlate two notes side-by-side.

## When to skip the check

- Pre-open ticks (before 13:30 UTC / 09:30 ET): the prior tick is
  usually a no-trade-pre-open note, not a candidate-evaluated note.
  Nothing to compare against.
- First tick after a session break: same as above — the prior note is
  from yesterday, its candidates are stale regardless of price.
- After a halt/correction event: the prior tick's "considered"
  candidates are no longer the right comparison set. Use the current
  briefing alone.

## Pitfalls

- **The focus file's `intraday_chg_pct` is a pre-open snapshot**, not
  the live tape. Use the briefing's "top movers (1d, focus list)" close
  column for cross-tick comparisons — that table IS the live tape
  (subject to the staleness banner; see `stale-context-data.md`).
- **A falling price is only constructive if a fresh catalyst leg
  remains.** Falling price with no news = falling knife. Falling price
  with a fresh positive catalyst = a real entry maturing. Don't
  invert the rule.
- **The cross-tick check is a no-op when the prior tick was a
  no-trade-no-candidates note.** Reading "MPC was +3.52% at 16:00"
  when 16:00 didn't consider MPC at all is meaningless. The discipline
  is only as good as the candidates-considered list from the prior
  note.

## Related

- `references/stale-context-data.md` — the briefing itself can be
  wrong day; cross-check first.
- `references/no-news-edge-trap.md` — the "no thesis" branch; the
  cross-tick check is the "yes thesis, but worsening" branch.
- `references/tick-pitfalls.md` §0 — the no-chase filter is the
  point-in-time version of this discipline.
- `templates/no-trade-note.py` — extend `candidates_evaluated` shape
  to carry prior-tick deltas when relevant (optional field, not
  required).
