# Two corrections that cost real money if missed — Sunday preview, 2026-10-25

Both of these bit on the 2026-10-25 Sunday planning tick (REGN / NVDA), and
both are generalizable. Neither was covered by an existing pitfall.

---

## 1. The R:R entry ceiling does the job the no-chase filter cannot

**The trap.** A fresh, genuinely positive catalyst lands over a weekend. The
headline is compelling, the gate passes, and you prepare a market order for
Monday's open. But the *only* entry that satisfies the 2:1 reward:risk
requirement is at or below some price — and a gap up on the good news
destroys the ratio while leaving the *headline* even more attractive. The
no-chase filter (3% day change) is far too loose to catch this: an entry
0.5% higher on a +2.5% day still passes the gate and still fails the ratio.

**The fix — compute the ceiling and make it part of the entry rule.**

Given stop `S` and target `T`, the price at which R:R is exactly 2:1 is:

```
max_entry = (2*S + T) / 3
```

(derive: `(T - e) = 2*(e - S)` → `3e = T + 2S`).

Worked example, REGN 2026-10-25: stop `$778.00`, target `$859.34` (52-week
high) → `max_entry = (2*778.00 + 859.34)/3 = $805.11`. Friday closed
`$805.02` — the ceiling sat essentially ON the Friday close, which means the
trade was only live on a flat-to-DOWN open. A gap up to `$820` (a +1.9% day,
well inside the 3% no-chase filter) would have passed the gate while
collapsing R:R to 1.39:1.

**Detection assert.** For every fresh-catalyst candidate, before writing the
entry trigger, compute `(2*stop + target)/3` and compare it to the reference
close. Then the entry rule is not "buy the open" but "buy at or below
`max_entry`" — and a gap up becomes an automatic skip *because the ratio
broke*, not because you had to override your own excitement. State the
ceiling in the audit payload so Monday's tick does not re-derive it.

**Corollary — a ceiling can also make a candidate unbuyable.** ABBV 2026-10-25:
FDA approved subcutaneous SKYRIZI induction for Crohn's (a genuine dated
approval, released 31 minutes after Friday's close, so Monday's open was
first price discovery). But with a structural stop below Friday's low and the
only structural target being the 52-week high `+2.0%` away, R:R was
**0.75:1** — and reaching 2:1 would have required a target *above* the
all-time high. The candidate died on arithmetic, not on judgment. Compute
the ratio against *structural* levels (prior swing low, 52-week high) before
deciding whether a candidate is worth arguing about.

**Related trap — a favourable gate verdict is not a recommendation.** Four of
six candidates on that tick passed every hard gate (`APPROVED`) and were still
declined by the strategy layer. Log the gate verdict in `candidates_evaluated`
as opportunity evidence, and log the strategy decline separately — never let
`APPROVED` silently become "buy".

---

## 2. A queued condition's *precondition* can be flipped by news between ticks

**The trap.** The 10/23 tick left a standing NVDA rule:

> "close below `$206.89` with **no fresh positive catalyst** → manual exit
> preferable to waiting for the `$208.48` stop"

The natural carry-forward on Sunday was to treat it as a price rule: *if it
closes below $206.89, exit*. But the condition has two legs — a price leg
AND a news leg — and the news leg had **inverted** over the weekend: three
fresh positive NVDA catalysts landed (Supermicro/Nokia AI-RAN deployment,
HUMAIN Saudi AI-infrastructure expansion, Higgsfield Series B extension).
The price leg had not fired ($210.96 close), and the news leg now pointed
the opposite way from what the rule assumed.

Carrying the rule forward as written would have imported a stale
conclusion. The correct handling was to re-read the condition against the new
tape and re-derive the action (hold, with fresh price rules), not to
mechanically re-arm it.

**Detection assert.** For every queued condition, list its legs and check
each one against the *new* information since it was written — not just its
price leg. Any condition containing a clause like "no fresh positive
catalyst", "catalyst intact", or "with the Q3 catalyst intact" has a
news-dependent leg that must be re-verified, not assumed.

**Where the news leg is self-contradictory, say so.** SLB's carried
condition was "enter only if it trades ≤ $51.04 with the Q3 catalyst intact
AND no oil de-escalation headline". The "no de-escalation" leg *requires*
escalation (which pushes price UP) while the "≤ $51.04" leg *requires* a
sell-off — the two legs pull in opposite directions, so the condition is
close to self-cancelling. Flag that explicitly rather than carrying it as if
it were a live, fillable setup. A condition that cannot practically fire
should be labelled `carried_forward_not_fireable`, with the reason.

---

## 3. Small but useful: "rating MAINTAINED" is not a rating action (extends pitfall 0t)

Pitfall 0t covers headlines that *look* like a rating action on a name you
are about to exit. The mirror case showed up here: Seaport Research
**maintained** Sell with the same `$180` target on NVDA (2026-10-23), and the
headline reads like fresh bad news on a held position. Read the per-firm
text: a rating *maintained* at the same rating and target is not a new
rating action, and on its own it is not an exit trigger for a position whose
real exit rule is a price level. Log it as context, not as an action.

Also worth keeping from the same tick: an FDA approval or trial readout
announced *after* the close (or over a weekend) is genuinely unpriced and is
first price discovery at the next open — that is the legitimate
"known-outcome binary, pre-stage" shape the skill recommends, as opposed to
a poster on a trial whose topline the market already priced and rejected.
The distinguishing question is not "is the data good" but **"has the market
traded this number yet, and is the outcome known before my entry?"**
