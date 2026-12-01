# Stale focus-list indicators: when the brief's RSI / momentum are yesterday's

**Discovered 2026-08-17 17:00 UTC tick.** The brief's focus-list
summary reports per-symbol `rsi`, `mom_60d_pct`, and 20d relative
volume alongside the 1d `intraday_chg_pct`. The 1d figure has a
banner / a known trap (see `references/stale-context-data.md`
"Standing rule"). The **indicator columns do not** — and the failure
mode is in the *opposite direction* from the no-chase trap: a stale
1d value can block a name that hasn't actually run; a stale RSI
makes a fully-extended name look "buyable on a pullback" when it is
already overbought.

## The mechanism (why it happens)

`trading-focus-daily` runs at **09:00 ET, pre-open** and writes
`data/focus/YYYY-MM-DD.json` with one score row per symbol. The
scorer computes `rsi(14)`, `mom_60d_pct`, and 20d relative volume
against the *prior completed bar* (yesterday's close). It does
this **on purpose** — the design intent is "rank the universe for
today's candidates on yesterday's tape." The result is a daily
ranked list of names that *yesterday* looked tradable; it is
correct to use as a candidate filter.

It is **wrong to use the indicator columns as live trade triggers**
at 17:00 UTC. The focus file is structurally day-old on every
column, not just `intraday_chg_pct`. The brief has no banner
flagging this for the indicator fields, because (unlike the
1d / sector-rotation tables) the focus list is *meant* to be a
prior-session ranking.

## Worked example — 2026-08-17 17:00 UTC tick (ETN)

| Source | RSI(14) | 60d mom | Last close | 20d SMA | Verdict |
|---|---|---|---|---|---|
| **Brief / focus row** | 63.0 | +20.6% | $457.74 | (n/a) | "room to run" |
| **Live `fetch_history` + manual calc** | **74.7** | +20.0% | $457.74 | $426.59 | overbought, +7.3% above SMA |
| **Delta** | **+11.7** | -0.6pp | same | $31.15 | chase |

The thesis was real and a fresh catalyst: Trane + Eaton announced
integrated thermal / electrical systems for AI data centers
(Benzinga 8/17) — a real product line riding hyperscaler capex.
A naive reading of "RSI 63, mom +20.6%, AI-factory catalyst" was
a textbook "buy on momentum" setup. The live indicator state
told the truth: today was a +1.38% bounce off a 2-day dip *into*
a 20-day high, with realized vol 50% annualised. That's a chase,
not an entry. The Thursday 8/14 close ($451.51) or a pullback
to 20d SMA ($426) would have been a real entry. The brief's
indicator columns actively pointed me away from the correct
verdict.

## Detection (one `fetch_history` call, ~5s)

```python
from trading.data import fetch_history, rsi
bars = fetch_history("ETN", range_="3mo", use_cache=True)
closes = [b.close for b in bars]
rsi_live = rsi(closes, 14)
# or manual:
gains = [max(closes[i] - closes[i-1], 0) for i in range(-14, 0)]
losses = [max(closes[i-1] - closes[i], 0) for i in range(-14, 0)]
rs = (sum(gains)/14) / (sum(losses)/14)
rsi_now = 100 - 100/(1+rs)
print(f"live_rsi={rsi_now:.1f}  brief_rsi=63.0  delta={rsi_now-63.0:+.1f}")
```

If `|rsi_live - rsi_in_brief| > 10`, the focus-list column is
stale and the indicator is no longer saying what the brief claims
it says. **Walk away** unless the entry was a setup you could
justify from the live data alone.

## Rule of thumb

The focus list is a **prior-session ranking on every column**, not
just `intraday_chg_pct`. Treat RSI / mom / vol-spike the same way:
- **Fine for ranking candidates** — a name that screened well
  yesterday is usually still in play today.
- **Never trust as live trade triggers** — a fresh
  `fetch_history(symbol, range_=...)` takes ~5 seconds and gives
  you today's tape.

## Companion stalenesses (already documented)

This indicator-staleness is structurally the same problem as
the existing `intraday_chg_pct` staleness, but the failure mode
is the inverse. Worth treating them as one family:

| Field | Staleness direction | Wrong decision if read live |
|---|---|---|
| `intraday_chg_pct` | yesterday's chg presented as "today's" | no-chase gate blocks clean entries, clears chased ones |
| `rsi` | yesterday's RSI presented as "now" | chase into overbought names that look "buyable" |
| `mom_60d_pct` | yesterday's mom, near-identical usually | mild — over 60d, day-to-day drift is small |
| `20d_rel_volume` | yesterday's relvol | chase-or-no-volume calls based on stale tape |

For all four, the recipe is the same: pull the live cache, recompute,
compare to the brief, and only proceed if the live number still
supports the thesis. The brief's "STALE" banner is on the
top-movers and sector-rotation tables; it is not on the focus
list (which is structurally always a day old). The indicator
columns of the focus list are a quieter version of the same trap.

## Audit convention

When a focus-row indicator was the sole reason a trade looked
attractive and the live fetch flips the verdict, log the rejected
trade with:

```python
audit.append(Event.now(
    kind="note",
    decision="no_trade_stale_indicator_setup_exhausted",
    stale_indicator_check={
        "symbol": "ETN",
        "field": "rsi14",
        "focus_value": 63.0,
        "live_value": 74.7,
        "delta": 11.7,
        "threshold_to_reject": 10,
    },
    # ... rest of payload
))
```

This makes the pattern greppable across ticks: `jq 'select(.stale_indicator_check != null)'`
pulls the rejection log; the post-mortem can compute how many
ticks would have been overbought-chases without the live fetch.

Verified 2026-08-17 17:00Z: ETN logged with `stale_indicator_check:
{focus_rsi: 63.0, live_rsi: 74.7, delta: 11.7}`. Thesis kept on
the watchlist (real catalyst) but entry deferred to a pullback
to 20d SMA ~$426 or a close below $450 with positive breadth.
