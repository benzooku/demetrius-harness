# No-news edge trap — TA-only signals are not a thesis

## The trap

A momentum-only name passes every hard filter in `risk.check()`:

- Symbol is in `ALLOWED_UNIVERSE`.
- Today's intraday change ≤ 3% (no-chase filter passes).
- Total positions < 5 (slot free).
- Exposure < 50% (capacity free).
- Per-symbol < 10% (room to size).
- Cash > 10% buffer.

The agent sees this template and feels the trade is "allowed." It
forwards a name from the focus list (e.g., DHR, ABT, GE, TGT, CSCO, VLO,
XBI, LLY, COF) — names that rank high on the composite score because
of 60d momentum + RSI not overbought + acceptable volume — and the only
field filled in by the news block is "no specific catalyst today."

**This is not a thesis.** A name that passes the hard gates has *permission*
to be traded; it has not *earned* a trade. Buying DHR because it's ranked
#9 in the focus list and "60d trend up +23%" is a trend-following decision
without a catalyst. The risk gate does not (and should not) detect this —
it can't read the news. The agent has to.

## Why this bites

The post-mortem 2026-08-09 showed this exact pattern: AMZN entry on
"strong earnings, let it run" was a momentum chase with no edge beyond
the price move itself. The mechanical score said yes; the news block
said "earnings already happened, PTs at-spot, fundamentals already
priced." Three days later it gave it back.

The discriminator isn't "the price is going up" — it's "there's a known
reason the price is going up that the broader market is still digesting."

## Concrete pattern (2026-08-10 13:00 UTC tick)

- Focus list top 10: ABNB, LYFT, BKNG, HUM, MRNA, TMO, TTWO, AJG, DHR, ABT.
- The 5 names with real news (ABNB post-Q2 beat, LYFT PT raise, MRNA
  XBI hot rotation, TTWO PT raises, HUM no-news-but-blocked-anyway)
  were all blocked by the 3% no-chase filter.
- The 5 names that passed the filter (TMO, AJG, DHR, ABT, plus the
  long tail of valid candidates) had no news catalyst. The composite
  score was driven by 60d momentum + RSI not overbought.
- **Decision**: no trade. Logging the "I could buy this but shouldn't"
  discipline is the lesson.

## The decision tree

```
                 ┌─ Has fresh news catalyst? ──── NO ───→ Skip.
                 │                                     (this trap)
Does it pass ────┤
hard gates? ─────┤
                 │      ┌─ Already owned? ──── YES ───→ Skip (no scale
                 │      │                              on gap, even if
                 │      │                              the catalyst is real)
                 └─ YES ┤
                        │      ┌─ Day chg > 3%? ──── YES ───→ Skip (post-mortem
                        │      │                              chase trap)
                        └─ NO ─┤
                               └─ Otherwise → Build thesis, run risk.check(),
                                              log risk_check, submit.
```

The "no news" branch is the explicit one this reference covers. The
risk gate handles the boxes below; the agent has to police the top
branch.

## What "no news" specifically means

The news block (Alpaca news API + per-symbol Google News + general market
RSS) has either:
- No headlines mentioning the symbol in the last 7 days, OR
- Only headlines that are **at-spot or stale** (analyst PTs at current
  price, repeated sector-tagged news already priced in, general market
  color).

If the news isn't *new* AND *market-moving*, it's not a thesis. A
60d-momentum rank is a *filter* (tells you which names are worth
looking at), not a *signal* (tells you when to enter).

## The honest no-trade label

Use `decision: "no_trade_no_catalyst_above_chase_filter"` (or similar)
in the note payload so post-mortem grep can distinguish this from:
- `no_trade_*` weekend/market-closed ticks (template-driven)
- `no_trade_no_edge` from prior ticks (different reasoning)

The label lets post-mortem analysis answer: "On how many ticks did the
agent have valid capacity but no trade because the universe didn't
produce a catalyst?" That's a market-condition signal, not an agent
failure signal.

## The two-sided squeeze — when it happens ALL day (2026-08-10)

Once the stale-data bug was fixed and the *correct* prices were in
hand, the whole session collapsed into a clean structural pattern:

- Every name with a **real catalyst** was already up >3% → blocked by
  the no-chase filter. (Energy: XOM +4.00%, CVX +3.91%, SLB +4.18%,
  MPC +5.56%, VLO +5.23%. Plus TTWO +3.06%.)
- Every name that **cleared the filter** had no fresh catalyst.

So the set {passes no-chase} ∩ {has catalyst} was **empty for the
entire session** — seven consecutive no-trade ticks. This is not the
agent being timid and it is not a bug. On a strong trend day the two
constraints are *naturally* anti-correlated: the catalyst is what
caused the >3% move. **Expect this on big rotation days and log it as a
market-condition finding, not an agent failure.**

The honest framing when it happens: *"correct data revealed the move
AND that it was already too late to chase."* Do not talk yourself into
relaxing the gate because you finally saw the rotation — being late is
a reason to stand down, not to widen the filter.

Watch instead for a **pullback entry**: a name with an intact catalyst
that retraces back under +3% clears the gate with the trend still
alive. That's the tradeable version of the same idea.

### Corollary: a large negative move is not automatically a setup

ZTS looked interesting at a glance (−5.97%). Two separate checks killed
it. First, that figure was *Friday's* — it was actually **+1.36%**
today (see `references/stale-context-data.md`). Second, once the real
news was pulled: Q2 revenue miss, **FY26 guidance cut**, UBS PT
85 → 80, new 52-week low, deepening companion-animal weakness.

A falling knife on deteriorating fundamentals is not mean reversion.
**"It dropped a lot" is a screen, not a thesis** — the same rule as
"it went up a lot," and it needs the same fresh-catalyst test.

## Related

- `references/thesis-reassessment.md` — same-discipline thinking applied
  to existing positions whose thesis is challenged.
- `references/event-payload-convention.md` — the FLAT-payload rule
  (the `decision` field above follows that convention).
- `references/post-mortem-2026-08-09.md` — the AMZN/AMGN/COR chase
  evidence that produced the no-chase filter *and* this "no-news =
  no-trade" corollary.
