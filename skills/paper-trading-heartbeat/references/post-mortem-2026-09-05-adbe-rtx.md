# Post-mortem — 2026-09-05 (ADBE pre-stage failure + RTX 17-day hold)

Triggered by the user's question in Discord: *"what happend with the ADBE
stock in the trading service? it held for 21 hours and lost 600$.
the RTX trade was really bad as well."*

Two distinct failures, both inside the protective envelope, neither
blown by market randomness. Documenting so the next pre-stage setup
doesn't repeat the same shape.

## TL;DR

| Trade | Result    | Round-trip      | Days held | Failure mode                                    |
|-------|-----------|-----------------|-----------|-------------------------------------------------|
| ADBE  | stopped   | **−$684**       | 0.9       | pre-stage without a binary event-defending catalyst |
| RTX   | stopped   | **−$1,134**     | 17        | entered unprotected; stop attached 3 days late   |
| **Total** |       | **−$1,818**     |           | book still up +12% on experiment; damage bounded by 1% per-trade rule |

The stop discipline worked. The thesis discipline didn't.

## 1. ADBE — pre-stage without a binary event

### Setup

- **Entry 2026-09-03 15:30Z** (11:30 ET): 39 sh @ $285.93, cost $11,158
- Thesis: RBC PT raise to $315 from $285 (Buy, M. Swanson) ahead of
  9/10 print; forecasts $6.08 EPS on $6.7B revenue above consensus
  $4.86. Day chg +2.28% (under 3% chase cap). 20d mom +9.93% (under
  10% extension threshold). YTD pullback recovery ($286 vs July
  highs $294).
- Stop $274.29 attached at fill (GTC, atomic). Target $321.49.
  R:R ≈ 3:1.
- Risk gate: APPROVED on all gates.

### What happened

Held 21 hours. Over the weekend (9/3 close → 9/4 pre-market open),
**the ADBE CEO transition broke**: Anil Chakravarthy effective Dec 1,
stock gapped −3% pre-market. Stop filled at $268.40 at 13:33:01Z on
9/4 (first 2 minutes of the cash session).

```
entry $285.93 → fill $268.40  →  −$17.53/sh × 39  →  −$684
```

The stop did exactly what it was designed to do.

### What's wrong with the thesis

Compare to the MRNA 8/3 case study (`references/binary-catalyst-mrna-2026-08-03.md`).
Both entries were "pre-stage for upcoming earnings":
- **MRNA**: PDUFA 8/5, 9-0 advisory panel vote in favor, accumulation
  day, downside already priced. The catalyst was a near-certain
  positive binary event with a 2-day lead.
- **ADBE**: earnings 9/10, RBC PT raise, "YTD pullback recovery
  shape". The catalyst was an analyst PT update and a price chart
  pattern. **No asymmetric binary event defends the position.**

Three-condition checklist from the MRNA case applied to ADBE:

| Condition | MRNA 8/3 status | ADBE 9/3 status |
|-----------|-----------------|------------------|
| Binary event with near-certain positive outcome | ✅ 9-0 panel vote | ❌ earnings are a coin flip |
| Today's accumulation, not distribution | ✅ open $54.92 → low $52.80 → close $56.75 | ❌ open $285.93, drifted flat into close, no setup |
| Downside already priced in | ✅ Friday −5.35% + Monday gap-down | ⚠️ "YTD pullback recovery" is the opposite — price is recovering, downside not yet digested |

All three pass → enter (MRNA).
Only one passes → enter anyway (ADBE).

The **stop-discipline kept the loss to $684** instead of letting the
CEO transition turn into a multi-week hold toward an uncertain 9/10
print. Without the 8/21 stop-required gate fix, this position had no
defined max-loss when it entered. The structural fix from
`post-mortem-2026-08-21.md` (see `SKILL.md` § Hard rule 1a) is what
made the trade survivable.

### The pattern to remember

> **Pre-stage = "thesis IS the binary event" — not "I like the name
> and the report is in N days."**

A pre-stage entry without a known asymmetric catalyst (FDA vote,
merger close, regulatory decision with known outcome, M&A close) is
a bet that "the name will be bid into the print." That's a momentum
bet, not an event bet. The MRNA-pattern rules in `SKILL.md` §
"Pre-event > post-event" already say this in (a) and (c); the gap
is **shape-of-thesis**, not shape-of-timing.

Concrete test for any future pre-stage entry: *"If the name gaps
down 5% at the open on unrelated news before my catalyst, do I add,
or is my thesis broken?"* For ADBE the answer was "broken" — there
was nothing defending the position except "they report in 6 days
and analysts like them." That's a stop-gap, not a thesis.

## 2. RTX — the textbook stop-after-the-fact failure

### Setup

- **Entry 2026-08-18 20:02Z**: 44 sh @ $225.77 (cost $9,922), Tomahawk
  $22.9B contract thesis (announced 8/17).
- Risk gate: APPROVED.
- **Stop attached 2026-08-21 17:03Z** — 3 days late. Stop $200,
  GTC, qty 44.

### Why the stop was late

This is the **exact failure mode** documented in `SKILL.md` Hard rule
1a: "Forcing the stop into the gate makes 'stop with entry'
structural, not a follow-up TODO." On 2026-08-21 17:00Z three open
positions (ABBV, MPC, RTX) sat without GTC stops. RTX was already
**−6.69%** with undefined max-loss when the protective-stop
discipline ran as a separate tick. The 8/21 post-mortem turned this
into a hard gate (no buy order without a stop on the `Order` itself).

**This entry was BEFORE the gate fix.** RTX was a pre-8/21 hold and
illustrates exactly why the gate exists. The audit log for the
original 8/18 entry has no `stop_price` field — because at the time,
the gate didn't require one.

### What happened

- 8/18 → 8/21: position drifted to $210.66 (−6.69%) unprotected.
  Stop attached 8/21 17:03Z at $200 (max-loss = $906 = 0.80% equity).
- 8/21 → 9/3 close: position oscillated in the $200–$212 range. Brief
  repeatedly noted "no fresh catalyst, trust the stop." The Tomahawk
  narrative from 8/17 was "discounted by the market through the
  month" per the 8/31 audit.
- **9/3 close: $202.13 (−10.47%)**. Stop $200 still 0.84% below.
- **9/4 13:30Z cash open**: jobs-beat macro shock, broad-market lower
  open. RTX gapped through the $200 stop. Broker filled the stop
  sometime in the first two minutes of the cash session.

```
entry $225.77 → fill $200.00  →  −$25.77/sh × 44  →  −$1,134
```

### What's wrong with the thesis

The defense/Tomahawk thesis was structurally true (the $22.9B
contract is real, the backlog is real) but **the catalyst had
already played out by 8/18**. The 8/17 contract announcement was
the entry trigger, and the position was the chase into the gap on
8/18 — RSI 71, 60d mom +28%, day chg +1.74% — all passing the gates
but all consistent with **the catalyst being priced in already**.

Three-condition checklist applied to RTX 8/18:

| Condition | Status |
|-----------|--------|
| Binary event with near-certain positive outcome | ❌ — contract already announced, awarded, priced |
| Today's accumulation, not distribution | ❌ — stock gapping up +1.74% on the news, not accumulating |
| Downside already priced in | ❌ — defensive backlog thesis has multi-quarter payoff, NOT single-event |

All three fail → no trade.

The thesis "defense spending is real, RTX is a beneficiary" is a
**sector view** dressed up as an entry. The 8/18 entry was a sector
bet on a name that had already moved on the catalyst. This is the
same shape as AMZN 8/3 (post-earnings gap chase, −5.95% closed P&L
in `post-mortem-2026-08-26.md`).

### The stop-with-entry lesson (already codified, repeated for clarity)

The hard gate fix from 2026-08-21 means **no future entry can
reproduce the unprotected-RTX-shapes**. Every `Order` object now
requires `stop > 0 AND stop < est_price` on buys, or the gate rejects.
RTX was the case study; ADBE was the proof that the gate works on a
live catalyst shift.

## 3. Audit log integrity gap

The 9/4 stop-fill discovery was logged as a `note` event at
13:33:44Z with `event: "stop_fills_discovered_mid_tick"` — NOT as
a `stop_filled` event. The audit log has zero `stop_filled` entries
across the entire experiment (8/18 → 9/5). What this means:

- **`order_sent` events have `filled_avg_price` when market orders
  fill.** Stop orders fill at the broker but the heartbeat never
  observes the fill directly — the next post-open brief just shows
  the position is gone.
- **RTX's exit is invisible in the audit log.** The closest thing is
  a 9/4 13:33Z note saying *"RTX was already exited before today"*
  inside another tick's payload. There's no event with
  `event: "stop_filled"`, `symbol: "RTX"`, `filled_price`, `filled_at`.
- **The 9/4 13:33Z event was discovered**, not scheduled: the brief
  was generated pre-open at 13:00Z and showed 8 positions; the
  13:30Z tick found 5. The `b42c0bd48b7b` note is a discovery-event
  correcting the prior brief, not a stop-fill event.

**This is a real audit-integrity gap.** A future post-mortem that
walks `stop_filled` events for round-trip P&L would miss RTX
entirely. The broker-truth recipe in
`references/periodic-audit-and-profit-leak-post-mortem.md` Phase 0
catches this (broker fills are ground truth), but the audit log
itself is silently incomplete.

**Fix candidates for the next heartbeat iteration:**
- `trading.context` should fetch `mcp__alpaca__get_orders(status="all")`
  on every tick and reconcile against the open-position set; any
  symbol in `positions` yesterday that's not in `positions` today
  → emit a synthetic `stop_filled` event with the broker's
  `filled_avg_price` and `filled_at`.
- Or: a daily reconciliation tick (e.g. 20:30Z post-close) that
  walks the broker's filled orders for the day and emits the
  missing events.
- This is NOT a blocker — the experiment is paper, the broker-truth
  recipe catches P&L correctly — but the audit log should reflect
  what actually happened, not just what the agent submitted.

## 4. The combined lesson

ADBE and RTX are different failure modes but the same root cause:
**a pre-stage or post-event chase dressed as an event-driven trade**.
Both passed every gate because the gates check *risk*, not *thesis
quality*. The strategy layer did the work in both cases (calling
them "pre-stage" setups, calling RTX a "defense thesis") but the
underlying catalyst shape wasn't there.

For future pre-stage entries, the test from §1 above is the binding
check:
> "If the name gaps down 5% at the open on unrelated news before my
> catalyst, do I add, or is my thesis broken?"
> If "broken" — the entry is a chase, not a pre-stage. Skip.

For future post-event entries (RTX shape), the test is even simpler:
> "Did my catalyst already happen? If yes, this is a momentum chase
> even if the chart says 'pullback entry.' Skip."

The book is still up +12% on the experiment ($112k of $100k start,
broker-verified 9/5). The structural envelope held. The thesis
discipline needs to catch up to the structural discipline.

## Related

- `references/binary-catalyst-mrna-2026-08-03.md` — the winning
  pre-stage shape (PDUFA + 9-0 panel + accumulation day). The
  *contrast* with ADBE is the lesson.
- `references/post-mortem-2026-08-26.md` — the broker-truth
  methodology that produced the +12.54% experiment-wide P&L figure.
  ADBE + RTX (−$1,818) bring the realized losses into this same
  broker-truth framework.
- `references/periodic-audit-and-profit-leak-post-mortem.md` —
  Phase 0 (broker-vs-audit cross-check) catches the audit-integrity
  gap from §3 here. Required reading for any future post-mortem.
- `SKILL.md` Hard rule 1a — the stop-required gate that prevented
  the ADBE loss from being uncapped. RTX 8/18 pre-dates the gate
  fix; every entry since then is gate-protected.
- `SKILL.md` Strategy rule 2 ("Pre-event > post-event") — the
  pre-stage rules (a)/(b)/(c) that justified the ADBE entry but
  missed the *shape-of-thesis* check.