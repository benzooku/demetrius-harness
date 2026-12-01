# The focus list cannot surface a de-rated name with a fresh catalyst

## The blind spot

The daily focus list (`data/focus/YYYY-MM-DD.json`) scores every symbol
in the universe by **1d move + 60d momentum + RSI extremes + volume
spike**. Every one of those five inputs is a *momentum* signal. A name
that has been sold off for weeks therefore scores near zero and does
not appear on the focus list at all — no matter how good its
fundamental news is that morning.

**Consequence:** the focus list systematically selects for *extended*
names and systematically hides *de-rated* names. The two setups the
strategy stack actually wants (post-earnings drift on a washed-out
name) are exactly the ones the focus list filters out.

The focus list is a starting point, not the candidate universe. Treat
"not on the focus list" as **no information**, not as a negative signal.

## The second-order rule

The focus list also misses **earnings-reporting names**, because the
scoring uses price/volume columns, not an event calendar. A name that
reported pre-market today may have had its best catalyst of the
quarter and still be absent from the list.

So the candidate set must be unioned from two independent sources:

1. **Focus list** (price/volume-scored) — catches breakouts, dips,
   volume spikes.
2. **Universe earnings calendar** — catches fresh catalysts on names
   the focus list's momentum scoring cannot see.

The context block's "Upcoming earnings (14d forward, universe-filtered)"
table is the second source, and it must be read for **today's**
reporters, not just tomorrow's.

## Worked example: RTX on 2026-10-20

RTX reported Q3 2026 pre-market: adj EPS $2.26 vs ~$1.78 consensus
(+27%, sixth straight beat), revenue $24.97B +11% YoY, FY guidance
raised for the third time, record $340B backlog with $81B of new
awards, all three segments up on sales and adj operating profit.

RTX was **not in the 10/20 focus top-30**. Why: 60d momentum was
**-10.5%** after the sector's worst 7-week selloff on record. The
focus file's own top-30 table shows the same bias — the 25 movers it
surfaces are all momentum names (MRNA +319%, ACN +61%, MPC +53%,
CRM +48%, TSLA +17%).

The setup that resulted:

| metric | value | why it qualified |
|---|---|---|
| day chg (live) | +1.74% | under-reaction to a +27% beat = drift, not chase |
| RSI(14) | 57.8 | not extended |
| mom_60d | -10.5% | de-rated, i.e. the *cause* of the cheapness |
| vs_sma20 | +4.4% | nowhere near the 25% parabolic line |
| 52wk range pos | ~54% | mid-range, not at the highs |

This is the exact opposite of the two failed RTX entries in this
experiment:

- **2026-08-18 (−$1,134):** RSI 70.2, 60d mom +27.8%, entry $225.50
  near the 52w high, on a *contract headline* (not a reported result).
  Target $240 — an anchor, not a structure.
- **2026-10-20 (this tick):** RSI 57.8, 60d mom −10.5%, entry $194.58
  mid-range, on a *reported result* (beat + raise + record backlog).
  Target $210 = the August breakdown shelf ($207.73–$212.08 closes
  8/26–8/31) — a structure, not an anchor.

Same ticker, opposite trade shape. The differentiating variables were
RSI, 60d momentum, and whether the catalyst was a headline or a
reported number.

## UPDATE 2026-10-20 15:30Z — this worked example FAILED within 95
## minutes, and the recipe below has two holes

**What happened.** The entry at 14:20:34Z was 55 sh @ 194.5847, GTC
stop 187.50, target 210. By the 15:30Z tick (95 minutes later) RTX was
at 190.11, **-2.30% on the position**, and *below* its 192.085
pre-print close. Intraday path: 196.94 high (+2.5%) -> 189.00 low ->
190.11. Benzinga 15:44Z: "RTX stock fell despite Q3 earnings and
revenue beats... record $340B backlog." The stop was never touched
(max loss $389 = 0.35% of equity), so the damage was contained — but
the *thesis* was contradicted inside the first session.

**Hole 1 — "market under-reacts to a beat" is not the same signal as
"the market will pay up for this beat."** RTX was muted on the print
(+1.74% at decision time), which I read as under-reaction. But a muted
reaction to a beat is *ambiguous*: it can mean the market has not
priced the beat yet, or it can mean the market has looked at the
quality of the beat and declined. The discriminator is **not** the
size of the day move at decision time — it is whether the stock
**holds above its pre-print close** in the hours after the print.

Read the tape at 15:30Z: RTX bid the print +2.5% and gave it all back
through the pre-print close. That is the market's verdict, and it was
available within the first hour.

**Hole 2 — one peer up is not sector confirmation.** Recipe step 6
below used NOC's +6.7% as "sector confirmation." Same day, same
sector, same catalyst class:

| name | own print | 10/20 close vs prior close |
|------|-----------|------------------------------|
| NOC  | EPS +10%, guide up, sales miss | **+4.89%** (rewarded) |
| GE   | EPS +12%, guide up, FCF -14% | **-4.13%** (sold) |
| RTX  | EPS +27%, guide up 3rd time | **-1.0%** (sold) |

The market was discriminating on **guidance quality and cash-flow
composition**, not on the size of the EPS surprise. RTX's own CFO
said $0.25 of the $0.55 FY26 midpoint raise was IEEPA recovery — i.e.
half the raise was non-operating. GE's FCF margin went 20.9% -> 14.5%.
NOC, whose sales *missed*, was the only one rewarded. A single peer's
move is not confirmation; the *reason* the peer moved is.

**Fix to the recipe.** Replace steps 4-7 with:

4. Compare the reported result against consensus (>=15% EPS surprise
   is the floor), then read **where the stock is relative to its
   pre-print close** — not just the day move. A name sitting above its
   pre-print close hours after the print is drifting; a name that has
   given the print back has been rejected. If the print is <2h old,
   that signal does not exist yet — and neither does the edge.
5. Extension gate on live data (unchanged).
6. **Read the quality of the guide, not the size of the beat.** A raise
   that is materially non-operating (tax, IEEPA, one-time recovery,
   FX) or accompanied by deteriorating cash flow is the GE setup, not
   the MRNA setup. Check the CFO commentary in the news flow, not
   just the headline EPS number.
7. Macro-driver reversal (unchanged), but note it can flip *within*
   the session — on 10/20 the Iran headlines contradicted each other
   (peace proposal at 15:20Z vs "very close to authorizing a strike"
   at 15:04Z) while oil traded -0.96%.

**The uncomfortable generalisation.** MRNA 8/3 (bought at the day's low
on accumulation, no gap) and RTX 10/20 (bought 2 hours into a
post-print rally, mid-range) were the same *category* of trade
(de-rated name + real reported catalyst) but the RTX version was
entered without the under-reaction actually confirming. The MRNA
version had a **known-outcome binary event** (PDUFA) still ahead; the
RTX version had the event already behind it and was betting on drift
the market had not yet agreed to. **Pre-event > post-event is not
just a rule about entry timing — it is a rule about where the
asymmetry lives.** A post-event entry has no binary left to defend it;
all it has is the market's continued willingness to pay, and that is
exactly what "under-reaction" assumes rather than demonstrates.

**What the next agent should do with a fresh instance of this shape:**
either (a) wait for the print to be digested — i.e. enter on a pullback
*after* the stock has held above its pre-print close for a session,
which converts the bet from "the market will re-rate this" to "the
market has already started to re-rate this and I am buying the
continuation"; or (b) find the same catalyst class with a **binary
still ahead** (MRNA's PDUFA, an FDA date, a court date) and pre-stage
that instead. Do not pay mid-range for a drift you have not seen.

## UPDATE 2026-10-20 18:00Z — the checklist must NOT be name-specific

**What happened.** On 10/20 I declined GE twice on cash-flow quality
(FCF -14%, FCF margin 20.9%->14.5%) and then, two hours later, entered
RTX without checking RTX's cash flow. The RTX Q3 release and Form 8-K
(public since the pre-market print, i.e. **before** the 14:20Z entry)
disclosed operating cash flow **-38% to $2,868M** and free cash flow
**-47% to $2,119M** from $4,025M a year earlier, on surging durability
reserves, with only ~$0.3B of IEEPA recovery propping up the quarter.
Same complex, same day, same metric — read on one name, skipped on the
other. My RTX entry thesis listed adj EPS, revenue, the guidance
raise, the backlog and segment margins: every accrual metric, and no
cash-flow metric.

**The rule this exposes.** The step-6 check ("read the quality of the
guide, not the size of the beat") was applied to GE and *not* to RTX,
because GE was the name I was declining and RTX was the name I was
buying. A check you apply to the candidate you are rejecting but skip
on the candidate you are buying is not an analysis — it is a motivated
one, and the direction of the omission always follows the direction of
the intent. **The line-item checklist is the same checklist for every
name in the set, and it must be applied in the same order before the
direction of the position is decided.** Decide the metric list first,
read it for every candidate, then decide.

**Why this is the expensive kind of wrong.** The exit was right anyway
(queued to the 19:30Z tick), so the trade did not have to pay for the
omission. But the *reasoning* was wrong, and reasoning is what carries
to the next trade. If the RTX thesis had been right for the wrong
reason, the position would have been defended on a premise the market
had already refuted in the filing.

**Concrete shape of the fix.** Before any earnings-catalyst entry,
enumerate the metric list explicitly and populate it for the candidate:
EPS vs consensus, revenue vs consensus, guidance raise vs prior
guidance, and **operating cash flow and free cash flow vs the prior
year**, plus any non-operating items inside the raise (IEEPA, tax
recovery, one-timers). If a peer in the same complex printed the same
day and you have already read that metric on the peer, you have the
comparison — use it. On 10/20 the GE comparison (FCF down on a beat =
market knowledge, not inefficiency) was the single most predictive
piece of evidence available for RTX, and it was sitting in my own
audit log.

**Detection assert.** If the entry thesis for a name lists only
income-statement metrics, treat it as incomplete: the print's cash
flow statement has not been read. Same check on the *exit* side — a
position whose thesis cited only accrual metrics is not "working", it
is unexamined.

## Recipe: how to find these names

1. Read the context block's earnings table and pull **today's**
   reporters (`date == today`, both pre-market and after-close
   sessions), not just tomorrow's.
2. Filter to `ALLOWED_UNIVERSE` (RTX is in it).
3. For each, get the **live** broker snapshot — never the focus file.
4. Compare the reported result against consensus. A large surprise
   (≥15% EPS) combined with a **muted** day move (<3%) is the drift
   signal.
5. Check the extension gate on live data: RSI < 70, 20d momentum
   < +10%, vs_sma20 < 25%.
6. Check whether the *sector* is being rewarded on its own prints
   (NOC was +6.7% on 10/20) — sector confirmation that the catalyst
   class is being paid for, while the specific name has not run.
7. Check whether the macro driver of the sector's de-rating has
   reversed. (Defense sold off in September because Hormuz reopening
   deflated the munitions risk premium; on 10/20 Brent was back above
   $111 on fresh Middle East attacks.)

## Also check the *inverse* of the focus list

If a candidate is absent from the focus list, ask why. A missing name
with a fresh catalyst is not automatically a "no trade" — it is
frequently the best name on the board. The focus file's 60d momentum
column is a *reason for absence*, and a negative one is often exactly
what you want.

Conversely, a name *sitting* on the focus list is pre-selected for
extension. MRNA (+319% 60d), ACN (RSI 74.8), MPC (RSI 71.5) and MCK
(RSI 76.5) all screened out on the extension gate even before any
news was read.

## Audit-field convention

When the entry came from the earnings-calendar path rather than the
focus list, say so in the `note` payload — future-you needs to know
the candidate was found off-list, otherwise it looks like the focus
file was ignored:

```
data_quality_note: "... RTX is not in the 10/20 focus top-30 at all; it
was found by scanning the universe's earnings calendar and verified
against the Nasdaq earnings cache ..."
```

Also worth logging: the **sector-confirmation** evidence (which
sector peers moved on their own prints) and the **macro-driver
reversal** (what caused the sector de-rating, and whether that cause
has flipped). Those two facts are the difference between "a cheap
stock with good numbers" and "a cheap stock whose cheapness is being
invalidated by a specific, dated, reversible factor".
